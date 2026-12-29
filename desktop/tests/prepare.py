"""Prepare a separate, synthetic offline test kit. Never copy a live project."""

import argparse
import hashlib
import json
import shutil
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from desktop.tests.acceptance import MANUAL
from synthetic.renderers.desktop import render
from tests.desktop.helpers import Client
from tests.desktop.prior import prior

ROOT = Path(__file__).resolve().parents[2]
FILES = (
    "desktop/tests/check_pair.py",
    "desktop/tests/host.ps1",
    "desktop/tests/workstation.ps1",
    "desktop/tests/rehearsal.ps1",
    "desktop/tests/rehearse.py",
    "tests/__init__.py",
    "tests/desktop/__init__.py",
    "tests/desktop/helpers.py",
    "tests/desktop/pipe_host.py",
    "tests/desktop/prior.py",
)


def build(destination):
    output = destination.resolve()
    if output.exists() or output.is_relative_to(ROOT):
        raise ValueError("Choose a fresh test directory outside the checkout")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp)
        kit = stage / "kit"
        sample = render(kit / "sample")
        with closing(Client(stage)) as client:
            client.create()
            client.publish_library(sample / "library.xlsx")
            client.publish_experience(client.import_experience(sample)["draft"])
            client.bind(sample)
            root = client.run()
            client.confirm(root)
            prior(kit / "prior", client.app.store.folder)
        for name in FILES:
            target = kit / name.removeprefix("desktop/tests/")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        (kit / "manual.template.json").write_text(
            json.dumps(dict.fromkeys((*MANUAL, "notes_sha256")), indent=2), encoding="utf-8"
        )
        checks = []
        for path in sorted(kit.rglob("*")):
            if path.is_file():
                pin = hashlib.sha256(path.read_bytes()).hexdigest()
                checks.append(f"{pin}  {path.relative_to(kit).as_posix()}\n")
        data = "".join(checks).encode()
        (kit / "SHA256SUMS").write_bytes(data)
        kit.rename(output)
        print("Synthetic kit SHA256SUMS", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args().output)
