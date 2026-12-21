"""Identity, lifecycle and live checks for the single-user Linux project."""

import http.client
import json
import os
import re
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from scripts.release_engine import IMAGE
from scripts.release_files import ROOT, read_json, regular, require, write_json


def _location(path):
    require(
        path.is_absolute()
        and path.resolve() == path
        and re.fullmatch(r"/[a-zA-Z0-9._/-]+", str(path))
        and not path.is_relative_to(ROOT),
        "Use a separate absolute path without redirects",
    )


def _private(path, mode):
    info = path.stat()
    require(
        info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == mode,
        "Unexpected owner or permissions",
    )
    if mode == 0o700:
        require(path.is_dir() and not path.is_symlink(), "Expected private directory")
    else:
        regular(path)
        require(info.st_nlink == 1, "Unexpected linked file")


@dataclass(frozen=True)
class Target:
    root: Path
    image: str
    port: int
    purpose: str
    instance: str

    def __post_init__(self):
        _location(self.root)
        require(
            IMAGE.fullmatch(self.image)
            and type(self.port) is int
            and 1024 <= self.port <= 65535
            and self.purpose in ("active", "recovery")
            and re.fullmatch("[a-f0-9]{32}", self.instance),
            "Invalid instance settings",
        )

    @property
    def project(self):
        return "bc-" + self.instance

    @property
    def private(self):
        return self.root / "private"

    @property
    def env(self):
        return self.root / "server.env"

    def settings(self):
        return (
            f"INSTANCE_ID={self.instance}\nAPP_IMAGE={self.image}\n"
            f"PRIVATE_DIR={self.private}\nAPI_PORT={self.port}\n"
        ).encode("ascii")

    @classmethod
    def create(cls, root, image, port, purpose):
        fields = dict(image=image, port=port, purpose=purpose, instance=secrets.token_hex(16))
        target = cls(root, **fields)
        root.mkdir(mode=0o700)
        target.private.mkdir(mode=0o700)
        for name in ("database", "reviewer", "bootstrap"):
            path = target.private / name
            with path.open("xb") as file:
                file.write(secrets.token_hex(32).encode() + b"\n")
                # Bind mounts keep host permissions across different container UIDs.
                # Neither enclosing directory is traversable by another host user.
                os.fchmod(file.fileno(), 0o444)
        write_json(root / "instance.json", fields)
        with target.env.open("xb") as file:
            os.fchmod(file.fileno(), 0o600)
            file.write(target.settings())
        return cls.load(root)

    @classmethod
    def load(cls, root):
        _location(root)
        _private(root, 0o700)
        path = root / "instance.json"
        _private(path, 0o600)
        target = cls(root, **read_json(path))
        _private(target.env, 0o600)
        require(target.env.read_bytes() == target.settings(), "Unexpected Compose settings")
        _private(target.private, 0o700)
        distinct = set()
        for name in ("database", "reviewer", "bootstrap"):
            credential = target.private / name
            _private(credential, 0o444)
            with credential.open("rb") as stream:
                value = stream.read(66)
            require(
                re.fullmatch(rb"[a-f0-9]{64}\n", value) and len(set(value)) >= 11,
                "Invalid instance credential",
            )
            distinct.add(value)
        require(len(distinct) == 3, "Use separate instance credentials")
        return target

    def compose(self, engine, *args, timeout=120, step="Compose", data=None, diagnostics=()):
        require(Target.load(self.root) == self, "Changed instance settings")
        return engine.run(
            "compose",
            "-p",
            self.project,
            "--env-file",
            str(self.env),
            "-f",
            str(ROOT / "deploy/compose.yaml"),
            *args,
            timeout=timeout,
            step=step,
            data=data,
            diagnostics=diagnostics,
        )


def check_container(target, service, report):
    api = service == "api"
    networks = [target.project + "_default"]
    published = {}
    if api:
        networks.append(target.project + "_loopback")
        published = {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(target.port)}]}
    require(
        service in ("api", "worker")
        and report
        == dict(
            image=target.image,
            project=target.project,
            service=service,
            status="healthy",
            user="10001:10001",
            read_only=True,
            volumes=[target.project + "_artifacts"],
            networks=networks,
            published=published,
        ),
        "Application image, mounts, health or loopback mapping differ",
    )


