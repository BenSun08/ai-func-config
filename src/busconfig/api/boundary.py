"""Strict HTTP inputs and safe, stable response codes."""

import re
from typing import Annotated

from pydantic import StringConstraints
from starlette.responses import JSONResponse

from busconfig.persistence.records import Conflict, Missing

SAFE = r"^[\p{L}\p{N}_][\p{L}\p{N}:.\-_]{0,159}$"
PublicId = Annotated[str, StringConstraints(strict=True, pattern=SAFE)]


class Problem(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code
        super().__init__(code)


def error_response(exc):
    if isinstance(exc, Problem):
        return JSONResponse({"code": exc.code}, exc.status)
    if isinstance(exc, Missing):
        return JSONResponse({"code": "NOT_FOUND"}, 404)
    if isinstance(exc, Conflict):
        code = str(exc)
        if code == "STALE_GENERATION":
            code = "STALE_INPUT_GENERATION"
        if not re.fullmatch("[A-Z][A-Z0-9_]{0,70}", code):
            code = "CONFLICT"
        return JSONResponse({"code": code}, 409)
    return JSONResponse({"code": "INVALID_REQUEST"}, 422)


def read(request, kind):
    try:
        if (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            raise ValueError
        body = request.state.raw
        if b"\\u0000" in body:
            raise ValueError
        return kind.model_validate_json(body)
    except (ValueError, TypeError, RecursionError, OverflowError):
        raise Problem(422, "INVALID_REQUEST") from None


def mutation_key(request):
    headers = request.headers.getlist("idempotency-key")
    if len(headers) != 1 or not re.fullmatch(r"[A-Za-z0-9_.:~-]{1,160}", headers[0]):
        raise Problem(422, "INVALID_REQUEST")
    return headers[0]
