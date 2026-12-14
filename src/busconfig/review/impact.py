"""Compare actual before/after validation, retaining both old and new dependency paths."""

from busconfig.domain.contracts import CandidateAction, ChangeImpact, Demand, Dependency, Exclusion
from busconfig.domain.serialization import canonical_hash
from busconfig.validation.constraints import OrderConstraints


def _check_index(bundle, report):
    return {
        check.check_id: (check.config_revision_id, canonical_hash(check))
        for check in (
            *(
                c
                for family in bundle.preparation.assessments.values()
                for assessment in family
                for c in assessment.checks
            ),
            *report.checks,
        )
    }


def _requirements(bundle):
    return {
        r.requirement_id: canonical_hash(r)
        for r in (*bundle.order.requirements, *bundle.plan.active_derived_requirements)
    }


def _difference(left, right):
    return {key for key in left.keys() | right.keys() if left.get(key) != right.get(key)}


def _active_rules(bundle, knowledge):
    # Directive and preference rules need not create a dependency edge.
    # Re-evaluate the actual choices on each side, including exceptions.
    assessments = (item for family in bundle.preparation.assessments.values() for item in family)
    branch = OrderConstraints(bundle.order, knowledge, assessments).branch(bundle.plan.selections)
    targets = {}
    for effect in branch.rules.effects:
        owners = targets.setdefault(effect.rule_revision_id, set())
        action = effect.action
        if isinstance(action, (Demand, CandidateAction, Dependency)):
            owners.add(action.function_id)
        elif isinstance(action, Exclusion):
            owners.update((action.left.function_id, action.right.function_id))
    for edge in branch.edges:
        targets.setdefault(edge.rule_revision_id, set()).update(
            (edge.source_function_id, edge.target_function_id)
        )
    return targets


def impact(before, old_report, draft, requested, knowledge):
    old = before.plan
    new = draft.plan
    old_rules = _active_rules(before, knowledge)
    new_rules = _active_rules(draft, knowledge)
    previous = _check_index(before, old_report)
    current = _check_index(draft, draft.validation)
    changed = _difference(previous, current)
    owners = {c.config_revision_id: c.function_id for c in knowledge.config_revisions}
    affected = set(requested) | _difference(old.selections, new.selections)
    for rule in _difference(old_rules, new_rules):
        affected.update(old_rules.get(rule, ()))
        affected.update(new_rules.get(rule, ()))
    # A joint check may address more than one function. When its reference
    # cannot be attributed to a single owner, invalidate every active owner.
    for key in changed:
        ref = (current.get(key) or previous[key])[0]
        if ref in owners:
            affected.add(owners[ref])
        else:
            affected.update(old.selections.keys() | new.selections.keys())

    def inventory(plan):
        return {a.function_id: canonical_hash(a) for a in plan.assessments}

    affected.update(_difference(inventory(old), inventory(new)))
    edges = (*old.dependency_edges, *new.dependency_edges)
    while True:
        targets = {e.target_function_id for e in edges if e.source_function_id in affected}
        if targets <= affected:
            break
        affected.update(targets)
    return ChangeImpact(
        before=old.selections,
        after=new.selections,
        affected_function_ids=tuple(sorted(affected)),
        removed_rules=tuple(sorted(old_rules.keys() - new_rules.keys())),
        added_rules=tuple(sorted(new_rules.keys() - old_rules.keys())),
        changed_check_ids=tuple(sorted(changed)),
        changed_requirements=tuple(
            sorted(_difference(_requirements(before), _requirements(draft)))
        ),
        approval_eligible=draft.validation.approval_eligible,
    )
