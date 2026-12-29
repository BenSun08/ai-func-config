"""Local files, immutable content and a per-project writer lock."""

import hashlib
import os
import re
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from busconfig.desktop.boundary import Fault
from busconfig.domain.serialization import canonical_hash

MAX_OBJECT = 64 * 1024 * 1024
MAX_SOURCE = 16 * 1024 * 1024
MAX_DATABASE = 256 * 1024 * 1024


def digest(data: bytes):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def hex_digest(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", value):
        raise Fault("INVALID_DIGEST")
    return value[7:]


def local(path: Path) -> Path:
    """Reject UNC, device paths, alternate streams, junctions and symlink ancestors."""
    if not path.is_absolute() or ".." in path.parts:
        raise Fault("INVALID_PATH")
    if os.name == "nt" and (
        not re.fullmatch("[a-zA-Z]:", path.drive)
        or any(":" in part or part.endswith((" ", ".")) for part in path.parts[1:])
        or path.is_reserved()
    ):
        raise Fault("INVALID_PATH")
    for parent in (*reversed(path.parents), path):
        try:
            info = parent.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise Fault("UNSAFE_PATH")
    return path


def directory_id(path: Path) -> str:
    """Bind recovery to the directory itself, including across a same-parent rename."""
    if not local(path).is_dir():
        raise Fault("STAGING_MISMATCH")
    info = path.stat()
    if not info.st_ino:
        raise Fault("STAGING_MISMATCH")
    return canonical_hash([info.st_dev, info.st_ino])


def read_file(path: Path, limit=MAX_SOURCE) -> bytes:
    if not local(path).is_file():
        raise Fault("MISSING_FILE")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        if before.st_size > limit or not stat.S_ISREG(before.st_mode):
            raise Fault("FILE_LIMIT")
        data = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if (
        len(data) != before.st_size
        or before.st_size != after.st_size
        or before.st_mtime_ns != after.st_mtime_ns
    ):
        raise Fault("FILE_CHANGED")
    return data


def sync_folder(path: Path):
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def publish(staged: Path, final: Path):
    """Same-directory rename. Call under the writer lock or to a fresh output name."""
    if staged.parent != final.parent or local(final).exists():
        raise Fault("DESTINATION_EXISTS")
    if os.name == "nt":
        import ctypes
        from ctypes.wintypes import BOOL, DWORD, LPCWSTR

        move = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
        move.argtypes = (LPCWSTR, LPCWSTR, DWORD)
        move.restype = BOOL
        if not move(str(staged), str(final), 8):  # MOVEFILE_WRITE_THROUGH, no replace
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        staged.rename(final)
        sync_folder(final.parent)


def write_file(path: Path, data: bytes):
    with local(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def verify_object(folder: Path, key: str, size: int) -> bytes:
    if not 0 <= size <= MAX_OBJECT:
        raise Fault("FILE_LIMIT")
    data = read_file(folder / hex_digest(key), MAX_OBJECT)
    if len(data) != size or digest(data) != key:
        raise Fault("OBJECT_MISMATCH")
    return data


def immutable(folder: Path, data: bytes, inject) -> str:
    if len(data) > MAX_OBJECT:
        raise Fault("FILE_LIMIT")
    key = digest(data)
    final = local(folder / hex_digest(key))
    if not final.exists():
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".pending-", delete=False) as stream:
            staged = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            inject("before_publish")
            publish(staged, final)
            inject("after_publish")
        finally:
            staged.unlink(missing_ok=True)
    verify_object(folder, key, len(data))
    return key


@contextmanager
def writer(folder: Path):
    with local(folder / "writer.lock").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise Fault("PROJECT_BUSY") from exc
        # Closing the handle, including abrupt process death, releases the lock.
        yield
