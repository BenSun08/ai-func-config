"""Typed, serializable experience rules and their evaluation context."""

from datetime import date
from graphlib import CycleError, TopologicalSorter
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from busconfig.domain.contracts import (
    Action,
    CandidateAction,
    CandidateAssessment,
    Demand,
    Dependency,
    DomainModel,
    Exclusion,
    Identifier,
    Nonblank,
    Note,
    ResolvedFact,
    SourceDocument,
    VersionedModel,
    XlsxLocator,
    sorted_ids,
    unique_sorted,
)
from busconfig.domain.immutable import FrozenMap
from busconfig.domain.invariants import source_block_id
from busconfig.knowledge.schedule_rules import (
    Derivation,
    ScheduleTrigger,
    validate_program,
)

REVIEWED_PROFILE = "experience-v2"

type Scalar = bool | int | float | str
type PathType = Literal["BOOLEAN", "INTEGER", "NUMBER", "STRING"]
type Priority = Literal["HARD", "PREFERENCE", "HINT", "INFORMATIONAL", "DERIVATION"]


class Group(DomainModel):
    op: Literal["all", "any"]
    args: Annotated[tuple["Predicate", ...], Field(min_length=1)]


class Negation(DomainModel):
    op: Literal["not"]
    arg: "Predicate"


class Comparison(DomainModel):
    op: Literal["eq", "lt", "le", "gt", "ge"]
    path: Identifier
    value: Scalar


class Membership(DomainModel):
    op: Literal["in"]
    path: Identifier
    values: Annotated[tuple[Scalar, ...], Field(min_length=1)]


type Predicate = Annotated[Group | Negation | Comparison | Membership, Field(discriminator="op")]


def matches_type(value, kind):
    return type(value) in {
        "BOOLEAN": (bool,),
        "INTEGER": (int,),
        "NUMBER": (int, float),
        "STRING": (str,),
    }[kind] and not (isinstance(value, str) and not value.strip())


def validate_predicate(node, paths):
    if isinstance(node, Group):
        for child in node.args:
            validate_predicate(child, paths)
    elif isinstance(node, Negation):
        validate_predicate(node.arg, paths)
    else:
        kind = paths.get(node.path)
        values = node.values if isinstance(node, Membership) else (node.value,)
        if not kind or not all(matches_type(v, kind) for v in values):
            raise ValueError(f"Unregistered path or incorrect operand type for {node.path}")
        if node.op not in ("eq", "in") and kind not in ("NUMBER", "INTEGER"):
            raise ValueError("Ordered comparisons require a registered numeric path")


class CompiledRule(VersionedModel):
    rule_id: Identifier
    revision: Identifier
    rule_revision_id: Identifier
    scope: Identifier
    effective_from: date
    effective_through: date | None
    condition: Predicate | None
    counterexample: Comparison | None = Field(default=None, exclude_if=lambda v: v is None)
    action: Action | Derivation
    schedule: ScheduleTrigger | None = Field(default=None, exclude_if=lambda v: v is None)
    priority_category: Priority
    exceptions: tuple[Identifier, ...]
    source_ref: Nonblank
    basis: Nonblank
    owner: Nonblank
    review_state: Literal["CONFIRMED"]
    reviewer: Nonblank
    locator: XlsxLocator
    source_block_id: Identifier

    _unique = field_validator("exceptions")(sorted_ids)

    def in_scope(self, scope: str | None, as_of: date | None) -> bool:
        return (
            self.scope == scope
            and as_of is not None
            and self.effective_from <= as_of <= (self.effective_through or date.max)
        )

    @model_validator(mode="after")
    def reviewed_contract(self) -> Self:
        category = {
            "PREFER_CONFIG": "PREFERENCE",
            "DERIVE_FACT": "DERIVATION",
            "EVIDENCE_HINT": "HINT",
            "INFORMATIONAL": "INFORMATIONAL",
        }.get(self.action.type, "HARD")
        if isinstance(self.action, Derivation) and not self.schedule:
            raise ValueError("Derivations require a reviewed schedule condition")
        if self.schedule and (
            self.condition != Comparison(op="eq", path=f"check/{self.rule_revision_id}", value=True)
            or category not in {"HARD", "DERIVATION", "HINT"}
            or (
                not isinstance(self.action, Note)
                and self.schedule.target not in effect_functions(self.action)
            )
        ):
            raise ValueError("Mismatched schedule proof and effect")
        if self.counterexample and (
            not isinstance(self.condition, Comparison)
            or self.condition.path != self.counterexample.path
            or self.condition.op != "eq"
            or self.counterexample.op != "eq"
            or self.condition.value == self.counterexample.value
        ):
            raise ValueError("Counterexample must change the value of the tested field")
        if self.priority_category != category:
            raise ValueError("Priority category must agree with the rule action")
        if (self.condition is None) != (category == "INFORMATIONAL"):
            raise ValueError("Executable rules need a condition; informational text is inert")
        if self.effective_through and self.effective_through < self.effective_from:
            raise ValueError("Effective range ends before it starts")
        return self


