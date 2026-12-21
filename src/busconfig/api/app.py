"""Local HTTP interface. The same repository backs the worker and review service."""

from tempfile import TemporaryFile
from typing import Annotated

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import Field
from starlette.responses import JSONResponse

from busconfig.api import exports, intake, knowledge, orders, review, runs, views
from busconfig.api.auth import COOKIE, TTL
from busconfig.api.boundary import Problem, error_response, read
from busconfig.api.limits import Boundary
from busconfig.domain.contracts import DomainModel
from busconfig.persistence.migrate import SchemaError, check_current
from busconfig.persistence.records import Conflict, Missing
from busconfig.ui import routes as pages


class Login(DomainModel):
    token: Annotated[str, Field(max_length=256)]


def create_app(runner, accounts):
    check_current(runner.repo.db)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.state.runner = runner
    app.state.release_list = knowledge.ReleaseList(runner.repo)
    app.add_middleware(Boundary, accounts=accounts)

    async def invalid(_, exc):
        return error_response(exc)

    for kind in (Problem, Conflict, Missing, ValueError, RequestValidationError):
        app.add_exception_handler(kind, invalid)

    @app.exception_handler(psycopg.Error)
    @app.exception_handler(OSError)
    @app.exception_handler(SchemaError)
    async def unavailable(_, exc):
        return JSONResponse({"code": "STORAGE_UNAVAILABLE"}, 503)

    @app.get("/health/live")
    def live():
        return {"status": "ok"}

    @app.get("/health/ready")
    def ready():
        check_current(runner.repo.db)
        with TemporaryFile(dir=runner.store.directory) as handle:
            handle.write(b"ready")
            handle.flush()
        return {"status": "ok"}

    @app.post("/session")
    def login(request: Request, response: Response):
        who = accounts.login(read(request, Login).token)
        response.set_cookie(
            COOKIE,
            who.session_id,
            max_age=TTL,
            httponly=True,
            samesite="strict",
            secure=request.url.scheme == "https",
        )
        return {"role": who.role, "csrf": who.csrf}

    @app.get("/session")
    def session(request: Request):
        user = request.state.user
        return {"role": user.role, "csrf": user.csrf}

    @app.delete("/session")
    def logout(request: Request, response: Response):
        accounts.logout(request.state.user)
        response.delete_cookie(COOKIE, httponly=True, samesite="strict")
        return {"status": "ok"}

    app.include_router(orders.router)
    app.include_router(knowledge.router)
    app.include_router(intake.router)
    app.include_router(runs.router)
    app.include_router(views.router)
    app.include_router(exports.router)
    app.include_router(review.router)
    pages.install(app, accounts)
    return app


def app():
    """Uvicorn factory. Fail startup if credentials or migrations are missing."""
    from busconfig.api.auth import Accounts
    from busconfig.persistence.migrate import Database
    from busconfig.persistence.repository import PostgresRepository
    from busconfig.settings import load_settings
    from busconfig.workflow.files import BlobStore
    from busconfig.workflow.runner import Runner

    settings = load_settings()
    accounts = Accounts.from_env()
    try:
        db = Database.from_env()
        return create_app(
            Runner(PostgresRepository(db), BlobStore(settings.data_dir), settings=settings),
            accounts,
        )
    except (psycopg.Error, OSError, SchemaError, ValueError):
        raise RuntimeError("Check local database, schema version and data directory") from None
