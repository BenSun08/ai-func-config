"""Shared domain types from design §§2, 8 and 20; no planner/model dependencies."""

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from busconfig.domain.diagnostics import public_issue_code
from busconfig.domain.immutable import FrozenMap, immutable_sequences
from busconfig.domain.serialization import (
    canonical_hash,
    canonical_json,
    validate_domain_json,
)

# Opaque IDs are validated, never split, trimmed or manufactured from device scope.
Identifier = Annotated[str, StringConstraints(strict=True, pattern=r"^[^\s,]+$")]
FunctionId = Identifier
ConfigRevisionId = Identifier
DecisionRevisionId = Identifier
SelectionMap = dict[FunctionId, ConfigRevisionId]
SourceDocumentId = Identifier
SourceBlockId = Identifier
StatementScope = Literal["CURRENT_ORDER", "HISTORICAL_REFERENCE", "PLANNED_USE"]
OrderSnapshotId = Identifier
KnowledgeSnapshotId = Identifier
DiscoveryPolicy = Literal["function", "row", "hybrid", "catalog-v1"]
Digest = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
Nonblank = Annotated[str, StringConstraints(pattern=r"\S")]
SCHEMA_VERSION = "1.0"


def _fact_input(value):
    # Even strict float validation accepts objects with __float__ or __index__.
    # Check each child before coercion so a changed value cannot inherit a hash.
    if value is not None and type(value) not in (
        bool,
        int,
        float,
        str,
        tuple,
        list,
        dict,
        FrozenMap,
    ):
        raise ValueError("Expected a JSON fact value")
    return immutable_sequences(value)


# Typed JSON-compatible values include structured bindings, not only scalars.
type FactValue = Annotated[
    bool | int | float | str | tuple[FactValue, ...] | FrozenMap[str, FactValue] | None,
    BeforeValidator(_fact_input),
]


class ValueState(StrEnum):
    KNOWN = "KNOWN"
    MISSING = "MISSING"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    CONFLICT = "CONFLICT"


class DomainModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        revalidate_instances="always",
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )

    @classmethod
    def model_validate_json(cls, json_data, **kwargs):
        validate_domain_json(json_data)
        return super().model_validate_json(json_data, **kwargs)

    def model_copy(self, *, update=None, deep=False):
        # Pydantic's default copy(update=...) bypasses validation. Public domain
        # copies must instead recheck nested contracts and any supplied hashes.
        values = {field: getattr(self, field) for field in type(self).model_fields}
        values.update(update or {})
        return type(self).model_validate(values)


class SelectionInput(DomainModel):
    """One external selected row; null/instance keys are not selected rows."""

    function_id: FunctionId
    config_revision_id: ConfigRevisionId


class Selection(SelectionInput):
    """A selected row belonging to exactly one decision revision."""

    decision_revision_id: DecisionRevisionId


class SelectionRequest(DomainModel):
    """Design §16.2 request body; the route supplies the function ID.

    Explicit null means clear, while an omitted field is malformed. Applying the
    request, checking ownership and persisting revisions belong to later tasks.
    """

    expected_decision_revision_id: DecisionRevisionId
    config_revision_id: ConfigRevisionId | None
    reason: Annotated[str, StringConstraints(pattern=r"\S")]


class FunctionInstance(DomainModel):
    """Evidence scope, optionally mapped to a maintained catalog function."""

    instance_id: Identifier
    scope: Annotated[str, StringConstraints(pattern=r"\S")]
    function_id: FunctionId | None = None


class _TypedValueRecord(DomainModel):
    """Use the schema's typed JSON identity even inside nested values (false differs from 0)."""

    def __eq__(self, other):
        if type(self) is not type(other):
            return NotImplemented
        return canonical_json(self) == canonical_json(other)

    def __hash__(self):
        return hash((type(self), canonical_json(self)))


class SourceAssertion(_TypedValueRecord):
    """Design §8.1 assertion fields with explicit §8.2 value state.

    Block IDs retain provenance without substituting text for source identity.
    Source-document versions/locators are retained through the referenced blocks.
    Raw text distinguishes an observed blank from absent text. Interpreting a
    standalone slash as a blank is a parser responsibility, not value coercion.
    """

    assertion_id: Identifier
    subject_id: Identifier
    property: Annotated[str, StringConstraints(pattern=r"\S")]
    source_block_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    statement_scope: StatementScope
    value_state: ValueState
    value: FactValue = None
    raw_text: str | None = None
    origin: Literal[
        "UNSPECIFIED",
        "NATIVE_DOCUMENT",
        "INHERITED",
        "DEFAULT",
        "MODEL_PROPOSAL",
        "HUMAN_CONFIRMED",
    ] = "UNSPECIFIED"
    review_state: Literal["UNREVIEWED", "CONFIRMED", "REJECTED"] = "UNREVIEWED"

    @model_validator(mode="after")
    def check_value_state(self) -> Self:
        if self.value_state == ValueState.KNOWN:
            if self.value is None:
                raise ValueError("KNOWN requires an explicit non-null value")
        elif self.value is not None:
            raise ValueError("Only KNOWN can carry a resolved value")
        return self


class VersionedModel(DomainModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION


class TextSpan(DomainModel):
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=0)]

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end < self.start:
            raise ValueError("Text span end precedes start")
        return self


class XlsxLocator(DomainModel):
    kind: Literal["xlsx"] = "xlsx"
    sheet: Nonblank
    cells: Annotated[
        tuple[Annotated[str, StringConstraints(pattern=r"^[A-Z]+[1-9][0-9]*$")], ...],
        Field(min_length=1),
    ]
    text_span: TextSpan | None = None


class DocxLocator(DomainModel):
    kind: Literal["docx"] = "docx"
    heading_path: tuple[str, ...] = ()
    block_index: Annotated[int, Field(ge=0)]
    xml_path: Nonblank
    table_path: tuple[Annotated[int, Field(ge=0)], ...] = ()
    cell: tuple[Annotated[int, Field(ge=0)], Annotated[int, Field(ge=0)]] | None = None
    text_span: TextSpan | None = None


SourceLocator = Annotated[XlsxLocator | DocxLocator, Field(discriminator="kind")]


class SourceDocument(VersionedModel):
    document_id: SourceDocumentId
    role: Nonblank
    business_revision: Nonblank
    byte_hash: Digest
    original_path: Nonblank
    layout_profile: Identifier
    parser_version: Nonblank


class LayoutProfile(VersionedModel):
    """One worksheet with a scope band immediately above its field headers."""

    profile_id: Identifier
    role: Nonblank
    sheet: Nonblank
    preamble_rows: Annotated[int, Field(ge=0)]
    required_headers: FrozenMap[
        StatementScope,
        Annotated[tuple[Nonblank, ...], BeforeValidator(immutable_sequences), Field(min_length=1)],
    ]
    # Within each scope, map a blank dependent field to its Boolean applicability field.
    blank_inapplicable_if_false: FrozenMap[StatementScope, FrozenMap[Nonblank, Nonblank]] = Field(
        default_factory=lambda: FrozenMap({})
    )

    @model_validator(mode="after")
    def check_required_headers(self) -> Self:
        if not self.required_headers:
            raise ValueError("Layout requires at least one scoped header")
        for headers in self.required_headers.values():
            if len(set(headers)) != len(headers):
                raise ValueError("Duplicate header in the same layout scope")
        for scope, rules in self.blank_inapplicable_if_false.items():
            headers = self.required_headers.get(scope, ())
            for target, flag in rules.items():
                if target == flag or target not in headers or flag not in headers:
                    raise ValueError(
                        "Applicability requires two distinct headers in the same scope"
                    )
        return self


class CatalogConfiguration(DomainModel):
    configuration_id: Identifier
    config_revision_id: ConfigRevisionId
    revision: Nonblank
    lifecycle: Nonblank | None = None

    @property
    def declares_active(self) -> bool:
        """Interpret the declaration without changing the source or reviewed spelling."""
        return (self.lifecycle or "").strip().casefold() == "active"


class Function(DomainModel):
    function_id: FunctionId


class CatalogFunction(Function):
    configurations: FrozenMap[Nonblank, CatalogConfiguration]


EffectiveContentPolicy = Literal["WORD_FINAL"]


class DocxLayoutProfile(VersionedModel):
    """Map native heading levels and exact heading labels to catalog identities."""

    profile_id: Identifier
    role: Nonblank
    function_level: Annotated[int, Field(ge=1, le=8)]
    configuration_level: Annotated[int, Field(ge=2, le=9)]
    functions: FrozenMap[Nonblank, CatalogFunction]
    effective_content_policy: EffectiveContentPolicy | None = None

    @model_validator(mode="after")
    def check_levels(self) -> Self:
        if self.function_level >= self.configuration_level:
            raise ValueError("Configuration headings must be below their owning functions")
        return self


class ParsedConfiguration(CatalogConfiguration):
    function_id: FunctionId
    function_heading_id: SourceBlockId
    configuration_heading_id: SourceBlockId
    body_block_ids: tuple[SourceBlockId, ...]


class SourceBlock(VersionedModel):
    block_id: SourceBlockId
    document_id: SourceDocumentId
    document_hash: Digest
    locator: SourceLocator
    raw_text: str
    effective_status: Literal["CURRENT", "DELETED", "SUPERSEDED", "UNRESOLVED"]
    formatting: FrozenMap[str, FactValue] = Field(default_factory=lambda: FrozenMap({}))


class ResolvedFact(_TypedValueRecord):
    fact_id: Identifier
    order_snapshot_id: OrderSnapshotId
    subject_id: Identifier
    property: Nonblank
    value_state: ValueState
    value: FactValue = None
    assertion_ids: tuple[Identifier, ...]
    resolution_method: Nonblank
    review_state: Literal["UNREVIEWED", "CONFIRMED", "REJECTED"]

    @field_validator("assertion_ids")
    @classmethod
    def canonical_references(cls, value):
        return sorted_ids(value)

    @model_validator(mode="after")
    def check_value_state(self) -> Self:
        if (self.value_state == ValueState.KNOWN) != (self.value is not None):
            raise ValueError("Only KNOWN has a non-null resolved value")
        return self


