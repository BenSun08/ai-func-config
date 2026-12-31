"""A scoped demand can be undecided without changing any other version.

Prove the two cases by inspection, only for a single additive obligation
on a complete product of independent singleton domains. No assumptions
about missing cells, no extra order facts and no general conflict recovery.
"""

from busconfig.domain.contracts import (
    CURRENT_SCHEDULE_READING,
    Demand,
    PendingDemandProof,
    ValueState,
)
from busconfig.domain.schedule_facts import isolated_action_question
from busconfig.knowledge.schedule_rules import UNITS, VALUES
from busconfig.knowledge.tabular import TabularSnapshot
from busconfig.orders.templates import single_demand

# Candidate comparisons must not read the same schedule properties that
# supply the rule, its ancestors, exceptions or implicit fitment checks.
_SCHEDULE_FIELDS = {path.split(".")[1] for path in VALUES.keys() | UNITS.keys()}


def _one_local_question(problem, owner):
    """An unresolved clause has no asserted subject. Verify both cell links
    against one identified logic row before assigning the question to it.
    """
    order, index = problem.order, problem.index
    if len(order.residual_demands) != 2 or len(order.issues) != 4:
        return False
    cells, subjects = {}, set()
    for residual in order.residual_demands:
        clause = index.clauses[residual.clause_id]
        block = index.blocks[clause.source_span.block_id]
        if (
            residual.code != "UNPARSED_REQUIREMENT"
            or clause.statement_scope != "CURRENT_ORDER"
            or clause.disposition != "UNRESOLVED"
            or block.effective_status != "UNRESOLVED"
            or index.documents[block.document_id].role != "logic"
            or not any(
                i.code == "UNPARSED_REQUIREMENT"
                and i.resolution_target == clause.clause_id
                and set(i.evidence_ids) == {clause.clause_id, block.block_id}
                for i in order.issues
            )
            or not any(
                i.code == "UNKNOWN_REQUIRED_FIELD"
                and i.scope == block.document_id
                and i.evidence_ids == (block.block_id,)
                for i in order.issues
            )
        ):
            return False
        subjects.add(index.row_ids[clause.clause_id])
        cells[block.formatting.get("header")] = block
    if len(subjects) != 1 or cells.keys() != {"action", "要求"}:
        return False
    [subject] = subjects
    row = index.schedule_facts.rows.get(subject)
    return (
        row is not None
        and row.role == "logic"
        and row.value("Item") == owner
        and index.owners[subject] == {owner}
        and index.functions.get(index.subject(subject)) == owner
        and row.cells.keys() == {*row.context, "reset", "exception"}
        and isolated_action_question(
            cells["action"].raw_text,
            {
                k: a.raw_text if a.value_state == ValueState.NOT_APPLICABLE else row.value(k)
                for k, a in row.cells.items()
            },
        )
        and single_demand(cells["要求"].raw_text, owner, index.schedule_facts.reserved)
    )


def _can_defer(problem, owner):
    """Only a separately located open question or explicit unsigned negative.
    Never infer absence from a quantity, a missing setting or a lack of rows.
    """
    order = problem.order
    if order.context.schedule.version != CURRENT_SCHEDULE_READING or not any(
        r.function_id == owner
        and r.demand_state == "UNDETERMINED"
        and r.resolution == "NEEDS_EVIDENCE"
        for r in order.root_demands
    ):
        return False
    if not problem.pending_negatives:
        return _one_local_question(problem, owner)
    if order.issues or order.residual_demands or problem.pending_negatives.keys() != {owner}:
        return False
    return any(
        c.function_id == owner
        and c.disposition == "PARSED"
        and c.statement_scope == "CURRENT_ORDER"
        and c.kind == "DEMAND"
        and not c.requirement_id
        and c.clause_id in problem.pending_negatives[owner]
        for c in order.clauses
    )


