"""Describe retained search failures from the saved revision, without replaying a search."""

from collections import defaultdict


def rejected_dependencies(evidence) -> dict[str, str]:
    """Map dependency issues belonging only to rejected choices to their display context.

    The final inventory includes all active hard demands, even ones that
    oppose an exclusion. A composition can be disputed before activation,
    so keep every source and preparation finding current as well.
    """
    plan = evidence.plan
    if plan.best_plan_count or not plan.rejected_branches:
        return {}
    required = {a.function_id for a in plan.assessments if a.demand_state == "REQUIRED"}
    required.update(edge.target_function_id for edge in plan.dependency_edges)
    initial = {i.issue_id for i in (*evidence.order.issues, *evidence.preparation.issues)}
    rejected = defaultdict(set)
    for branch in plan.rejected_branches:
        if "DEPENDENCY_CONFLICT" in branch.reasons:
            for target in branch.affected_functions:
                rejected[target].update(c.config_revision_id for c in branch.choices)
    guards = {g.rule_revision_id: g.config_revision_id for g in evidence.preparation.guards}
    notes = {}
    for item in plan.issues:
        target = item.resolution_target
        if (
            item.code != "DEPENDENCY_CONFLICT"
            or target in required
            or item.issue_id in initial
            or not rejected.get(target)
        ):
            continue
        # Only name a parent when both the cited guard and rejected choices
        # identify it. Older revisions may not have cited any rule IDs.
        parents = sorted(rejected[target].intersection(guards.get(k) for k in item.evidence_ids))
        label = "（" + "、".join(parents) + "）" if parents else ""
        notes[item.issue_id] = f"已拒绝的搜索分支{label}触发了此冲突。当前选择未触发这项依赖。"
    return notes
