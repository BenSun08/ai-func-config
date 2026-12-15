"""Queue initial and revised orders and read authenticated execution history."""

from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, Request

from busconfig.api.boundary import PublicId, read
from busconfig.api.intake import Expected, current_source
from busconfig.domain.contracts import Digest, DomainModel, SearchBudget
from busconfig.domain.serialization import canonical_hash
from busconfig.persistence import approvals, exports
from busconfig.persistence import transactions as tx
from busconfig.workflow.records import StartRun

router = APIRouter()


class Start(Expected):
    knowledge_snapshot_id: Digest
    policy: Literal["function", "hybrid", "row"] = "function"


class Cancel(DomainModel):
    pass


@router.get("/orders/{order_id}")
def order(request: Request, order_id: PublicId):
    return order_view(request.app.state.runner.repo, order_id)


def order_view(repo, order_id):
    with repo.history() as h:
        c = h.connection
        root = tx.state(c, order_id)
        initial, pin, source = current_source(c, order_id, root.input_generation)
        snapshot = h.snapshot(order_id, root.input_generation)
        active = approvals.current(c, order_id)
        current = c.execute(
            """SELECT id FROM decision_revision WHERE id=%s
                AND order_id=%s AND input_generation=%s""",
            (root.working_revision_id, order_id, root.input_generation),
        ).fetchone()
        pending = None
        if root.working_revision_id and not current:
            change = tx.clarification(c, order_id, root.input_generation)
            if change and change.expected_revision_id == root.working_revision_id:
                pending = dict(
                    actor=change.actor,
                    reason=change.reason,
                    inputs=dict(change.inputs),
                    resume_key=canonical_hash(change),
                )
        runs = c.execute(
            """SELECT id AS run_id,stage,status,input_generation,result_revision_id,
            changed_at,error_code,unresolved_count,search_limits,model_failures,stale_responses
            FROM workflow_run WHERE order_id=%s ORDER BY created_at DESC LIMIT 50""",
            (order_id,),
        ).fetchall()
        revisions = c.execute(
            """SELECT d.id AS decision_revision_id,d.input_generation,
            d.knowledge_snapshot_id,e.request_body IS NOT NULL AS recorded,
            e.action,e.occurred_at,a.reviewer,a.approved_at,a.validation_hash
            FROM decision_revision d JOIN change_event e ON d.id=e.decision_revision_id
             AND e.action<>'APPROVE' LEFT JOIN approval a ON a.decision_revision_id=d.id
            WHERE d.order_id=%s ORDER BY e.sequence DESC LIMIT 100""",
            (order_id,),
        ).fetchall()
        return {
            **asdict(root),
            "current_approval": active,
            "pending_clarification": pending,
            "current_revision_id": current["id"] if current else None,
            "revisions": revisions,
            "label": initial.get("label"),
            "signal_ids": initial.get("signal_ids", ()),
            "knowledge_snapshot_id": pin,
            "snapshot_id": snapshot.snapshot_id,
            "import_id": f"IN-{source}" if source is not None else None,
            "documents": snapshot.documents,
            "runs": runs,
            "exports": exports.history(c, order_id),
        }


@router.post("/orders/{order_id}/runs", status_code=202)
def enqueue(request: Request, order_id: PublicId):
    start = read(request, Start)
    runner = request.app.state.runner
    settings = runner.settings
    command = StartRun(
        actor=request.state.user.actor,
        key=request.state.key,
        order_id=order_id,
        **start.model_dump(),
        preparation_limit=min(settings.preparation_limit, 500),
        budget=SearchBudget(
            max_nodes=min(10000, settings.search_max_nodes),
            timeout_seconds=min(30.0, settings.search_timeout_seconds),
        ),
    )
    return runner.enqueue(command, server_budgets=True).model_dump(mode="json")


@router.get("/runs/{run_id}")
def status(request: Request, run_id: PublicId):
    return request.app.state.runner.status(run_id).model_dump(mode="json")


@router.post("/runs/{run_id}/cancel")
def cancel(request: Request, run_id: PublicId):
    read(request, Cancel)
    return request.app.state.runner.cancel(
        run_id, request.state.user.actor, request.state.key
    ).model_dump(mode="json")
