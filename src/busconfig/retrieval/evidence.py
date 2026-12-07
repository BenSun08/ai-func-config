"""Project scoped order evidence before any candidate comparison."""

import re
from collections import defaultdict

from busconfig.domain.contracts import (
    CandidateAssessment,
    CandidateSet,
    EvidenceExcerpt,
    EvidencePacket,
    Function,
    KnowledgeSnapshot,
    LinkedOrder,
    OrderEvidenceContext,
    ValueState,
    XlsxLocator,
)
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot, SnapshotCompilation


class OrderIndex:
    """Index the native blocks and T06 decisions without resolving any new links."""

    def __init__(self, order: LinkedOrder):
        self.order = order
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
        self.lineages = {}
        for subject, clauses in self.rows.items():
            canonical = self.subject(subject)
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
                    )
                )
        self.facts = {(f.subject_id, f.property): f for f in order.facts}
        self.conflict_evidence = set()
        for issue in order.issues:
            if issue.code != "SOURCE_CONFLICT":
                continue
            refs = set(issue.evidence_ids)
            # A cell can contain several distinct clauses. A cited assertion
            # or span locates the conflict more narrowly than the entire cell.
            for ref in issue.evidence_ids:
                if ref in self.clauses:
                    refs.discard(self.clauses[ref].source_span.block_id)
                if ref in self.assertions:
                    refs.difference_update(self.assertions[ref].source_block_ids)
            self.conflict_evidence.update(refs)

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
        excerpts = sorted(
            (
                self.excerpt(c, competing=key in competing)
                for key in selected | competing
                for c in self.rows.get(key, ())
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


def _build_order_evidence(
    index: OrderIndex, function: Function, knowledge: KnowledgeSnapshot
) -> OrderEvidenceContext:
    order = index.order
    function_id = function.function_id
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
    evidence_ids = refs | block_ids | requirement_ids | subjects | {function_id}
    evidence_ids.update(e.clause.clause_id for e in excerpts)
    evidence_ids.update(f.fact_id for f in facts)
    issues = tuple(
        i
        for i in order.issues
        if set(i.evidence_ids) & evidence_ids or i.resolution_target in evidence_ids
    )
    issue_ids = {i.issue_id for i in issues}
    clarifications = tuple(q for q in order.clarifications if q.issue_id in issue_ids)
    blocks = tuple(index.blocks[ref] for ref in sorted(block_ids))
    documents = tuple(index.documents[ref] for ref in sorted({b.document_id for b in blocks}))
    questions = {q.question for q in clarifications}
    for assessment in order.root_demands:
        if assessment.function_id == function_id:
            questions.update(assessment.unresolved_questions)
    for definition in _required_fields(function_id, knowledge):
        matching = [f for f in facts if f.property == definition.attribute_code]
        if not matching or any(
            f.value_state not in {ValueState.KNOWN, ValueState.NOT_APPLICABLE} for f in matching
        ):
            questions.add(
                f"Confirm {definition.attribute_code} for {function_id} "
                f"(see {definition.order_evidence_hints})."
            )
    return OrderEvidenceContext(
        order_snapshot_id=order.order_snapshot_id,
        order_content_hash=index.order_hash,
        knowledge_snapshot_id=knowledge.snapshot_id,
        function_id=function_id,
        facts=facts,
        requirements=requirements,
        instances=tuple(i for i in order.instances if i.instance_id in subjects),
        links=links,
        unresolved_items=tuple(i for i in order.unresolved_items if i in issue_ids),
        issues=issues,
        clarifications=clarifications,
        source_documents=documents,
        source_blocks=blocks,
        assertions=assertions,
        excerpts=excerpts,
        unanswered_questions=tuple(sorted(questions)),
    )


def build_comparison_packet(
    context: OrderEvidenceContext, candidates: CandidateSet, checks: list[CandidateAssessment]
) -> EvidencePacket:
    """Carry through independent checks and the full retrieved comparison context."""
    return EvidencePacket(
        context=context,
        candidates=candidates,
        assessments=tuple(sorted(checks, key=lambda a: a.config_revision_id)),
        rules=candidates.rules,
        obligations=(),  # Proven allocation of order requirements belongs to T08/T09.
        composition_templates=candidates.composition_templates,
    )
