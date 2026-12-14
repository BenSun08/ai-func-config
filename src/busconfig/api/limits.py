"""Authenticate before reading a bounded body. Do not log headers, input or error text."""

import asyncio
import logging
import re

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse

from busconfig.api.boundary import Problem, error_response, mutation_key

MAX_BODY = 32 * 1024 * 1024
MAX_JSON = 64 * 1024
CSP = (
    "default-src 'self'; frame-ancestors 'none'; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; connect-src 'self'"
)
_LOG = logging.getLogger(__name__)


async def _body(request):
    content = request.headers.getlist("content-type")
    sizes = request.headers.getlist("content-length")
    if len(content) > 1 or len(sizes) > 1 or (sizes and not re.fullmatch(r"[0-9]{1,16}", sizes[0])):
        raise Problem(400, "INVALID_HEADERS")
    multipart = bool(content and content[0].lower().startswith("multipart/form-data"))
    limit = MAX_BODY if multipart else min(MAX_JSON, MAX_BODY)
    if sizes and int(sizes[0]) > limit:
        raise Problem(413, "REQUEST_TOO_LARGE")
    data = bytearray()
    async with asyncio.timeout(30):
        async for chunk in request.stream():
            if len(data) + len(chunk) > limit:
                raise Problem(413, "REQUEST_TOO_LARGE")
            data.extend(chunk)
    return bytes(data)


class Boundary:
    def __init__(self, app, accounts):
        self.app = app
        self.accounts = accounts
        self.slots = asyncio.Semaphore(8)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope, receive)
        started = False

        async def secured(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers["cache-control"] = "no-store"
                headers["x-content-type-options"] = "nosniff"
                headers["referrer-policy"] = "no-referrer"
                headers["content-security-policy"] = CSP
                headers["x-frame-options"] = "DENY"
            await send(message)

        try:
            hosts = request.headers.getlist("host")
            if len(hosts) != 1 or not re.fullmatch(
                r"(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?", hosts[0]
            ):
                raise Problem(400, "INVALID_HOST")
            request.state.user = self.accounts.authorize(request)
            if request.method not in {"GET", "HEAD"} and scope["path"] != "/session":
                request.state.key = mutation_key(request)
            if self.slots.locked():
                raise Problem(503, "BUSY")
            async with self.slots:
                request.state.raw = await _body(request)
                first = True

                async def replay():
                    nonlocal first
                    if first:
                        first = False
                        return {
                            "type": "http.request",
                            "body": request.state.raw,
                            "more_body": False,
                        }
                    return await receive()

                return await self.app(scope, replay, secured)
        except TimeoutError:
            response = JSONResponse({"code": "REQUEST_TIMEOUT"}, 408)
        except Problem as exc:
            response = error_response(exc)
            if (
                exc.status == 401
                and request.method == "GET"
                and (scope["path"] == "/app" or scope["path"].startswith("/app/"))
            ):
                response = RedirectResponse("/?expired=1", status_code=303)
        except Exception as exc:
            _LOG.error("Local request failed (%s)", type(exc).__name__)
            response = JSONResponse({"code": "SERVICE_ERROR"}, 500)
        if not started:
            await response(scope, receive, secured)
