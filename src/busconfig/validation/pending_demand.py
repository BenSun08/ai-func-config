"""A scoped demand can be undecided without changing any other version.

Prove the two cases by inspection, only for a single additive obligation
on a complete product of independent singleton domains. No assumptions
about missing cells, no extra order facts and no general conflict recovery.
"""

from busconfig.domain.contracts import Demand, PendingDemandProof
from busconfig.knowledge.schedule_rules import UNITS, VALUES
from busconfig.knowledge.tabular import TabularSnapshot

# Candidate comparisons must not read the same schedule properties that
# supply the rule, its ancestors, exceptions or implicit fitment checks.
_SCHEDULE_FIELDS = {path.split(".")[1] for path in VALUES.keys() | UNITS.keys()}


def _independent_domains(problem, preparation):
    if (
        not preparation.completeness.complete
        or preparation.candidate_pool is not None
        or preparation.issues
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
    verified, refuted = {}, set()
    for owner, packet in preparation.packets.items():
        if not packet.candidates.search.complete or packet.context.issues:
            return None
        for item in preparation.assessments[packet.context.context_hash]:
            if any(
                c.effective_method != "EXACT_FIELD"
                or not c.operands
                or c.operands.target.rsplit("/", 1)[-1] in _SCHEDULE_FIELDS
                for c in item.checks
            ):
                return None
            if item.eligible and owner not in verified:
                verified[owner] = item.config_revision_id
            elif any(c.proven_failure for c in item.checks):
                refuted.add(item.config_revision_id)
            else:
                return None
    if (
        verified.keys() != preparation.packets.keys()
        or set(verified.values()) | refuted != problem.catalog.keys()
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
    if (
        order.context.review
        or order.issues
        or order.residual_demands
        or problem.pending_negatives
        or problem.unverified
        or state.required != _explicit_roots(order)
        or state.required | {target} != set(problem.knowledge.function_ids)
    ):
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
    domains = _independent_domains(problem, preparation)
    if not domains:
        return None
    verified, refuted = domains
    return PendingDemandProof(
        rule_revision_id=rule.rule_revision_id,
        issue_id=blocker.issue_id,
        function_id=target,
        already_required=repeated,
        verified=verified,
        refuted=refuted,
    )
