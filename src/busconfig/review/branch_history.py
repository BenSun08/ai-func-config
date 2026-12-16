"""Describe retained search failures from the saved revision, without replaying a search."""

from collections import defaultdict


def _guard_sources(evidence, ids_only):
    """Some rule findings cite the source row instead of the rule identifier."""
    preparation = evidence.preparation
    guards = {g.rule_revision_id: g.config_revision_id for g in preparation.guards}
    sources = defaultdict(set)
    active = {edge.rule_revision_id for edge in evidence.plan.dependency_edges}
    chosen = set(evidence.plan.selections.values())
    if not ids_only:
        guards = {
            rule: parent
            for rule, parent in guards.items()
            if parent and parent not in chosen and rule not in active
        }
    for rule, parent in guards.items():
        sources[rule].add(parent)
    if ids_only:
        # The v2 writer only considered literal rule identifiers.
        return sources
    for packet in preparation.packets.values():
        for rule in packet.rules:
            parent = guards.get(rule.rule_revision_id)
            if parent:
                for ref in rule.evidence_ids:
                    sources[ref].add(parent)
    return sources


def rejected_dependencies(evidence, *, ids_only=False) -> dict[str, str]:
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
    sources = _guard_sources(evidence, ids_only)
    notes = {}
    for item in plan.issues:
        target = item.resolution_target
        if (
            item.code != "DEPENDENCY_CONFLICT"
            or (ids_only and target in required)
            or item.issue_id in initial
            or not rejected.get(target)
        ):
            continue
        # A child can be independently required. Its presence cannot prove
        # that the rejected parent's extra constraint is active.
        cited = {parent for k in item.evidence_ids for parent in sources.get(k, ())}
        parents = sorted(rejected[target] & cited)
        if target in required and not parents:
            continue
        label = "（" + "、".join(parents) + "）" if parents else ""
        status = "该功能仍为必需项，" if target in required else ""
        notes[item.issue_id] = (
            f"已拒绝的搜索分支{label}触发了此冲突。{status}当前选择未触发这项依赖。"
        )
    return notes