def unique_sorted(records, key):
    identities = [getattr(record, key) for record in records]
    if len(identities) != len(set(identities)):
        raise ValueError("DUPLICATE_ID")
    return tuple(sorted(records, key=lambda record: getattr(record, key)))


def sorted_ids(values):
    if len(values) != len(set(values)):
        raise ValueError("DUPLICATE_ID")
    return tuple(sorted(values))


class Issue(DomainModel):
    issue_id: Identifier
    code: Nonblank
    severity: Literal["BLOCKING", "INFO"] = "BLOCKING"
    scope: Identifier
    evidence_ids: tuple[Identifier, ...]
    resolution_target: Nonblank
    message: Nonblank

    @property
    def public_code(self) -> str:
        return public_issue_code(self.code)

    @model_validator(mode="after")
    def severity_policy(self) -> Self:
        expected = "INFO" if self.code == "METADATA_NOTE" else "BLOCKING"
        if self.severity != expected:
            raise ValueError("Issue severity cannot be downgraded")
        return self

    _evidence = field_validator("evidence_ids")(sorted_ids)


class FunctionAssessment(DomainModel):
    function_id: FunctionId
    demand_state: Literal["REQUIRED", "NOT_REQUIRED", "UNDETERMINED"]
    resolution: Literal[
        "PROPOSED",
        "EXCLUDED",
        "NEEDS_EVIDENCE",
        "AMBIGUOUS_CHOICE",
        "CONFLICT",
        "NO_MATCH_FOUND",
        "LIBRARY_GAP_CONFIRMED",
    ]
    candidate_revision_ids: tuple[ConfigRevisionId, ...]
    preferred_config_revision_id: ConfigRevisionId | None
    unresolved_questions: tuple[str, ...] = ()

    _candidates = field_validator("candidate_revision_ids")(sorted_ids)

    @model_validator(mode="after")
    def preferred_is_candidate(self) -> Self:
        if (
            self.preferred_config_revision_id is not None
            and self.preferred_config_revision_id not in self.candidate_revision_ids
        ):
            raise ValueError("Preferred configuration is not a candidate")
        return self


DecisionRole = Literal["REQUIRED_CONDITION", "PREFERENCE", "DISPLAY_ONLY"]


class ComparisonOperands(DomainModel):
    target: Nonblank
    order_value: FactValue = None
    candidate_value: FactValue = None
    order_state: ValueState | None = Field(default=None, exclude_if=lambda v: v is None)
    candidate_state: ValueState | None = Field(default=None, exclude_if=lambda v: v is None)
    order_unit: Nonblank | None = Field(default=None, exclude_if=lambda v: v is None)
    candidate_unit: Nonblank | None = Field(default=None, exclude_if=lambda v: v is None)


class CandidateCheck(DomainModel):
    check_id: Identifier
    config_revision_id: ConfigRevisionId
    requirement_ids: tuple[Identifier, ...]
    outcome: Literal["PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"]
    comparator: Nonblank
    evidence_ids: tuple[Identifier, ...]
    counterexample: FactValue = None
    applicable: bool | None = None
    operands: ComparisonOperands | None = Field(default=None, exclude_if=lambda v: v is None)
    method: (
        Literal[
            "EXACT_FIELD",
            "APPROVED_RULE",
            "TRUTH_TABLE",
            "EVENT_TRACE",
            "MANUAL_REVIEW",
            "MODEL_COMPARISON",
        ]
        | None
    ) = Field(default=None, exclude_if=lambda v: v is None)
    instance_id: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)
    decision_role: DecisionRole = Field(
        default="REQUIRED_CONDITION", exclude_if=lambda v: v == "REQUIRED_CONDITION"
    )
    reason: Nonblank | None = Field(default=None, exclude_if=lambda v: v is None)
    verification_scope: Nonblank | None = Field(default=None, exclude_if=lambda v: v is None)

    _references = field_validator("requirement_ids", "evidence_ids")(sorted_ids)

    @property
    def effective_method(self) -> str:
        """Older checks stored the verification method in the comparator field."""
        return self.method or self.comparator

    @property
    def independent_evidence(self):
        return self.effective_method in {
            "EXACT_FIELD",
            "APPROVED_RULE",
            "TRUTH_TABLE",
            "EVENT_TRACE",
            "MANUAL_REVIEW",
        } and bool(self.evidence_ids)

    @property
    def proven_failure(self):
        return (
            self.decision_role == "REQUIRED_CONDITION"
            and self.independent_evidence
            and self.outcome == "FAIL"
            and self.applicable is not False
        )

    @property
    def independently_supported(self):
        return self.independent_evidence and (
            self.outcome == "NOT_APPLICABLE"
            and self.applicable is False
            or self.outcome == "PASS"
            and self.applicable is not False
        )

    @model_validator(mode="after")
    def explicit_applicability(self) -> Self:
        if self.outcome == "NOT_APPLICABLE" and self.applicable is not False:
            raise ValueError("NOT_APPLICABLE requires an explicit false applicability predicate")
        return self


class DecisionPayload(VersionedModel):
    order_snapshot_id: OrderSnapshotId
    knowledge_snapshot_id: KnowledgeSnapshotId
    input_generation: Annotated[int, Field(ge=0)]
    parent_revision_id: DecisionRevisionId | None
    selections: FrozenMap[FunctionId, ConfigRevisionId]
    facts: tuple[ResolvedFact, ...]
    assessments: tuple[FunctionAssessment, ...]
    issues: tuple[Issue, ...]
    evidence_ids: tuple[Identifier, ...]

    @field_validator("selections", mode="before")
    @classmethod
    def external_rows(cls, value):
        if isinstance(value, list):
            from busconfig.domain.invariants import validate_selection_rows

            return validate_selection_rows(value)
        return value

    _evidence = field_validator("evidence_ids")(sorted_ids)

    @field_validator("facts", "assessments", "issues")
    @classmethod
    def indexed_records(cls, value, info):
        return unique_sorted(
            value,
            {"facts": "fact_id", "assessments": "function_id", "issues": "issue_id"}[
                info.field_name
            ],
        )

    @model_validator(mode="after")
    def fact_scope(self) -> Self:
        if any(fact.order_snapshot_id != self.order_snapshot_id for fact in self.facts):
            raise ValueError("Fact belongs to another order snapshot")
        return self


class DecisionRevision(VersionedModel):
    decision_revision_id: DecisionRevisionId
    payload: DecisionPayload
    payload_hash: Digest | None = None

    @model_validator(mode="after")
    def verify_hash(self) -> Self:
        if self.payload.parent_revision_id == self.decision_revision_id:
            raise ValueError("SELF_PARENT_REVISION")
        digest = canonical_hash(self.payload)
        if self.payload_hash is not None and self.payload_hash != digest:
            raise ValueError("HASH_MISMATCH")
        object.__setattr__(self, "payload_hash", digest)
        return self


class ValidationReport(VersionedModel):
    report_id: Identifier
    decision_revision_id: DecisionRevisionId
    payload_hash: Digest
    validator_version: Nonblank
    checks: tuple[CandidateCheck, ...]
    issues: tuple[Issue, ...]
    evidence_ids: tuple[Identifier, ...]
    approval_eligible: bool
    report_hash: Digest | None = None

    _evidence = field_validator("evidence_ids")(sorted_ids)

    @field_validator("checks", "issues")
    @classmethod
    def indexed_records(cls, value, info):
        return unique_sorted(value, "check_id" if info.field_name == "checks" else "issue_id")

    @model_validator(mode="after")
    def verify_hash(self) -> Self:
        if self.approval_eligible and (
            any(issue.severity == "BLOCKING" for issue in self.issues)
            or any(
                check.decision_role == "REQUIRED_CONDITION"
                and (
                    check.outcome in ("FAIL", "UNKNOWN")
                    or check.effective_method == "MODEL_COMPARISON"
                    or check.method is not None
                    and not check.independently_supported
                )
                for check in self.checks
            )
        ):
            raise ValueError("Blocking findings cannot be approval eligible")
        digest = canonical_hash(self.model_dump(mode="json", exclude={"report_hash"}))
        if self.report_hash is not None and self.report_hash != digest:
            raise ValueError("HASH_MISMATCH")
        object.__setattr__(self, "report_hash", digest)
        return self


class DocxStructureCounts(DomainModel):
    source_function_headings: Annotated[int, Field(ge=0)]
    source_configuration_headings: Annotated[int, Field(ge=0)]
    extracted_configuration_units: Annotated[int, Field(ge=0)]


class Completeness(DomainModel):
    complete: bool
    supported_regions: tuple[str, ...]
    unsupported_regions: tuple[str, ...]
    mapped_columns: tuple[str, ...]
    unmapped_columns: tuple[str, ...]
    mandatory_sections_found: bool
    docx_structure: DocxStructureCounts | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def incomplete_regions(self) -> Self:
        counts = self.docx_structure
        if (
            self.complete
            and counts
            and counts.source_configuration_headings != counts.extracted_configuration_units
        ):
            raise ValueError("Missing or extra DOCX configuration units cannot be complete")
        if self.complete and (
            self.unsupported_regions or self.unmapped_columns or not self.mandatory_sections_found
        ):
            raise ValueError("Unsupported or missing mandatory input cannot be complete")
        return self


class ArchiveLimits(DomainModel):
    """Inclusive limits applied before an OOXML parser receives the document."""

    max_file_bytes: Annotated[int, Field(gt=0)] = 16 * 1024 * 1024
    max_members: Annotated[int, Field(gt=0)] = 2048
    max_expanded_bytes: Annotated[int, Field(gt=0)] = 64 * 1024 * 1024
    max_worksheet_cells: Annotated[int, Field(gt=0)] = Field(
        default=250_000, exclude_if=lambda value: value == 250_000
    )


