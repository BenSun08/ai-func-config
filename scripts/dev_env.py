"""Create an untracked, owner-only environment for a fresh development volume."""

import argparse
import os
import secrets
from pathlib import Path


def create(path: Path, port=5432):
    if not 1 <= port <= 65535:
        raise ValueError("Invalid PostgreSQL port")
    lines = [f"BUSCONFIG_ADMIN_PASSWORD={secrets.token_hex(24)}"]
    for role, prefix in (("busconfig", "BUSCONFIG"), ("busconfig_test", "BUSCONFIG_TEST")):
        password = secrets.token_hex(24)
        url = f"postgresql://{role}:{password}@127.0.0.1:{port}/{role}"
        lines.extend((f"{prefix}_DB_PASSWORD={password}", f"{prefix}_DATABASE_URL={url}"))
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as file:
        file.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5432)
    args = parser.parse_args()
    try:
        create(Path(".env.dev.local"), args.port)
    except FileExistsError:
        parser.error("Already configured. Existing .env.dev.local preserved.")
