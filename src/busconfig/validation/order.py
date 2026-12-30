"""Reconstruct a proposed decision from native requirements and released engineering data."""

from collections import Counter
from time import monotonic

from busconfig.domain import behavior_evidence
from busconfig.domain.contracts import (
    BehaviorCheck,
    CoverageLink,
    DecisionRevision,
    KnowledgeSnapshot,
    LinkedOrder,
    SelectionPlan,
    ValidationReport,
)
from busconfig.domain.decisions import decision_from_plan
from busconfig.domain.invariants import SelectionInvariantError, validate_selection_rows
from busconfig.domain.order_sources import applicability_issue, issue, link_policy, order_id
from busconfig.domain.serialization import canonical_hash
from busconfig.retrieval.preparation import allocated_context, replay_preparation
from busconfig.validation import behavior, candidate, composition, source_behavior
from busconfig.validation.candidate import _check_candidate
from busconfig.validation.composition import joint_trace_check
from busconfig.validation.constraints import OrderConstraints
from busconfig.validation.pending_demand import pending_demand

VERSION = "whole-order-v1"
# The v1 identifier already denotes this tuple in signed and frozen reports.
_V1_COMPONENTS = ("typed-engineering-v1", "finite-behavior-v1", "connected-trace-v1")


def report_version(order: LinkedOrder | None = None) -> str:
    """Bind a report to every component used by approval replay."""
    components = (candidate.VERSION, behavior.VERSION, composition.VERSION)
    if source_behavior.applies(order):
        components += (source_behavior.VERSION,)
    if order is not None and (policy := link_policy(order)):
        components += (policy,)
    if order is not None and order.context and order.context.schedule:
        components += (order.context.schedule.version,)
    if behavior_evidence.applies(order):
        components += (behavior_evidence.VERSION,)
    if components == _V1_COMPONENTS:
        return VERSION
    return f"{VERSION}/{canonical_hash(components)}"


def _report(revision, digest, checks, issues, evidence, *, order=None):
    checks = {c.check_id: c for c in checks}
    findings = {i.issue_id: i for i in issues}
    evidence = set(evidence)
    evidence.update(x for c in checks.values() for x in c.evidence_ids)
    evidence.update(x for i in findings.values() for x in i.evidence_ids)
    version = report_version(order)
    return ValidationReport(
        report_id=order_id("REPORT", revision, digest, version, checks, findings),
        decision_revision_id=revision,
        payload_hash=digest,
        validator_version=version,
        checks=tuple(checks.values()),
        issues=tuple(findings.values()),
        evidence_ids=tuple(evidence),
        approval_eligible=not any(i.severity == "BLOCKING" for i in findings.values())
        and all(
            c.independently_supported
            for c in checks.values()
            if c.decision_role == "REQUIRED_CONDITION"
        ),
    )


def _preference(choices, checked, branch):
    fields = sum(checked[ref].preference_count for ref in choices.values())
    rules = {
        e.rule_revision_id
        for e in branch.rules.effects
        if e.action.type == "PREFER_CONFIG"
        and choices.get(e.action.function_id) == e.action.config_revision_id
    }
    return fields + len(rules)


