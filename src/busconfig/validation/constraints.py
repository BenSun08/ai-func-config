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
from busconfig.domain.order_sources import issue, order_id
from busconfig.domain.serialization import canonical_json
from busconfig.knowledge.rule_contracts import FactSet
from busconfig.knowledge.rules import evaluate_rules
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot
from busconfig.orders.mica import scope_issues
from busconfig.orders.replay import NativeEvidence
from busconfig.retrieval.evidence import OrderIndex, _build_order_evidence
from busconfig.validation.composition import applicable_compositions, verify_composition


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
        self.rule_set = (
            knowledge.contents.rules if isinstance(knowledge, CompiledKnowledgeSnapshot) else None
        )
        self.issues = []
        self.facts = None
        if index.replay_issue:
            self.issues.append(index.replay_issue)
        self.issues.extend(scope_issues(order))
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
            self.facts = FactSet(
                order_snapshot_id=order.order_snapshot_id,
                scope=order.context.rule_scope,
                as_of=order.context.rule_as_of,
                facts=tuple(_rule_facts(index, knowledge, self.rule_set)),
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


def _drive_definition(candidate, name):
    """Normalize logical output aliases to a reviewed physical signal before comparison."""
    outputs = [p for p in candidate.ports if p.direction == "OUT" and p.signal_identity == name]
    interface = sorted((p.polarity_or_encoding, p.timing, p.reset) for p in outputs)
    spec = candidate.formal_behavior
    if not spec:
        return canonical_json(interface)
    aliases = {name, *(p.name for p in outputs)}
    rules = [r.model_copy(update={"output": name}) for r in spec.rules if r.output in aliases]
    defaults = [spec.defaults[key] for key in sorted(aliases) if key in spec.defaults]
    if not rules and not defaults:
        return canonical_json(interface)
    # Different physical wiring, polarities and timing remain distinct even if
    # the transition text happens to use the same local variable names.
    inputs = sorted(
        (p.name, p.signal_identity, p.polarity_or_encoding, p.timing, p.reset)
        for p in candidate.ports
        if p.direction == "IN"
    )
    return canonical_json((interface, inputs, spec.mode, rules, defaults))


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
        self.excluded = {
            a.function_id for a in order.root_demands if a.demand_state == "NOT_REQUIRED"
        }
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
        for owner in sorted(required & self.excluded):
            issues.append(
                issue(
                    "DEPENDENCY_CONFLICT",
                    self.scope,
                    owner,
                    (owner,),
                    "A required function is explicitly excluded.",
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
            spec = candidate.formal_behavior
            if (
                spec
                and any(r.sharing == "ARBITRATED" for r in candidate.resources)
                and (spec.unsupported or not set(spec.evidence_ids) <= candidate.definition_ids)
            ):
                yield issue(
                    "UNVERIFIED_RESOURCE",
                    self.scope,
                    owner,
                    (revision, *spec.evidence_ids),
                    "Verify the formal drive behavior behind the arbitration policy.",
                )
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
                    first = _drive_definition(self.catalog[choices[left]], name)
                    second = _drive_definition(self.catalog[choices[right]], name)
                    if first == second:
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
