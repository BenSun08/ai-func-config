"""Route-specific HTTP payloads. Only a verified principal supplies the actor."""

import json
from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import Field, TypeAdapter, model_validator

from busconfig.api.boundary import FunctionSegment, Problem, PublicId, read
from busconfig.domain.contracts import (
    ConfigRevisionId,
    Digest,
    DomainModel,
    FactValue,
    FunctionId,
    Nonblank,
)
from busconfig.domain.serialization import (
    canonical_hash,
    parse_representable_decimal,
    reject_duplicate_json_keys,
)
from busconfig.persistence.artifacts import owner
from busconfig.persistence.records import Conflict
from busconfig.persistence.transactions import clarification
from busconfig.review import commands, service
from busconfig.workflow.stages import check_originals

router = APIRouter()
Generation = Annotated[int, Field(ge=0, le=2**63 - 2)]
_SELECTION = "/orders/{order_id}/functions/{function_id}/selection"


class Select(DomainModel):
    expected_decision_revision_id: PublicId
    expected_generation: Generation | None = None
    config_revision_id: ConfigRevisionId | None
    reason: Nonblank

    @model_validator(mode="after")
    def explicit_generation(self):
        if "expected_generation" in self.model_fields_set and self.expected_generation is None:
            raise ValueError("Expected generation must be an integer")
        return self


class Answer(DomainModel):
    expected_decision_revision_id: PublicId
    expected_generation: Generation
    reason: Nonblank


class Fact(Answer):
    kind: Literal["fact"]
    fact_id: PublicId
    value: FactValue
    basis: Nonblank


class Demand(Answer):
    kind: Literal["demand"]
    function_id: FunctionId
    required: bool
    basis: Nonblank


class Manual(Answer):
    kind: Literal["manual"]
    config_revision_id: ConfigRevisionId
    check_id: PublicId
    expected_check_hash: Digest
    tested_scope: Nonblank
    conclusion: Literal["PASS", "FAIL"]
    basis: Nonblank


class Gap(Answer):
    kind: Literal["gap"]
    function_id: FunctionId
    expected_search_hash: Digest


class Answers:
    adapter = TypeAdapter(Annotated[Fact | Demand | Manual | Gap, Field(discriminator="kind")])

    @classmethod
    def model_validate_json(cls, data):
        reject_duplicate_json_keys(data)
        # Reject decimals which would silently round or underflow. Preserve integer tokens.
        parsed = json.loads(
            data.decode("utf-8"),
            parse_float=parse_representable_decimal,
            parse_constant=parse_representable_decimal,
        )
        return cls.adapter.validate_python(parsed)


class Resume(DomainModel):
    expected_generation: Annotated[int, Field(gt=0, le=2**63 - 1)]
    expected_decision_revision_id: PublicId


class Approve(DomainModel):
    expected_generation: Generation
    reason: Nonblank
    payload_hash: Digest
    validation_hash: Digest


def _identity(request, order):
    return dict(actor=request.state.user.actor, key=request.state.key, order_id=order)


def _check_command(repo, cmd, actions):
    # One HTTP action can translate to several distinct domain commands.
    with repo.db.connect() as c:
        if owner(c, cmd.expected_decision_revision_id) != cmd.order_id:
            raise Conflict("STALE_REVISION")
        if c.execute(
            """SELECT 1 FROM change_event WHERE order_id=%s
            AND idempotency_key=%s AND action=ANY(%s) AND action<>%s""",
            (cmd.order_id, cmd.key, actions, cmd.action),
        ).fetchone():
            raise Conflict("IDEMPOTENCY_CONFLICT")


def _result(repo, revision):
    impact = repo.evidence(revision.decision_revision_id).impact
    return dict(
        decision_revision_id=revision.decision_revision_id,
        input_generation=revision.payload.input_generation,
        payload_hash=revision.payload_hash,
        selections=dict(revision.payload.selections),
        impact=impact,
        affected_function_ids=impact.affected_function_ids,
    )


def _selection(request, order_id, function_id):
    data = read(request, Select)
    repo = request.app.state.runner.repo
    args = data.model_dump()
    if data.expected_generation is None:
        args["expected_generation"] = repo.revision(
            data.expected_decision_revision_id
        ).payload.input_generation
    if data.config_revision_id is None:
        args.pop("config_revision_id")
        kind = commands.ClearSelectionCommand
    else:
        kind = commands.ReplaceSelectionCommand
    cmd = kind(**_identity(request, order_id), function_id=function_id, **args)
    _check_command(repo, cmd, ["CLEAR", "REPLACE"])
    return repo, cmd


@router.post(_SELECTION + "/preview")
def preview(request: Request, order_id: PublicId, function_id: FunctionSegment):
    repo, cmd = _selection(request, order_id, function_id)
    return service.preview_selection(cmd, repo)


@router.put(_SELECTION)
def select(request: Request, order_id: PublicId, function_id: FunctionSegment):
    repo, cmd = _selection(request, order_id, function_id)
    submit = (
        service.clear_selection
        if isinstance(cmd, commands.ClearSelectionCommand)
        else service.replace_selection
    )
    return _result(repo, submit(cmd, repo))


@router.post("/orders/{order_id}/clarifications")
def answer(request: Request, order_id: PublicId):
    data = read(request, Answers)
    kind, submit = {
        "fact": (commands.ClarifyFactCommand, service.clarify_fact),
        "demand": (commands.ConfirmDemandCommand, service.confirm_demand),
        "manual": (commands.ManualVerificationCommand, service.verify_manually),
        "gap": (commands.ConfirmGapCommand, service.confirm_gap),
    }[data.kind]
    cmd = kind(**_identity(request, order_id), **data.model_dump(exclude={"kind"}))
    repo = request.app.state.runner.repo
    _check_command(repo, cmd, ["CLARIFY", "CONFIRM"])
    return _result(repo, submit(cmd, repo))


@router.post("/orders/{order_id}/clarifications/resume")
def resume(request: Request, order_id: PublicId):
    data = read(request, Resume)
    repo = request.app.state.runner.repo
    with repo.db.connect() as c:
        change = clarification(c, order_id, data.expected_generation)
    if not change or change.expected_generation + 1 != data.expected_generation:
        raise Conflict("STALE_GENERATION")
    if change.actor != request.state.user.actor:
        raise Problem(403, "FORBIDDEN")
    if change.expected_revision_id != data.expected_decision_revision_id:
        raise Conflict("STALE_REVISION")
    if request.state.key != canonical_hash(change):
        raise Conflict("IDEMPOTENCY_CONFLICT")
    return _result(repo, service.resume_clarification(change, repo))


@router.post("/decisions/{revision_id}/approvals")
def approve(request: Request, revision_id: PublicId):
    data = read(request, Approve)
    repo = request.app.state.runner.repo
    with repo.db.connect() as c:
        order = owner(c, revision_id)
    cmd = commands.ApproveDecisionCommand(
        **_identity(request, order), expected_decision_revision_id=revision_id, **data.model_dump()
    )
    # A durable receipt remains replayable after a storage outage.
    if not repo.prior(cmd.mutation()):
        generation = repo.revision(revision_id).payload.input_generation
        check_originals(request.app.state.runner.store, repo.snapshot(order, generation).documents)
    result = service.approve_decision(cmd, repo)
    return {
        **result.model_dump(mode="json"),
        "input_generation": cmd.expected_generation,
        "affected_function_ids": [],
    }
