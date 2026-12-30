"""Compile a pinned experience workbook and evaluate its reviewed, typed rules."""

import json
import operator
from collections import defaultdict
from datetime import date, datetime, time

from pydantic import TypeAdapter, ValidationError

from busconfig.domain.contracts import (
    AppliedEffect,
    BranchGuard,
    CandidateAction,
    Demand,
    Dependency,
    Exclusion,
    Issue,
    Requirement,
    RuleEvaluation,
    RuleOutcome,
    SelectionMap,
    SourceDocument,
    ValueState,
)
from busconfig.domain.invariants import source_block_id
from busconfig.domain.serialization import (
    canonical_hash,
    canonical_json,
    parse_representable_decimal,
    reject_duplicate_json_keys,
)
from busconfig.knowledge.authoring import authoring_book
from busconfig.knowledge.compiler import (
    AuthoringReviewRequired,
    ImportIssue,
    authoring_locator,
    read_authoring_rows,
)
from busconfig.knowledge.rule_contracts import (
    REVIEWED_PROFILE,
    Comparison,
    CompiledRule,
    FactSet,
    Group,
    Membership,
    Negation,
    RuleSet,
    RuleViolation,
    matches_type,
)

COLUMNS = (
    "rule_id",
    "revision",
    "rule_revision_id",
    "scope",
    "effective_from",
    "effective_through",
    "rule_type",
    "condition",
    "effect",
    "priority_category",
    "exceptions",
    "source_ref",
    "basis",
    "owner",
    "review_state",
    "reviewer",
    "schema_version",
)


def compile_rules(
    source: SourceDocument, *, fact_paths, config_owners, function_ids=None
) -> RuleSet:
    """Compile every authored row or reject the draft. Registry and catalog are caller inputs."""
    if (source.role, source.layout_profile, source.parser_version) != (
        "experience",
        "experience-rules-v1",
        "rules-v1",
    ):
        raise ValueError("Expected the v1 experience-rule workbook profile")
    with authoring_book(source) as book:
        issues = []
        rows, _ = read_authoring_rows(book, "Rules", COLUMNS, issues)
        if issues:
            raise AuthoringReviewRequired(issues)
        compiled = []
        for index, row, unsafe in rows:
            try:
                if unsafe:
                    raise ValueError("Formula or error in a rule row")
                for key in ("condition", "effect", "exceptions"):
                    if row[key] is not None:
                        reject_duplicate_json_keys(row[key])
                        row[key] = json.loads(row[key], parse_float=parse_representable_decimal)
                for key in ("effective_from", "effective_through"):
                    value = row[key]
                    if isinstance(value, datetime):
                        if value.time() != time.min:
                            raise ValueError("Effective dates cannot include a time of day")
                        value = value.date()
                    if isinstance(value, date):
                        row[key] = value.isoformat()
                effect = row.pop("effect")
                if not isinstance(effect, dict) or "type" in effect:
                    raise ValueError(
                        "Effect must supply only the parameters of the named rule type"
                    )
                row["action"] = dict(type=row.pop("rule_type"), **effect)
                locator = authoring_locator("Rules", index, len(COLUMNS))
                row["locator"] = locator
                row["source_block_id"] = source_block_id(source, locator)
                compiled.append(CompiledRule.model_validate_json(canonical_json(row)))
            except (TypeError, ValueError, RecursionError) as exc:
                issue = ImportIssue(
                    code="RULE_INVALID",
                    location=f"Rules!{index}",
                    message=f"Rules!{index}: {exc}",
                    evidence_ids=(source.document_id,),
                )
                raise AuthoringReviewRequired([issue]) from exc
    try:
        return RuleSet(
            source=source,
            fact_paths=fact_paths,
            config_owners=config_owners,
            function_ids=function_ids,
            rules=tuple(compiled),
        )
    except ValidationError as exc:
        # Pydantic retains the original application exception in the error context.
        # Only native locators from our own validated rule rows may cross this boundary.
        for error in exc.errors(include_input=False, include_url=False):
            problem = error.get("ctx", {}).get("error")
            if isinstance(problem, RuleViolation):
                raise AuthoringReviewRequired(
                    [
                        ImportIssue(
                            code=problem.code,
                            location=f"{loc.sheet}!{loc.cells[0][1:]}",
                            message=str(problem),
                            evidence_ids=(source.document_id,),
                        )
                        for loc in problem.locators
                    ]
                ) from exc
        raise


