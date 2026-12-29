"""Transfer a freshly packaged kit to the dedicated local Linux rehearsal host."""

import json
import os
import platform
import re
import subprocess

from scripts.package_release import package
from scripts.release_files import ROOT, read_json

# No checkout, test answers, host processes' environment, or database credentials
# enter the disposable projects. The caller supplies the offline wheel directory.
_LINUX = """set -euo pipefail
umask 077
work=$(mktemp -d /tmp/busconfig-check.XXXXXXXX)
cd "$work"
cat > kit.tgz
printf '%s  kit.tgz\\n' "$1" | sha256sum --check --status -
tar --no-same-owner -xzf kit.tgz
cd kit
find . -type d -exec chmod 0755 {} +
find . -type f -exec chmod 0444 {} +
extra=()
if [[ "$3" == 1 ]]; then extra=(--sudo); fi
python3 -B -m scripts.rehearsal --wheelhouse "$2" --output "$work/result" "${extra[@]}"
"""


def exercise(folder):
    wheels = os.environ.get("BUSCONFIG_RELEASE_WHEELS", "")
    if not re.fullmatch(r"/[a-zA-Z0-9._/-]+", wheels):
        raise RuntimeError("Set BUSCONFIG_RELEASE_WHEELS to the absolute Linux wheel directory")
    sudo = os.environ.get("BUSCONFIG_RELEASE_SUDO", "0")
    if sudo not in ("0", "1"):
        raise RuntimeError("Set BUSCONFIG_RELEASE_SUDO to 0 or 1")
    bridge = os.environ.get("BUSCONFIG_RELEASE_LIMA")
    env = {
        k: os.environ[k]
        for k in ("HOME", "PATH", "TMPDIR", "XDG_CACHE_HOME", "LIMA_HOME")
        if k in os.environ
    }
    command = []
    if bridge:
        if not re.fullmatch("[a-z0-9][a-z0-9-]{0,30}", bridge):
            raise RuntimeError("Use a dedicated local Lima instance name")
        command = ["limactl", "shell", "--workdir=/tmp", bridge]
        if "BUSCONFIG_RELEASE_LIMA_HOME" in os.environ:
            env["HOME"] = os.environ["BUSCONFIG_RELEASE_LIMA_HOME"]
    elif platform.system() != "Linux":
        raise RuntimeError("Run on Linux or configure BUSCONFIG_RELEASE_LIMA")

    archive = folder / "kit.tgz"
    checksum = package(ROOT, archive, candidate=True)
    with archive.open("rb") as f:
        job = subprocess.run(
            [*command, "bash", "-c", _LINUX, "check", checksum, wheels, sudo],
            stdin=f,
            capture_output=True,
            env=env,
            cwd="/tmp",
            timeout=3600,
        )
    if job.returncode:
        # Only display known diagnostics from our own controlled command.
        steps = re.findall(rb"^Linux operator step failed \(([a-z]+)\)$", job.stderr, re.M)
        step = steps[-1].decode() if steps else "prerequisites, verification or teardown"
        raise RuntimeError(f"Linux rehearsal failed at {step}. See docs/operations/runbook.md.")
    report = json.loads(job.stdout)
    proof = folder / "rehearsal.json"
    proof.write_bytes(job.stdout)
    assert read_json(proof) == report
    print("Linux rehearsal", report["build"]["image"], checksum, report["elapsed_s"])
    return report