class ParseResult(VersionedModel):
    document: SourceDocument
    source_blocks: tuple[SourceBlock, ...]
    assertions: tuple[SourceAssertion, ...]
    issues: tuple[Issue, ...]
    completeness: Completeness
    archive_limits: ArchiveLimits | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    configurations: tuple[ParsedConfiguration, ...] = Field(default=(), exclude_if=lambda v: not v)
    effective_content_policy: EffectiveContentPolicy | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    def effective_configuration_body(
        self, configuration_heading_id: SourceBlockId
    ) -> tuple[SourceBlock, ...]:
        """Return the entire resolved body in source order for downstream knowledge review."""
        scoped_elsewhere = {u.configuration_heading_id for u in self.configurations} - {
            configuration_heading_id
        }
        blockers = [issue for issue in self.issues if issue.severity == "BLOCKING"]
        if (
            self.effective_content_policy is None
            or any(i.scope not in scoped_elsewhere for i in blockers)
            or (not self.completeness.complete and not blockers)
        ):
            raise ValueError("Configuration effective content is unresolved")
        unit = next(
            (
                u
                for u in self.configurations
                if u.configuration_heading_id == configuration_heading_id
            ),
            None,
        )
        if unit is None:
            raise ValueError("Unknown configuration heading")
        blocks = {b.block_id: b for b in self.source_blocks}
        body = tuple(blocks[i] for i in unit.body_block_ids)
        if any(b.effective_status == "UNRESOLVED" for b in body) or any(
            blocks[i].effective_status != "CURRENT"
            for i in (unit.function_heading_id, unit.configuration_heading_id)
        ):
            raise ValueError("Configuration effective content is unresolved")
        return tuple(b for b in body if b.effective_status == "CURRENT")

    @model_validator(mode="after")
    def source_identity(self) -> Self:
        from busconfig.domain.invariants import validate_source_ids

        validate_source_ids([self.document], list(self.source_blocks), list(self.assertions))
        counts = self.completeness.docx_structure
        if counts and counts.extracted_configuration_units != len(self.configurations):
            raise ValueError("DOCX extraction count must match the reported configuration units")
        if self.configurations:
            positions = {
                b.block_id: i
                for i, b in enumerate(self.source_blocks)
                if isinstance(b.locator, DocxLocator)
            }
            last_body = -1
            for unit in self.configurations:
                refs = (
                    unit.function_heading_id,
                    unit.configuration_heading_id,
                    *unit.body_block_ids,
                )
                if any(ref not in positions for ref in refs):
                    raise ValueError("Unknown DOCX configuration source reference")
                indexes = [positions[ref] for ref in refs]
                if indexes[1] <= last_body or any(a >= b for a, b in zip(indexes, indexes[1:])):
                    raise ValueError("Configuration references must follow native block order")
                if self.completeness.complete:
                    function, heading = (self.source_blocks[i] for i in indexes[:2])
                    heading_path = heading.locator.heading_path
                    parent_path = function.locator.heading_path
                    if (
                        heading.formatting.get("kind") != "heading"
                        or function.formatting.get("kind") != "heading"
                        or not parent_path
                        or len(parent_path) >= len(heading_path)
                        or heading_path[: len(parent_path)] != parent_path
                    ):
                        raise ValueError("Configuration headings must identify their native owner")
                    expected = []
                    for position in range(indexes[1] + 1, len(self.source_blocks)):
                        block = self.source_blocks[position]
                        if (
                            not isinstance(block.locator, DocxLocator)
                            or block.locator.heading_path[: len(heading_path)] != heading_path
                            # A new heading at this depth closes the previous
                            # occurrence even when both labels are identical.
                            or (
                                block.formatting.get("kind") == "heading"
                                and not block.locator.table_path
                                and len(block.locator.heading_path) == len(heading_path)
                            )
                        ):
                            break
                        expected.append(position)
                    if indexes[2:] != expected:
                        raise ValueError(
                            "Complete configuration must reference its entire native body"
                        )
                last_body = indexes[-1]
        return self


class Predicate(DomainModel):
    operator: Literal["EQ", "GT", "GE", "LT", "LE", "ALL", "ANY", "NOT"]
    signal: Identifier | None = None
    value: bool | int | str | None = None
    operands: tuple["Predicate", ...] = ()

    @model_validator(mode="after")
    def check_shape(self) -> Self:
        if self.operator in {"EQ", "GT", "GE", "LT", "LE"}:
            valid = self.signal is not None and self.value is not None and not self.operands
            if self.operator != "EQ":
                valid = valid and type(self.value) is int
        else:
            count = len(self.operands)
            valid = (
                self.signal is None
                and self.value is None
                and (count == 1 if self.operator == "NOT" else count >= 2)
            )
        if not valid:
            raise ValueError("Invalid predicate operands")
        return self


SignalValue = bool | int | Nonblank
Milliseconds = Annotated[int, Field(ge=0)]


class TimedInput(DomainModel):
    ms: Milliseconds
    changes: FrozenMap[Identifier, SignalValue]


class InputDomain(DomainModel):
    values: FrozenMap[Identifier, tuple[SignalValue, ...]]
    valid_when: Predicate | None = None
    traces: tuple[tuple[TimedInput, ...], ...] = ()
    material_outputs: tuple[Identifier, ...] = ()
    evidence_ids: tuple[Identifier, ...] = ()


class Transition(DomainModel):
    condition: Predicate
    output: Identifier
    value: SignalValue
    effect: Literal["ASSIGN", "FORBID"] = "ASSIGN"
    trigger: Literal["LEVEL", "RISING", "FALLING"] = "LEVEL"
    polarity: Literal["ACTIVE_HIGH", "ACTIVE_LOW"] | None = None
    delay_ms: Milliseconds | None = None
    tolerance_ms: Milliseconds = 0
    reset: Predicate | None = None
    reset_value: SignalValue | None = None
    reset_delay_ms: Milliseconds | None = None
    timeout_ms: Annotated[int, Field(gt=0)] | None = None


class BehaviorSpec(DomainModel):
    rules: tuple[Transition, ...]
    mode: Literal["EXACT_WITHIN_DOMAIN", "SATISFY_SPECIFIED_CONDITIONS"] = "EXACT_WITHIN_DOMAIN"
    defaults: FrozenMap[Identifier, SignalValue] = Field(default_factory=lambda: FrozenMap({}))
    evidence_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    unsupported: tuple[Nonblank, ...] = ()


class OrderBehavior(DomainModel):
    condition: Predicate
    output: Identifier
    value: bool | int | str
    delay_ms: Annotated[int, Field(ge=0)] | None = None
    polarity: Literal["ACTIVE_HIGH", "ACTIVE_LOW"] | None = None
    reset: Predicate | None = None
    comparison_mode: Literal["SATISFY_SPECIFIED_CONDITIONS"] = "SATISFY_SPECIFIED_CONDITIONS"


class CompositionRequest(DomainModel):
    pattern: Nonblank
    clauses: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    operating_domain: Nonblank
    interface_assumptions: Nonblank
    interface_property: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)

    _distinct = field_validator("clauses")(sorted_ids)


class Requirement(DomainModel):
    requirement_id: Identifier
    order_snapshot_id: OrderSnapshotId
    scope: Nonblank
    condition: str
    action: str
    timing: str | None
    source_assertion_ids: tuple[Identifier, ...]
    extraction_status: Literal["PROPOSED", "CONFIRMED", "UNRESOLVED"]
    behavior: OrderBehavior | None = Field(default=None, exclude_if=lambda v: v is None)
    composition: CompositionRequest | None = Field(default=None, exclude_if=lambda v: v is None)
    property_keys: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)

    _properties = field_validator("property_keys")(sorted_ids)


class OrderSnapshot(VersionedModel):
    snapshot_id: OrderSnapshotId
    order_id: Identifier
    input_generation: Annotated[int, Field(ge=0)]
    documents: tuple[SourceDocument, ...]
    context: FrozenMap[str, FactValue]

    @field_validator("documents")
    @classmethod
    def source_identity(cls, value):
        from busconfig.domain.invariants import validate_source_ids

        validate_source_ids(list(value), [])
        return unique_sorted(value, "document_id")


class AttributeValue(_TypedValueRecord):
    value_state: ValueState
    value: FactValue = None
    evidence_ids: tuple[Identifier, ...]
    review_state: Literal["UNREVIEWED", "CONFIRMED", "REJECTED"]

    @model_validator(mode="after")
    def explicit_value_state(self) -> Self:
        if (self.value_state == ValueState.KNOWN) != (self.value is not None):
            raise ValueError("Only KNOWN has a non-null attribute value")
        return self


class AttributeSpec(DomainModel):
    """Released comparison semantics for a property in one family and scope."""

    attribute_code: Identifier
    scope: Identifier = "configuration"
    value_type: Literal[
        "BOOLEAN",
        "INTEGER",
        "DECIMAL",
        "STRING_ID",
        "ENUM",
        "ORDERED_SEQUENCE",
        "SET",
        "BINDING_LIST",
        "BEHAVIOR_REFERENCE",
    ] = "STRING_ID"
    unit: Nonblank | None = None
    domain: tuple[Nonblank, ...] | None = None
    comparison_operator: Literal[
        "EQ", "ONE_OF", "SET_CONTAINS", "SET_EQUALS", "RANGE_WITHIN", "SEQUENCE_EQUALS"
    ] = "EQ"
    decision_role: DecisionRole = "REQUIRED_CONDITION"
    applies_when: Predicate | None = None
    binding_fields: tuple[Identifier, ...] = ()

    @property
    def key(self):
        return f"{self.scope}/{self.attribute_code}"

    @property
    def target(self):
        return self.attribute_code if self.scope == "configuration" else self.key


class SignalPort(DomainModel):
    name: Identifier
    direction: Literal["IN", "OUT"]
    signal_identity: Nonblank
    polarity_or_encoding: Nonblank
    timing: Nonblank
    reset: Nonblank
    evidence_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]


class ResourceClaim(DomainModel):
    """A physical resource with a reviewed ownership policy and source citations."""

    resource_id: Identifier
    direction: Literal["INPUT", "OUTPUT"]
    sharing: Literal["EXCLUSIVE", "SHARED_INPUT", "ARBITRATED"] = "EXCLUSIVE"
    arbitration: Identifier | None = None
    material_action: Identifier | None = None
    evidence_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def checked_sharing(self) -> Self:
        if (self.sharing == "ARBITRATED") != (self.arbitration is not None):
            raise ValueError("Arbitration requires exactly one reviewed policy")
        if self.direction == "INPUT" and (self.sharing == "ARBITRATED" or self.material_action):
            raise ValueError("Inputs cannot drive outputs")
        if self.direction == "OUTPUT" and self.sharing == "SHARED_INPUT":
            raise ValueError("Shared-input policy cannot authorize outputs")
        return self


