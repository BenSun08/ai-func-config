"""One local process. Access tokens are supplied by the operator, roles by this server."""

import os
import re
import secrets
from dataclasses import dataclass, field
from hashlib import sha256
from hmac import compare_digest
from threading import Lock
from time import monotonic as clock

from busconfig.api.boundary import Problem

TTL = 3600
COOKIE = "bc_session"
_ROLES = ("viewer", "editor", "reviewer")
_EDITOR_ACTIONS = re.compile(
    r"/(?:orders|orders/[^/]+/(?:documents|runs|context)|runs/[^/]+/cancel|knowledge/imports)"
)


@dataclass(frozen=True)
class Principal:
    role: str
    session_id: str = field(default="", repr=False)
    csrf: str = field(default="", repr=False)
    expires: float = 0

    @property
    def actor(self):
        return self.role


class Accounts:
    def __init__(self, tokens):
        if (
            "reviewer" not in tokens
            or not set(tokens) <= set(_ROLES)
            or any(
                not isinstance(t, str) or not re.fullmatch(r"[A-Za-z0-9._~-]{32,256}", t)
                for t in tokens.values()
            )
            or len(set(tokens.values())) != len(tokens)
        ):
            raise ValueError("Use a distinct random token for each configured local role")
        self._tokens = {role: sha256(t.encode()).digest() for role, t in tokens.items()}
        self._sessions = {}
        self._lock = Lock()

    @classmethod
    def from_env(cls):
        from busconfig.operations.config import deployment, reviewer

        if deployment(os.environ):
            return cls({"reviewer": reviewer()})
        return cls(
            {
                role: value
                for role in _ROLES
                if (value := os.getenv(f"BUSCONFIG_{role.upper()}_TOKEN"))
            }
        )

    def _verify(self, value):
        digest = sha256(value.encode()).digest()
        roles = [r for r, expected in self._tokens.items() if compare_digest(digest, expected)]
        if not roles:
            raise Problem(401, "UNAUTHORIZED")
        return roles[0]

    def login(self, value):
        role = self._verify(value)
        now = clock()
        with self._lock:
            self._sessions = {k: v for k, v in self._sessions.items() if v.expires > now}
            if len(self._sessions) >= 128:
                raise Problem(429, "SESSION_LIMIT")
            identity = Principal(
                role, secrets.token_urlsafe(32), secrets.token_urlsafe(32), now + TTL
            )
            self._sessions[identity.session_id] = identity
            return identity

    def logout(self, who):
        with self._lock:
            self._sessions.pop(who.session_id, None)

    def identity(self, request):
        auth = request.headers.getlist("authorization")
        if auth:
            if len(auth) != 1 or not auth[0].startswith("Bearer "):
                raise Problem(401, "UNAUTHORIZED")
            return Principal(self._verify(auth[0][7:]))
        with self._lock:
            user = self._sessions.get(request.cookies.get(COOKIE))
        if not user or user.expires <= clock():
            raise Problem(401, "UNAUTHORIZED")
        return user

    def authorize(self, request):
        method = request.method
        path = request.scope["path"]
        if method == "GET" and (
            path in {"/", "/health/live", "/health/ready"} or path.startswith("/assets/")
        ):
            return None
        login = method == "POST" and path == "/session"
        user = None if login else self.identity(request)
        if method in {"GET", "HEAD"}:
            return user
        if login or user.session_id:
            expected = request.scope["scheme"] + "://" + request.headers["host"]
            if request.headers.getlist("origin") != [expected]:
                raise Problem(403, "ORIGIN_REQUIRED")
            if login:
                return None
            if request.headers.getlist("x-csrf-token") != [user.csrf]:
                raise Problem(403, "INVALID_CSRF")
        if method == "DELETE" and path == "/session":
            # Bearer authentication cannot identify or revoke a browser session.
            if not user.session_id:
                raise Problem(403, "COOKIE_SESSION_REQUIRED")
            return user
        if user.role == "reviewer" or (
            user.role == "editor" and method == "POST" and _EDITOR_ACTIONS.fullmatch(path)
        ):
            return user
        raise Problem(403, "FORBIDDEN")
