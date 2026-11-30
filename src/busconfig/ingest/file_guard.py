"""Bound and validate pinned local OOXML bytes before handing them to a document parser."""

import hashlib
import stat
import zlib
from copy import copy
from io import BytesIO
from pathlib import Path, PureWindowsPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from busconfig.domain.contracts import ArchiveLimits, SourceDocument
from busconfig.domain.invariants import SourceIdentityError


class ArchiveGuardError(ValueError):
    def __init__(self, code: str, limits: ArchiveLimits, member: str | None = None):
        self.code = code
        self.limits = limits
        self.member = member
        super().__init__(code)


def _check_directory(members: list[ZipInfo], limits: ArchiveLimits) -> None:
    if len(members) > limits.max_members:
        raise ArchiveGuardError("ARCHIVE_MEMBER_LIMIT", limits)
    if sum(info.file_size for info in members) > limits.max_expanded_bytes:
        raise ArchiveGuardError("ARCHIVE_EXPANSION_LIMIT", limits)

    names = set()
    for info in members:
        # orig_filename retains characters that ZipInfo can truncate or normalize.
        name = info.orig_filename
        part = name.removesuffix("/")
        if (
            "\x00" in name
            or "\\" in name
            or PureWindowsPath(name).drive
            or any(segment in {"", ".", ".."} for segment in part.split("/"))
            or stat.S_ISLNK(info.external_attr >> 16)
            or part in names
        ):
            raise ArchiveGuardError("ARCHIVE_UNSAFE_ENTRY", limits, name)
        names.add(part)
        # ZIP flags 0, 5 and 6 denote encryption, patched data and strong encryption.
        if info.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or info.flag_bits & 0x61:
            raise ArchiveGuardError("ARCHIVE_UNSUPPORTED_ENTRY", limits, name)


def _verify_member_size(archive: ZipFile, info: ZipInfo, limits: ArchiveLimits) -> None:
    # ZipExtFile clips its output to the directory's claimed size. Allow one extra
    # byte to expose an undercount, and bound each inflate before any parser read().
    probe = copy(info)
    probe.file_size += 1
    size = 0
    with archive.open(probe) as stream:
        while chunk := stream.read(64 * 1024):
            size += len(chunk)
    if size != info.file_size:
        raise ArchiveGuardError("ARCHIVE_INVALID", limits, info.orig_filename)


def read_guarded_archive(source: SourceDocument, limits: ArchiveLimits) -> bytes:
    """Check all directory entries before reading any member. Return the same pinned bytes."""
    with Path(source.original_path).open("rb") as stream:
        data = stream.read(limits.max_file_bytes + 1)
    if len(data) > limits.max_file_bytes:
        raise ArchiveGuardError("ARCHIVE_FILE_LIMIT", limits)
    if "sha256:" + hashlib.sha256(data).hexdigest() != source.byte_hash:
        raise SourceIdentityError("SOURCE_HASH_MISMATCH", source.document_id)

    try:
        with ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            _check_directory(members, limits)
            for info in members:
                _verify_member_size(archive, info, limits)
    except NotImplementedError as exc:
        raise ArchiveGuardError("ARCHIVE_UNSUPPORTED_ENTRY", limits) from exc
    except (BadZipFile, EOFError, UnicodeDecodeError, zlib.error) as exc:
        raise ArchiveGuardError("ARCHIVE_INVALID", limits) from exc
    return data
