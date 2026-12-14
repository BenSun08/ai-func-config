"""Decode multipart data within the whole-request limit, before native parsing."""

import re
from contextlib import contextmanager
from dataclasses import dataclass
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from python_multipart.exceptions import MultipartParseError
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException

from busconfig.api.boundary import Problem
from busconfig.domain.contracts import ArchiveLimits
from busconfig.persistence.records import Conflict
from busconfig.workflow.files import digest

MAX_FILE = ArchiveLimits().max_file_bytes


@dataclass(frozen=True)
class Part:
    role: str
    name: str
    data: bytes

    @property
    def byte_hash(self):
        return digest(self.data)


@contextmanager
def preflight():
    try:
        yield
    except Conflict:
        raise
    except (
        SyntaxError,
        HTTPException,
        MultipartParseError,
        BadZipFile,
        ParseError,
        ValueError,
        TypeError,
        IndexError,
        KeyError,
        RecursionError,
        OverflowError,
    ):
        raise Problem(422, "INVALID_DOCUMENT") from None


async def decode(request, metadata=None):
    parts = []
    command = None
    with preflight():
        if request.headers.get("content-type", "").split(";")[0].strip() != "multipart/form-data":
            raise ValueError
        async with request.form(max_files=6, max_fields=1, max_part_size=65536) as form:
            for key, value in form.multi_items():
                if isinstance(value, UploadFile):
                    name = value.filename
                    if (
                        not name
                        or len(name.encode()) > 240
                        or name != name.strip()
                        or name.startswith(".")
                        or re.search(r"[/\\:\x00-\x1f\x7f]", name)
                    ):
                        raise ValueError
                    data = await value.read(MAX_FILE + 1)
                    if len(data) > MAX_FILE:
                        raise Problem(413, "REQUEST_TOO_LARGE")
                    if not data:
                        raise ValueError
                    parts.append(Part(key, name, data))
                elif key == "metadata" and metadata and command is None and "\\u0000" not in value:
                    command = metadata.model_validate_json(value)
                else:
                    raise ValueError
        if not parts or (metadata is not None and command is None):
            raise ValueError
    return command, parts
