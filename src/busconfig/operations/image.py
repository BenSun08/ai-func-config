"""Report the installed code, migrations and prompt contracts. No service credentials."""

import hashlib
import json
import os
import platform
from importlib.metadata import version
from pathlib import Path

import busconfig
from busconfig.models.compare import COMPARE
from busconfig.models.endpoint import CHAT_HASH, SERVER, WEIGHTS
from busconfig.models.extract import EXTRACT, LINK
from busconfig.persistence import exports
from busconfig.persistence.migrate import migrations
from busconfig.workflow import records


def software():
    root = Path(busconfig.__file__).resolve().parent
    files = {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    return {
        "version": version("ai-func-config"),
        "python": platform.python_version(),
        "machine": platform.machine(),
        "uid": os.geteuid(),
        "schema": {m.name: m.checksum for m in migrations()},
        "workflow": records.VERSION,
        "export": exports.VERSION,
        "model": {"weights": WEIGHTS, "server": SERVER, "template": CHAT_HASH},
        "prompts": {
            item.name: hashlib.sha256(item.prompt.encode()).hexdigest()
            for item in (EXTRACT, LINK, COMPARE)
        },
        "files": files,
    }


if __name__ == "__main__":
    print(json.dumps(software(), sort_keys=True))