def _challenge(problem, preparation, checked, choices, budget):
    """Try to disprove an automatic winner independently of the planner's search trace."""
    scope = problem.scope
    threshold = _preference(choices, checked, problem.branch(choices))
    options = {
        k: tuple(a.config_revision_id for a in packet.assessments if a.eligible)
        for k, packet in preparation.packets.items()
    }
    if problem.order.context and (review := problem.order.context.review):
        # Reconstruct the admissible set from current, independently checked candidates.
        for item in review.choices:
            if item.function_id in options:
                options[item.function_id] = tuple(
                    ref for ref in options[item.function_id] if ref == item.config_revision_id
                )
    visited = 0
    stack = [iter(({},))]
    deadline = monotonic() + min(budget.timeout_seconds, 30)
    while stack:
        prefix = next(stack[-1], None)
        if prefix is None:
            stack.pop()
            continue
        visited += 1
        if visited > min(budget.max_nodes, 10000) or monotonic() >= deadline:
            return issue(
                "SEARCH_LIMIT_REACHED",
                scope,
                "verification",
                (),
                "Automatic choice could not be independently confirmed within budget.",
            )
        state = problem.branch(prefix)
        if any(problem.resource_issues(prefix)):
            continue
        todo = state.required - prefix.keys()
        if todo:
            if not todo <= options.keys():
                return issue(
                    "MISSING_ASSESSMENT_CONTEXT",
                    scope,
                    "verification",
                    todo,
                    "A potential branch lacks complete evidence.",
                )
            owner = min(todo, key=lambda f: (len(options[f]), f))
            stack.append(_extensions(prefix, owner, options[owner]))
            continue
        if (
            prefix == choices
            or state.issues
            or state.required != prefix.keys()
            or _preference(prefix, checked, state) < threshold
        ):
            continue
        if any(r.behavior.outcome != "PASS" for r in problem.joint_checks(prefix)):
            continue
        code = (
            "AMBIGUOUS_CHOICE"
            if _preference(prefix, checked, state) == threshold
            else "PREFERENCE_MISMATCH"
        )
        return issue(
            code,
            scope,
            "selection",
            prefix.values(),
            "Another feasible choice matches or exceeds the submitted preference.",
        )
    if monotonic() >= deadline:
        return issue(
            "SEARCH_LIMIT_REACHED",
            scope,
            "verification",
            (),
            "Independent verification exceeded its time budget.",
        )
    return None


def _extensions(prefix, owner, options):
    for ref in options:
        yield {**prefix, owner: ref}