def _check_dependency_cycles(rules):
    """Every new dependency edge starts on one of these inclusive boundaries."""
    dependencies = [r for r in rules if isinstance(r.action, Dependency)]
    for day in {r.effective_from for r in dependencies}:
        edges = {}
        for r in dependencies:
            if r.effective_from <= day <= (r.effective_through or date.max):
                edges.setdefault(r.action.function_id, set()).add(r.action.parent.function_id)
        try:
            TopologicalSorter(edges).prepare()
        except CycleError as exc:
            raise ValueError("Circular experience dependency") from exc


def effect_functions(action):
    if isinstance(action, Exclusion):
        return {action.left.function_id, action.right.function_id}
    if isinstance(action, Note):
        return set()
    return {action.function_id}


def _opposing_actions(first, second, owners):
    """Only competing hard obligations can have a reviewed exception relationship."""

    def required_options(action):
        if isinstance(action, Dependency) and action.allowed_configs:
            return set(action.allowed_configs)
        return {c for c, f in owners.items() if f == action.function_id}

    demands = (Demand, Dependency)
    if isinstance(first, demands) and isinstance(second, demands):
        return first.function_id == second.function_id and required_options(first).isdisjoint(
            required_options(second)
        )
    if isinstance(second, demands):
        first, second = second, first
    if not isinstance(first, demands):
        return False
    required = required_options(first)
    if isinstance(second, Exclusion):
        if not isinstance(first, Dependency):
            return False
        return any(
            first.parent == parent
            and first.function_id == target.function_id
            and required == {target.config_revision_id}
            for parent, target in ((second.left, second.right), (second.right, second.left))
        )
    return (
        isinstance(second, CandidateAction)
        and first.function_id == second.function_id
        and required == {second.config_revision_id}
    )


class RuleViolation(ValueError):
    """A reviewed set failed on known native rows. Never infer codes from user text."""

    def __init__(self, reason: str, *rules: CompiledRule, code: str = "RULE_INVALID"):
        self.code = code
        self.locators = tuple(r.locator for r in rules)
        super().__init__(f"{code}: {reason}")


