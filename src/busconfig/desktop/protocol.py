"""Length-delimited pipe session with one bounded command or read batch per frame."""

import json
import re
import sqlite3
import struct
from pathlib import Path
from typing import BinaryIO

from busconfig.desktop import SYSTEMS
from busconfig.desktop.boundary import Application, Clock, Fault, Grants, milliseconds
from busconfig.desktop.commands import (
    MAX_BATCH,
    MAX_DEADLINE_MS,
    MAX_FRAME,
    VERSION,
    Close,
    Create,
    Grant,
    Health,
    Hello,
    Open,
    Page,
    Query,
    Read,
    Request,
    Response,
    Restore,
    Upgrade,
)
from busconfig.domain.serialization import canonical_json, validate_domain_json

PREFIX = struct.Struct(">I")


def read_exact(stream: BinaryIO, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = stream.read(size - len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


def read_frame(stream, limit=MAX_FRAME):
    (size,) = PREFIX.unpack(read_exact(stream, PREFIX.size))
    if size == 0 or size > limit:
        raise Fault("INVALID_LENGTH")
    return read_exact(stream, size)


def frame(payload: bytes):
    return PREFIX.pack(len(payload)) + payload


def trace_rows(record, limit):
    """Page collections separately. One nested search pass can itself exceed a frame."""
    budget = min(6144, limit - 512)
    for name, value in record.items():
        if isinstance(value, dict):
            entries = sorted(value.items())
        elif isinstance(value, list):
            entries = value
        else:
            entries = [value]
        for start in range(0, max(1, len(entries)), 32):
            block = entries[start : start + 32]
            if isinstance(value, dict):
                block = dict(block)
            elif not isinstance(value, list):
                block = value
            data = canonical_json(block)
            header = {"section": name, "offset": start}
            if len(data) <= budget:
                yield header | {"values": block}
                continue
            # UTF-8 boundaries are preserved. Four bytes per character covers
            # non-BMP code points and escaping a serialized JSON string again.
            size = budget // 4
            text = data.decode("utf-8")
            for pos in range(0, len(text), size):
                yield header | {"part": pos // size, "json": text[pos : pos + size]}


class Session:
    def __init__(self, app: Application | None = None, *, grants=None, clock: Clock = milliseconds):
        self.clock = clock
        self.grants = grants or Grants(clock)
        self.app = app
        self.ready = False
        self.limit, self.batch = MAX_FRAME, MAX_BATCH

    def page(self, query: Query):
        if query.resource == "systems":
            rows = [{"name": name} for name in SYSTEMS]
        elif self.app:
            rows = self.app.read(query)
        else:
            raise Fault("NO_PROJECT")
        if query.resource == "trace" and query.target in {"discovery", "search"} and rows:
            rows = list(trace_rows(rows[0], self.limit))
        stop = query.cursor + query.limit
        if query.resource in {"chapters", "evidence", "scopes", "rule_checks"}:
            # Word runs and schedule history can each fill a whole audit cell.
            # Keep a page inside the pipe frame without splitting a block.
            size = 0
            for index in range(query.cursor, min(stop, len(rows))):
                size += len(canonical_json(rows[index])) + 1
                if index > query.cursor and size > self.limit - 1024:
                    stop = index
                    break
        return Page(
            rows=rows[query.cursor : stop],
            total=len(rows),
            next_cursor=stop if stop < len(rows) else None,
        ).model_dump(mode="json")

    def execute(self, req: Request):
        def check():
            now = self.clock()
            if req.expires <= now:
                raise Fault("DEADLINE")
            if req.expires - now > MAX_DEADLINE_MS:
                raise Fault("INVALID_DEADLINE")

        check()
        command = req.body
        if isinstance(command, Hello):
            if self.ready:
                raise Fault("ALREADY_CONNECTED")
            self.limit, self.batch, self.ready = command.frame, command.batch, True
            return {"version": VERSION, "frame": self.limit, "batch": self.batch}
        if not self.ready:
            raise Fault("HELLO_REQUIRED")
        if isinstance(command, Health):
            return {"ready": True, "version": VERSION}
        if isinstance(command, Read):
            if len(command.queries) > self.batch or (
                len(command.queries) > 1
                and any(
                    q.resource == "release_checks" or (q.resource == "rule_checks" and q.target)
                    for q in command.queries
                )
            ):
                raise Fault("BATCH_LIMIT")
            return {"pages": [self.page(q) for q in command.queries]}
        if isinstance(command, Grant):
            return {"handle": self.grants.issue(Path(command.path), command.purpose)}
        if isinstance(command, Close):
            if self.app:
                self.app.close()
            self.grants.clear()
            return {"closed": True}
        if not self.app:
            raise Fault("UNAVAILABLE")
        result = self.app.execute(command, check)
        if isinstance(command, Open | Create | Restore | Upgrade):
            self.grants.clear()
        return result

    def reply(self, data: bytes) -> bytes:
        ident = None
        try:
            text = data.decode("utf-8")
            validate_domain_json(text)
            raw = json.loads(text)
            if not isinstance(raw, dict):
                raise Fault("INVALID_REQUEST")
            # Correlate errors only after validating the envelope ID.
            candidate = raw.get("id")
            if isinstance(candidate, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", candidate):
                ident = candidate
            if type(raw.get("v")) is not int or raw["v"] != VERSION:
                raise Fault("VERSION_MISMATCH")
            request = Request.model_validate_json(data)
            result = self.execute(request)
            if self.clock() >= request.expires:
                raise Fault("DEADLINE")
            payload = canonical_json(Response(id=ident, result=result))
            if len(payload) > self.limit:
                raise Fault("RESPONSE_LIMIT")
            return payload
        except Fault as exc:
            code = exc.code
        except (ValueError, RecursionError, OverflowError):
            code = "INVALID_REQUEST"
        except (OSError, sqlite3.Error):
            code = "STORAGE_ERROR"
        except Exception:
            code = "WORKER_ERROR"
        return canonical_json(Response(id=ident, error=code))

    def serve(self, reader: BinaryIO, writer: BinaryIO):
        try:
            while True:
                data = read_frame(reader, self.limit)
                writer.write(frame(self.reply(data)))
                writer.flush()
        except (EOFError, BrokenPipeError, Fault):
            # Never try to resynchronize after ambiguous framing.
            return
        finally:
            self.grants.clear()
            if self.app:
                self.app.close()
