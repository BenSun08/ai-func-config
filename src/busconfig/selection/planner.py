"""Deterministic single-choice planning over a pinned potential frontier."""

from collections import defaultdict
from time import monotonic

from busconfig.domain.contracts import (
    AssessmentPreparation,
    BehaviorCheck,
    CoverageLink,
    Dependency,
    KnowledgeSnapshot,
    LinkedOrder,
    RejectedBranch,
    SearchBudget,
    SearchMetadata,
    SelectionInput,
    SelectionPlan,
)
from busconfig.domain.order_sources import applicability_issue, issue
from busconfig.domain.serialization import canonical_hash
from busconfig.retrieval.preparation import replay_preparation
from busconfig.validation.constraints import OrderConstraints
from busconfig.validation.pending_demand import pending_demand


def _distinct(issues):
    by_id = {i.issue_id: i for i in issues}
    return tuple(by_id[k] for k in sorted(by_id))


def _eligible(preparation):
    return {
        owner: tuple(sorted(a.config_revision_id for a in packet.assessments if a.eligible))
        for owner, packet in preparation.packets.items()
    }


def _required_contexts(problem, preparation):
    """Check potential reachability before exploring any choices."""
    owners = set(problem.roots)
    owners.update(
        i.function_id
        for i in problem.order.instances
        if i.function_id in problem.knowledge.function_ids and i.function_id not in problem.excluded
    )
    rules = problem.rule_context.rule_set
    if rules:
        owners.update(
            r.action.function_id for r in rules.rules if r.action.type == "REQUIRE_FUNCTION"
        )
    while True:
        old = len(owners)
        for packet in preparation.packets.values():
            if packet.context.function_id not in owners:
                continue
            ids = {c.config_revision_id for c in packet.candidates.candidates}
            for template in packet.composition_templates:
                if packet.context.function_id in template.participants:
                    owners.update(template.participants)
            if rules:
                owners.update(
                    r.action.function_id
                    for r in rules.rules
                    if isinstance(r.action, Dependency)
                    and r.action.parent.config_revision_id in ids
                )
        if len(owners) == old:
            return owners


def _audit(problem, preparation):
    missing = _required_contexts(problem, preparation) - preparation.packets.keys()
    if (
        not missing
        and replay_preparation(problem.order, problem.knowledge, preparation).preparation_hash
        != preparation.preparation_hash
    ):
        missing.add("preparation-replay")
    if preparation.guards != problem.rule_context.evaluate({}).guards:
        missing.add("branch-guards")
    for owner, packet in preparation.packets.items():
        context = packet.context
        local = problem.local.get(owner)
        expected = local.obligations if local else ()
        family = {c.config_revision_id for c in problem.catalog.values() if c.function_id == owner}
        if preparation.candidate_pool is not None:
            family.intersection_update(preparation.candidate_pool)
        if (
            owner not in problem.knowledge.function_ids
            or context.knowledge_snapshot_id != problem.knowledge.snapshot_id
            or context.order_snapshot_id != problem.scope
            or packet.obligations != expected
            or not packet.candidates.search.complete
            or {c.config_revision_id for c in preparation.assessments[context.context_hash]}
            != family
        ):
            missing.add(owner)
    return missing


def _complementary(checks):
    """Two different hard conditions each pass on the other's failing revision."""
    passed, failed = defaultdict(set), defaultdict(set)
    for assessment in checks:
        for check in assessment.checks:
            if check.decision_role != "REQUIRED_CONDITION" or not check.operands:
                continue
            if check.proven_failure:
                failed[assessment.config_revision_id].add(check.operands.target)
            elif check.outcome == "PASS" and check.independently_supported:
                passed[assessment.config_revision_id].add(check.operands.target)
    return any(
        (failed[a] & passed[b]) - failed[b] and (failed[b] & passed[a]) - failed[a]
        for a in failed
        for b in failed
        if a != b
    )