class RuleSet(VersionedModel):
    source: SourceDocument
    fact_paths: FrozenMap[Identifier, PathType]
    config_owners: FrozenMap[Identifier, Identifier]
    function_ids: tuple[Identifier, ...] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    rules: Annotated[tuple[CompiledRule, ...], Field(min_length=1)]

    @field_validator("rules")
    @classmethod
    def distinct_revisions(cls, value):
        seen = {}
        for row in value:
            if first := seen.get(row.rule_revision_id):
                raise RuleViolation("DUPLICATE_ID: repeated rule revision", first, row)
            seen[row.rule_revision_id] = row
        return tuple(sorted(value, key=lambda row: row.rule_revision_id))

    @model_validator(mode="after")
    def reviewed_set(self) -> Self:
        by_revision = {r.rule_revision_id: r for r in self.rules}
        identities = {}
        windows = {}
        functions = set(self.config_owners.values())
        if self.function_ids is not None:
            if self.function_ids != sorted_ids(self.function_ids) or not functions <= set(
                self.function_ids
            ):
                raise ValueError("Rule owners must belong to the declared catalog")
            functions = set(self.function_ids)
        for r in self.rules:
            identity = (r.rule_id, r.revision)
            if identity in identities:
                raise RuleViolation("Duplicate rule identity and version", identities[identity], r)
            identities[identity] = r
            windows.setdefault((r.rule_id, r.scope), []).append(r)
            if r.source_block_id != source_block_id(self.source, r.locator):
                raise RuleViolation("Rule source does not match its pinned row", r)
            if r.condition is not None:
                try:
                    validate_predicate(r.condition, self.fact_paths)
                    if r.counterexample:
                        if self.source.layout_profile != REVIEWED_PROFILE:
                            raise ValueError("Counterexample needs a reviewed profile")
                        validate_predicate(r.counterexample, self.fact_paths)
                except ValueError as exc:
                    raise RuleViolation(str(exc), r) from exc
            act = r.action
            refs = []
            if isinstance(act, CandidateAction):
                refs.append(act)
            elif isinstance(act, Dependency):
                if act.parent.function_id == act.function_id:
                    raise RuleViolation(
                        "dependency needs another function", r, code="RULE_CARDINALITY_CONFLICT"
                    )
                refs.append(act.parent)
                if any(self.config_owners.get(c) != act.function_id for c in act.allowed_configs):
                    raise RuleViolation("Unknown dependency alternative or wrong owner", r)
            elif isinstance(act, Exclusion):
                if act.left.function_id == act.right.function_id:
                    raise RuleViolation(
                        "exclusion needs two functions", r, code="RULE_CARDINALITY_CONFLICT"
                    )
                refs.extend((act.left, act.right))
            if not effect_functions(act) <= functions or any(
                self.config_owners.get(ref.config_revision_id) != ref.function_id for ref in refs
            ):
                raise RuleViolation("Unknown rule target or wrong configuration owner", r)
            for target in r.exceptions:
                other = by_revision.get(target)
                if (
                    other is None
                    or other.schedule
                    or other.exceptions
                    or other.scope != r.scope
                    or (r.effective_through or date.max) < other.effective_from
                    or (other.effective_through or date.max) < r.effective_from
                    or r.priority_category != "HARD"
                    or other.priority_category != "HARD"
                    or not _opposing_actions(act, other.action, self.config_owners)
                ):
                    involved = (r, other) if other and other is not r else (r,)
                    raise RuleViolation(
                        "Exception needs a named, overlapping hard rule; chains are unsupported",
                        *involved,
                    )
        if any(r.schedule for r in self.rules):
            if self.source.layout_profile != REVIEWED_PROFILE or self.source.role != "experience":
                raise ValueError("Scoped rules require their native publication profile")
            validate_program(self.rules, functions)
        if self.source.layout_profile == REVIEWED_PROFILE:
            _check_dependency_cycles(self.rules)
        for ranges in windows.values():
            ordered = sorted(ranges, key=lambda row: row.effective_from)
            for prior, following in zip(ordered, ordered[1:]):
                if following.effective_from <= (prior.effective_through or date.max):
                    raise RuleViolation(
                        "Revisions of one rule overlap within the same scope", prior, following
                    )
        return self


class FactSet(VersionedModel):
    order_snapshot_id: Identifier
    scope: Identifier
    as_of: date
    facts: tuple[ResolvedFact, ...]
    assessments: tuple[CandidateAssessment, ...] = ()
    parents: FrozenMap[Identifier, tuple[Identifier, ...]] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda v: not v
    )

    @model_validator(mode="after")
    def scoped_context(self) -> Self:
        unique_sorted(self.facts, "property")
        unique_sorted(self.facts, "fact_id")
        unique_sorted(self.assessments, "config_revision_id")
        if any(
            f.order_snapshot_id != self.order_snapshot_id or f.subject_id != self.scope
            for f in self.facts
        ):
            raise ValueError("Resolved facts must belong to this order snapshot and subject scope")
        return self