def _issue(code, scope, target, evidence, message):
    ids = tuple(sorted(set(evidence)))
    return Issue(
        issue_id=canonical_hash((code, scope, target, ids)),
        code=code,
        scope=scope,
        resolution_target=target,
        evidence_ids=ids,
        message=message,
    )


def known_rule_conflicts(rules: RuleSet) -> tuple[Issue, ...]:
    """Detect an unconditional-on-selection contradiction for a shared equality.

    Checked effect windows are inclusive. Potential exceptions and conditions
    requiring additional order facts are resolved by the branch evaluator.
    """
    # Subtract only dates on which a reviewed exception can possibly apply.
    exceptions = defaultdict(list)
    groups = defaultdict(list)
    catalog = defaultdict(set)
    for config, owner in rules.config_owners.items():
        catalog[owner].add(config)
    for rule in rules.rules:
        for target in rule.exceptions:
            exceptions[target].append(rule)
        condition = rule.condition
        if (
            isinstance(condition, Comparison)
            and condition.op == "eq"
            and rule.action.type in {"REQUIRE_FUNCTION", "FORBID_CONFIG"}
        ):
            # A registered path has one operand type. Python numeric equality
            # is also the evaluator's equality for both INTEGER and NUMBER.
            groups[(rule.scope, rule.action.function_id, condition.path, condition.value)].append(
                rule
            )

    issues = []
    for (scope, owner, _, _), group in groups.items():
        if not any(isinstance(rule.action, Demand) for rule in group):
            continue
        events = defaultdict(list)
        for rule in group:
            start = rule.effective_from.toordinal()
            stop = (rule.effective_through or date.max).toordinal() + 1
            # Half-open ordinal intervals also accommodate inclusive date.max.
            for exception in sorted(
                exceptions[rule.rule_revision_id], key=lambda r: r.effective_from
            ):
                end = min(stop, exception.effective_from.toordinal())
                if start < end:
                    events[start].append((True, rule))
                    events[end].append((False, rule))
                start = max(start, (exception.effective_through or date.max).toordinal() + 1)
            if start < stop:
                events[start].append((True, rule))
                events[stop].append((False, rule))
        demands = set()
        bans = defaultdict(set)
        for day in sorted(events):
            for starts, rule in events[day]:
                action = rule.action
                active = demands if isinstance(action, Demand) else bans[action.config_revision_id]
                if starts:
                    active.add(rule.source_block_id)
                else:
                    active.remove(rule.source_block_id)
                    if not active and not isinstance(action, Demand):
                        del bans[action.config_revision_id]
            if demands and catalog[owner] <= bans.keys():
                issues.append(
                    _issue(
                        "DEPENDENCY_CONFLICT",
                        scope,
                        owner,
                        demands.union(*bans.values()),
                        f"Rules with the same condition require {owner} and leave no eligible "
                        f"revision on {date.fromordinal(day).isoformat()}",
                    )
                )
                break
    return tuple({issue.issue_id: issue for issue in issues}.values())


def _truth(node, by_path, types, evidence, unknown, conflicts):
    if isinstance(node, Group):
        # Evaluate every operand: a decisive sibling cannot hide a source conflict.
        pending = set()
        values = [_truth(n, by_path, types, evidence, pending, conflicts) for n in node.args]
        decisive = node.op == "any"
        if decisive in values:
            return decisive
        if None in values:
            unknown.update(pending)
            return None
        return not decisive
    if isinstance(node, Negation):
        value = _truth(node.arg, by_path, types, evidence, unknown, conflicts)
        return None if value is None else not value
    fact = by_path.get(node.path)
    if fact is not None:
        evidence.update((fact.fact_id, *fact.assertion_ids))
        if fact.value_state == ValueState.CONFLICT:
            conflicts.add(node.path)
    if (
        fact is None
        or fact.value_state != ValueState.KNOWN
        or fact.review_state != "CONFIRMED"
        or not matches_type(fact.value, types[node.path])
    ):
        unknown.add(node.path)
        return None
    if isinstance(node, Membership):
        return fact.value in node.values
    return {
        "eq": operator.eq,
        "lt": operator.lt,
        "le": operator.le,
        "gt": operator.gt,
        "ge": operator.ge,
    }[node.op](fact.value, node.value)


