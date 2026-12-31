"""Project scoped order evidence before any candidate comparison."""

import re
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property

from busconfig.domain.contracts import (
    AssessmentPreparation,
    CandidateAssessment,
    CandidateSet,
    Clarification,
    EntityLink,
    EvidenceExcerpt,
    EvidencePacket,
    Function,
    FunctionInstance,
    Issue,
    KnowledgeSnapshot,
    LinkedOrder,
    OrderEvidenceContext,
    Requirement,
    ResolvedFact,
    SourceAssertion,
    SourceBlock,
    SourceDocument,
    ValueState,
    XlsxLocator,
    family_digest,
)
from busconfig.domain.order_sources import (
    CUSTOM_LINK_POLICY,
    LABEL_FIELDS,
    V8_OR_LATER,
    V9_OR_LATER,
    order_id,
    projected_assertion_ids,
)
from busconfig.domain.schedule_facts import ScheduleFacts
from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot, SnapshotCompilation
from busconfig.knowledge.tabular import TabularSnapshot
from busconfig.orders import mica_v2
from busconfig.orders.replay import replay_issue
from busconfig.retrieval.material import LibrarySources
from busconfig.validation.schedule_rules import ScheduleProjection


class OrderIndex:
    """Index the native blocks and T06 decisions without resolving any new links."""

    def __init__(self, order: LinkedOrder):
        if order.context is None or order.registry is None:
            raise ValueError("Rebuild the linked order with its context and registry")
        self.order = order
        self._projections = {}
        self.replay_issue = replay_issue(order)
        self.order_hash = canonical_hash(order)
        self.blocks = {b.block_id: b for b in order.source_blocks}
        self.documents = {d.document_id: d for d in order.source_documents}
        self.assertions = {a.assertion_id: a for a in order.assertions}
        self.clauses = {c.clause_id: c for c in order.clauses}
        self.functions = {i.instance_id: i.function_id for i in order.instances}
        self.canonical = {}
        # T06 accepts complete groups and uses the smallest native subject ID.
        for link in order.links:
            if link.disposition == "ACCEPTED":
                pair = (link.source_entity_id, link.target_entity_id)
                for subject in pair:
                    self.canonical[subject] = min(*pair, self.canonical.get(subject, subject))
        self.rows = defaultdict(list)
        self.owners = defaultdict(set)
        self.row_ids = {}
        native_rows = {
            self.native_row(clause): clause.subject_id
            for clause in order.clauses
            if clause.subject_id is not None
        }
        for clause in order.clauses:
            native = self.native_row(clause)
            key = clause.subject_id or native_rows.get(native) or order_id("QUERY", *native)
            self.row_ids[clause.clause_id] = key
            self.rows[key].append(clause)
            if clause.statement_scope == "CURRENT_ORDER":
                owner = clause.function_id or self.functions.get(self.subject(key))
                if owner:
                    self.owners[key].add(owner)
        # A FUNCTION clause owns its demand. The linker can leave a
        # neighbouring observation on the same row without a catalog owner.
        self.unassigned_rows = set()
        if order.context.link_policy == CUSTOM_LINK_POLICY:
            catalog = set(order.context.catalog_function_ids)
            for residual in order.residual_demands:
                row = self.row_ids[residual.clause_id]
                if (
                    residual.code in {"UNMAPPED_REQUIREMENT", "CATALOG_UNKNOWN_REQUIREMENT"}
                    and self.functions.get(self.subject(row)) not in catalog
                ):
                    self.unassigned_rows.add(row)
        self.identity_sources = defaultdict(set)
        fitment_rows = self._fitment_rows() if order.registry.completeness_policies else set()
        self.lineages = {}
        for subject, clauses in self.rows.items():
            canonical = self.subject(subject)
            fields = {
                self.assertions[ref].property: self.assertions[ref].value
                for c in clauses
                if c.statement_scope == "CURRENT_ORDER"
                for ref in c.assertion_ids
                if c.template_id == "native-field-v1"
            }
            if order.registry:
                profile = self.documents[
                    self.blocks[clauses[0].source_span.block_id].document_id
                ].layout_profile
                labels = {fields.get(key) for key in LABEL_FIELDS}
                for alias in order.registry.aliases:
                    if (
                        alias.layout_profile == profile
                        and alias.label in labels
                        and alias.location == fields.get("Location")
                        and alias.function_id == self.functions.get(canonical)
                    ):
                        self.identity_sources[canonical].add(alias.source_ref)
                for policy in order.registry.completeness_policies:
                    if (
                        subject in fitment_rows
                        and policy.layout_profile == profile
                        and policy.subject in labels
                        and policy.function_id == self.functions.get(canonical)
                    ):
                        self.identity_sources[canonical].add(policy.source_ref)
            # Copy grouping is deliberately conservative for scoring. Unlinked
            # identical observations share a scoring bucket without joining devices.
            if subject in self.canonical:
                self.lineages[subject] = canonical
            else:
                self.lineages[subject] = canonical_hash(
                    sorted(
                        (
                            c.statement_scope or "",
                            str(self.blocks[c.source_span.block_id].formatting.get("header", "")),
                            c.raw_text.strip(),
                        )
                        for c in clauses
                        if c.statement_scope == "CURRENT_ORDER"
                    )
                )
        self.facts = {(f.subject_id, f.property): f for f in order.facts}
        self.unverified_evidence = {
            ref for demand in order.demand_evidence for ref in demand.unverified_ids
        }
        self.conflict_evidence = set()
        disputed_labels = set()
        applicability = {a.function_id for a in order.root_demands if a.resolution == "CONFLICT"}
        for issue in order.issues:
            if issue.code != "SOURCE_CONFLICT":
                continue
            refs = set(issue.evidence_ids)
            if issue.resolution_target in applicability:
                # A function conflict can cite declarations from several rows.
                # Only a cited native label ties its row to an owner dispute.
                disputed_labels.update(
                    ref
                    for ref in refs
                    if ref in self.blocks
                    and self.blocks[ref].formatting.get("header") in LABEL_FIELDS
                )
            # A cell can contain several distinct clauses. A cited assertion
            # or span locates the conflict more narrowly than the entire cell.
            for ref in issue.evidence_ids:
                if ref in self.clauses:
                    refs.discard(self.clauses[ref].source_span.block_id)
                    refs.difference_update(self.clauses[ref].assertion_ids)
                    # A behavior also implies demand. Its presence can conflict with
                    # absence without its output assignment itself being disputed.
                    if (
                        issue.resolution_target in applicability
                        and self.clauses[ref].kind == "BEHAVIOR"
                    ):
                        refs.discard(ref)
                if ref in self.assertions:
                    refs.difference_update(self.assertions[ref].source_block_ids)
            self.conflict_evidence.update(refs)
        # Linker disputes about a row with no accepted owner must not
        # become exact hits just because its text names one function.
        self.disputed_rows = {
            i.resolution_target
            for i in order.issues
            if order.context.link_policy in V9_OR_LATER
            and i.resolution_target in self.rows
            and not self.functions.get(self.subject(i.resolution_target))
            and (
                i.code == "SOURCE_CONFLICT"
                or i.code == "IDENTITY_INCOMPLETE"
                and (
                    order.context.link_policy == CUSTOM_LINK_POLICY
                    or any(
                        c.source_span.block_id in disputed_labels
                        for c in self.rows[i.resolution_target]
                    )
                )
            )
        }
        self.uncertain = self.disputed_rows | {
            issue.resolution_target for issue in order.issues if issue.code == "AMBIGUOUS_JOIN"
        }
        if order.context.link_policy == CUSTOM_LINK_POLICY:
            # A known component can have a disputed demand without losing
            # comparable observations in its other rows. Suppress exact-owner
            # bonuses for this group independently of physical join ambiguity.
            contested = {
                i.resolution_target
                for i in order.issues
                if i.code == "SOURCE_CONFLICT"
                and i.resolution_target in self.rows
                and any(
                    ref in self.clauses and self.clauses[ref].function_id for ref in i.evidence_ids
                )
            }
            contested.update(self.subject(row) for row in self.disputed_rows)
            self.disputed_rows.update(row for row in self.rows if self.subject(row) in contested)
        for issue in order.issues:
            if issue.code == "LINK_SCOPE_LIMIT":
                self.uncertain.update(
                    self.subject(c.subject_id)
                    for c in order.clauses
                    if c.source_span.block_id in issue.evidence_ids
                )

    def _fitment_rows(self):
        # The presence of the current native field permits identification.
        # A signed exclusion still needs a Boolean value and an exact signer.
        projected = projected_assertion_ids(self.order)
        return {
            a.subject_id
            for a in self.order.assertions
            if a.property == "Fitted"
            and a.assertion_id not in projected
            and a.statement_scope == "CURRENT_ORDER"
            and a.review_state != "REJECTED"
            and all(self.blocks[ref].effective_status == "CURRENT" for ref in a.source_block_ids)
        }

    @cached_property
    def current_clause_ids(self):
        """Locate each cited span even when another participant supplied the assertion."""
        clauses = defaultdict(set)
        for item in self.order.clauses:
            if item.statement_scope == "CURRENT_ORDER":
                for ref in item.assertion_ids:
                    clauses[ref].add(item.clause_id)
        return clauses

    @cached_property
    def schedule_facts(self):
        return ScheduleFacts(self.order)

    @cached_property
    def effective_schedule_rows(self):
        """Use the same validated answers for rule evaluation and evidence display."""
        return self.schedule_facts.effective_rows(self.order.facts, self.functions)

    @cached_property
    def withheld_wording(self):
        if self.replay_issue or not self.order.context.schedule:
            return frozenset()
        return frozenset(
            row.cells[key].assertion_id
            for row in self.effective_schedule_rows.values()
            for key in row.withheld
        )

    def schedule_projection(self, knowledge):
        if not isinstance(knowledge, TabularSnapshot) or not knowledge.rules:
            return None
        key = knowledge.snapshot_id
        if key not in self._projections:
            self._projections[key] = (
                ScheduleProjection(self, knowledge.rules)
                if any(r.schedule for r in knowledge.rules.rules)
                else None
            )
        return self._projections[key]

    def require_catalog(self, knowledge):
        if self.order.context.catalog_function_ids != knowledge.function_ids:
            raise ValueError("Linked order catalog differs from the pinned knowledge catalog")

    def subject(self, key):
        return self.canonical.get(key, key)

    def native_row(self, clause):
        block = self.blocks[clause.source_span.block_id]
        locator = block.locator
        if isinstance(locator, XlsxLocator):
            return block.document_id, locator.sheet, re.sub(r"^[A-Z]+", "", locator.cells[0])
        return (block.block_id,)

    def lineage(self, clause):
        key = self.row_ids[clause.clause_id]
        return canonical_hash((self.lineages[key], clause.statement_scope, clause.raw_text))

    def excerpt(self, clause, *, competing=False):
        assertions = [self.assertions[ref] for ref in clause.assertion_ids]
        block = self.blocks[clause.source_span.block_id]
        if clause.statement_scope in {
            "HISTORICAL_REFERENCE",
            "PLANNED_USE",
        } or block.effective_status in {"DELETED", "SUPERSEDED"}:
            role = "REFERENCE"
        elif not self.withheld_wording.isdisjoint(clause.assertion_ids):
            # A conflict can cite the whole row, including an older quotation.
            role = "UNRESOLVED"
        elif any(
            ref in self.conflict_evidence
            for ref in (clause.clause_id, block.block_id, *clause.assertion_ids)
        ):
            role = "CONTRARY"
        elif competing or clause.disposition == "UNRESOLVED" or clause.statement_scope is None:
            role = "UNRESOLVED"
        elif assertions and all(a.value_state == ValueState.MISSING for a in assertions):
            role = "MISSING"
        elif clause.disposition == "PARSED":
            role = "SUPPORT"
        else:
            role = "REFERENCE"
        return EvidenceExcerpt(clause=clause, lineage_id=self.lineage(clause), role=role)

    def evidence_for(self, function_id):
        order = self.order
        demand_refs = {
            ref
            for d in order.demand_evidence
            if d.function_id == function_id
            for ref in d.evidence_ids
        }
        selected = {key for key, owners in self.owners.items() if function_id in owners}
        selected.update(i.instance_id for i in order.instances if i.function_id == function_id)
        selected.update(
            self.row_ids[c.clause_id]
            for c in order.clauses
            if c.clause_id in demand_refs or c.source_span.block_id in demand_refs
        )
        subjects = {self.subject(key) for key in selected}
        selected.update(key for key in self.rows if self.subject(key) in subjects)
        links = tuple(r for r in order.links if {r.source_entity_id, r.target_entity_id} & selected)
        competing = {
            endpoint
            for link in links
            if link.disposition == "UNCERTAIN"
            for endpoint in (link.source_entity_id, link.target_entity_id)
        } - selected

        def needs_owner(key, clause):
            subject = self.subject(key)
            if key in competing or subject in self.uncertain:
                return True
            if order.context.link_policy != CUSTOM_LINK_POLICY or clause.kind != "FACT":
                return False
            actual = self.functions.get(subject)
            return key in self.unassigned_rows or (actual is not None and actual != function_id)

        excerpts = sorted(
            (
                self.excerpt(c, competing=needs_owner(key, c))
                for key in selected | competing
                for c in self.rows.get(key, ())
                if c.function_id in (None, function_id)
                and (
                    not c.requirement_id
                    or (
                        key not in competing
                        and (c.function_id or self.functions.get(self.subject(key))) == function_id
                    )
                )
            ),
            key=lambda e: e.clause.clause_id,
        )
        return subjects, links, tuple(excerpts)