class ConfigRevision(DomainModel):
    resources: tuple[ResourceClaim, ...] = Field(default=(), exclude_if=lambda v: not v)
    config_revision_id: ConfigRevisionId
    configuration_id: Identifier
    function_id: FunctionId
    revision: Nonblank
    lifecycle: Nonblank | None = Field(default=None, exclude_if=lambda value: value is None)
    behavior: str
    attributes: FrozenMap[str, AttributeValue]
    applicability: str
    ports: tuple[SignalPort, ...] = Field(default=(), exclude_if=lambda v: not v)
    source_block_ids: tuple[SourceBlockId, ...]
    conditions: tuple[AttributeSpec, ...] = Field(default=(), exclude_if=lambda v: not v)
    formal_behavior: BehaviorSpec | None = Field(default=None, exclude_if=lambda v: v is None)
    parent_block_ids: tuple[SourceBlockId, ...] = Field(default=(), exclude_if=lambda v: not v)

    @property
    def definition_ids(self) -> set[str]:
        return set(self.source_block_ids) | set(self.parent_block_ids)


class RuleRevision(DomainModel):
    rule_revision_id: Identifier
    revision: Nonblank
    scope: Nonblank
    predicate: Nonblank
    effect: Nonblank
    exceptions: tuple[str, ...]
    evidence_ids: tuple[Identifier, ...]
    review_state: Literal["UNREVIEWED", "CONFIRMED", "REJECTED"]
    source_document: SourceDocument | None = Field(default=None, exclude_if=lambda v: v is None)
    source_locator: XlsxLocator | None = Field(default=None, exclude_if=lambda v: v is None)
    rule_id: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)
    effective_from: date | None = Field(default=None, exclude_if=lambda v: v is None)
    effective_through: date | None = Field(default=None, exclude_if=lambda v: v is None)
    priority_category: (
        Literal["HARD", "PREFERENCE", "HINT", "INFORMATIONAL", "DERIVATION"] | None
    ) = Field(default=None, exclude_if=lambda v: v is None)
    source_ref: Nonblank | None = Field(default=None, exclude_if=lambda v: v is None)
    basis: Nonblank | None = Field(default=None, exclude_if=lambda v: v is None)
    owner: Nonblank | None = Field(default=None, exclude_if=lambda v: v is None)
    reviewer: Nonblank | None = Field(default=None, exclude_if=lambda v: v is None)


class SignalBinding(DomainModel):
    binding_id: Identifier
    signal_role: Nonblank
    source_entity_id: Identifier
    target_entity_id: Identifier
    controller_id: Identifier | None
    network_id: Identifier | None
    interface: str | None
    polarity: str | None
    evidence_ids: tuple[Identifier, ...]


class Obligation(DomainModel):
    required_fields: FrozenMap[Identifier, FactValue] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda v: not v
    )
    clause_id: Identifier
    function_id: FunctionId
    role: Nonblank
    inputs: tuple[Identifier, ...]
    outputs: tuple[Identifier, ...]
    behavior: Nonblank
    source_ref: Nonblank


class Connection(DomainModel):
    producer: FunctionId
    output: Identifier
    consumer: FunctionId
    input: Identifier
    signal_identity: Nonblank
    polarity_or_encoding: Nonblank
    timing: Nonblank
    reset: Nonblank
    source_ref: Nonblank


class CompositionDependency(DomainModel):
    when_participating: FunctionId
    requires: FunctionId
    source_ref: Nonblank


class CompositionStep(DomainModel):
    ms: Milliseconds
    inputs: FrozenMap[Identifier, SignalValue]
    changes: FrozenMap[Identifier, SignalValue]
    witnesses: tuple[Identifier, ...]


class CompositionTemplate(DomainModel):
    template_id: Identifier
    revision: Identifier
    template_revision_id: Identifier
    requirement_pattern: Nonblank
    required_clauses: Annotated[FrozenMap[Identifier, Nonblank], Field(min_length=1)]
    participants: Annotated[tuple[FunctionId, ...], Field(min_length=2)]
    obligations: tuple[Obligation, ...]
    connections: Annotated[tuple[Connection, ...], Field(min_length=1)]
    interface_assumptions: Nonblank
    operating_domain: Nonblank
    dependencies: tuple[CompositionDependency, ...]
    verification_method: Literal["EVENT_TRACE", "REGISTERED_VERIFIER"]
    verification_basis: Nonblank
    trace: tuple[CompositionStep, ...] = Field(default=(), exclude_if=lambda v: not v)
    source_ref: Nonblank
    owner: Nonblank
    reviewer: Nonblank
    review_state: Literal["CONFIRMED"]

    @model_validator(mode="after")
    def allocation_and_interfaces(self) -> Self:
        participants = set(self.participants)
        if len(participants) != len(self.participants):
            raise ValueError("Composition needs distinct participating functions")
        if {o.clause_id for o in self.obligations} != set(self.required_clauses):
            raise ValueError("Every required clause needs an explicit obligation owner")
        if {o.function_id for o in self.obligations} != participants:
            raise ValueError("Obligations must cover exactly the participating functions")
        allocations = {(o.clause_id, o.function_id, o.role) for o in self.obligations}
        if len(allocations) != len(self.obligations):
            raise ValueError("Duplicate composition obligation")
        outputs = {(o.function_id, port) for o in self.obligations for port in o.outputs}
        inputs = {(o.function_id, port) for o in self.obligations for port in o.inputs}
        sinks = set()
        for link in self.connections:
            sink = (link.consumer, link.input)
            if (
                link.producer == link.consumer
                or (link.producer, link.output) not in outputs
                or sink not in inputs
                or sink in sinks
            ):
                raise ValueError("Connection needs two declared endpoints and one driver per input")
            sinks.add(sink)
        for dependency in self.dependencies:
            pair = {dependency.when_participating, dependency.requires}
            if len(pair) != 2 or not pair <= participants:
                raise ValueError("Composition dependencies must connect different participants")
        return self


class KnowledgeSnapshot(VersionedModel):
    snapshot_id: KnowledgeSnapshotId
    function_ids: tuple[FunctionId, ...]
    config_revisions: tuple[ConfigRevision, ...]
    attribute_revision_ids: tuple[Identifier, ...]
    rule_revision_ids: tuple[Identifier, ...]
    composition_template_revision_ids: tuple[Identifier, ...]
    composition_templates: tuple[CompositionTemplate, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )

    _membership = field_validator(
        "function_ids",
        "attribute_revision_ids",
        "rule_revision_ids",
        "composition_template_revision_ids",
    )(sorted_ids)

    @field_validator("config_revisions")
    @classmethod
    def unique_configs(cls, value):
        return unique_sorted(value, "config_revision_id")

    @model_validator(mode="after")
    def owners_in_catalog(self) -> Self:
        if self.composition_templates:
            templates = unique_sorted(self.composition_templates, "template_revision_id")
            if tuple(
                t.template_revision_id for t in templates
            ) != self.composition_template_revision_ids or any(
                not set(t.participants) <= set(self.function_ids) for t in templates
            ):
                raise ValueError("Template membership differs from the pinned catalog")
        owners = {}
        for config in self.config_revisions:
            owner = owners.setdefault(config.configuration_id, config.function_id)
            if owner != config.function_id or owner not in self.function_ids:
                raise ValueError("CONFIG_FUNCTION_MISMATCH")
        return self


class KnowledgeCompilation(VersionedModel):
    draft_snapshot: KnowledgeSnapshot
    issues: tuple[Issue, ...]


class SourceSpan(DomainModel):
    block_id: SourceBlockId
    text_span: TextSpan


class SelectionSource(DomainModel):
    """A separate native decision table. Row i is the range A(i+2):C(i+2)."""

    document: SourceDocument
    sheet: Literal["Submission", "Selections"]
    scope: Literal["SUBMITTED", "HISTORICAL_REFERENCE"]
    rows: Annotated[tuple[SelectionInput, ...], Field(min_length=1)]
    parent_order: Identifier | None = None
    parent_knowledge: Identifier | None = None
    parent_demand: Nonblank | None = None
    parent_rules: tuple[Identifier, ...] = ()


class ReviewRecord(VersionedModel):
    request_hash: Digest
    source_revision_id: DecisionRevisionId
    reviewer: Identifier
    reason: Nonblank


class ReviewedFact(ReviewRecord):
    basis: Nonblank
    source_fact_id: Identifier
    fact_id: Identifier
    subject_id: Identifier
    function_id: FunctionId
    property: Identifier
    assertion_ids: tuple[Identifier, ...]
    value: FactValue


class ReviewedDemand(ReviewRecord):
    basis: Nonblank
    function_id: FunctionId
    required: bool


class ManualVerification(ReviewRecord):
    basis: Nonblank
    check_id: Identifier
    expected_check_hash: Digest
    config_revision_id: ConfigRevisionId
    knowledge_snapshot_id: KnowledgeSnapshotId
    function_id: FunctionId
    tested_scope: Nonblank
    conclusion: Literal["PASS", "FAIL"]


class GapConfirmation(ReviewRecord):
    function_id: FunctionId
    expected_search_hash: Digest
    knowledge_snapshot_id: KnowledgeSnapshotId


class ReviewedChoice(ReviewRecord):
    function_id: FunctionId
    previous_revision_id: ConfigRevisionId | None
    config_revision_id: ConfigRevisionId | None


class ReviewState(VersionedModel):
    """Explicit human inputs kept separate from original document claims."""

    choices: tuple[ReviewedChoice, ...] = ()

    facts: tuple[ReviewedFact, ...] = Field(default=(), exclude_if=lambda v: not v)
    demands: tuple[ReviewedDemand, ...] = Field(default=(), exclude_if=lambda v: not v)
    manual: tuple[ManualVerification, ...] = Field(default=(), exclude_if=lambda v: not v)
    gaps: tuple[GapConfirmation, ...] = Field(default=(), exclude_if=lambda v: not v)

    @field_validator("facts", "demands", "manual", "gaps")
    @classmethod
    def canonical_active_inputs(cls, items, info):
        key = {"facts": "fact_id", "manual": "check_id"}.get(info.field_name, "function_id")
        return unique_sorted(items, key)

    def active_records(self):
        return (*self.choices, *self.facts, *self.demands, *self.manual, *self.gaps)

    @field_validator("choices")
    @classmethod
    def one_choice_per_function(cls, items):
        return unique_sorted(items, "function_id")