def _failed_family(problem, preparation, owner):
    packet = preparation.packets[owner]
    checks = preparation.assessments[packet.context.context_hash]
    ids = {c.check_id for a in checks for c in a.checks if c.outcome in {"FAIL", "UNKNOWN"}}
    ids.update(r.requirement_id for r in packet.context.requirements)
    ids.update(a.requirement_id for a in packet.obligations)
    complete_failure = bool(checks) and all(any(c.proven_failure for c in a.checks) for a in checks)
    if complete_failure and _complementary(checks):
        yield issue(
            "SAME_FUNCTION_COMPOSITION_FORBIDDEN",
            problem.scope,
            owner,
            ids,
            "Alternatives cover different hard conditions. Require one complete alternative.",
        )
    if not complete_failure:
        yield issue(
            "UNKNOWN_REQUIRED_FIELD",
            problem.scope,
            owner,
            ids,
            "Resolve the missing or unverifiable conditions for this function.",
        )
    yield issue(
        "UNCOVERED_REQUIREMENT",
        problem.scope,
        owner,
        ids,
        f"No independently verified alternative covers all requirements for {owner}.",
    )


class _Search:
    def __init__(self, problem, preparation, budget, checked):
        self.problem = problem
        self.preparation = preparation
        self.budget = budget
        self.checked = checked
        self.options = _eligible(preparation)
        self.cleared = set()
        if problem.order.context and (review := problem.order.context.review):
            for item in review.choices:
                owner = item.function_id
                if item.config_revision_id is None:
                    self.cleared.add(owner)
                elif owner in self.options:
                    self.options[owner] = tuple(
                        ref for ref in self.options[owner] if ref == item.config_revision_id
                    )
        self.best = -1
        self.count = 0
        self.witness = {}
        self.consensus = {}
        self.ambiguous = set()
        self.failures = []
        self.rejected = []
        self.nodes = 0
        self.exhausted = False
        self.proof = None
        self.missing = set()
        self.joint_results = {}
        rule_set = problem.rule_context.rule_set
        self.exceptions = bool(rule_set and any(r.exceptions for r in rule_set.rules))

    def _reject(self, choices, findings):
        self.failures.extend(findings)
        self.rejected.append(
            RejectedBranch(
                choices=tuple(
                    SelectionInput(function_id=k, config_revision_id=v) for k, v in choices.items()
                ),
                reasons=tuple(sorted({i.code for i in findings})),
                affected_functions=tuple(
                    sorted(
                        {i.resolution_target for i in findings}
                        & set(self.problem.knowledge.function_ids)
                    )
                ),
            )
        )

    def joint(self, choices):
        key = tuple((k, choices.get(k)) for k in sorted(self.problem.local))
        if key not in self.joint_results:
            self.joint_results[key] = self.problem.joint_checks(choices)
        return self.joint_results[key]

    def _consider(self, choices, branch):
        failures = [
            issue(
                "COMPOSITION_FAILED" if r.behavior.outcome == "FAIL" else "UNSUPPORTED_COMPOSITION",
                self.problem.scope,
                r.template_revision_id,
                r.behavior.evidence_ids,
                "Verify every connected behavior and interface against the actual choices.",
            )
            for r in self.joint(choices)
            if r.behavior.outcome != "PASS"
        ]
        if failures:
            self._reject(choices, failures)
            return
        score = sum(self.checked[v].preference_count for v in choices.values())
        score += sum(
            1
            for effect in branch.rules.effects
            if effect.action.type == "PREFER_CONFIG"
            and choices.get(effect.action.function_id) == effect.action.config_revision_id
        )
        if score > self.best:
            self.best, self.count = score, 1
            self.witness = choices.copy()
            self.consensus = choices.copy()
            self.ambiguous.clear()
        elif score == self.best:
            self.count += 1
            for key in self.consensus.keys() | choices.keys():
                if self.consensus.get(key) != choices.get(key):
                    self.ambiguous.add(key)
                    self.consensus.pop(key, None)

    def _blocking(self, state):
        # The blocker stays in the plan and validation. It cannot affect
        # search when the only possible effect is disjoint or redundant.
        if (
            self.proof
            and len(state.issues) == 1
            and state.issues[0].issue_id == self.proof.issue_id
        ):
            return ()
        return state.issues

    def _visit(self, choices):
        branch = self.problem.branch(choices)
        if not choices and branch.issues:
            self.proof = pending_demand(self.problem, self.preparation, branch)
        pending = branch.required - choices.keys() - self.cleared
        missing = pending - self.options.keys()
        if missing:
            self.missing.update(missing)
            return
        failures = list(self.problem.resource_issues(choices))
        # A later guard can activate a reviewed exception. Defer rule pruning
        # in that case until all active parents have a choice.
        if not pending or not self.exceptions:
            failures.extend(self._blocking(branch))
        for key in sorted(choices.keys() - branch.required):
            failures.append(
                issue(
                    "UNJUSTIFIED_SELECTION",
                    self.problem.scope,
                    key,
                    (choices[key],),
                    "The selected alternative has no current demand.",
                )
            )
        if failures:
            self._reject(choices, failures)
            return
        if not pending:
            self._consider(choices, branch)
            return
        empty = sorted(k for k in pending if not self.options[k])
        if empty:
            self._reject(
                choices,
                [i for k in empty for i in _failed_family(self.problem, self.preparation, k)],
            )
            return
        owner = min(pending, key=lambda k: (len(self.options[k]), k))
        return (choices | {owner: ref} for ref in self.options[owner])

    def explore(self):
        deadline = monotonic() + self.budget.timeout_seconds
        stack = [iter(({},))]
        while stack:
            choices = next(stack[-1], None)
            if choices is None:
                stack.pop()
                continue
            if self.nodes >= self.budget.max_nodes or monotonic() >= deadline:
                self.exhausted = True
                break
            self.nodes += 1
            children = self._visit(choices)
            if monotonic() >= deadline:
                self.exhausted = True
                break
            if children is not None:
                stack.append(children)

    def draft(self):
        """Keep only independently justified consensus. Never retain an orphan."""
        selected = (self.witness if self.exhausted else self.consensus).copy()
        if self.proof and (self.exhausted or selected != self.proof.common_choices):
            return {}
        while selected:
            state = self.problem.branch(selected)
            discard = selected.keys() - state.required
            if not self.problem.local.keys() <= selected.keys():
                discard |= set(self.problem.local)
            remove = set(discard) & selected.keys()
            if remove:
                selected = {k: v for k, v in selected.items() if k not in remove}
                continue
            if self._blocking(state) or any(self.problem.resource_issues(selected)):
                return {}
            if any(r.behavior.outcome != "PASS" for r in self.joint(selected)):
                return {}
            break
        return selected


