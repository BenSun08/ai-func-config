"""Order creation and display projections for the local application."""

from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import Field, model_validator

from busconfig.api.boundary import PublicId, read
from busconfig.domain.contracts import Digest, DomainModel, Nonblank, OrderSnapshot
from busconfig.domain.order_sources import order_id

router = APIRouter()


class Context(DomainModel):
    label: Annotated[Nonblank, Field(max_length=240)] | None = None
    signal_ids: Annotated[tuple[PublicId, ...], Field(max_length=256)] = ()

    @model_validator(mode="after")
    def unique_ids(self):
        if len(set(self.signal_ids)) != len(self.signal_ids):
            raise ValueError("Duplicate signals")
        return self


class NewOrder(DomainModel):
    schema_version: Literal["1.0"]
    order_id: PublicId
    context: Context
    knowledge_snapshot_id: Digest | None = None


@router.post("/orders", status_code=201)
def create_order(request: Request):
    command = read(request, NewOrder)
    repo = request.app.state.runner.repo
    if command.knowledge_snapshot_id:
        repo.knowledge(command.knowledge_snapshot_id)
    context = command.context.model_dump(mode="json")
    context["knowledge_snapshot_id"] = command.knowledge_snapshot_id
    initial = OrderSnapshot(
        snapshot_id=order_id("ORD", command.order_id, context),
        order_id=command.order_id,
        input_generation=0,
        documents=(),
        context=context,
    )
    created = repo.create(initial, request.state.user.actor, request.state.key)
    return {
        "order_id": created.order_id,
        "input_generation": 0,
        "snapshot_id": created.snapshot_id,
        "decision_revision_id": None,
        "affected_function_ids": [],
    }


@router.get("/orders")
def list_orders(request: Request, offset: int = 0):
    return order_rows(request.app.state.runner.repo, offset)


def order_rows(repo, offset):
    if offset < 0 or offset > 1000000:
        raise ValueError("Invalid page")
    with repo.db.connect() as c:
        rows = c.execute(
            """SELECT r.id AS order_id, r.input_generation,
             document(s.body)->'context'->>'label' AS label,
             r.working_decision_revision_id AS working_revision_id,
             d.id AS current_revision_id
             FROM order_root r JOIN order_snapshot s
               ON r.id=s.order_id AND s.input_generation=0
             LEFT JOIN decision_revision d ON d.id=r.working_decision_revision_id
               AND d.order_id=r.id AND d.input_generation=r.input_generation
             ORDER BY r.id LIMIT 51 OFFSET %s""",
            (offset,),
        ).fetchall()
    return {"orders": rows[:50], "next": offset + 50 if len(rows) > 50 else None}
