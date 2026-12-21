"""Authorize submission and download. File names never come from HTTP inputs."""

from typing import Literal

from fastapi import APIRouter, Request, Response

from busconfig.api.boundary import PublicId, read
from busconfig.persistence import exports
from busconfig.persistence.records import Conflict

router = APIRouter()
_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.post("/decisions/{revision_id}/exports", status_code=202)
def export(request: Request, revision_id: PublicId):
    runner = request.app.state.runner
    command = read(request, exports.ExportRequest)
    return exports.enqueue(
        runner.repo.db,
        revision_id,
        command,
        request.state.user.actor,
        request.state.key,
        runner.capacity,
    )


@router.get("/exports/{export_id}")
def get_export(request: Request, export_id: PublicId, download: Literal["true", "false"] = "false"):
    runner = request.app.state.runner
    with runner.repo.history() as h:
        job = exports.status(h.connection, export_id)
    if download == "false":
        return job
    if job["status"] != "READY":
        raise Conflict("EXPORT_NOT_READY")
    content = runner.store.read(job["file_hash"])
    name = job["export_id"] + "-" + job["kind"] + ".xlsx"
    return Response(
        content,
        media_type=_MIME,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "ETag": f'"{job["file_hash"]}"',
            "X-Export-Current": "true" if job["current"] else "false",
        },
    )
