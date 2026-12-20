"""Capture only complete single-link objects and install them in a fresh volume."""

import hashlib
import os
import re
import stat
from contextlib import contextmanager

from busconfig.workflow.files import MAX_OBJECT


def directory(path, *, empty=False):
    if path.resolve() != path.absolute() or not path.is_dir():
        raise ValueError("INVALID_DIRECTORY")
    if empty and any(path.iterdir()):
        raise ValueError("TARGET_NOT_EMPTY")


def flush_directory(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def new_directory(path, *, shared=False):
    directory(path.parent)
    path.mkdir(mode=0o700)
    if shared:
        # An operator-owned 0700 parent encloses the dedicated transfer group.
        path.chmod(0o2770)


@contextmanager
def regular(path):
    if path.resolve() != path.absolute():
        raise ValueError("INVALID_FILE")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("INVALID_FILE")
        yield f


@contextmanager
def new_file(path, *, shared=False):
    with path.open("xb") as f:
        os.fchmod(f.fileno(), 0o640 if shared else 0o600)
        yield f
        f.flush()
        os.fsync(f.fileno())


def fingerprint_file(f):
    f.seek(0)
    digest = hashlib.file_digest(f, "sha256").hexdigest()
    f.seek(0)
    return {"bytes": os.fstat(f.fileno()).st_size, "sha256": digest}


def _object(path):
    if not re.fullmatch("[a-f0-9]{64}", path.name):
        raise ValueError("INVALID_OBJECT")
    with regular(path) as f:
        size = os.fstat(f.fileno()).st_size
        if size > MAX_OBJECT:
            raise ValueError("INVALID_OBJECT")
        data = f.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != path.name:
        raise ValueError("INVALID_OBJECT")
    return data


def _read_store(root, destination=None, *, shared=False):
    directory(root)
    source = root / "objects"
    if set(root.iterdir()) != {source}:
        raise ValueError("INVALID_LAYOUT")
    directory(source)
    result = {}
    for path in sorted(source.iterdir()):
        data = _object(path)
        if destination is not None:
            with new_file(destination / path.name, shared=shared) as output:
                if output.write(data) != len(data):
                    raise OSError("Short write")
        result["sha256:" + path.name] = len(data)
    return result


def scan_store(root):
    return _read_store(root)


def copy_store(root, target, *, shared=False):
    directory(target, empty=True)
    if root.is_relative_to(target) or target.is_relative_to(root):
        raise ValueError("OVERLAPPING_DIRECTORIES")
    destination = target / "objects"
    new_directory(destination, shared=shared)
    result = _read_store(root, destination, shared=shared)
    flush_directory(destination)
    flush_directory(target)
    if scan_store(target) != result:
        raise ValueError("COPY_MISMATCH")
    return result
