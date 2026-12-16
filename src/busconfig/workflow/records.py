"""Workflow identities. All stage arguments are pinned by the enqueue request."""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from busconfig.domain.contracts import (
    AssessmentPreparation,
    DecisionRevision,
    Digest,
    Identifier,
    LinkedOrder,
    SearchBudget,
    SelectionPlan,
    SemanticComparison,
    ValidationReport,
    VersionedModel,
)
from busconfig.retrieval.candidates import DiscoveryTrace
from busconfig.workflow.telemetry import AdviceTelemetry

VERSION = "workflow-v3"
STAGES = ("INGEST", "ASSESS", "PLAN", "VALIDATE")
MAX_ATTEMPTS = 3


class StartRun(VersionedModel):
    actor: Identifier
    order_id: Identifier
    key: Annotated[Identifier, Field(max_length=160)]
    expected_generation: Annotated[int, Field(ge=0)]
    expected_decision_revision_id: Identifier | None
    knowledge_snapshot_id: Digest
    policy: Literal["function", "hybrid", "row"] = "function"
    preparation_limit: Annotated[int, Field(gt=0, le=500)] = 500
    budget: SearchBudget = Field(default_factory=SearchBudget)

    @model_validator(mode="after")
    def check_budget(self):
        if self.budget.timeout_seconds > 30 or self.budget.max_nodes > 10000:
            raise ValueError("Search exceeds worker bounds")
        return self


class Cancel(VersionedModel):
    actor: Identifier
    run_id: Identifier
    key: Annotated[Identifier, Field(max_length=160)]


@dataclass(frozen=True)
class ClaimFailure:
    """A worker terminated this run before creating a new attempt."""

    run_id: str
    stage: str


@dataclass(frozen=True)
class Attempt:
    run_id: str
    stage: str
    token: UUID
    attempt_id: str
    number: int
    input_hash: str
    snapshot_hash: str
    previous: str | None
    deadline: datetime
    request: StartRun
    model_pin: str | None


class AttemptStatus(VersionedModel):
    attempt_id: Identifier
    stage: Identifier
    number: int
    input_hash: Digest
    outcome: Identifier
    output_hash: Digest | None
    error_code: Identifier | None
    started_at: datetime
    lease_until: datetime
    finished_at: datetime | None


class RunStatus(VersionedModel):
    run_id: Identifier
    order_id: Identifier
    input_generation: int
    knowledge_snapshot_id: Digest
    version: Identifier
    status: Identifier
    stage: Identifier
    result_revision_id: Identifier | None
    error_code: Identifier | None
    unresolved_count: int
    search_limits: int
    model_pin: Digest | None
    model_error_code: Identifier | None
    model_failures: int
    stale_responses: int
    attempts: tuple[AttemptStatus, ...]


class Advice(VersionedModel):
    status: Identifier
    function_id: Identifier | None = None
    packet_hash: Digest | None = None
    attempts: int = 0
    calls: int = 0
    request_id: Identifier | None = None
    comparison: SemanticComparison | None = None
    telemetry: AdviceTelemetry | None = Field(default=None, exclude_if=lambda v: v is None)
    attempt_binding: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def check_telemetry(self):
        report = self.telemetry
        if report is None:
            return self  # Legacy checkpoints and skips have no client report.
        last = report.attempts[-1] if report.attempts else None
        if (
            self.attempts != len(report.attempts)
            or self.calls != report.calls
            or self.request_id != (last.request_id if last else None)
            or (last and (self.status != last.status or self.packet_hash != last.packet_hash))
            or (self.comparison is not None) != (self.status == "VALID_PROPOSAL")
            or (
                self.comparison
                and (not self.calls or self.comparison.function_id != self.function_id)
            )
        ):
            raise ValueError("Advice does not match model attempts")
        return self

    @property
    def failure(self):
        return None if self.status in {"VALID_PROPOSAL", "NO_COMPARISON"} else self.status


class Checkpoint(VersionedModel):
    attempt_id: Identifier
    run_id: Identifier
    stage: Identifier
    input_hash: Digest
    order: LinkedOrder
    discovery: DiscoveryTrace | None = None
    preparation: AssessmentPreparation | None = None
    advice: Advice | None = None
    plan: SelectionPlan | None = None
    decision: DecisionRevision | None = None
    validation: ValidationReport | None = None

    @model_validator(mode="after")
    def check_fields(self):
        stage = STAGES.index(self.stage)
        for value, required in (
            (self.discovery, 1),
            (self.preparation, 1),
            (self.plan, 2),
            (self.decision, 3),
            (self.validation, 3),
        ):
            if (value is not None) != (stage >= required):
                raise ValueError("Unexpected checkpoint fields")
        return self