def _required_fields(function_id, knowledge):
    if not isinstance(knowledge, CompiledKnowledgeSnapshot) or not knowledge.contents.attributes:
        return ()
    contents = knowledge.contents.attributes
    family_keys = {
        key
        for c in knowledge.config_revisions
        if c.function_id == function_id
        for key in c.attributes
    }
    return tuple(
        d
        for d in contents.definitions
        if d.decision_role == "REQUIRED_CONDITION"
        and any(key.endswith("/" + d.attribute_code) for key in family_keys)
    )


def _conditions(family, knowledge, *, mica_endpoints):
    definitions = {}
    if isinstance(knowledge, CompiledKnowledgeSnapshot) and knowledge.contents.attributes:
        definitions = {d.attribute_code: d for d in knowledge.contents.attributes.definitions}
    specs = {}
    for revision in family:
        declared = list(revision.conditions)
        for key in revision.attributes:
            scope, _, code = key.partition("/")
            if d := definitions.get(code):
                bindings = (
                    mica_v2.BINDING_FIELDS
                    if mica_endpoints
                    and key == "configuration/bindings"
                    and d.value_type == "BINDING_LIST"
                    else ()
                )
                declared.append(d.comparison_spec(scope, binding_fields=bindings))
        for spec in declared:
            if canonical_hash(specs.setdefault(spec.key, spec)) != canonical_hash(spec):
                raise ValueError("Conflicting attribute definitions in one family")
    return tuple(specs[key] for key in sorted(specs))