def _coverage(search, choices):
    if not choices:
        return
    results = {c.template_revision_id: c for c in search.joint(choices)}
    for owner, ref in sorted(choices.items()):
        context = search.preparation.packets[owner].context
        assessment = search.checked[ref]
        for req in context.requirements:
            if req.composition:
                continue
            checks = [
                c
                for c in assessment.checks
                if c.independently_supported
                and c.decision_role == "REQUIRED_CONDITION"
                and (req.requirement_id in c.requirement_ids or req.action == f"Require {owner}")
            ]
            if checks:
                evidence = tuple(
                    sorted(
                        {k for c in checks for k in c.evidence_ids} | set(req.source_assertion_ids)
                    )
                )
                yield CoverageLink(
                    requirement_id=req.requirement_id,
                    config_revision_id=ref,
                    covered_behavior=req.action,
                    verification_method="INDEPENDENT_LOCAL_CHECKS",
                    result=BehaviorCheck(
                        outcome="PASS",
                        verifier_version="selection-coverage-v1",
                        evidence_ids=evidence,
                        counterexample=None,
                        verification_scope=req.scope,
                        unknowns=(),
                        applicable=True,
                    ),
                )
        if local := search.problem.local.get(owner):
            result = results[local.template.template_revision_id]
            if result.behavior.outcome == "PASS":
                yield CoverageLink(
                    requirement_id=local.requirement.requirement_id,
                    config_revision_id=ref,
                    covered_behavior=local.requirement.action,
                    verification_method="CONNECTED_TRACE",
                    result=result.behavior,
                )