class ChangeImpact(VersionedModel):
    before: FrozenMap[FunctionId, ConfigRevisionId]
    after: FrozenMap[FunctionId, ConfigRevisionId]
    affected_function_ids: tuple[FunctionId, ...]
    added_rules: tuple[Identifier, ...]
    removed_rules: tuple[Identifier, ...]
    changed_check_ids: tuple[Identifier, ...]
    changed_requirements: tuple[Identifier, ...]
    approval_eligible: bool


CURRENT_SCHEDULE_READING = "scoped-schedules-v2"


class ScheduleReading(DomainModel):
    """The four original schedules certify one effective date, not an open-ended interval."""

    version: Literal["scoped-schedules-v1", "scoped-schedules-v2"] = CURRENT_SCHEDULE_READING
    as_of: date


class OrderContext(VersionedModel):
    schedule: ScheduleReading | None = Field(default=None, exclude_if=lambda v: v is None)
    link_policy: (
        Literal[
            "order-link-v2",
            "order-link-v3",
            "order-link-v4",
            "order-link-v5",
            "order-link-v6",
            "order-link-v7",
            "order-link-v8",
            "order-link-v9",
            # v10 was used by two incompatible development builds only.
            "order-link-v11",
        ]
        | None
    ) = Field(default=None, exclude_if=lambda v: v is None)
    review: ReviewState | None = Field(default=None, exclude_if=lambda v: v is None)
    rule_scope: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)
    rule_as_of: date | None = Field(default=None, exclude_if=lambda v: v is None)
    language_profile: Literal["mica-v1"] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    selection_sources: tuple[SelectionSource, ...] = Field(default=(), exclude_if=lambda v: not v)
    order_snapshot_id: OrderSnapshotId
    catalog_function_ids: tuple[FunctionId, ...]
    signal_ids: tuple[Identifier, ...] = ()
    baselines: tuple[OrderSnapshot, ...] = ()
    behavior_domain: InputDomain | None = Field(default=None, exclude_if=lambda v: v is None)

    _ids = field_validator("catalog_function_ids", "signal_ids")(sorted_ids)

    @field_validator("baselines")
    @classmethod
    def unique_baselines(cls, value):
        return unique_sorted(value, "snapshot_id")

    @model_validator(mode="after")
    def other_revisions_only(self) -> Self:
        if (self.rule_scope is None) != (self.rule_as_of is None):
            raise ValueError("Rule scope and effective date must be supplied together")
        if self.schedule and (
            self.language_profile or self.rule_as_of not in (None, self.schedule.as_of)
        ):
            raise ValueError("Schedule profile and effective date must match the original order")
        if any(b.snapshot_id == self.order_snapshot_id for b in self.baselines):
            raise ValueError("A baseline must be a different order snapshot")
        return self


class ReviewedAlias(DomainModel):
    label: Nonblank
    layout_profile: Identifier
    location: Nonblank | None
    entity_id: Identifier
    function_id: FunctionId
    reviewer: Nonblank
    source_ref: Identifier


class CompletenessPolicy(DomainModel):
    policy_id: Identifier
    layout_profile: Identifier
    subject: Nonblank
    function_id: FunctionId
    signer: Nonblank
    reviewer: Nonblank
    source_ref: Identifier


class AliasRegistry(VersionedModel):
    aliases: Annotated[tuple[ReviewedAlias, ...], BeforeValidator(immutable_sequences)] = ()
    completeness_policies: Annotated[
        tuple[CompletenessPolicy, ...], BeforeValidator(immutable_sequences)
    ] = ()

    @model_validator(mode="after")
    def unique_scopes(self) -> Self:
        aliases = {(a.layout_profile, a.label, a.location) for a in self.aliases}
        policies = {(p.layout_profile, p.subject) for p in self.completeness_policies}
        if len(aliases) != len(self.aliases) or len(policies) != len(self.completeness_policies):
            raise ValueError("Duplicate reviewed scope")
        unique_sorted(self.completeness_policies, "policy_id")
        return self


class SourceClause(DomainModel):
    clause_id: Identifier
    source_span: SourceSpan
    raw_text: str
    statement_scope: StatementScope | None
    disposition: Literal["PARSED", "IRRELEVANT", "UNRESOLVED"]
    kind: Literal["FACT", "BEHAVIOR", "DEMAND", "REFERENCE", "CONTEXT"]
    basis: Nonblank
    template_id: Identifier | None = None
    subject_id: Identifier | None = None
    assertion_ids: tuple[Identifier, ...] = ()
    requirement_id: Identifier | None = None
    function_id: FunctionId | None = None
    baseline_id: OrderSnapshotId | None = None

    @property
    def projects_values(self):
        return self.template_id in {"property-v1", "property-json-v1"} or (
            self.kind in {"FACT", "BEHAVIOR"} and (self.template_id or "").startswith("mica.")
        )


class ResidualDemand(DomainModel):
    clause_id: Identifier
    code: Literal["UNPARSED_REQUIREMENT", "CATALOG_UNKNOWN_REQUIREMENT", "UNMAPPED_REQUIREMENT"]
    requirement_id: Identifier | None = None
    function_id: FunctionId | None = None


class Clarification(DomainModel):
    issue_id: Identifier
    target: Nonblank
    question: Nonblank
    evidence_ids: tuple[Identifier, ...]


class DemandEvidence(DomainModel):
    function_id: FunctionId
    negative_ids: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)
    unverified_ids: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)
    evidence_ids: tuple[Identifier, ...]
    policy_id: Identifier | None = None


class EntityLink(DomainModel):
    link_id: Identifier
    source_entity_id: Identifier
    target_entity_id: Identifier
    relationship: Nonblank
    evidence_ids: tuple[Identifier, ...]
    method: Nonblank
    review_state: Literal["UNREVIEWED", "CONFIRMED", "REJECTED"]

    disposition: Literal["ACCEPTED", "REJECTED", "UNCERTAIN"] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )


