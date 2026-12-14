"""Order-side constraints shared by search and independent validation."""

from collections import defaultdict

from busconfig.domain.contracts import Function, RuleEvaluation
from busconfig.domain.order_sources import issue, order_id
from busconfig.knowledge.rule_contracts import FactSet
from busconfig.knowledge.rules import evaluate_rules
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot
from busconfig.orders.mica import reviewed_aliases
from busconfig.orders.replay import NativeEvidence
from busconfig.retrieval.evidence import OrderIndex, _build_order_evidence


def _rule_facts(index, knowledge, rules):
    """Only one replayed, unambiguous subject may supply a scalar rule path."""
    order = index.order
    scope = order.context.rule_scope
    subjects = defaultdict(list)
    for fact in order.facts:
        if fact.property in rules.fact_paths:
            subjects[fact.property].append(fact)
    contexts = {}
    for key, facts in sorted(subjects.items()):
        if len(facts) != 1:
            continue
        [fact] = facts
        owner = index.functions.get(fact.subject_id)
        if not owner or owner not in knowledge.function_ids or fact.subject_id in index.uncertain:
            continue
        if order.context.language_profile == "mica-v1":
            if key == "count_once" and owner != "F-CALL":
                continue
        elif fact.subject_id != scope and owner != scope:
            continue
        if owner not in contexts:
            context = _build_order_evidence(index, Function(function_id=owner), knowledge)
            contexts[owner] = (context, NativeEvidence(context))
        context, native = contexts[owner]
        if any(i.severity == "BLOCKING" for i in context.issues):
            continue
        if not any(native.supports_fact(ref, fact) for ref in fact.assertion_ids):
            continue
        yield fact.model_copy(
            update={
                "fact_id": order_id("RULE-FACT", scope, fact.fact_id),
                "subject_id": scope,
                "review_state": "CONFIRMED",
                "resolution_method": "VERIFIED_NATIVE_PROJECTION",
            }
        )


class RuleContext:
    """Use a pinned scope/date. Every evaluation starts from the supplied scalar choices."""

    def __init__(self, order, knowledge, assessments=(), *, index=None):
        index = index or OrderIndex(order)
        index.require_catalog(knowledge)
        self.rules = (
            knowledge.contents.rules if isinstance(knowledge, CompiledKnowledgeSnapshot) else None
        )
        self.issues = []
        self.facts = None
        if index.replay_issue:
            self.issues.append(index.replay_issue)
        if order.context.language_profile == "mica-v1" and (
            order.registry != reviewed_aliases() or order.context.rule_scope != "mica"
        ):
            self.issues.append(
                issue(
                    "UNVERIFIED_ORDER_SCOPE",
                    order.order_snapshot_id,
                    "registry",
                    (),
                    "Restore the pinned Mica registry and rule scope.",
                )
            )
        if not self.rules:
            if knowledge.rule_revision_ids:
                self.issues.append(
                    issue(
                        "MISSING_RULE_CONTEXT",
                        order.order_snapshot_id,
                        "rules",
                        knowledge.rule_revision_ids,
                        "Supply the compiled rule set.",
                    )
                )
            return
        if not order.context.rule_scope or not order.context.rule_as_of:
            self.issues.append(
                issue(
                    "MISSING_RULE_CONTEXT",
                    order.order_snapshot_id,
                    "rules",
                    knowledge.rule_revision_ids,
                    "Supply a reviewed rule scope and effective date.",
                )
            )
        if not self.issues:
            self.facts = FactSet(
                order_snapshot_id=order.order_snapshot_id,
                scope=order.context.rule_scope,
                as_of=order.context.rule_as_of,
                facts=tuple(_rule_facts(index, knowledge, self.rules)),
                assessments=tuple(assessments),
            )

    def evaluate(self, selections):
        if self.facts:
            return evaluate_rules(self.facts, self.rules, dict(selections))
        return RuleEvaluation(
            outcomes=(), derived_requirements=(), guards=(), issues=tuple(self.issues)
        )
