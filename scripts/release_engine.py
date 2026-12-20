"""Linux operator commands against the local Unix socket only."""

import json
import os
import platform
import re
import secrets
import subprocess
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.release_files import ROOT, ReleaseError, digest, encoded, require, verify_bundle
from scripts.release_wheels import pins, planned, verify

IMAGE = re.compile(r"sha256:[0-9a-f]{64}")
BASE_ARGS = (
    "--pull",
    "never",
    "--read-only",
    "--cap-drop",
    "ALL",
    "--security-opt",
    "no-new-privileges",
)
ENV = {"PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "LC_ALL": "C.UTF-8"}


class Docker:
    def __init__(self, *, sudo=False):
        self.prefix = (["sudo", "-n"] if sudo else []) + [
            "docker",
            "--host",
            "unix:///var/run/docker.sock",
        ]

    def run(self, *args, timeout=90, step="Docker", data=None, diagnostics=()):
        try:
            p = subprocess.run(
                [*self.prefix, *args],
                input=data if data is not None else b"",
                cwd=ROOT,
                capture_output=True,
                timeout=timeout,
                env={**ENV, "HOME": str(Path.home())},
            )
        except (OSError, subprocess.TimeoutExpired):
            raise ReleaseError(f"{step} could not complete on the local engine") from None
        if p.returncode:
            for code in diagnostics:
                if code.encode("ascii") in p.stderr.splitlines():
                    raise ReleaseError(f"{step}: {code}")
            raise ReleaseError(f"{step} failed on the local engine")
        return p.stdout.decode().strip()

    def image(self, tag):
        line = self.run(
            "image",
            "inspect",
            "--format",
            "{{.Id}} {{.Os}} {{.Architecture}}",
            tag,
            step="Local image check",
        )
        identity, system, arch = line.split()
        require(
            IMAGE.fullmatch(identity) and (system, arch) == ("linux", "amd64"),
            "Expected a local Linux amd64 image",
        )
        return identity

    def host(self):
        require(
            platform.system() == "Linux" and platform.machine() == "x86_64" and os.geteuid() != 0,
            "Use a regular Linux amd64 operator account",
        )
        return {
            "engine": self.run("version", "--format", "{{.Server.Version}}"),
            "compose": self.run("compose", "version", "--short"),
            "machine": platform.machine(),
            "system": platform.system(),
            "kernel": platform.release(),
            "python": platform.python_version(),
            "cpus": os.cpu_count(),
            "memory_bytes": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"),
        }


def software(engine, image, origin):
    require(IMAGE.fullmatch(image) and engine.image(image) == image, "Unexpected runtime image")
    installed = json.loads(
        engine.run(
            "run",
            "--rm",
            *BASE_ARGS,
            "--network",
            "none",
            image,
            "python",
            "-IB",
            "-m",
            "busconfig.operations.image",
            step="Installed software check",
        )
    )
    files = installed.pop("files")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    require(
        {f"src/busconfig/{key}": value for key, value in files.items()} == origin["runtime"]
        and installed["version"] == version
        and installed["uid"] == 10001
        and installed["python"].startswith("3.12.")
        and installed["machine"] == "x86_64",
        "Installed runtime differs from the checkout",
    )
    installed["runtime_sha256"] = digest(encoded(origin["runtime"]))
    installed["installed_files"] = len(files)
    return installed


def _layers(engine, image):
    layers = json.loads(
        engine.run("image", "inspect", "--format", "{{json .RootFS.Layers}}", image)
    )
    require(
        isinstance(layers, list)
        and len(layers) > 1
        and all(isinstance(layer, str) and IMAGE.fullmatch(layer) for layer in layers),
        "Expected an ordered image layer inventory",
    )
    return layers


def build(engine, wheels, *, repeat=False):
    origin = verify_bundle()
    host = engine.host()
    require(
        wheels.is_absolute()
        and wheels.resolve() == wheels
        and re.fullmatch(r"/[a-zA-Z0-9._/-]+", str(wheels)),
        "Use an absolute local wheel directory",
    )
    plan = planned(ROOT)
    verify(wheels, plan)
    toolchain = {key: {"pin": ref, "image": engine.image(ref)} for key, ref in pins(ROOT).items()}
    # Compose writes its project name into the image configuration. Keep that
    # label stable across builds but never reuse a temporary build tag.
    project = "bc-build-" + digest(encoded(origin["runtime"]))[:24]
    images = []
    for _ in range(2 if repeat else 1):
        tag = "busconfig-local:kit-" + secrets.token_hex(16)
        with TemporaryDirectory() as work:
            env = Path(work) / "build.env"
            env.write_text(f"BUILD_TAG={tag}\nWHEELHOUSE={wheels}\n")
            args = (
                "compose",
                "--env-file",
                str(env),
                "-p",
                project,
                "-f",
                str(ROOT / "deploy/build.yaml"),
            )
            engine.run(*args, "config", "--quiet", step="Build configuration")
            engine.run(
                *args,
                "--progress",
                "plain",
                "build",
                "--no-cache",
                "--provenance=false",
                timeout=600,
                step="Offline build",
            )
        image = engine.image(tag)
        layers = _layers(engine, image)
        images.append(dict(image=image, layers=layers, software=software(engine, image, origin)))
    if repeat:
        require(images[0] == images[1], "Cold builds disagree")
    verify(wheels, plan)
    require(origin == verify_bundle(), "Build inputs changed while packaging")
    return {
        "schema": "busconfig-build-v1",
        "host": host,
        "commit": origin["commit"],
        "candidate": origin["candidate"],
        "inputs": digest(encoded(origin)),
        "operator": origin["operator"],
        "toolchain": toolchain,
        "build_project": project,
        "wheel_count": len(plan),
        "builds": len(images),
        **images[0],
    }


def verify_build(engine, receipt):
    origin = verify_bundle()
    require(isinstance(receipt, dict), "Expected a build receipt object")
    require(
        type(receipt.get("builds")) is int and receipt["builds"] == 2,
        "Installation requires build --repeat",
    )
    require(
        receipt["schema"] == "busconfig-build-v1"
        and receipt["inputs"] == digest(encoded(origin))
        and receipt["commit"] == origin["commit"]
        and receipt["candidate"] is origin["candidate"]
        and receipt["operator"] == origin["operator"]
        and receipt["software"] == software(engine, receipt["image"], origin)
        and receipt.get("layers") == _layers(engine, receipt["image"])
        and receipt["toolchain"]
        == {k: {"pin": v, "image": engine.image(v)} for k, v in pins(ROOT).items()},
        "Build and installation inputs differ",
    )
