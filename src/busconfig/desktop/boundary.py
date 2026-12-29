"""Adapters and short-lived local capabilities for a single worker session."""

import re
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from busconfig.desktop.commands import Operation, Purpose, Query

type Clock = Callable[[], int]
type Check = Callable[[], None]


class Fault(Exception):
    """Only a bounded public code may cross the pipe."""

    def __init__(self, code: str):
        if not re.fullmatch(r"[A-Z0-9_]{1,64}", code):
            raise ValueError("Invalid fault code")
        self.code = code
        super().__init__(code)


class Application(Protocol):
    def read(self, query: Query) -> list[dict]: ...
    def execute(self, command: Operation, check: Check) -> dict: ...
    def close(self) -> None: ...


class Credentials(Protocol):
    def get(self, reference: str) -> str: ...


class Provider(Protocol):
    def prepare(self, settings: dict) -> object: ...
    def send(self, pin, headers: dict, body: bytes, *, authorize: Check) -> tuple[int, bytes]: ...


class Files(Protocol):
    def resolve(self, handle: str, purpose: Purpose) -> Path: ...


def milliseconds() -> int:
    return time.time_ns() // 1_000_000


@dataclass(frozen=True)
class Permission:
    path: Path
    purpose: Purpose
    expires: int


class Grants:
    def __init__(self, clock: Clock = milliseconds):
        self.clock = clock
        self.entries: dict[str, Permission] = {}

    def issue(self, path: Path, purpose: Purpose):
        now = self.clock()
        self.entries = {k: v for k, v in self.entries.items() if v.expires > now}
        if len(self.entries) >= 128:
            raise Fault("GRANT_LIMIT")
        if not path.is_absolute() or ".." in path.parts or "\x00" in str(path):
            raise Fault("INVALID_PATH")
        handle = secrets.token_hex(24)
        self.entries[handle] = Permission(path, purpose, now + 900_000)
        return handle

    def resolve(self, handle, purpose):
        grant = self.entries.get(handle)
        if grant is None or grant.purpose != purpose or grant.expires <= self.clock():
            raise Fault("INVALID_GRANT")
        return grant.path

    def clear(self):
        self.entries.clear()