def _constraints(active, rules, selections, facts):
    """Apply hard constraints to this proposed branch without selecting an alternative."""
    domains = defaultdict(set)
    for config, owner in rules.config_owners.items():
        domains[owner].add(config)
    required = set(selections)
    provenance = defaultdict(set)
    pairs = []
    for item in active:
        act = item.action
        if isinstance(act, Exclusion):
            pairs.append(item)
            continue
        provenance[act.function_id].update(item.evidence_ids)
        if isinstance(act, Demand):
            required.add(act.function_id)
        elif isinstance(act, Dependency):
            required.add(act.function_id)
            if act.allowed_configs:
                domains[act.function_id].intersection_update(act.allowed_configs)
        elif isinstance(act, CandidateAction):
            domains[act.function_id].discard(act.config_revision_id)
    # Exceptions can suppress a rule. They cannot suppress a failed order check.
    for assessment in facts.assessments:
        config = assessment.config_revision_id
        owner = rules.config_owners.get(config)
        if owner is None:
            continue
        for check in assessment.checks:
            if check.proven_failure:
                domains[owner].discard(config)
                provenance[owner].update((check.check_id, *check.evidence_ids))
    for owner, selected in selections.items():
        domains[owner].intersection_update((selected,))
    # A selected or forced singleton excludes the opposite end of its pair.
    # Domains only shrink, so cycles settle without adding selections or demands.
    changed = True
    while changed:
        changed = False
        for item in pairs:
            left, right = item.action.left, item.action.right
            for source, target in ((left, right), (right, left)):
                if (
                    source.function_id in required
                    and domains[source.function_id] == {source.config_revision_id}
                    and target.config_revision_id in domains[target.function_id]
                ):
                    domains[target.function_id].remove(target.config_revision_id)
                    provenance[target.function_id].update(item.evidence_ids)
                    provenance[target.function_id].update(provenance[source.function_id])
                    changed = True
    issues = [
        _issue(
            "DEPENDENCY_CONFLICT",
            facts.scope,
            owner,
            provenance[owner],
            "Active hard constraints leave no compatible revision on this branch",
        )
        for owner in sorted(required)
        if not domains[owner]
    ]
    return domains, issues


def _verified_assessment(assessment):
    if assessment is None:
        return False
    required = tuple(c for c in assessment.checks if c.decision_role == "REQUIRED_CONDITION")
    if (
        not assessment.evidence_sufficient
        or any(i.severity == "BLOCKING" for i in assessment.issues)
        or any(c.outcome in {"FAIL", "UNKNOWN"} for c in required)
    ):
        return False
    verified = [check for check in required if check.independently_supported]
    covered = {
        (requirement, check.outcome) for check in verified for requirement in check.requirement_ids
    }
    return any(c.outcome == "PASS" for c in verified) and all(
        check in verified
        or (
            bool(check.requirement_ids)
            and {(requirement, check.outcome) for requirement in check.requirement_ids} <= covered
        )
        for check in required
    )


def evaluate_rules(facts: FactSet, rules: RuleSet, selections: SelectionMap) -> RuleEvaluation:
    selections = TypeAdapter(SelectionMap).validate_python(selections, strict=True)
    if any(rules.config_owners.get(c) != f for f, c in selections.items()):
        raise ValueError("Selection is outside the registered catalog or has the wrong owner")
    return _evaluate_rules(facts, rules, selections, include_preferences=True)


