"""Private content-addressed files. Only the process configuration supplies a directory."""

import hashlib
import os
import re
import stat
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from busconfig.persistence.records import Conflict

MAX_OBJECT = 128 * 1024 * 1024


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


class BlobStore:
    def __init__(self, root: Path):
        self.root = root.absolute()
        if self.root.is_symlink():
            raise ValueError("Invalid artifact root")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory = self.root / "objects"
        self.directory.mkdir(mode=0o700, exist_ok=True)
        self._check_directory()

    def _check_directory(self):
        if self.root.is_symlink() or self.directory.is_symlink() or not self.directory.is_dir():
            raise Conflict("ARTIFACT_MISMATCH")

    def path(self, identity: str) -> Path:
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", identity):
            raise ValueError("Invalid artifact digest")
        self._check_directory()
        return self.directory / identity[7:]

    def read(self, identity: str, *, limit=MAX_OBJECT) -> bytes:
        path = self.path(identity)
        if path.is_symlink():
            raise Conflict("ARTIFACT_MISMATCH")
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
                raise Conflict("ARTIFACT_MISMATCH")
            data = stream.read(info.st_size + 1)
        if len(data) > limit or digest(data) != identity:
            raise Conflict("ARTIFACT_MISMATCH")
        return data

    def put(self, data: bytes) -> str:
        if len(data) > MAX_OBJECT:
            raise Conflict("ARTIFACT_TOO_LARGE")
        identity = digest(data)
        target = self.path(identity)
        if target.is_symlink() or target.exists():
            self.read(identity)
            return identity
        directory = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            with _pending(directory, self.directory) as (stream, path):
                if stream.write(data) != len(data):
                    raise OSError("Short write")
                stream.flush()
                os.fsync(stream.fileno())
                stream.seek(0)
                if "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest() != identity:
                    raise OSError("Short write")
                try:
                    os.link(path, target.name, dst_dir_fd=directory, follow_symlinks=True)
                except FileExistsError:
                    # Another writer may have won. Do not replace or assume its bytes.
                    pass
            os.fsync(directory)
        finally:
            os.close(directory)
        self.read(identity)
        return identity


@contextmanager
def _pending(directory, folder):
    if sys.platform == "linux":
        # On the release volume the inode has no name until linkat succeeds.
        # SIGKILL closes the descriptor and cannot leave a partial file to capture.
        fd = os.open(".", os.O_TMPFILE | os.O_RDWR, 0o600, dir_fd=directory)
        with os.fdopen(fd, "w+b") as stream:
            yield stream, f"/proc/self/fd/{fd}"
    else:
        # Developer platforms without Linux anonymous inode publication.
        with tempfile.NamedTemporaryFile(dir=folder, suffix=".tmp") as stream:
            yield stream, stream.name