def _independent_domains(problem, preparation, deferred):
    if (
        not preparation.completeness.complete
        or preparation.candidate_pool is not None
        or preparation.issues != problem.order.issues
        or preparation.packets.keys() != set(problem.knowledge.function_ids)
        or problem.local
        or problem.knowledge.composition_template_revision_ids
        or any(r.ports or r.resources or r.formal_behavior for r in problem.catalog.values())
        or any(
            spec.applies_when or spec.binding_fields
            for revision in problem.catalog.values()
            for spec in revision.conditions
        )
        or any(r.behavior or r.composition for r in problem.order.requirements)
    ):
        return None
    verified, refuted, unanswered = {}, set(), set()
    for owner, packet in preparation.packets.items():
        issues = problem.order.issues if owner == deferred else ()
        if not packet.candidates.search.complete or packet.context.issues != issues:
            return None
        for item in preparation.assessments[packet.context.context_hash]:
            if any(
                c.effective_method != "EXACT_FIELD"
                or not c.operands
                or c.operands.target.rsplit("/", 1)[-1] in _SCHEDULE_FIELDS
                for c in item.checks
            ):
                return None
            if owner == deferred:
                # Every candidate is accounted for, without treating a lack
                # of evidence as a refutation or an eligible alternative.
                if (
                    item.eligible
                    or not item.checks
                    or any(c.outcome != "UNKNOWN" for c in item.checks)
                ):
                    return None
                unanswered.add(item.config_revision_id)
            elif item.eligible and owner not in verified:
                verified[owner] = item.config_revision_id
            elif any(c.proven_failure for c in item.checks):
                refuted.add(item.config_revision_id)
            else:
                return None
    if (
        verified.keys() != preparation.packets.keys() - {deferred}
        or set(verified.values()) | refuted | unanswered != problem.catalog.keys()
        or (deferred is not None and not unanswered)
    ):
        return None
    return verified, tuple(sorted(refuted))


def _explicit_roots(order):
    clauses = {
        c.clause_id: c.function_id
        for c in order.clauses
        if c.kind == "DEMAND"
        and c.statement_scope == "CURRENT_ORDER"
        and c.disposition == "PARSED"
        and c.requirement_id
    }
    return {
        d.function_id
        for d in order.demand_evidence
        if any(clauses.get(ref) == d.function_id for ref in d.evidence_ids)
    }


def pending_demand(problem, preparation, state):
    """Rebuild from the pinned rule, current roots and complete replayed assessments."""
    schedule = problem.rule_context.schedule
    if not (
        isinstance(problem.knowledge, TabularSnapshot)
        and schedule
        and len(state.issues) == 1
        and state.issues == state.rules.issues
        and state.issues[0].code == "UNKNOWN_REQUIRED_FIELD"
    ):
        return None
    [blocker] = state.issues
    context = problem.order.context
    hard = [
        r
        for r in problem.knowledge.rules.rules
        if r.priority_category == "HARD" and r.in_scope(context.rule_scope, context.rule_as_of)
    ]
    if len(hard) != 1 or any(
        r.priority_category not in {"HARD", "DERIVATION", "HINT", "INFORMATIONAL"}
        for r in problem.knowledge.rules.rules
    ):
        return None
    [rule] = hard
    if (
        not rule.schedule
        or not isinstance(rule.action, Demand)
        or rule.rule_revision_id != blocker.resolution_target
        or schedule.outcomes.get(rule.rule_revision_id) != "UNKNOWN"
        or state.rules.effects
    ):
        return None
    target = rule.action.function_id
    order = problem.order
    if order.context.review or problem.unverified or state.required != _explicit_roots(order):
        return None
    deferred = None
    other = set(problem.knowledge.function_ids) - state.required - {target}
    if other:
        # Requiring an explicit root again cannot add another obligation.
        # Keep a separate unanswered group out of both versions of the proof.
        if len(other) != 1 or not {target, rule.schedule.owner} <= state.required:
            return None
        [deferred] = other
        if not _can_defer(problem, deferred):
            return None
    elif order.issues or order.residual_demands or problem.pending_negatives:
        return None
    # A single-sheet condition cannot assume installation. If the order
    # itself requires its owner, retaining those choices says nothing about
    # fitment. Any vehicle row or fitment term requires a positive check.
    if rule.rule_revision_id not in schedule.fitted and not (
        rule.rule_revision_id in schedule.single_sheet and rule.schedule.owner in state.required
    ):
        return None
    # Requiring an already explicit root cannot change any domain. Even
    # a missing role leaves that existing obligation intact. Otherwise
    # require a scoped device on every role and keep the target pending.
    repeated = target in state.required
    if not repeated and (
        rule.rule_revision_id not in schedule.complete_roles
        or not any(
            r.function_id == target
            and r.demand_state == "UNDETERMINED"
            and r.resolution == "NEEDS_EVIDENCE"
            for r in order.root_demands
        )
    ):
        return None
    domains = _independent_domains(problem, preparation, deferred)
    if not domains:
        return None
    verified, refuted = domains
    return PendingDemandProof(
        rule_revision_id=rule.rule_revision_id,
        issue_id=blocker.issue_id,
        function_id=target,
        already_required=repeated,
        deferred=deferred,
        verified=verified,
        refuted=refuted,
    )
