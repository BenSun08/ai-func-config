"""Launch one hash-checked Qwen server in local CPU mode on loopback."""

import argparse
import hashlib
import os
from pathlib import Path

from busconfig.models.endpoint import SERVED, WEIGHTS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    args = parser.parse_args()
    try:
        with args.weights.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError:
        parser.error("WEIGHT_UNAVAILABLE")
    if "sha256:" + digest != WEIGHTS:
        parser.error("WEIGHT_MISMATCH")
    command = [
        str(args.server.resolve()),
        "-m",
        str(args.weights.resolve()),
        "--host",
        "127.0.0.1",
        "--port",
        "18193",
        "--alias",
        SERVED,
        "-np",
        "1",
        "-ngl",
        "0",
        "-c",
        "8192",
        "-t",
        "3",
        "--no-ui",
        "--cors-origins",
        "localhost",
        "--offline",
    ]
    try:
        os.execv(command[0], command)
    except OSError:
        parser.error("SERVER_UNAVAILABLE")


if __name__ == "__main__":
    main()