def build_order_evidence(
    order: LinkedOrder, function: Function, knowledge: KnowledgeSnapshot
) -> OrderEvidenceContext:
    return _build_order_evidence(OrderIndex(order), function, _released_knowledge(knowledge))


def _released_knowledge(knowledge: KnowledgeSnapshot) -> KnowledgeSnapshot:
    if isinstance(knowledge, CompiledKnowledgeSnapshot):
        return SnapshotCompilation(
            draft_snapshot=knowledge, issues=knowledge.contents.issues
        ).validated_snapshot()
    return knowledge


@dataclass(frozen=True)
class FunctionSources:
    subjects: frozenset[str]
    links: tuple[EntityLink, ...]
    excerpts: tuple[EvidenceExcerpt, ...]
    facts: tuple[ResolvedFact, ...]
    requirements: tuple[Requirement, ...]
    assertions: tuple[SourceAssertion, ...]
    issues: tuple[Issue, ...]
    clarifications: tuple[Clarification, ...]
    source_blocks: tuple[SourceBlock, ...]
    source_documents: tuple[SourceDocument, ...]
    instances: tuple[FunctionInstance, ...]


def function_sources(index: OrderIndex, function_id: str) -> FunctionSources:
    """Project recorded order evidence without building a candidate or comparison."""
    order = index.order
    subjects, links, excerpts = index.evidence_for(function_id)
    facts = tuple(f for f in order.facts if f.subject_id in subjects)
    requirement_ids = {e.clause.requirement_id for e in excerpts}
    requirements = tuple(r for r in order.requirements if r.requirement_id in requirement_ids)

    refs = {ref for f in facts for ref in f.assertion_ids}
    refs.update(ref for r in requirements for ref in r.source_assertion_ids)
    refs.update(ref for e in excerpts for ref in e.clause.assertion_ids)
    assertions = tuple(index.assertions[ref] for ref in sorted(refs))
    block_ids = {e.clause.source_span.block_id for e in excerpts}
    block_ids.update(ref for a in assertions for ref in a.source_block_ids)
    block_ids.update(ref for link in links for ref in link.evidence_ids if ref in index.blocks)
    if order.context.link_policy in V8_OR_LATER:
        # A conflicting declaration belongs to its stated function. Show
        # the other owner its original cell without adding a requirement.
        block_ids.update(
            ref
            for issue in order.issues
            if issue.code == "SOURCE_CONFLICT" and issue.resolution_target == function_id
            for ref in issue.evidence_ids
            if ref in index.blocks
        )
    evidence_ids = refs | block_ids | requirement_ids | subjects | {function_id}
    evidence_ids.update(e.clause.clause_id for e in excerpts)
    evidence_ids.update(f.fact_id for f in facts)
    document_ids = {index.blocks[ref].document_id for ref in block_ids}
    issues = tuple(
        i
        for i in order.issues
        if set(i.evidence_ids) & evidence_ids
        or i.resolution_target in evidence_ids
        or i.scope in document_ids
        and i.code == "PARSE_INCOMPLETE"
    )
    if index.replay_issue:
        issues += (index.replay_issue,)
    issue_ids = {i.issue_id for i in issues}
    clarifications = tuple(q for q in order.clarifications if q.issue_id in issue_ids)
    blocks = tuple(index.blocks[ref] for ref in sorted(block_ids))
    documents = tuple(index.documents[ref] for ref in sorted({b.document_id for b in blocks}))
    return FunctionSources(
        frozenset(subjects),
        links,
        excerpts,
        facts,
        requirements,
        assertions,
        issues,
        clarifications,
        blocks,
        documents,
        tuple(i for i in order.instances if i.instance_id in subjects),
    )