def _inventory(search, choices, state, issues, complete):
    problem = search.problem
    prepared = search.preparation.packets
    joint_questions = defaultdict(list)
    for finding in search.preparation.issues:
        if finding.code == "ALLOCATION_FIELD_CONFLICT":
            local = problem.local.get(finding.resolution_target)
            if local and local.requirement.requirement_id in finding.evidence_ids:
                for participant in local.template.participants:
                    joint_questions[participant].append(finding.message)
    for root in problem.order.root_demands:
        owner = root.function_id
        selected = choices.get(owner)
        packet = prepared.get(owner)
        candidates = (
            tuple(
                c.config_revision_id
                for c in search.preparation.assessments[packet.context.context_hash]
            )
            if packet
            else ()
        )
        demand = "REQUIRED" if owner in state.required else root.demand_state
        resolution = root.resolution
        questions = root.unresolved_questions
        if selected:
            resolution, questions = "PROPOSED", ()
        elif owner in search.cleared and demand == "REQUIRED":
            resolution = "NEEDS_EVIDENCE"
            questions = (f"Select a valid alternative for the cleared function {owner}.",)
            issues.append(
                issue("SELECTION_CLEARED", problem.scope, owner, candidates, questions[0])
            )
        elif complete and owner in search.ambiguous:
            resolution = "AMBIGUOUS_CHOICE"
            questions = (f"Which globally feasible alternative should be used for {owner}?",)
            issues.append(issue("AMBIGUOUS_CHOICE", problem.scope, owner, candidates, questions[0]))
        elif demand == "REQUIRED":
            questions = tuple(joint_questions[owner]) or (
                f"Resolve the uncovered demand for {owner}.",
            )
            if complete:
                hard = bool(candidates) and all(
                    any(c.proven_failure for c in search.checked[k].checks) for k in candidates
                )
                decisive = any(
                    i.code
                    in {
                        "DEPENDENCY_CONFLICT",
                        "RESOURCE_CONFLICT",
                        "UNWANTED_SHARED_OUTPUT",
                        "COMPOSITION_FAILED",
                    }
                    for i in issues
                )
                disputed = packet and any(
                    i.code == "SOURCE_CONFLICT" for i in packet.context.issues
                )
                resolution = "CONFLICT" if hard or decisive or disputed else "NEEDS_EVIDENCE"
            else:
                resolution = "NEEDS_EVIDENCE"
        elif demand == "UNDETERMINED" and packet and packet.context.instances:
            issues.append(applicability_issue(problem.scope, owner, packet.context.instances))
        if demand == "REQUIRED" and not selected and complete and problem.order.context.review:
            from busconfig.domain.reviews import gap_supported

            for gap in problem.order.context.review.gaps:
                if (
                    gap.function_id == owner
                    and gap.knowledge_snapshot_id == problem.knowledge.snapshot_id
                    and gap_supported(
                        problem.order,
                        search.preparation,
                        owner,
                        problem.knowledge,
                        gap.expected_search_hash,
                    )
                ):
                    resolution = "LIBRARY_GAP_CONFIRMED"
                    questions = ("Request a new reviewed configuration revision.",)
        yield root.model_copy(
            update={
                "demand_state": demand,
                "resolution": resolution,
                "candidate_revision_ids": candidates,
                "preferred_config_revision_id": selected,
                "unresolved_questions": questions,
            }
        )