# Inspect only runtime identity and networking. Never read the container environment.
_INSPECT = """{{.Image}}
{{index .Config.Labels "com.docker.compose.project"}}
{{index .Config.Labels "com.docker.compose.service"}}
{{.State.Health.Status}}
{{.Config.User}}
{{.HostConfig.ReadonlyRootfs}}
{{json .Mounts}}
{{json .NetworkSettings.Networks}}
{{json .NetworkSettings.Ports}}"""


def service_id(engine, target, name):
    value = target.compose(engine, "ps", "-q", name)
    require(re.fullmatch("[0-9a-f]{64}", value), "Expected one running service")
    return value


def inspect(engine, target, name, db_image):
    cid = service_id(engine, target, name)
    image, project, service, status, user, readonly, mounts, networks, published = engine.run(
        "inspect", "--format", _INSPECT, cid
    ).splitlines()
    destination = "/var/lib/postgresql/data" if name == "db" else "/var/lib/busconfig"
    attached = [m for m in json.loads(mounts) if m["Type"] == "volume"]
    require(
        len(attached) == 1 and attached[0]["Destination"] == destination and attached[0]["RW"],
        "Expected a writable service volume",
    )
    info = dict(
        image=image,
        project=project,
        service=service,
        status=status,
        user=user,
        read_only=readonly == "true",
        volumes=[attached[0]["Name"]],
        networks=sorted(json.loads(networks)),
        published=json.loads(published),
    )
    if name == "db":
        require(
            image == db_image
            and project == target.project
            and service == name
            and status == "healthy"
            and info["volumes"] == [project + "_postgres"]
            and info["networks"] == [project + "_default"]
            and not any(info["published"].values()),
            "Unexpected database service",
        )
    else:
        check_container(target, name, info)
    return info


def request(target, path, *, authenticated=False, expected=200, binary=False, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", target.port, timeout=10)
    headers = {}
    if authenticated:
        token = (target.private / "reviewer").read_text("ascii").strip()
        headers["Authorization"] = "Bearer " + token
    try:
        if payload is None:
            conn.request("GET", path, headers=headers)
        else:
            headers["Content-Type"] = "application/json"
            headers["Idempotency-Key"] = uuid4().hex
            conn.request("POST", path, json.dumps(payload), headers=headers)
        response = conn.getresponse()
        require(response.status == expected, "Unexpected response on the local port")
        if binary:
            # Both recovery and restart probes read the effective signed copy.
            require(
                response.getheader("X-Export-Current") == "true",
                "Expected the current signed workbook",
            )
        limit = 8 * 1024 * 1024
        content = response.read(limit + 1)
        require(len(content) <= limit, "Host response exceeds the demo limit")
        return content if binary else json.loads(content)
    finally:
        conn.close()


def health(engine, target, db_image):
    services = {name: inspect(engine, target, name, db_image) for name in ("db", "api", "worker")}
    require(
        engine.run("network", "inspect", "--format", "{{.Internal}}", target.project + "_default")
        == "true",
        "Expected an internal network",
    )
    for page in ("live", "ready"):
        require(request(target, "/health/" + page) == {"status": "ok"}, "Unhealthy API")
    request(target, "/session", expected=401)
    require(
        request(target, "/session", authenticated=True)["role"] == "reviewer",
        "Local reviewer session failed",
    )
    stats = target.compose(
        engine,
        "exec",
        "-T",
        "worker",
        "python",
        "-IB",
        "-c",
        "import os,shutil; p='/var/lib/busconfig'; "
        "print(os.geteuid(),os.getegid(),shutil.disk_usage(p).free); "
        "print(*(f'{s.st_uid} {s.st_gid} {s.st_mode&511}' "
        "for s in (os.stat(p),os.stat(p+'/objects'))))",
    )
    uid, gid, free, *modes = map(int, stats.split())
    require(
        (uid, gid) == (10001, 10001) and modes == [uid, gid, 0o700] * 2 and free > 0,
        "Unexpected artifact storage ownership or capacity",
    )
    return dict(
        services=services,
        live=200,
        ready=200,
        guest=401,
        reviewer=200,
        artifacts=dict(uid=uid, gid=gid, mode="0700", free_bytes=free),
    )


def monitor(engine, target, run_id=None):
    args = ["--run-id", run_id] if run_id else []
    return json.loads(
        target.compose(
            engine,
            "exec",
            "-T",
            "worker",
            "python",
            "-IB",
            "-m",
            "busconfig.operations.monitor",
            *args,
            step="Worker diagnostics",
        )
    )