def _evaluate_rules(facts, rules, selections, *, include_preferences):
    by_path = {f.property: f for f in facts.facts}
    assessments = {a.config_revision_id: a for a in facts.assessments}
    outcomes, guards, questions, issues = [], [], [], []
    active = {}
    pending_exceptions = set()
    assertion_ids = {}
    for rule in rules.rules:
        if not rule.in_scope(facts.scope, facts.as_of) or rule.condition is None:
            continue
        act = rule.action
        if act.type == "PREFER_CONFIG" and not include_preferences:
            continue
        if isinstance(act, Dependency):
            guards.append(
                BranchGuard(
                    rule_revision_id=rule.rule_revision_id,
                    function_id=act.parent.function_id,
                    config_revision_id=act.parent.config_revision_id,
                    predicate=canonical_json(rule.condition).decode(),
                )
            )
            if selections.get(act.parent.function_id) != act.parent.config_revision_id:
                continue
        evidence = {rule.source_block_id}
        if rule.schedule:
            evidence.update(facts.parents.get(rule.rule_revision_id, ()))
        unknown, conflicts = set(), set()
        truth = _truth(rule.condition, by_path, rules.fact_paths, evidence, unknown, conflicts)
        for path in sorted(conflicts):
            f = by_path[path]
            issues.append(
                _issue(
                    "SOURCE_CONFLICT",
                    facts.scope,
                    path,
                    (f.fact_id, *f.assertion_ids),
                    "Resolve conflicting current-order assertions",
                )
            )
        ids = tuple(sorted(evidence))
        outcomes.append(
            RuleOutcome(
                rule_revision_id=rule.rule_revision_id,
                outcome={None: "UNKNOWN", True: "TRUE", False: "FALSE"}[truth],
                evidence_ids=ids,
            )
        )
        # Scoped derivations and review hints are reported by the evidence
        # pass. Neither is an obligation, a preference or a choice.
        if rule.schedule and rule.priority_category != "HARD":
            continue
        if truth is None:
            if rules.source.layout_profile == REVIEWED_PROFILE:
                # In reviewed workbooks a hard effect must wait for all
                # in-scope exceptions to be excluded. Preserve v1 replay.
                pending_exceptions.update(rule.exceptions)
            question = f"Resolve {', '.join(sorted(unknown))} for {rule.rule_revision_id}"
            questions.append(question)
            if rule.priority_category == "HARD":
                issues.append(
                    _issue(
                        "UNKNOWN_REQUIRED_FIELD", facts.scope, rule.rule_revision_id, ids, question
                    )
                )
        elif truth:
            active[rule.rule_revision_id] = AppliedEffect(
                rule_revision_id=rule.rule_revision_id, action=act, evidence_ids=ids
            )
            assertion_ids[rule.rule_revision_id] = tuple(
                sorted({i for f in facts.facts if f.fact_id in evidence for i in f.assertion_ids})
            )

    excepted = {
        ref
        for r in rules.rules
        if r.rule_revision_id in active
        for ref in r.exceptions
        if ref in active
    }
    withheld = excepted | pending_exceptions
    hard = [
        active[r.rule_revision_id]
        for r in rules.rules
        if r.priority_category == "HARD"
        and r.rule_revision_id in active
        and r.rule_revision_id not in withheld
    ]
    domains, contradictions = _constraints(hard, rules, selections, facts)
    issues.extend(contradictions)
    effects, requirements = [], []
    for rule in rules.rules:
        item = active.get(rule.rule_revision_id)
        if item is None or rule.rule_revision_id in withheld:
            continue
        act = item.action
        if act.type == "PREFER_CONFIG":
            if issues or act.config_revision_id not in domains[act.function_id]:
                continue
            proposed = selections | {act.function_id: act.config_revision_id}
            if not all(_verified_assessment(assessments.get(c)) for c in proposed.values()):
                continue
            if (
                proposed != selections
                and _evaluate_rules(facts, rules, proposed, include_preferences=False).issues
            ):
                continue
        effects.append(item)
        if isinstance(act, (Demand, Dependency)):
            requirements.append(
                Requirement(
                    requirement_id=canonical_hash(
                        (
                            facts.order_snapshot_id,
                            rule.rule_revision_id,
                            facts.scope,
                            item.evidence_ids,
                        )
                    ),
                    order_snapshot_id=facts.order_snapshot_id,
                    scope=facts.scope,
                    condition=canonical_json(rule.condition).decode(),
                    action=canonical_json(act).decode(),
                    timing=None,
                    source_assertion_ids=assertion_ids[rule.rule_revision_id],
                    extraction_status="CONFIRMED",
                )
            )
    return RuleEvaluation(
        outcomes=tuple(outcomes),
        guards=tuple(guards),
        derived_requirements=tuple(requirements),
        effects=tuple(effects),
        unresolved_questions=tuple(questions),
        excepted_rule_revision_ids=tuple(sorted(excepted)),
        issues=tuple({i.issue_id: i for i in issues}.values()),
    )
