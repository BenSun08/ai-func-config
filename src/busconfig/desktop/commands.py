"""The pipe v1 application vocabulary. All messages are untrusted, including UI input."""

from typing import Annotated, Literal, Self

from pydantic import Field, JsonValue, StringConstraints, model_validator

from busconfig.domain.contracts import Digest, DomainModel

VERSION = 1
MAX_FRAME = 1_048_576
MAX_BATCH = 8
MAX_PAGE = 100
MAX_DEADLINE_MS = 300_000
Id = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,80}$")]
Label = Annotated[str, StringConstraints(min_length=1, max_length=160, pattern=r"\S")]
Text = Annotated[str, StringConstraints(min_length=1, max_length=2048, pattern=r"\S")]
Mode = Literal["disabled", "intranet", "external"]
Purpose = Literal[
    "library",
    "vehicle",
    "pins",
    "switches",
    "logic",
    "experience",
    "template",
    "reference",
    "destination",
    "backup",
    "restore",
]


class Hello(DomainModel):
    op: Literal["hello"]
    frame: Annotated[int, Field(ge=1024, le=MAX_FRAME)]
    batch: Annotated[int, Field(ge=1, le=MAX_BATCH)]


class Health(DomainModel):
    op: Literal["health"]


class Grant(DomainModel):
    """Host-internal only. No window may construct a grant from a path."""

    op: Literal["host.grant"]
    purpose: Purpose
    path: Annotated[str, StringConstraints(min_length=1, max_length=32767)]


class Query(DomainModel):
    resource: Literal[
        "systems",
        "projects",
        "state",
        "events",
        "command",
        "library",
        "chapters",
        "experience",
        "requirements",
        "inputs",
        "choices",
        "coverage",
        "trace",
        "runs",
        "issues",
        "confirmations",
        "targets",
        "scopes",
        "rule_checks",
        "release_checks",
        "evidence",
        "revisions",
        "exports",
    ]
    cursor: Annotated[int, Field(ge=0, le=2**31 - 1)] = 0
    limit: Annotated[int, Field(ge=1, le=MAX_PAGE)] = 25
    target: Label | None = None
    revision: Id | None = None


class Read(DomainModel):
    op: Literal["read"]
    queries: Annotated[tuple[Query, ...], Field(min_length=1, max_length=MAX_BATCH)]


class Page(DomainModel):
    rows: list[dict[str, JsonValue]]
    total: int
    next_cursor: int | None


class Create(DomainModel):
    op: Literal["project.create"]
    key: Id
    name: Label
    actor: Label


class Open(DomainModel):
    op: Literal["project.open"]
    project: Id


class Close(DomainModel):
    op: Literal["project.close"]


class Upgrade(DomainModel):
    op: Literal["project.upgrade"]
    key: Id
    project: Id
    destination: Id


class Restore(DomainModel):
    op: Literal["project.restore"]
    key: Id
    handle: Id


class Mutation(DomainModel):
    key: Id
    project: Id
    generation: Annotated[int, Field(ge=0)]
    revision: Id | None


class Backup(Mutation):
    op: Literal["project.backup"]
    handle: Id


class Import(Mutation):
    op: Literal["library.import", "experience.import"]
    handle: Id


class Publish(Mutation):
    op: Literal["library.publish", "experience.test"]
    draft: Digest


class PublishExperience(Mutation):
    op: Literal["experience.publish"]
    draft: Digest
    baseline: Id | None = Field(default=None, exclude_if=lambda v: v is None)


class OrderFiles(DomainModel):
    vehicle: Id
    pins: Id
    switches: Id
    logic: Id


class OrderPreview(OrderFiles):
    op: Literal["order.preview"]
    project: Id
    generation: Annotated[int, Field(ge=0)]
    revision: Id | None
    recalibrate: bool = False


class Intake(Mutation, OrderFiles):
    op: Literal["order.bind"]
    calibration: Digest | None = Field(default=None, exclude_if=lambda value: value is None)


class EditExperience(Mutation):
    op: Literal["experience.edit"]
    draft: Digest | None
    # A full typed row is validated against the authoring contract by the application.
    rows: Annotated[tuple[dict[Label, Text | None], ...], Field(min_length=1, max_length=500)]


class Clone(Mutation):
    op: Literal["experience.clone"]
    draft: Digest
    rule: Label
    new_id: Id
    version: Id


class Retire(Mutation):
    op: Literal["experience.retire"]
    draft: Digest
    rule: Label
    through: Label


class Select(Mutation):
    op: Literal["experience.select", "library.select"]
    release: Digest


class Connection(DomainModel):
    mode: Mode
    endpoint: Text | None = None
    model: Label | None = None
    credential_ref: Id | None = None
    allow_redacted: bool = False


class Configure(Mutation, Connection):
    op: Literal["connection.set"]


class Start(Mutation):
    op: Literal["run.start"]
    max_nodes: Annotated[int, Field(ge=0, le=10000)] = 10000


class Status(DomainModel):
    op: Literal["run.status"]
    run: Id


class Resume(Mutation):
    op: Literal["run.resume"]
    run: Id


class Cancel(Mutation):
    op: Literal["run.cancel"]
    run: Id


class Change(DomainModel):
    action: Literal["clarify", "replace", "clear"]
    target: Label
    value: Text | bool | int | None = None
    reason: Text


class Preview(DomainModel):
    op: Literal["review.preview"]
    project: Id
    generation: Annotated[int, Field(ge=0)]
    revision: Id
    change: Change


class Correct(Mutation):
    op: Literal["review.commit"]
    revision: Id
    change: Change
    preview: Digest


class Confirm(Mutation):
    op: Literal["review.confirm"]
    revision: Id
    payload: Digest
    report: Digest


class Export(Mutation):
    op: Literal["export.pair"]
    revision: Id
    destination: Id
    template: Id | None = None
    title: Text | None = None


class RecoverExport(Mutation):
    op: Literal["export.recover"]
    revision: Id
    original: Id
    destination: Id


class ExportExperience(Mutation):
    op: Literal["experience.export"]
    destination: Id
    draft: Digest


class BlankReference(DomainModel):
    op: Literal["compare.template"]
    project: Id
    revision: Id
    destination: Id


class Compare(DomainModel):
    op: Literal["compare"]
    project: Id
    revision: Id
    reference: Id
    destination: Id


Operation = Annotated[
    Hello
    | Health
    | Grant
    | Read
    | Create
    | Open
    | Close
    | Restore
    | Upgrade
    | Backup
    | Import
    | Publish
    | PublishExperience
    | Intake
    | OrderPreview
    | EditExperience
    | Clone
    | Retire
    | Select
    | Configure
    | Start
    | Status
    | Resume
    | Cancel
    | Preview
    | Correct
    | Confirm
    | Export
    | RecoverExport
    | ExportExperience
    | BlankReference
    | Compare,
    Field(discriminator="op"),
]


class Request(DomainModel):
    v: int
    id: Id
    expires: Annotated[int, Field(gt=0, le=2**53 - 1)]
    body: Operation


class Response(DomainModel):
    v: Literal[1] = VERSION
    id: Id | None
    result: dict[str, JsonValue] | None = None
    error: Annotated[str, StringConstraints(pattern=r"^[A-Z0-9_]{1,64}$")] | None = None

    @model_validator(mode="after")
    def exactly_one(self) -> Self:
        if (self.result is None) == (self.error is None):
            raise ValueError("Expected one outcome")
        return self
