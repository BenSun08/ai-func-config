"""Resolve the roles of issue citations in one saved order, without rerunning rules."""

from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property

from busconfig.domain.contracts import Demand, Dependency
from busconfig.domain.order_demands import pending_negatives
from busconfig.domain.order_sources import order_id
from busconfig.knowledge.rule_contracts import Group, Negation
from busconfig.retrieval.evidence import OrderIndex
from busconfig.validation.constraints import project_rule_facts


@dataclass(frozen=True)
class RuleKey:
    """A local reference to a rule revision. The original business ID stays intact."""

    revision: str


def _paths(node):
    # The evaluator cites every operand, even in a group with a decisive sibling.
    if isinstance(node, Group):
        for child in node.args:
            yield from _paths(child)
    elif isinstance(node, Negation):
        yield from _paths(node.arg)
    elif node is not None:
        yield node.path


class IssueReferences:
    """Recover roles before interpreting an untyped identifier as a source citation."""

    def __init__(self, order, knowledge):
        self.order = order
        self.knowledge = knowledge
        rules = knowledge.contents.rules.rules if knowledge is not None else ()
        self.rules = {r.rule_revision_id: r for r in rules}
        self.negatives = {k: set(v) for k, v in pending_negatives(order).items()}
        for root in order.root_demands:
            if root.demand_state == "NOT_REQUIRED":
                self.negatives[root.function_id] = {root.function_id}
        for item in order.demand_evidence:
            if item.function_id in self.negatives:
                self.negatives[item.function_id].update(item.evidence_ids)

    @cached_property
    def _operands(self):
        # Share the validator's scalar projection for this saved revision.
        # This reads neither current inventory nor current rule outcomes.
        facts = project_rule_facts(OrderIndex(self.order), self.knowledge)
        return {f.property: {f.fact_id, *f.assertion_ids} for f in facts}

    def _predicate_sources(self, triggers, evidence):
        paths = {path for rule in triggers for path in _paths(rule.condition)}
        if not paths:
            return
        # Exclusions and rule IDs can supply every ID of an ineligible
        # operand. Only a projected scalar can justify that second role.
        for path in paths:
            group = self._operands.get(path)
            if group and group <= evidence:
                yield from group

    @cached_property
    def _by_source(self):
        grouped = defaultdict(list)
        for rule in self.rules.values():
            grouped[rule.source_block_id].append(rule)
        return grouped

    def report_operands(self, ids):
        """Resolve one evidence set without borrowing missing IDs from another."""
        evidence = set(ids)
        active = (r for key in evidence for r in self._by_source.get(key, ()))
        return self._predicate_sources(active, evidence)

    def resolve(self, issue, *, legacy=False):
        ids = issue.evidence_ids
        if issue.code == "MISSING_RULE_CONTEXT":
            return tuple(RuleKey(k) for k in ids)
        target = issue.resolution_target
        negative = self.negatives.get(target)
        if issue.code != "DEPENDENCY_CONFLICT" or negative is None:
            return ids

        evidence = set(ids)
        triggers = {
            key: self.rules[key]
            for key in ids
            if key in self.rules and self.rules[key].source_block_id in evidence
        }
        if not triggers:
            return ids
        # Workbook v4 used only the exclusion to recover a second role.
        sources = negative
        if not legacy:
            # An empty configuration domain cites rule rows but no rule IDs.
            # Only the order-level conflict adds the IDs of active demands.
            expected = order_id(issue.code, self.order.order_snapshot_id, target, sorted(evidence))
            if issue.issue_id != expected:
                return ids
            triggers = {
                key: rule
                for key, rule in triggers.items()
                if isinstance(rule.action, (Demand, Dependency))
                and rule.action.function_id == target
            }
            sources = negative.union(self._predicate_sources(triggers.values(), evidence))

        refs = []
        for key in ids:
            if key not in triggers or key in sources:
                refs.append(key)
            if key in triggers:
                refs.append(RuleKey(key))
        return tuple(refs)
