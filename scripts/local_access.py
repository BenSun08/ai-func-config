"""Generate a reviewer token without printing it or changing existing files."""

import os
import secrets
from pathlib import Path


def create(path: Path):
    with os.fdopen(
        os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="ascii"
    ) as stream:
        stream.write("BUSCONFIG_REVIEWER_TOKEN=" + secrets.token_hex(32) + "\n")


if __name__ == "__main__":
    try:
        create(Path(".env.access.local"))
    except FileExistsError:
        raise SystemExit("Existing .env.access.local preserved.") from None