class OrderInterpretation(VersionedModel):
    order_snapshot_id: OrderSnapshotId
    facts: tuple[ResolvedFact, ...]
    requirements: tuple[Requirement, ...]
    instances: tuple[FunctionInstance, ...]
    unresolved_items: tuple[str, ...]
    issues: tuple[Issue, ...]

    context: OrderContext | None = Field(default=None, exclude_if=lambda v: v is None)
    source_documents: tuple[SourceDocument, ...] = Field(default=(), exclude_if=lambda v: not v)
    source_blocks: tuple[SourceBlock, ...] = Field(default=(), exclude_if=lambda v: not v)
    assertions: tuple[SourceAssertion, ...] = Field(default=(), exclude_if=lambda v: not v)
    clauses: tuple[SourceClause, ...] = Field(default=(), exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def evidence_scope(self) -> Self:
        for item in (*self.facts, *self.requirements):
            if item.order_snapshot_id != self.order_snapshot_id:
                raise ValueError("Evidence belongs to another order snapshot")
        if self.context is None:
            return self
        if self.context.order_snapshot_id != self.order_snapshot_id:
            raise ValueError("Order context belongs to another snapshot")
        from busconfig.domain.invariants import validate_source_ids

        validate_source_ids(
            list(self.source_documents), list(self.source_blocks), list(self.assertions)
        )
        blocks = {block.block_id: block for block in self.source_blocks}
        assertions = {assertion.assertion_id for assertion in self.assertions}
        requirements = {requirement.requirement_id for requirement in self.requirements}
        unique_sorted(self.clauses, "clause_id")
        unique_sorted(self.requirements, "requirement_id")
        unique_sorted(self.issues, "issue_id")
        if {clause.source_span.block_id for clause in self.clauses} != set(blocks):
            raise ValueError("The clause ledger must account for every native source block")
        from busconfig.domain.order_sources import clause_text

        derived = {ref for c in self.clauses if c.projects_values for ref in c.assertion_ids}
        native = {
            a.source_block_ids[0]: a for a in self.assertions if a.assertion_id not in derived
        }
        expected = sorted(
            (key, start, end)
            for key, block in blocks.items()
            for start, end, _ in clause_text(block, native.get(key))
        )
        actual = sorted(
            (c.source_span.block_id, c.source_span.text_span.start, c.source_span.text_span.end)
            for c in self.clauses
        )
        if actual != expected:
            raise ValueError(
                "Clause coverage must match every substantive native span exactly once"
            )
        issue_evidence = {
            ref for i in self.issues if i.code == "UNPARSED_REQUIREMENT" for ref in i.evidence_ids
        }
        for clause in self.clauses:
            block = blocks[clause.source_span.block_id]
            span = clause.source_span.text_span
            if (
                span.end > len(block.raw_text)
                or clause.raw_text != block.raw_text[span.start : span.end]
            ):
                raise ValueError("Clause does not match its native source span")
            if not assertions.issuperset(clause.assertion_ids):
                raise ValueError("Clause references an unknown assertion")
            if clause.disposition == "UNRESOLVED" and clause.clause_id not in issue_evidence:
                raise ValueError("An unresolved clause requires a blocking issue")
        cited_requirements = {
            c.requirement_id for c in self.clauses if c.requirement_id is not None
        }
        if requirements != cited_requirements:
            raise ValueError("Requirements must be retained with their source clauses")
        for item in (*self.facts, *self.requirements):
            refs = (
                item.assertion_ids if isinstance(item, ResolvedFact) else item.source_assertion_ids
            )
            if not assertions.issuperset(refs):
                raise ValueError("Order evidence references an unknown assertion")
        return self


class LinkedOrder(OrderInterpretation):
    registry: AliasRegistry | None = Field(default=None, exclude_if=lambda v: v is None)
    source_issue_ids: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)
    links: tuple[EntityLink, ...]
    root_demands: tuple[FunctionAssessment, ...] = Field(default=(), exclude_if=lambda v: not v)
    residual_demands: tuple[ResidualDemand, ...] = Field(default=(), exclude_if=lambda v: not v)
    clarifications: tuple[Clarification, ...] = Field(default=(), exclude_if=lambda v: not v)
    demand_evidence: tuple[DemandEvidence, ...] = Field(default=(), exclude_if=lambda v: not v)
    linked_baselines: tuple[OrderSnapshotId, ...] = Field(default=(), exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def keep_open_findings(self) -> Self:
        if self.context is None:
            if (
                self.registry
                or self.source_issue_ids
                or self.clauses
                or self.root_demands
                or self.residual_demands
                or self.demand_evidence
                or self.linked_baselines
            ):
                raise ValueError("T06 linked evidence requires order context")
            return self
        catalog = set(self.context.catalog_function_ids)
        inventory = unique_sorted(self.root_demands, "function_id")
        if {item.function_id for item in inventory} != catalog:
            raise ValueError("Root demand inventory must retain every catalog function")
        if len(self.residual_demands) != len({item.clause_id for item in self.residual_demands}):
            raise ValueError("Duplicate residual demand")
        conflicts = {
            item.resolution_target for item in self.issues if item.code == "SOURCE_CONFLICT"
        }
        if any(
            f.value_state == ValueState.CONFLICT and f.fact_id not in conflicts for f in self.facts
        ):
            raise ValueError("A conflicting fact requires a blocking issue")
        residuals = {item.clause_id: item for item in self.residual_demands}
        issue_evidence = {
            (item.code, ref)
            for item in self.issues
            if item.severity == "BLOCKING"
            for ref in item.evidence_ids
        }
        clauses = {clause.clause_id: clause for clause in self.clauses}
        for clause in self.clauses:
            required = (
                clause.disposition == "UNRESOLVED"
                or any(
                    (code, clause.clause_id) in issue_evidence
                    for code in ("CATALOG_UNKNOWN_REQUIREMENT", "UNMAPPED_REQUIREMENT")
                )
                or (clause.function_id is not None and clause.function_id not in catalog)
            )
            if required and clause.clause_id not in residuals:
                raise ValueError("An unresolved clause or function requires a residual demand")
        for residual in self.residual_demands:
            clause = clauses.get(residual.clause_id)
            if (
                clause is None
                or residual.requirement_id != clause.requirement_id
                or (residual.code, residual.clause_id) not in issue_evidence
            ):
                raise ValueError("A residual demand requires its source clause and blocking issue")
        blockers = {item.issue_id for item in self.issues if item.severity == "BLOCKING"}
        if (
            set(self.unresolved_items) != blockers
            or {q.issue_id for q in self.clarifications} != blockers
        ):
            raise ValueError("Blocking issues require unresolved items and clarification questions")
        available = {b.snapshot_id for b in self.context.baselines}
        requested = {c.baseline_id for c in self.clauses if c.baseline_id}
        if set(self.linked_baselines) != requested & available:
            raise ValueError("Linked baselines must match the requested pinned revisions")
        missing = {
            item.resolution_target for item in self.issues if item.code == "BASELINE_MISSING"
        }
        if requested - available != missing:
            raise ValueError("An absent baseline requires a blocking issue")

        # Recompute from source-stage issues only. Derived blockers must never
        # become inputs to the next replay or change the completeness decision.
        from busconfig.domain.order_linking import derive_links

        if self.registry is None:
            raise ValueError("Rebuild the linked order with its reviewed registry")
        source_issues = self.issues[: len(self.source_issue_ids)]
        if tuple(i.issue_id for i in source_issues) != self.source_issue_ids:
            raise ValueError("Missing or reordered interpretation issues")
        for name, expected in derive_links(self, self.registry, source_issues).items():
            if canonical_json(getattr(self, name)) != canonical_json(expected):
                raise ValueError(f"Linked order {name} disagrees with retained evidence")
        return self


class EvidenceExcerpt(DomainModel):
    clause: SourceClause
    lineage_id: Digest
    role: Literal["SUPPORT", "CONTRARY", "MISSING", "UNRESOLVED", "REFERENCE"]


class OrderEvidenceContext(LinkedOrder):
    # Suggestions are not unresolved conditions. In particular they must
    # never invalidate a complete check that establishes a catalog gap.
    review_hints: FrozenMap[Identifier, str] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda v: not v
    )
    reviewed_facts: tuple[ReviewedFact, ...] = Field(default=(), exclude_if=lambda v: not v)
    manual: tuple[ManualVerification, ...] = Field(default=(), exclude_if=lambda v: not v)
    allocation_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)
    knowledge_snapshot_id: KnowledgeSnapshotId
    function_id: FunctionId
    source_blocks: tuple[SourceBlock, ...]
    unanswered_questions: tuple[str, ...]
    projection_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)
    signal_ids: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)
    behavior_domain: InputDomain | None = Field(default=None, exclude_if=lambda v: v is None)
    bindings: tuple[SignalBinding, ...] = ()
    order_content_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)
    excerpts: tuple[EvidenceExcerpt, ...] = Field(default=(), exclude_if=lambda v: not v)
    identity_sources: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)
    family_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)
    revision_hashes: FrozenMap[ConfigRevisionId, Digest] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda v: not v
    )
    conditions: tuple[AttributeSpec, ...] = Field(default=(), exclude_if=lambda v: not v)

    def projection_digest(self) -> Digest:
        return canonical_hash(self.model_dump(mode="json", exclude={"projection_hash"}))

    @property
    def context_hash(self) -> Digest:
        return canonical_hash(self)

    @model_validator(mode="after")
    def validate_excerpts(self) -> Self:
        if self.order_content_hash is None:
            if self.excerpts:
                raise ValueError("Retrieval excerpts require a pinned order context")
            return self
        from busconfig.domain.invariants import validate_source_ids

        validate_source_ids(
            list(self.source_documents), list(self.source_blocks), list(self.assertions)
        )
        blocks = {b.block_id: b for b in self.source_blocks}
        assertions = {a.assertion_id for a in self.assertions}
        requirements = {r.requirement_id for r in self.requirements}
        for excerpt in self.excerpts:
            clause = excerpt.clause
            block = blocks.get(clause.source_span.block_id)
            span = clause.source_span.text_span
            if (
                block is None
                or span.end > len(block.raw_text)
                or block.raw_text[span.start : span.end] != clause.raw_text
            ):
                raise ValueError("Excerpt does not match its pinned source block and span")
            if not assertions.issuperset(clause.assertion_ids):
                raise ValueError("Excerpt references an unknown assertion")
            if clause.requirement_id is not None and clause.requirement_id not in requirements:
                raise ValueError("Excerpt references an unknown requirement")
            if excerpt.role == "SUPPORT" and (
                clause.statement_scope != "CURRENT_ORDER" or block.effective_status != "CURRENT"
            ):
                raise ValueError("Supporting evidence must be effective current-order evidence")
        for item in (*self.facts, *self.requirements):
            refs = (
                item.assertion_ids if isinstance(item, ResolvedFact) else item.source_assertion_ids
            )
            if not assertions.issuperset(refs):
                raise ValueError("Retrieval evidence references an unknown assertion")
        return self


class SearchPass(DomainModel):
    method: Literal["KNOWN_FAMILY", "LEXICAL", "BROAD"]
    limit: Annotated[int, Field(ge=1)] | None
    eligible_count: Annotated[int, Field(ge=0)]
    revision_ids: tuple[ConfigRevisionId, ...]

    @model_validator(mode="after")
    def bounded_revision_ids(self) -> Self:
        sorted_ids(self.revision_ids)
        count = self.eligible_count
        if self.limit is not None:
            count = min(count, self.limit)
        if len(self.revision_ids) != count:
            raise ValueError("Search pass does not account for its budget and scope")
        return self


class SearchMetadata(DomainModel):
    complete: bool
    budget_exhausted: bool
    searched_revision_ids: tuple[ConfigRevisionId, ...]
    unresolved_function_ids: tuple[FunctionId, ...]
    nodes_visited: Annotated[int, Field(ge=0)]
    passes: tuple[SearchPass, ...] = Field(default=(), exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def budget_is_not_completeness(self) -> Self:
        if self.complete and self.budget_exhausted:
            raise ValueError("Budget exhaustion cannot establish complete search")
        if self.passes:
            final = self.passes[-1]
            if (
                self.searched_revision_ids != sorted_ids(final.revision_ids)
                or self.nodes_visited != len(final.revision_ids)
                or self.complete != (self.nodes_visited == final.eligible_count)
                or self.budget_exhausted == self.complete
            ):
                raise ValueError("Search metadata disagrees with the recorded passes")
        return self


class HardIncompatibility(ComparisonOperands):
    outcome: Literal["FAIL"] = "FAIL"
    comparator: Nonblank
    evidence_ids: tuple[Identifier, ...]


class CandidateExclusion(DomainModel):
    candidate: ConfigRevision
    comparisons: Annotated[tuple[HardIncompatibility, ...], Field(min_length=1)]


class OpenComparison(DomainModel):
    config_revision_id: ConfigRevisionId
    attribute: Nonblank
    reason: Nonblank
    instance_id: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)


class CandidateSource(DomainModel):
    config_revision_id: ConfigRevisionId
    document: SourceDocument
    function_heading: SourceBlock
    function_preamble: tuple[SourceBlock, ...] = Field(default=(), exclude_if=lambda v: not v)
    configuration_heading: SourceBlock
    body: tuple[SourceBlock, ...]


def family_digest(revisions, sources):
    return canonical_hash(
        (
            unique_sorted(tuple(revisions), "config_revision_id"),
            unique_sorted(tuple(sources), "config_revision_id"),
        )
    )