def plan_selection(
    order: LinkedOrder,
    preparation: AssessmentPreparation,
    knowledge: KnowledgeSnapshot,
    budget: SearchBudget = SearchBudget(),
) -> SelectionPlan:
    if not isinstance(preparation, AssessmentPreparation) or not isinstance(budget, SearchBudget):
        raise TypeError("Selection requires the whole preparation and a search budget")
    if (
        preparation.order_content_hash != canonical_hash(order)
        or preparation.knowledge_hash != canonical_hash(knowledge)
        or preparation.preparation_hash
        != canonical_hash(preparation.model_dump(mode="json", exclude={"preparation_hash"}))
    ):
        raise ValueError("Selection requires the pinned order, knowledge and preparation")
    checked = {
        a.config_revision_id: a for family in preparation.assessments.values() for a in family
    }
    problem = OrderConstraints(order, knowledge, checked.values())
    search = _Search(problem, preparation, budget, checked)
    search.missing.update(_audit(problem, preparation))
    issues = list((*order.issues, *preparation.issues, *problem.allocation_issues))
    blocked = {
        "MULTIPLE_CONFIGS_FOR_FUNCTION",
        "SUBMISSION_REVIEW_REQUIRED",
        "SOURCE_REPLAY_MISMATCH",
        "UNVERIFIED_ORDER_SCOPE",
    }
    if (
        not search.missing
        and not problem.allocation_issues
        and (
            preparation.completeness.complete
            or (
                preparation.candidate_pool is not None
                and not preparation.pending_function_ids
                and not any(
                    i.code
                    in {
                        "MISSING_ASSESSMENT_CONTEXT",
                        "MISSING_RULE_CONTEXT",
                        "UNSUPPORTED_COMPOSITION",
                    }
                    for i in issues
                )
            )
        )
        and not any(i.code in blocked for i in issues)
    ):
        search.explore()
    if search.missing:
        issues.append(
            issue(
                "MISSING_ASSESSMENT_CONTEXT",
                problem.scope,
                "preparation",
                search.missing,
                "Prepare all reachable contexts before planning.",
            )
        )
    if search.exhausted:
        issues.append(
            issue(
                "SEARCH_LIMIT_REACHED",
                problem.scope,
                "selection",
                (),
                "The search limit was reached. Preference optimality is unproven.",
            )
        )
    complete = bool(
        preparation.completeness.complete
        and not search.exhausted
        and not search.missing
        and search.nodes
    )
    if not search.count:
        issues.extend(search.failures)
    choices = search.draft()
    state = problem.branch(choices)
    issues.extend(state.issues)
    assessments = tuple(_inventory(search, choices, state, issues, complete))
    unresolved = tuple(
        sorted(a.function_id for a in assessments if a.resolution not in {"PROPOSED", "EXCLUDED"})
    )
    return SelectionPlan(
        candidate_pool=preparation.candidate_pool,
        order_content_hash=preparation.order_content_hash,
        knowledge_hash=preparation.knowledge_hash,
        preparation_hash=preparation.preparation_hash,
        preparation_limit=preparation.limit,
        discovery_policy=preparation.policy,
        row_limit=preparation.row_limit,
        budget=budget,
        pending_demand=search.proof if choices else None,
        preference_optimal=complete and search.count > 0 and not search.proof,
        best_plan_count=0 if search.proof else search.count,
        selections=choices,
        assessments=assessments,
        coverage_claims=tuple(_coverage(search, choices)),
        active_derived_requirements=state.rules.derived_requirements,
        dependency_edges=state.edges,
        issues=_distinct(issues),
        rejected_branches=tuple(search.rejected),
        search=SearchMetadata(
            complete=complete,
            budget_exhausted=search.exhausted,
            searched_revision_ids=tuple(sorted(checked)),
            unresolved_function_ids=unresolved,
            nodes_visited=search.nodes,
        ),
    )