class _Validation:
    def __init__(self, order, plan, knowledge):
        self.order = order
        self.scope = order.order_snapshot_id
        self.plan = plan
        self.knowledge = knowledge
        self.issues = [*order.issues, *plan.issues, *source_behavior.findings(order)]
        self.checks = []
        self.evidence = {r.requirement_id for r in order.requirements}
        self.evidence.update(s.document_id for s in order.source_documents)
        self.evidence.update(x for d in order.demand_evidence for x in d.evidence_ids)
        self.selected = {}
        self.local = {}
        self.covered = {}

    def add(self, code, target, refs, message):
        self.issues.append(issue(code, self.scope, target, refs, message))

    def ownership(self):
        catalog = {c.config_revision_id: c for c in self.knowledge.config_revisions}
        for owner, ref in self.plan.selections.items():
            if ref not in catalog:
                self.add("UNKNOWN_CONFIG_REVISION", owner, (ref,), "Unknown released revision.")
            elif owner != catalog[ref].function_id:
                self.add("CONFIG_FUNCTION_MISMATCH", owner, (ref,), "Wrong configuration owner.")
            else:
                self.selected[owner] = ref
        if self.plan.knowledge_hash != canonical_hash(
            self.knowledge
        ) or self.plan.order_content_hash != canonical_hash(self.order):
            self.add(
                "SNAPSHOT_MISMATCH",
                "snapshots",
                (),
                "The proposal does not reference these exact order and knowledge snapshots.",
            )

    def prepare(self):
        plan = self.plan
        result = replay_preparation(self.order, self.knowledge, plan)
        self.issues.extend(result.issues)
        self.checked = {
            c.config_revision_id: c for family in result.assessments.values() for c in family
        }
        self.preparation = result
        if (
            not result.completeness.complete
            or result.candidate_pool != plan.candidate_pool
            or result.preparation_hash != plan.preparation_hash
            or tuple(sorted(self.checked)) != plan.search.searched_revision_ids
        ):
            self.add(
                "INCOMPLETE_PREPARATION",
                "preparation",
                result.pending_function_ids,
                "Preparation does not replay in full against the pinned inputs.",
            )
        if plan.search.budget_exhausted:
            self.add("SEARCH_LIMIT_REACHED", "selection", (), "Exhausted selection budget.")
        if (
            not plan.search.complete
            or not plan.preference_optimal
            or not len(self.selected) + 1 <= plan.search.nodes_visited <= plan.budget.max_nodes
            or not plan.budget.timeout_seconds
            or plan.best_plan_count != 1
        ):
            self.add(
                "INCOMPLETE_SELECTION",
                "selection",
                (),
                "The proposal lacks a uniquely justified complete selection.",
            )
        self.problem = OrderConstraints(self.order, self.knowledge, self.checked.values())
        self.state = self.problem.branch(self.selected)

    def demand(self):
        required = self.state.required
        records = {r.function_id: r for r in self.plan.assessments}
        if len(records) != len(self.plan.assessments) or records.keys() != set(
            self.knowledge.function_ids
        ):
            self.add(
                "ASSESSMENT_MISMATCH",
                "inventory",
                (),
                "Restore one assessment per catalog function.",
            )
        unresolved = []
        for root in self.order.root_demands:
            key = root.function_id
            chosen = self.selected.get(key)
            state = "REQUIRED" if key in required else root.demand_state
            if key in self.problem.excluded and chosen:
                self.add(
                    "EXCLUDED_FUNCTION_SELECTED",
                    key,
                    (chosen,),
                    "The signed schedule excludes this function.",
                )
            if state == "REQUIRED" and not chosen:
                self.add(
                    "MISSING_REQUIRED_SELECTION",
                    key,
                    (key,),
                    "A mandatory function has no selection.",
                )
            if state == "UNDETERMINED":
                self.add("DEMAND_UNDETERMINED", key, (key,), f"Resolve applicability of {key}.")
            if not chosen and state != "NOT_REQUIRED":
                unresolved.append(key)
            expected = self.preparation.packets.get(key)
            ids = (
                tuple(
                    c.config_revision_id
                    for c in self.preparation.assessments[expected.context.context_hash]
                )
                if expected
                else ()
            )
            record = records.get(key)
            if (
                not record
                or (chosen or state == "NOT_REQUIRED")
                and record.unresolved_questions
                or record.demand_state != state
                or record.candidate_revision_ids != ids
                or record.preferred_config_revision_id != chosen
                or chosen
                and record.resolution != "PROPOSED"
                or not chosen
                and record.resolution == "PROPOSED"
                or state == "NOT_REQUIRED"
                and record.resolution != "EXCLUDED"
            ):
                self.add(
                    "ASSESSMENT_MISMATCH",
                    key,
                    ids,
                    "The function inventory contradicts the evidence.",
                )
        if tuple(sorted(unresolved)) != self.plan.search.unresolved_function_ids:
            self.add(
                "ASSESSMENT_MISMATCH", "inventory", unresolved, "Incorrect unresolved inventory."
            )

    def candidates(self):
        for owner, ref in sorted(self.selected.items()):
            allocation = self.problem.local.get(owner)
            context = allocated_context(self.problem.index, owner, self.knowledge, allocation)
            candidate = self.problem.catalog[ref]
            result = _check_candidate(context, candidate, allocation)
            self.local[owner] = (context, result)
            self.checks.extend(result.checks)
            self.issues.extend(result.issues)
            self.evidence.update(context.identity_sources)
            self.evidence.update(candidate.definition_ids)
            packet = self.preparation.packets.get(owner)
            if (
                not result.eligible
                or not packet
                or ref not in {a.config_revision_id for a in packet.assessments if a.eligible}
            ):
                self.add(
                    "INELIGIBLE_SELECTION",
                    owner,
                    (ref, *(c.check_id for c in result.checks)),
                    "The submitted revision does not pass all required checks.",
                )
            if owner not in self.state.required:
                self.add(
                    "UNJUSTIFIED_SELECTION",
                    owner,
                    (ref,),
                    "No active demand justifies this selection.",
                )

    def _pending_demand(self):
        # Rebuild both domains from fresh local checks even though the
        # whole-order blocker prevents a normal preference challenge.
        proof = pending_demand(self.problem, self.preparation, self.state)
        plan = self.plan
        questions = {
            a.function_id: (a.resolution, a.unresolved_questions)
            for a in plan.assessments
            if a.function_id not in self.selected
        }
        expected = {
            r.function_id: (r.resolution, r.unresolved_questions)
            for r in self.order.root_demands
            if r.demand_state == "UNDETERMINED"
        }
        blockers = [*self.state.issues, *self.order.issues]
        for owner in expected:
            packet = self.preparation.packets.get(owner)
            if packet and packet.context.instances:
                blockers.append(
                    applicability_issue(self.problem.scope, owner, packet.context.instances)
                )
        if (
            not proof
            or proof != plan.pending_demand
            or self.selected != proof.common_choices
            or questions != expected
            or any(i not in plan.issues for i in blockers)
            or not plan.search.complete
            or plan.search.budget_exhausted
            or not len(self.selected) + 1 == plan.search.nodes_visited <= plan.budget.max_nodes
            or plan.rejected_branches
            or not plan.budget.timeout_seconds
            or plan.preference_optimal
            or plan.best_plan_count
        ):
            self.add(
                "ASSESSMENT_MISMATCH",
                "pending-demand",
                self.selected.values(),
                "Retained choices lack a replayable proof for both demand states.",
            )

    def constraints(self):
        self.issues.extend(self.state.issues)
        if self.plan.pending_demand or (
            self.selected and self.state.issues and self.problem.rule_context.schedule
        ):
            self._pending_demand()
        self.issues.extend(self.problem.resource_issues(self.selected))
        self.issues.extend(self.problem.allocation_issues)
        for effect in self.state.rules.effects:
            self.evidence.update(effect.evidence_ids)
        if (
            self.state.edges != self.plan.dependency_edges
            or self.state.rules.derived_requirements != self.plan.active_derived_requirements
        ):
            self.add(
                "DEPENDENCY_REPLAY_MISMATCH",
                "dependencies",
                (),
                "The submitted branch does not carry the current guarded obligations.",
            )

    def coverage(self):
        for owner, (context, result) in self.local.items():
            if not result.eligible or owner not in self.state.required:
                continue
            for r in context.requirements:
                if r.composition:
                    continue
                checks = [
                    c
                    for c in result.checks
                    if c.independently_supported
                    and c.decision_role == "REQUIRED_CONDITION"
                    and (r.requirement_id in c.requirement_ids or r.action == f"Require {owner}")
                ]
                fields = {c.operands.target for c in checks if c.operands and c.outcome == "PASS"}
                if checks and set(r.property_keys) <= fields:
                    refs = set(r.source_assertion_ids)
                    refs.update(k for c in checks for k in c.evidence_ids)
                    self.covered[r.requirement_id, result.config_revision_id] = CoverageLink(
                        requirement_id=r.requirement_id,
                        config_revision_id=result.config_revision_id,
                        covered_behavior=r.action,
                        verification_method="INDEPENDENT_LOCAL_CHECKS",
                        result=BehaviorCheck(
                            outcome="PASS",
                            verifier_version="selection-coverage-v1",
                            evidence_ids=tuple(sorted(refs)),
                            counterexample=None,
                            verification_scope=r.scope,
                            unknowns=(),
                            applicable=True,
                        ),
                    )
        for result in self.problem.joint_checks(self.selected):
            self.checks.extend(result.connection_checks)
            verdict = result.behavior
            self.evidence.update(verdict.evidence_ids)
            template = self.problem.templates[result.template_revision_id]
            if (
                verdict.outcome != "PASS"
                or result.remaining_unknowns
                or any(
                    k not in self.local or not self.local[k][1].eligible
                    for k in template.participants
                )
            ):
                self.add(
                    "COMPOSITION_FAILED"
                    if verdict.outcome == "FAIL"
                    else "UNSUPPORTED_COMPOSITION",
                    result.template_revision_id,
                    verdict.evidence_ids,
                    "The connected selection does not establish the complete required behavior.",
                )
                continue
            for owner in template.participants:
                request = self.problem.local[owner].requirement
                revision = self.selected[owner]
                self.covered[request.requirement_id, revision] = CoverageLink(
                    requirement_id=request.requirement_id,
                    config_revision_id=revision,
                    covered_behavior=request.action,
                    verification_method="CONNECTED_TRACE",
                    result=verdict,
                )
                self.checks.append(joint_trace_check(result, revision, request.requirement_id))
        verified = {k for k, _ in self.covered}
        for req in self.order.requirements:
            if req.requirement_id not in verified:
                self.add(
                    "UNCOVERED_REQUIREMENT",
                    req.requirement_id,
                    req.source_assertion_ids,
                    "At least one original requirement is unsupported.",
                )
        proposed = Counter(
            (c.requirement_id, c.config_revision_id) for c in self.plan.coverage_claims
        )
        if proposed != Counter(self.covered.keys()) or any(
            c != self.covered.get((c.requirement_id, c.config_revision_id))
            for c in self.plan.coverage_claims
        ):
            self.add(
                "COVERAGE_REPLAY_MISMATCH",
                "coverage",
                verified,
                "Claimed coverage differs from current independently verified evidence.",
            )
        for r in self.order.residual_demands:
            self.add(
                "RESIDUAL_DEMAND",
                r.clause_id,
                (r.clause_id,),
                "Resolve the original source clause.",
            )

    def verify(self, authorized_review_hash=None):
        self.ownership()
        self.prepare()
        if self.order.context and (review := self.order.context.review):
            if authorized_review_hash != canonical_hash(review):
                self.add("UNVERIFIED_REVIEW", "review", (), "Verify the recorded human commands.")
            self.evidence.update(r.request_hash for r in review.active_records())
            for edit in review.choices:
                if (
                    edit.function_id not in self.knowledge.function_ids
                    or edit.function_id in self.state.required
                    and self.selected.get(edit.function_id) != edit.config_revision_id
                ):
                    self.add(
                        "REVIEW_CHOICE_MISMATCH",
                        edit.function_id,
                        (edit.request_hash,),
                        "Reconcile the selection with the reviewed alternative.",
                    )
        self.demand()
        self.candidates()
        self.constraints()
        self.coverage()
        if not any(i.severity == "BLOCKING" for i in self.issues):
            alternative = _challenge(
                self.problem, self.preparation, self.checked, self.selected, self.plan.budget
            )
            if alternative:
                self.issues.append(alternative)