class CandidateSet(VersionedModel):
    candidates: tuple[ConfigRevision, ...]
    search: SearchMetadata
    context_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)
    outcome: Literal["KNOWN_FAMILY", "UNRESOLVED_MAPPING", "NO_MATCH_FOUND"] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    exclusions: tuple[CandidateExclusion, ...] = Field(default=(), exclude_if=lambda v: not v)
    sources: tuple[CandidateSource, ...] = Field(default=(), exclude_if=lambda v: not v)
    rules: tuple[RuleRevision, ...] = Field(default=(), exclude_if=lambda v: not v)
    composition_templates: tuple[CompositionTemplate, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )
    open_comparisons: tuple[OpenComparison, ...] = Field(default=(), exclude_if=lambda v: not v)
    material_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)

    @field_validator("candidates")
    @classmethod
    def unique_configs(cls, value):
        return unique_sorted(value, "config_revision_id")

    @model_validator(mode="after")
    def account_for_revisions(self) -> Self:
        if self.outcome is None and self.context_hash is None:
            return self
        retained = {c.config_revision_id: c for c in self.candidates}
        excluded = {e.candidate.config_revision_id: e.candidate for e in self.exclusions}
        if (
            retained.keys() & excluded.keys()
            or len(excluded) != len(self.exclusions)
            or not self.context_hash
            or self.outcome is None
            or not (retained.keys() | excluded.keys()) <= set(self.search.searched_revision_ids)
        ):
            raise ValueError(
                "Retrieval results must account for distinct revisions in the pinned search"
            )
        revisions = retained | excluded
        if self.search.passes and self.search.passes[0].method == "KNOWN_FAMILY":
            if (
                len(self.search.passes) != 1
                or self.search.passes[0].limit is not None
                or set(revisions) != set(self.search.searched_revision_ids)
            ):
                raise ValueError("Retrieval must account for the complete known family")
            if len({r.function_id for r in revisions.values()}) > 1:
                raise ValueError("Known family candidates must have one owner")
            if self.outcome != ("KNOWN_FAMILY" if retained else "NO_MATCH_FOUND"):
                raise ValueError("Candidate status disagrees with known family")
        elif self.outcome == "KNOWN_FAMILY" or excluded:
            raise ValueError("Known family results require a recorded family search")
        elif bool(retained) != (self.outcome == "UNRESOLVED_MAPPING"):
            raise ValueError("Candidate status disagrees with exploratory search")
        if any(item.config_revision_id not in retained for item in self.open_comparisons):
            raise ValueError("Open comparisons require a retained candidate")
        for source in unique_sorted(self.sources, "config_revision_id"):
            revision = revisions.get(source.config_revision_id)
            blocks = (source.configuration_heading, *source.body)
            if revision is None or tuple(b.block_id for b in blocks) != revision.source_block_ids:
                raise ValueError(
                    "Candidate source context must retain the complete pinned revision"
                )
            from busconfig.domain.invariants import validate_source_ids

            validate_source_ids(
                [source.document], [source.function_heading, *source.function_preamble, *blocks]
            )
            if revision.parent_block_ids and revision.parent_block_ids != tuple(
                b.block_id for b in source.function_preamble
            ):
                raise ValueError("Candidate parent material differs from the released revision")
            if any(b.effective_status != "CURRENT" for b in source.function_preamble):
                raise ValueError("Candidate parent material is not effective")
        # Bind the retrieved content as well as the context. Consumer replay against the
        # trusted snapshot is still necessary, as a checksum alone cannot authenticate it.
        expected = canonical_hash(self.model_dump(mode="json", exclude={"material_hash"}))
        if self.material_hash is not None and self.material_hash != expected:
            raise ValueError("Candidate material hash mismatch")
        object.__setattr__(self, "material_hash", expected)
        return self


class CandidateAssessment(VersionedModel):
    config_revision_id: ConfigRevisionId
    checks: tuple[CandidateCheck, ...]
    evidence_sufficient: bool
    issues: tuple[Issue, ...]
    context_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)

    @property
    def eligible(self) -> bool:
        required = [c for c in self.checks if c.decision_role == "REQUIRED_CONDITION"]
        return (
            any(c.outcome == "PASS" for c in required)
            and self.evidence_sufficient
            and not any(i.severity == "BLOCKING" for i in self.issues)
            and all(c.independently_supported for c in required)
        )

    @property
    def preference_count(self) -> int:
        return sum(
            c.decision_role == "PREFERENCE" and c.outcome == "PASS" and c.independently_supported
            for c in self.checks
        )

    @model_validator(mode="after")
    def checks_belong_to_candidate(self) -> Self:
        if any(check.config_revision_id != self.config_revision_id for check in self.checks):
            raise ValueError("CONFIG_FUNCTION_MISMATCH")
        return self


class ObligationAllocation(DomainModel):
    requirement_id: Identifier
    clause_id: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)
    template_revision_id: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)
    function_id: FunctionId
    contribution_role: Nonblank
    source_assertion_ids: tuple[Identifier, ...]


class BranchGuard(DomainModel):
    rule_revision_id: Identifier
    function_id: FunctionId
    config_revision_id: ConfigRevisionId | None
    predicate: Nonblank


class EvidencePacket(VersionedModel):
    context: OrderEvidenceContext
    candidates: CandidateSet
    assessments: tuple[CandidateAssessment, ...]
    rules: tuple[RuleRevision, ...]
    obligations: tuple[ObligationAllocation, ...]
    composition_templates: tuple[CompositionTemplate, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )

    @property
    def differences(self) -> tuple[CandidateCheck, ...]:
        return tuple(check for assessment in self.assessments for check in assessment.checks)

    @model_validator(mode="after")
    def pinned_components(self) -> Self:
        if self.context.order_content_hash is None and self.candidates.context_hash is None:
            return self
        context_hash = self.context.context_hash
        if self.candidates.context_hash != context_hash:
            raise ValueError("Candidates belong to a different evidence context")
        if self.context.family_hash is not None:
            records = (
                *self.candidates.candidates,
                *(e.candidate for e in self.candidates.exclusions),
            )
            if family_digest(records, self.candidates.sources) != self.context.family_hash:
                raise ValueError("Candidate definitions differ from the pinned family")
        if (
            self.candidates.search.passes
            and self.candidates.search.passes[0].method == "KNOWN_FAMILY"
        ):
            family = (
                *self.candidates.candidates,
                *(e.candidate for e in self.candidates.exclusions),
            )
            if any(c.function_id != self.context.function_id for c in family):
                raise ValueError("CONFIG_FUNCTION_MISMATCH")
        if (
            self.rules != self.candidates.rules
            or self.composition_templates != self.candidates.composition_templates
        ):
            raise ValueError("Comparison rule and composition context must match retrieval")
        revisions = {c.config_revision_id for c in self.candidates.candidates}
        requirements = {r.requirement_id for r in self.context.requirements}
        order_evidence = (
            requirements
            | set(self.context.identity_sources)
            | {b.block_id for b in self.context.source_blocks}
            | {a.assertion_id for a in self.context.assertions}
            | {f.fact_id for f in self.context.facts}
            | {link.link_id for link in self.context.links}
            | {b.binding_id for b in self.context.bindings}
            | {e.clause.clause_id for e in self.context.excerpts}
        )
        if self.context.allocation_hash or self.obligations:
            if self.context.allocation_hash != canonical_hash(self.obligations):
                raise ValueError("Obligations differ from the prepared context")
            templates = {t.template_revision_id: t for t in self.composition_templates}
            for allocation in self.obligations:
                template = templates.get(allocation.template_revision_id)
                if (
                    not template
                    or allocation.function_id != self.context.function_id
                    or not any(
                        (o.clause_id, o.function_id, o.role)
                        == (
                            allocation.clause_id,
                            allocation.function_id,
                            allocation.contribution_role,
                        )
                        for o in template.obligations
                    )
                ):
                    raise ValueError("Missing released allocation for this participant")
                requirements.add(allocation.requirement_id)
                order_evidence.update(allocation.source_assertion_ids)
                order_evidence.add(template.template_revision_id)
        rule_evidence = {
            ref for rule in self.rules for ref in (rule.rule_revision_id, *rule.evidence_ids)
        }
        candidates = {c.config_revision_id: c for c in self.candidates.candidates}
        parents = {
            s.config_revision_id: {
                s.function_heading.block_id,
                *(b.block_id for b in s.function_preamble),
            }
            for s in self.candidates.sources
        }
        for assessment in unique_sorted(self.assessments, "config_revision_id"):
            if (
                assessment.config_revision_id not in revisions
                or assessment.context_hash != context_hash
            ):
                raise ValueError("Candidate assessment belongs to a different evidence context")
            if any(
                not requirements.issuperset(check.requirement_ids) for check in assessment.checks
            ):
                raise ValueError(
                    "Candidate check references a requirement outside its order context"
                )
            candidate = candidates[assessment.config_revision_id]
            evidence = order_evidence | rule_evidence | set(candidate.source_block_ids)
            evidence.update(ref for a in candidate.attributes.values() for ref in a.evidence_ids)
            if candidate.config_revision_id in parents:
                evidence.update(parents[candidate.config_revision_id])
            for check in assessment.checks:
                reviewed = {
                    r.request_hash
                    for r in self.context.reviewed_facts
                    if r.function_id == self.context.function_id
                    and r.subject_id == check.instance_id
                    and r.fact_id in check.evidence_ids
                    and set(r.assertion_ids) <= set(check.evidence_ids)
                }
                reviewed.update(
                    r.request_hash
                    for r in self.context.manual
                    if r.config_revision_id == assessment.config_revision_id
                    and r.function_id == self.context.function_id
                    and r.knowledge_snapshot_id == self.context.knowledge_snapshot_id
                    and r.check_id == check.check_id
                    and check.method == "MANUAL_REVIEW"
                    and r.tested_scope == check.verification_scope
                    and r.conclusion == check.outcome
                )
                if not (evidence | reviewed).issuperset(check.evidence_ids):
                    raise ValueError(
                        "Candidate check references evidence outside its pinned context"
                    )
        return self


class BehaviorCheck(VersionedModel):
    outcome: Literal["PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"]
    verifier_version: Nonblank
    evidence_ids: tuple[Identifier, ...]
    counterexample: FactValue
    verification_scope: Nonblank
    unknowns: tuple[str, ...]
    applicable: bool | None = None

    @model_validator(mode="after")
    def explicit_applicability(self) -> Self:
        if self.outcome == "NOT_APPLICABLE" and self.applicable is not False:
            raise ValueError("NOT_APPLICABLE requires an explicit false applicability predicate")
        return self


class ObligationResult(DomainModel):
    allocation: ObligationAllocation
    result: BehaviorCheck


