"""Order-side constraints shared by search and independent validation."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from busconfig.domain.contracts import (
    Demand,
    Dependency,
    DependencyEdge,
    Function,
    Issue,
    RuleEvaluation,
)
from busconfig.domain.order_demands import pending_negatives
from busconfig.domain.order_sources import issue, order_id, outdated_links
from busconfig.knowledge.rule_contracts import FactSet
from busconfig.knowledge.rules import evaluate_rules
from busconfig.knowledge.tabular import TabularSnapshot, snapshot_rules
from busconfig.orders.mica import scope_issues
from busconfig.orders.replay import NativeEvidence
from busconfig.retrieval.evidence import OrderIndex, _build_order_evidence
from busconfig.validation.composition import applicable_compositions, verify_composition
from busconfig.validation.drives import drive_signature


def project_rule_facts(index, knowledge):
    """Only one replayed, unambiguous subject may supply a scalar rule path."""
    order = index.order
    scope = order.context.rule_scope
    rules = snapshot_rules(knowledge)
    tabular = isinstance(knowledge, TabularSnapshot)
    subjects = defaultdict(list)
    instances = defaultdict(set)
    if tabular and order.context.schedule:
        for subject, owner in index.functions.items():
            instances[owner].add(subject)
    for fact in order.facts:
        owner = index.functions.get(fact.subject_id)
        path = f"{owner}.{fact.property}" if tabular else fact.property
        if path in rules.fact_paths:
            subjects[path].append(fact)
    contexts = {}
    for key, facts in sorted(subjects.items()):
        if len(facts) != 1:
            continue
        [fact] = facts
        owner = index.functions.get(fact.subject_id)
        if not owner or owner not in knowledge.function_ids or fact.subject_id in index.uncertain:
            continue
        # A withheld branch on another device must not turn the remaining
        # device into a unique source of a scalar rule operand.
        if owner in instances and instances[owner] != {fact.subject_id}:
            continue
        # A SET without an explicit demand may have no blocking issue yet.
        # It still cannot supply a rule while its prerequisite is unverified.
        if not index.unverified_evidence.isdisjoint(fact.assertion_ids):
            continue
        if order.context.language_profile == "mica-v1":
            if key == "count_once" and owner != "F-CALL":
                continue
        elif not tabular and fact.subject_id != scope and owner != scope:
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
                "property": key,
                "review_state": "CONFIRMED",
                "resolution_method": "VERIFIED_NATIVE_PROJECTION",
            }
        )


class RuleContext:
    """Use a pinned scope/date. Every evaluation starts from the supplied scalar choices."""

    def __init__(self, order, knowledge, assessments=(), *, index=None):
        index = index or OrderIndex(order)
        index.require_catalog(knowledge)
        self.rule_set = snapshot_rules(knowledge)
        self.issues = []
        self.facts = None
        self.schedule = None
        if index.replay_issue:
            self.issues.append(index.replay_issue)
        self.issues.extend(scope_issues(order))
        if outdated_links(order):
            self.issues.append(
                issue(
                    "SOURCE_REPLAY_MISMATCH",
                    order.order_snapshot_id,
                    "order-sources",
                    [s.document_id for s in order.source_documents],
                    "Re-import all original sources under the current linking policy.",
                )
            )
        if not self.rule_set:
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
            self.schedule = index.schedule_projection(knowledge)
            projected = tuple(project_rule_facts(index, knowledge))
            parents = {}
            if self.schedule:
                projected += tuple(self.schedule.operands)
                parents = self.schedule.parents
            self.facts = FactSet(
                order_snapshot_id=order.order_snapshot_id,
                scope=order.context.rule_scope,
                as_of=order.context.rule_as_of,
                facts=projected,
                parents=parents,
                assessments=tuple(assessments),
            )

    def evaluate(self, selections):
        if self.facts:
            return evaluate_rules(self.facts, self.rule_set, dict(selections))
        return RuleEvaluation(
            outcomes=(), derived_requirements=(), guards=(), issues=tuple(self.issues)
        )


@dataclass(frozen=True)
class Branch:
    required: frozenset[str]
    rules: RuleEvaluation
    edges: tuple[DependencyEdge, ...]
    issues: tuple[Issue, ...]


class OrderConstraints:
    """Pure branch checks. No choice, ranking, search history or model calls."""

    def __init__(self, order, knowledge, assessments=()):
        self.order = order
        self.knowledge = knowledge
        self.index = OrderIndex(order)
        self.rule_context = RuleContext(order, knowledge, assessments, index=self.index)
        self.scope = order.order_snapshot_id
        self.catalog = {c.config_revision_id: c for c in knowledge.config_revisions}
        self.local, self.allocation_issues = applicable_compositions(order, knowledge)
        self.templates = {a.template.template_revision_id: a.template for a in self.local.values()}
        self.roots = (
            frozenset(a.function_id for a in order.root_demands if a.demand_state == "REQUIRED")
            | self.local.keys()
        )
        self.pending_negatives = pending_negatives(order)
        self.unverified = {
            d.function_id: d.unverified_ids for d in order.demand_evidence if d.unverified_ids
        }
        self.excluded = {
            a.function_id for a in order.root_demands if a.demand_state == "NOT_REQUIRED"
        }
        self.drives = {}
        self.material = defaultdict(set)
        for req in order.requirements:
            if req.behavior:
                owner = self.index.functions.get(self.index.subject(req.scope))
                self.material[owner].add(req.behavior.output)
        for template in self.templates.values():
            for obligation in template.obligations:
                self.material[obligation.function_id].update(obligation.outputs)

    def branch(self, choices):
        """Rebuild from independent roots. An unsupported cycle cannot justify itself."""
        active = frozenset(self.roots)
        visited = set()
        issues = []
        while True:
            visible = {k: v for k, v in choices.items() if k in active}
            result = self.rule_context.evaluate(visible)
            derived = frozenset(
                e.action.function_id
                for e in result.effects
                if isinstance(e.action, (Demand, Dependency))
            )
            required = frozenset(self.roots) | derived
            if required == active:
                break
            if required in visited or len(visited) > len(choices) + 1:
                issues.append(
                    issue(
                        "UNSTABLE_DEPENDENCY",
                        self.scope,
                        "dependencies",
                        required,
                        "Resolve circular conditional demands.",
                    )
                )
                break
            visited.add(active)
            active = required
        issues.extend(result.issues)
        for owner in sorted(required & (self.pending_negatives.keys() | self.excluded)):
            if owner in self.excluded:
                evidence = {owner}
                for demand in self.order.demand_evidence:
                    if demand.function_id == owner:
                        evidence.update(demand.evidence_ids)
                message = "A required function is explicitly excluded."
            else:
                evidence = set(self.pending_negatives[owner])
                message = "Resolve the negative claim against this active rule requirement."
            for effect in result.effects:
                if (
                    isinstance(effect.action, (Demand, Dependency))
                    and effect.action.function_id == owner
                ):
                    evidence.update((effect.rule_revision_id, *effect.evidence_ids))
            issues.append(issue("DEPENDENCY_CONFLICT", self.scope, owner, evidence, message))
        for owner in sorted(required & self.unverified.keys()):
            refs = set(self.unverified[owner])
            for effect in result.effects:
                if (
                    isinstance(effect.action, (Demand, Dependency))
                    and effect.action.function_id == owner
                ):
                    refs.update((effect.rule_revision_id, *effect.evidence_ids))
            issues.append(
                issue(
                    "UNKNOWN_REQUIRED_FIELD",
                    self.scope,
                    owner,
                    refs,
                    "Verify the current schedule evidence before applying this requirement.",
                )
            )
        edges = []
        for effect in result.effects:
            action = effect.action
            if isinstance(action, Dependency):
                edges.append(
                    DependencyEdge(
                        source_function_id=action.parent.function_id,
                        target_function_id=action.function_id,
                        rule_revision_id=effect.rule_revision_id,
                        evidence_ids=effect.evidence_ids,
                    )
                )
        for template in self.templates.values():
            for effect in template.dependencies:
                if effect.when_participating in visible:
                    edges.append(
                        DependencyEdge(
                            origin="COMPOSITION",
                            source_function_id=effect.when_participating,
                            target_function_id=effect.requires,
                            rule_revision_id=template.template_revision_id,
                            evidence_ids=(template.template_revision_id,),
                        )
                    )
        return Branch(required, result, tuple(edges), tuple(issues))

    def joint_checks(self, choices):
        return tuple(
            verify_composition(t, choices, self.order, self.knowledge)
            for t in self.templates.values()
        )

    def resource_issues(self, choices):
        groups = defaultdict(list)
        signals = defaultdict(list)
        for owner, revision in sorted(choices.items()):
            candidate = self.catalog[revision]
            claims = set()
            for claim in candidate.resources:
                if (
                    claim.resource_id in claims
                    or not set(claim.evidence_ids) <= candidate.definition_ids
                ):
                    yield issue(
                        "UNVERIFIED_RESOURCE",
                        self.scope,
                        owner,
                        (revision, *claim.evidence_ids),
                        "Check resource ownership against the candidate definition.",
                    )
                claims.add(claim.resource_id)
                if claim.sharing == "ARBITRATED":
                    key = revision, claim.resource_id
                    if key not in self.drives:
                        self.drives[key] = drive_signature(candidate, claim.resource_id)
                    if self.drives[key] is None:
                        yield issue(
                            "UNVERIFIED_RESOURCE",
                            self.scope,
                            owner,
                            (revision, *claim.evidence_ids),
                            "Verify the individual drive, bindings and arbitration inputs.",
                        )
                if claim.material_action and claim.material_action not in self.material[owner]:
                    yield issue(
                        "UNWANTED_SHARED_OUTPUT",
                        self.scope,
                        owner,
                        (revision, *claim.evidence_ids),
                        f"Confirm extra action {claim.material_action} on {claim.resource_id}.",
                    )
                groups[claim.resource_id].append((owner, claim))
            port_names = set()
            for port in candidate.ports:
                if (port.direction, port.name) in port_names or not set(
                    port.evidence_ids
                ) <= candidate.definition_ids:
                    yield issue(
                        "UNVERIFIED_RESOURCE",
                        self.scope,
                        owner,
                        (revision, *port.evidence_ids),
                        "Verify the signal port against the candidate definition.",
                    )
                port_names.add((port.direction, port.name))
                signals[port.signal_identity].append((owner, port))
        for name, members in sorted(groups.items()):
            for (left, a), (right, b) in combinations(members, 2):
                if a.sharing == b.sharing == "SHARED_INPUT":
                    continue
                if a.sharing == b.sharing == "ARBITRATED" and a.arbitration == b.arbitration:
                    # A policy name grants ownership. It cannot resolve conflicting
                    # drive behavior without a supported joint arbitration contract.
                    first = self.drives[choices[left], name]
                    second = self.drives[choices[right], name]
                    if first is not None and first == second:
                        continue
                refs = (choices[left], choices[right], *a.evidence_ids, *b.evidence_ids)
                yield issue(
                    "RESOURCE_CONFLICT",
                    self.scope,
                    name,
                    refs,
                    f"Resolve incompatible resource ownership by {left} and {right}.",
                )
        for name, ports in sorted(signals.items()):
            members = {owner: claim for owner, claim in groups[name]}
            for owner, port in ports:
                claim = members.get(owner)
                if (members and not claim) or (
                    claim and claim.direction != ("INPUT" if port.direction == "IN" else "OUTPUT")
                ):
                    yield issue(
                        "RESOURCE_CONFLICT",
                        self.scope,
                        name,
                        (choices[owner], *port.evidence_ids, *(choices[k] for k in members)),
                        "A signal port conflicts with declared ownership or direction.",
                    )
            for (left, a), (right, b) in combinations(ports, 2):
                if a.direction == b.direction:
                    if (
                        left != right
                        and {left, right} <= members.keys()
                        and all(
                            members[fn].direction == ("INPUT" if a.direction == "IN" else "OUTPUT")
                            for fn in (left, right)
                        )
                    ):
                        continue
                else:
                    out, inp = (
                        ((left, a), (right, b)) if a.direction == "OUT" else ((right, b), (left, a))
                    )
                    if any(
                        (c.producer, c.output, c.consumer, c.input, c.signal_identity)
                        == (out[0], out[1].name, inp[0], inp[1].name, name)
                        for t in self.templates.values()
                        for c in t.connections
                    ):
                        continue
                yield issue(
                    "RESOURCE_CONFLICT",
                    self.scope,
                    name,
                    (choices[left], choices[right], *a.evidence_ids, *b.evidence_ids),
                    "Shared signals require explicit permissions or a verified connection.",
                )
