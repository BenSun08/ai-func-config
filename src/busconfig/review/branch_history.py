"""Describe retained search failures from the saved revision, without replaying a search."""

from collections import defaultdict
from typing import Literal

GuardBasis = Literal["id", "id_or_source", "source"]


def _guard_sources(evidence, basis: GuardBasis):
    """Resolve guards from source rows. Older reports also trusted bare IDs."""
    preparation = evidence.preparation
    guards = {g.rule_revision_id: g.config_revision_id for g in preparation.guards}
    sources = defaultdict(set)
    active = {
        edge.rule_revision_id
        for edge in evidence.plan.dependency_edges
        if basis != "source" or edge.origin == "RULE"
    }
    chosen = set(evidence.plan.selections.values())
    if basis != "id":
        guards = {
            rule: parent
            for rule, parent in guards.items()
            if parent and parent not in chosen and rule not in active
        }
    # A literal rule ID may also name the target or an exclusion
    # policy. Only the pinned source block identifies the rule's row.
    if basis in {"id", "id_or_source"}:
        for rule, parent in guards.items():
            sources[rule].add(parent)
    if basis == "id":
        return sources
    for packet in preparation.packets.values():
        for rule in packet.rules:
            parent = guards.get(rule.rule_revision_id)
            if parent:
                for ref in rule.evidence_ids:
                    sources[ref].add(parent)
    return sources


def rejected_dependencies(evidence, *, basis: GuardBasis = "source") -> dict[str, str]:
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
    sources = _guard_sources(evidence, basis)
    notes = {}
    for item in plan.issues:
        target = item.resolution_target
        if (
            item.code != "DEPENDENCY_CONFLICT"
            or (basis == "id" and target in required)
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