class CompositionCheck(VersionedModel):
    template_revision_id: Identifier
    obligation_results: tuple[ObligationResult, ...]
    connection_checks: tuple[CandidateCheck, ...]
    behavior: BehaviorCheck
    remaining_unknowns: tuple[str, ...]


class OrderExtractionProposal(VersionedModel):
    assertions: tuple[SourceAssertion, ...]
    requirements: tuple[Requirement, ...]
    source_spans: tuple[SourceSpan, ...]
    alternatives: tuple[str, ...]
    issues: tuple[Issue, ...]
    approved: Literal[False] = False

    @model_validator(mode="after")
    def proposals_are_unreviewed(self) -> Self:
        if any(
            assertion.review_state != "UNREVIEWED" or assertion.origin != "MODEL_PROPOSAL"
            for assertion in self.assertions
        ):
            raise ValueError("Model assertions must remain unreviewed proposals")
        if any(requirement.extraction_status != "PROPOSED" for requirement in self.requirements):
            raise ValueError("Model requirements must remain proposals")
        spanned = {span.block_id for span in self.source_spans}
        if self.requirements and not spanned:
            raise ValueError("Model requirements require source spans")
        for assertion in self.assertions:
            if not spanned.issuperset(assertion.source_block_ids):
                raise ValueError("Model assertion requires a source span for each cited block")
        return self


class LinkProposalSet(VersionedModel):
    proposed_links: tuple[EntityLink, ...]
    source_spans: tuple[SourceSpan, ...]
    alternatives: tuple[EntityLink, ...]
    issues: tuple[Issue, ...]
    approved: Literal[False] = False

    @model_validator(mode="after")
    def links_are_unreviewed(self) -> Self:
        if (self.proposed_links or self.alternatives) and not self.source_spans:
            raise ValueError("Model links require source spans")
        if any(
            link.review_state != "UNREVIEWED" for link in (*self.proposed_links, *self.alternatives)
        ):
            raise ValueError("Model links must remain unreviewed proposals")
        return self


class SemanticFinding(DomainModel):
    requirement_id: Identifier
    outcome: Literal["AGREEMENT", "DIFFERENCE", "INSUFFICIENT_EVIDENCE"]
    evidence_ids: tuple[Identifier, ...]
    summary: str


class SemanticComparison(VersionedModel):
    function_id: FunctionId
    candidate_config_revision_id: ConfigRevisionId
    findings: tuple[SemanticFinding, ...]
    unresolved_questions: tuple[str, ...]
    recommendation: Literal["SUPPORT", "REJECT", "REVIEW"]
    rationale_summary: str


class RuleOutcome(DomainModel):
    rule_revision_id: Identifier
    outcome: Literal["TRUE", "FALSE", "UNKNOWN"]
    evidence_ids: tuple[Identifier, ...]


class Demand(DomainModel):
    type: Literal["REQUIRE_FUNCTION"]
    function_id: Identifier


class CandidateAction(SelectionInput):
    type: Literal["FORBID_CONFIG", "PREFER_CONFIG"]


class Dependency(DomainModel):
    type: Literal["REQUIRE_DEPENDENCY"]
    parent: SelectionInput
    function_id: Identifier
    allowed_configs: tuple[Identifier, ...] = ()

    _distinct = field_validator("allowed_configs")(sorted_ids)


class Exclusion(DomainModel):
    type: Literal["EXCLUDE_PAIR"]
    left: SelectionInput
    right: SelectionInput


class Note(DomainModel):
    type: Literal["EVIDENCE_HINT", "INFORMATIONAL"]
    text: Nonblank


type Action = Annotated[
    Demand | CandidateAction | Dependency | Exclusion | Note, Field(discriminator="type")
]


class AppliedEffect(DomainModel):
    rule_revision_id: Identifier
    action: Action
    evidence_ids: tuple[Identifier, ...]


class RuleEvaluation(VersionedModel):
    outcomes: tuple[RuleOutcome, ...]
    derived_requirements: tuple[Requirement, ...]
    guards: tuple[BranchGuard, ...]
    issues: tuple[Issue, ...]
    effects: tuple[AppliedEffect, ...] = Field(default=(), exclude_if=lambda v: not v)
    unresolved_questions: tuple[str, ...] = Field(default=(), exclude_if=lambda v: not v)
    excepted_rule_revision_ids: tuple[Identifier, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )


class AssessmentPreparation(VersionedModel):
    candidate_pool: tuple[ConfigRevisionId, ...] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    order_content_hash: Digest
    knowledge_hash: Digest
    discovery_hash: Digest
    policy: DiscoveryPolicy
    row_limit: Annotated[int, Field(gt=0)]
    limit: Annotated[int, Field(ge=0)]
    pending_function_ids: tuple[FunctionId, ...]
    packets: FrozenMap[FunctionId, EvidencePacket]
    assessments: FrozenMap[Digest, tuple[CandidateAssessment, ...]]
    guards: tuple[BranchGuard, ...]
    allocations: tuple[ObligationAllocation, ...]
    completeness: Completeness
    issues: tuple[Issue, ...]
    preparation_hash: Digest | None = None

    @model_validator(mode="after")
    def verify_preparation(self) -> Self:
        keys = set()
        allocated = []
        for owner, packet in self.packets.items():
            context = packet.context
            key = context.context_hash
            keys.add(key)
            checks = self.assessments.get(key, ())
            revisions = {c.config_revision_id for c in packet.candidates.candidates}
            excluded = {e.candidate.config_revision_id for e in packet.candidates.exclusions}
            if self.candidate_pool is not None:
                if self.policy != "row" or self.candidate_pool != sorted_ids(self.candidate_pool):
                    raise ValueError("A fixed pool requires unique row hits")
                revisions.intersection_update(self.candidate_pool)
                excluded.intersection_update(self.candidate_pool)
            if (
                context.function_id != owner
                or context.order_content_hash != self.order_content_hash
                or context.projection_digest() != context.projection_hash
                or any(c.context_hash != key for c in checks)
                or {c.config_revision_id for c in checks} != revisions | excluded
                or len(checks) != len(revisions | excluded)
                or tuple(c for c in checks if c.config_revision_id in revisions)
                != packet.assessments
            ):
                raise ValueError("Prepared checks differ from the pinned family or context")
            allocated.extend(packet.obligations)
        if (
            keys != set(self.assessments)
            or len(keys) > self.limit
            or self.pending_function_ids
            and self.completeness.complete
            or tuple(allocated) != self.allocations
        ):
            raise ValueError("Inconsistent preparation inventory")
        digest = canonical_hash(self.model_dump(mode="json", exclude={"preparation_hash"}))
        if self.preparation_hash is not None and self.preparation_hash != digest:
            raise ValueError("PREPARATION_HASH_MISMATCH")
        object.__setattr__(self, "preparation_hash", digest)
        return self


class CoverageLink(DomainModel):
    requirement_id: Identifier
    config_revision_id: ConfigRevisionId
    covered_behavior: str
    verification_method: Nonblank
    result: BehaviorCheck


class DependencyEdge(DomainModel):
    origin: Literal["RULE", "COMPOSITION"] = "RULE"
    source_function_id: FunctionId
    target_function_id: FunctionId
    rule_revision_id: Identifier
    evidence_ids: tuple[Identifier, ...]


class SearchBudget(DomainModel):
    max_nodes: Annotated[int, Field(ge=0)] = 10000
    timeout_seconds: Annotated[float, Field(ge=0)] = 30.0


class RejectedBranch(DomainModel):
    choices: tuple[SelectionInput, ...]
    reasons: tuple[Identifier, ...]
    affected_functions: tuple[FunctionId, ...]


class PendingDemandProof(DomainModel):
    """Both states of one pending demand agree on the retained choices."""

    rule_revision_id: Identifier
    issue_id: Identifier
    function_id: FunctionId
    already_required: bool
    deferred: FunctionId | None = Field(default=None, exclude_if=lambda v: v is None)
    verified: FrozenMap[FunctionId, ConfigRevisionId]
    refuted: tuple[ConfigRevisionId, ...]

    @property
    def common_choices(self):
        if self.already_required:
            return dict(self.verified)
        return {k: v for k, v in self.verified.items() if k != self.function_id}


class SelectionPlan(VersionedModel):
    pending_demand: PendingDemandProof | None = Field(default=None, exclude_if=lambda v: v is None)
    candidate_pool: tuple[ConfigRevisionId, ...] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    order_content_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)
    knowledge_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)
    preparation_hash: Digest | None = Field(default=None, exclude_if=lambda v: v is None)
    preparation_limit: Annotated[int, Field(ge=0)] = 500
    discovery_policy: DiscoveryPolicy = "function"
    row_limit: Annotated[int, Field(gt=0)] = 20
    budget: SearchBudget = Field(default_factory=SearchBudget)
    preference_optimal: bool = False
    best_plan_count: Annotated[int, Field(ge=0)] = 0
    rejected_branches: tuple[RejectedBranch, ...] = ()
    selections: FrozenMap[FunctionId, ConfigRevisionId]
    assessments: tuple[FunctionAssessment, ...]
    coverage_claims: tuple[CoverageLink, ...]
    active_derived_requirements: tuple[Requirement, ...]
    dependency_edges: tuple[DependencyEdge, ...]
    issues: tuple[Issue, ...]
    search: SearchMetadata

    _rows = field_validator("selections", mode="before")(DecisionPayload.external_rows.__func__)


class Approval(VersionedModel):
    decision_revision_id: DecisionRevisionId
    payload_hash: Digest
    validation_hash: Digest
    reviewer: Identifier
    timestamp: Nonblank


class ExportManifest(VersionedModel):
    decision_revision_id: DecisionRevisionId
    payload_hash: Digest
    validation_hash: Digest
    destination: Nonblank
    file_hash: Digest
    label: Literal["DRAFT", "APPROVED"]


class ModelRequest(VersionedModel):
    """Data-only adapter contract; authentication is supplied outside this payload."""

    request_id: Identifier
    allowed_schema: FrozenMap[str, FactValue]
    payload: FactValue
    execution_settings: FrozenMap[str, FactValue]


class ModelResponse(VersionedModel):
    """Raw untrusted data, distinct from semantic proposals and domain checks."""

    request_id: Identifier
    response_id: Identifier
    model_revision: Nonblank
    content: FactValue