def validate_order(
    order: LinkedOrder,
    plan: SelectionPlan,
    knowledge: KnowledgeSnapshot,
    *,
    decision: DecisionRevision | None = None,
    authorized_review_hash: str | None = None,
) -> ValidationReport:
    """Validate a draft without invoking search code or accepting copied check results."""
    if isinstance(plan.selections, list):
        try:
            validate_selection_rows(plan.selections)
        except SelectionInvariantError as exc:
            finding = issue(
                exc.code,
                order.order_snapshot_id,
                exc.function_id,
                (),
                "Reject duplicate submitted selections before map conversion.",
            )
            digest = canonical_hash(plan.selections)
            return _report(order_id("REJECTED", digest), digest, (), (finding,), ())
    plan = SelectionPlan.model_validate(plan)
    order = LinkedOrder.model_validate(order)
    metadata = (
        {}
        if not decision
        else dict(
            input_generation=decision.payload.input_generation,
            parent_revision_id=decision.payload.parent_revision_id,
            decision_revision_id=decision.decision_revision_id,
        )
    )
    expected = decision_from_plan(order, plan, knowledge, **metadata)
    if decision and DecisionRevision.model_validate(decision) != expected:
        raise ValueError("Decision payload does not match the pinned proposal")
    audit = _Validation(order, plan, knowledge)
    audit.verify(authorized_review_hash)
    return _report(
        expected.decision_revision_id,
        expected.payload_hash,
        audit.checks,
        audit.issues,
        audit.evidence,
        order=order,
    )