def _build_order_evidence(
    index: OrderIndex, function: Function, knowledge: KnowledgeSnapshot
) -> OrderEvidenceContext:
    index.require_catalog(knowledge)
    order = index.order
    function_id = function.function_id
    sources = function_sources(index, function_id)
    instances = sources.instances
    issue_ids = {i.issue_id for i in sources.issues}
    questions = {q.question for q in sources.clarifications}
    for assessment in order.root_demands:
        if assessment.function_id == function_id:
            questions.update(assessment.unresolved_questions)
    for definition in _required_fields(function_id, knowledge):
        for subject in comparison_scopes(instances, function_id):
            fact = index.facts.get((subject, definition.attribute_code))
            if (
                subject in index.uncertain
                or not fact
                or fact.value_state not in {ValueState.KNOWN, ValueState.NOT_APPLICABLE}
            ):
                questions.add(
                    f"Confirm {definition.attribute_code} for {function_id} "
                    f"{subject or '(unmapped device)'} (see {definition.order_evidence_hints})."
                )
    family_hash = None
    family = ()
    if function_id in knowledge.function_ids:
        library = LibrarySources(knowledge)
        family = tuple(c for c in knowledge.config_revisions if c.function_id == function_id)
        family_hash = family_digest(family, (s for c in family if (s := library.source(c))))
    # Only the current native group declares the Mica endpoint schema. Never
    # infer required fields from the keys present on a candidate or order.
    mica_endpoints = order.context.language_profile == "mica-v1" and any(
        item.clause.template_id == "mica.endpoints.2"
        and item.clause.statement_scope == "CURRENT_ORDER"
        for item in sources.excerpts
    )
    conditions = _conditions(family, knowledge, mica_endpoints=mica_endpoints)
    review = order.context.review
    projection = index.schedule_projection(knowledge)
    hints = projection.hints.get(function_id, {}) if projection else {}
    context = OrderEvidenceContext(
        review_hints=hints,
        reviewed_facts=tuple(r for r in review.facts if r.function_id == function_id)
        if review
        else (),
        manual=tuple(r for r in review.manual if r.function_id == function_id) if review else (),
        family_hash=family_hash,
        revision_hashes={
            c.config_revision_id: canonical_hash((knowledge.snapshot_id, c, conditions))
            for c in family
        },
        conditions=conditions,
        behavior_domain=order.context.behavior_domain,
        signal_ids=order.context.signal_ids,
        order_snapshot_id=order.order_snapshot_id,
        order_content_hash=index.order_hash,
        knowledge_snapshot_id=knowledge.snapshot_id,
        function_id=function_id,
        facts=sources.facts,
        requirements=sources.requirements,
        instances=instances,
        identity_sources=tuple(
            sorted({ref for key in sources.subjects for ref in index.identity_sources[key]})
        ),
        links=sources.links,
        unresolved_items=tuple(i for i in order.unresolved_items if i in issue_ids),
        issues=sources.issues,
        clarifications=sources.clarifications,
        source_documents=sources.source_documents,
        source_blocks=sources.source_blocks,
        assertions=sources.assertions,
        excerpts=sources.excerpts,
        unanswered_questions=tuple(sorted(questions)),
    )
    return context.model_copy(update={"projection_hash": context.projection_digest()})


def comparison_scopes(instances, function_id):
    """A field on one device cannot supply a value for a distinct device."""
    return tuple(i.instance_id for i in instances if i.function_id == function_id) or (None,)


def build_comparison_packet(
    context: OrderEvidenceContext,
    candidates: CandidateSet,
    checks: list[CandidateAssessment],
    *,
    obligations=(),
) -> EvidencePacket:
    """Carry through independent checks and the full retrieved comparison context."""
    return EvidencePacket(
        context=context,
        candidates=candidates,
        assessments=tuple(sorted(checks, key=lambda a: a.config_revision_id)),
        rules=candidates.rules,
        obligations=obligations,
        composition_templates=candidates.composition_templates,
    )


def prepare_assessments(
    order: LinkedOrder,
    knowledge: KnowledgeSnapshot,
    limit: int = 500,
    *,
    discovery=None,
    freeze_row_pool: bool = False,
) -> AssessmentPreparation:
    """Expand and assess possible contexts without activating any parent choice."""
    from busconfig.retrieval.preparation import prepare

    return prepare(order, knowledge, limit, discovery, freeze_row_pool)
