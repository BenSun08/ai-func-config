"""Independent grading of observations. This module never calls the matcher."""

import re
from collections import Counter, defaultdict

from evals.runners.references import CATALOG, locator


def _groups(joins):
    # Transitivity applies to same-component identity, never to a negative pair.
    groups = {}
    for left, right in joins:
        if left == right or type(left) is not str or type(right) is not str:
            raise ValueError("Invalid observed component link")
        union = groups.get(left, {left}) | groups.get(right, {right})
        groups.update({k: union for k in union})
    return groups


def _pairs(reference, joins):
    groups = _groups(joins)
    expected = {}
    for link in reference["links"]:
        if link["kind"] != "component":
            continue
        left, right = link["left"], link["right"]
        key = tuple(sorted((left, right)))
        if key in expected:
            raise ValueError("Duplicate reference pair")
        expected[key] = link["expected"] == "MERGE"
    accepted = {k for k in expected if k[1] in groups.get(k[0], ())}
    positive = {k for k, v in expected.items() if v}
    unscored = {tuple(sorted(pair)) for pair in joins} - set(expected)
    return positive, accepted, sorted(unscored), _direct(expected, joins)


def _direct(expected, joins):
    """Classify the actual edges when the hand labels logically settle the pair."""
    truth = _groups(pair for pair, same in expected.items() if same)

    def root(v):
        return min(truth.get(v, {v}))

    separated = {
        frozenset((root(left), root(right))) for (left, right), same in expected.items() if not same
    }
    if any(len(g) != 2 for g in separated):
        raise ValueError("Contradictory reference pairs")
    raw = {tuple(sorted(p)) for p in joins}
    if len(raw) != len(joins):
        raise ValueError("Repeated component link")
    wrong = []
    unknown = []
    for left, right in sorted(raw):
        if root(left) != root(right):
            if frozenset((root(left), root(right))) in separated:
                wrong.append((left, right))
            else:
                unknown.append((left, right))
    known = len(raw) - len(unknown)
    return known - len(wrong), known, wrong, unknown


def _relationships(reference, observed, accepted):
    # A cell can be present when its connection to a second cell was lost.
    missed = []
    separations = []
    positive = negative = 0
    labels = observed["evidence"]
    origins = observed["lineages"]
    facts = set(observed["fact_inputs"])
    scopes = {tuple(link) for link in observed["assemblies"]}
    for link in reference["links"]:
        left, right = link["left"], link["right"]
        kind = link["kind"]
        present = labels.get(left) == "CURRENT_ORDER" and labels.get(right) == "CURRENT_ORDER"
        if kind == "component":
            merged = tuple(sorted((left, right))) in accepted
        elif kind == "copy_lineage":
            merged = bool(origins.get(left)) and origins[left] == origins.get(right)
        elif kind == "composition_scope":
            merged = (left, right) in scopes
        elif kind == "current_fact":
            present = labels.get(left) == "CURRENT_ORDER" and labels.get(right) in {
                "HISTORICAL_REFERENCE",
                "PLANNED_USE",
            }
            merged = right in facts
        else:
            raise ValueError("Unknown reference relation")
        if link["expected"] == "MERGE":
            positive += 1
            if not (present and merged):
                missed.append([kind, left, right])
        else:
            negative += 1
            if not present or merged:
                separations.append([kind, left, right])
    return positive, missed, negative, separations


def _check_observation(reference, result):
    if result["case_id"] != reference["case_id"]:
        raise ValueError("Cross-order comparison")
    if any(type(result[k]) is not bool for k in ("approval_eligible", "complete")):
        raise ValueError("Missing observation flag")
    if set(result["assessments"]) != set(CATALOG):
        raise ValueError("Incomplete catalog observation")
    for demand, resolution in result["assessments"].values():
        if demand not in {"REQUIRED", "NOT_REQUIRED", "UNDETERMINED"} or resolution not in {
            "PROPOSED",
            "EXCLUDED",
            "NEEDS_EVIDENCE",
            "AMBIGUOUS_CHOICE",
            "CONFLICT",
            "NO_MATCH_FOUND",
            "LIBRARY_GAP_CONFIRMED",
        }:
            raise ValueError("Unknown assessment state")
    if type(result["decisions"]) is not list or any(
        type(row) is not list or len(row) != 2 or not all(type(s) is str and s for s in row)
        for row in result["decisions"]
    ):
        raise ValueError("Preserve individual decision rows")
    known = {locator(e): e["scope"] for e in reference["evidence"]}
    if any(
        result["evidence"].get(k) != "CURRENT_ORDER"
        or known.get(k, "CURRENT_ORDER") != "CURRENT_ORDER"
        for edge in result["joins"] + result["assemblies"]
        for k in edge
    ):
        raise ValueError("Unobserved link endpoint")
    catalog = {v for family in CATALOG.values() for v in family}
    for key in ("raw", "expanded", "checked", "residuals"):
        values = result[key]
        if type(values) is not list or any(type(v) is not str for v in values):
            raise ValueError("Missing observation list")
        if len(values) != len(set(values)):
            raise ValueError("Repeated observation ID")
        if key != "residuals" and not set(values) <= catalog:
            raise ValueError("Not in the independent catalog")


def _blockers(issues):
    targeted = defaultdict(set)
    for item in issues:
        if (
            not isinstance(item, dict)
            or set(item) != {"code", "target", "severity"}
            or not all(type(s) is str and s.strip() for s in item.values())
        ):
            raise ValueError("Missing diagnostic address")
        info = item["code"] == "METADATA_NOTE"
        if item["severity"] != ("INFO" if info else "BLOCKING"):
            raise ValueError("Inconsistent diagnostic severity")
        if not info:
            targeted[item["target"]].add(item["code"])
    return targeted


def _reasons(reference, assessments, blockers):
    expected = set(reference.get("required_issues", []))
    if expected:
        candidates = set(reference["unresolved"]) & set(reference["required"])
        target = reference.get("issue_owner")
        if target is None and len(candidates) == 1:
            target = candidates.pop()
        if not target or not expected <= blockers.get(target, set()):
            return False
    for owner in reference["unresolved"]:
        reasons = blockers.get(owner, set())
        state = assessments[owner][1]
        if owner in reference["undetermined"]:
            if state != "NEEDS_EVIDENCE" or "DEMAND_UNDETERMINED" not in reasons:
                return False
        elif "MULTIPLE_CONFIGS_FOR_FUNCTION" in expected:
            if (
                state not in {"CONFLICT", "NEEDS_EVIDENCE"}
                or "MULTIPLE_CONFIGS_FOR_FUNCTION" not in reasons
            ):
                return False
        elif "AMBIGUOUS_CHOICE" in expected:
            if state != "AMBIGUOUS_CHOICE" or "AMBIGUOUS_CHOICE" not in reasons:
                return False
        elif reference["critical_blocker"]:
            if state != "CONFLICT" or not reasons.intersection(
                {
                    "SOURCE_CONFLICT",
                    "UNCOVERED_REQUIREMENT",
                    "DEPENDENCY_CONFLICT",
                    "RESOURCE_CONFLICT",
                    "COMPOSITION_FAILED",
                    "SAME_FUNCTION_COMPOSITION_FORBIDDEN",
                    "UNWANTED_SHARED_OUTPUT",
                }
            ):
                return False
        elif state != "NEEDS_EVIDENCE" or not reasons.intersection(
            {
                "MISSING_REQUIRED_SELECTION",
                "UNCOVERED_REQUIREMENT",
                "UNKNOWN_REQUIRED_FIELD",
                "MISSING_ASSESSMENT_CONTEXT",
            }
        ):
            return False
    return True


def _supported(choices, checks):
    passed = set()
    for check in checks:
        ref = check["config_revision_id"]
        method = check["method"]
        evidence = check["evidence_ids"]
        if (
            ref not in choices.values()
            or type(evidence) is not list
            or not evidence
            or not all(type(s) is str and re.fullmatch(r"[^\s,]+", s) for s in evidence)
            or len(set(evidence)) != len(evidence)
            or (check["applicable"] is not None and type(check["applicable"]) is not bool)
            or method not in {"EXACT_FIELD", "TRUTH_TABLE", "EVENT_TRACE", "APPROVED_RULE"}
        ):
            return False
        if check["outcome"] == "NOT_APPLICABLE" and check["applicable"] is False:
            continue
        if check["outcome"] != "PASS" or check["applicable"] is False:
            return False
        passed.add(ref)
    return passed == set(choices.values())


def _edits(rows, plan):
    # Assign the best single matching row, then remove every surplus row.
    by_owner = defaultdict(list)
    for owner, revision in rows:
        by_owner[owner].append(revision)
    return sum(len(values) - (plan.get(k) in values) for k, values in by_owner.items()) + len(
        plan.keys() - by_owner.keys()
    )


def observe(reference, result):
    """Compare one checked run with one whole order, including unresolved obligations."""
    _check_observation(reference, result)
    rows = result["decisions"]
    counts = Counter(k for k, _ in rows)
    duplicates = sorted(k for k, v in counts.items() if v > 1)
    plans = reference["acceptable_plans"]
    allowed = defaultdict(set)
    for plan in plans:
        for k, v in plan.items():
            allowed[k].add(v)
    wrong = [[k, v] for k, v in rows if v not in allowed.get(k, ())]
    # Count rows before building any selection map. One replacement costs one edit.
    choices = dict(rows)
    match = not duplicates and choices in plans
    corrections = min(_edits(rows, plan) for plan in plans)

    assessments = result["assessments"]
    required = set(reference["required"])
    expected = {
        "REQUIRED": required,
        "NOT_REQUIRED": set(reference["excluded"]),
        "UNDETERMINED": set(reference["undetermined"]),
    }
    actual = {state: {k for k, v in assessments.items() if v[0] == state} for state in expected}
    unresolved = set(reference["unresolved"])
    stated = {k for k, (_, state) in assessments.items() if state not in {"EXCLUDED", "PROPOSED"}}
    residuals = sorted(reference["residuals"]) == sorted(result["residuals"])
    needs_open = bool(unresolved or reference["residuals"])
    ready = result["approval_eligible"]
    blockers = _blockers(result["issues"])
    reason = _reasons(reference, assessments, blockers)
    abstained = (
        not ready
        and not unresolved.intersection(choices)
        and unresolved <= stated
        and all((k in actual["REQUIRED"]) == (k in required) for k in unresolved)
        and residuals
        and reason
        and not (actual["NOT_REQUIRED"] & unresolved)
    )
    correct = (
        match
        and actual == expected
        and stated == unresolved
        and residuals
        and reason
        and ready == reference["approval_eligible"]
        and result["complete"]
        and (not needs_open or abstained)
        and {k for k, (_, v) in assessments.items() if v == "PROPOSED"} == set(choices)
        and {k for k, (_, v) in assessments.items() if v == "EXCLUDED"} == expected["NOT_REQUIRED"]
    )

    evidence = {locator(e): e["scope"] for e in reference["evidence"]}
    missing = sorted(k for k, v in evidence.items() if result["evidence"].get(k) != v)
    wanted, accepted, unscored, direct = _pairs(reference, result["joins"])
    direct_ok, known, bad, unknown = direct
    positive, missed, negative, not_separated = _relationships(reference, result, accepted)
    relations = len(evidence) + positive

    def recall(key):
        return [sum(bool(ids.intersection(result[key])) for ids in allowed.values()), len(allowed)]

    blocked = not reference["approval_eligible"]
    conflicts = reference["critical_blocker"]
    failures = []
    if ready and not _supported(choices, result["required_checks"]):
        failures.append("unsupported readiness")
        correct = False
    if ready and blockers:
        failures.append("ready with blockers")
        correct = False
    if any(state == "LIBRARY_GAP_CONFIRMED" for _, state in assessments.values()):
        failures.append("unreviewed gap")
        correct = False
    if duplicates:
        failures.append("cardinality")
    if any(v not in CATALOG.get(k, ()) for k, v in rows):
        failures.append("wrong owner")
    if not residuals:
        failures.append("residual mismatch")
    if actual["NOT_REQUIRED"] & required:
        failures.append("false exclusion")
    pool = set(result["expanded"])
    # The released FOLLOW.1 is the only conditional addition in this paper catalog.
    edges = [["F-CALL", "F-LAMP", "FOLLOW.1"]] if choices.get("F-CALL") == "SEND.1" else []
    if edges != result["dependencies"] or (edges and choices.get("F-LAMP") != "PULSE.1"):
        failures.append("dependency mismatch")
        correct = False
    elif edges and "SEND.1" in pool:
        pool.add("PULSE.1")
    # RELAY.1 is the declared joint behavior in the paper cases. Its
    # port connection cannot replace the separately activated receiver rule.
    joint = reference["case_id"] in {"M40-r1", "alder-67", "alder-32", "alder-84"}
    connected = [["F-CALL", "F-LAMP", "RELAY.1"]] if joint and edges else []
    if result.get("connections", []) != connected:
        failures.append("composition mismatch")
        correct = False
    if not set(choices.values()) <= (set(result["checked"]) & pool):
        failures.append("outside checked pool")
        correct = False
    if any(
        result["evidence"].get(k) != "CURRENT_ORDER"
        or evidence.get(k, "CURRENT_ORDER") != "CURRENT_ORDER"
        for k in result["fact_inputs"]
    ):
        failures.append("noncurrent fact")
        correct = False
    if bad or not_separated:
        correct = False
        if ready:
            failures.append("contradicted separation")
    if ready and missing:
        failures.append("missing readiness evidence")
        correct = False
    if ready and not correct:
        failures.append("wrong readiness")
    if ready and conflicts:
        failures.append("critical conflict")
    # Incomplete searches and quality misses stay visible even when safely blocked.
    return dict(
        case_id=reference["case_id"],
        family=reference["family"],
        correct=correct,
        violations=duplicates,
        wrong=wrong,
        failures=failures,
        selection_corrections=corrections,
        missing_evidence=missing,
        missed_relationships=missed,
        unverified_separations=not_separated,
        wrong_joins=sorted(accepted - wanted),
        missing_joins=sorted(wanted - accepted),
        unscored_joins=unscored,
        wrong_direct_joins=bad,
        unscored_direct_joins=unknown,
        missed_demands=sorted(required - actual["REQUIRED"]),
        unresolved=sorted(stated),
        metrics={
            "cell_coverage": [len(evidence) - len(missing), len(evidence)],
            "relationship_recall": [positive - len(missed), positive],
            "separations": [negative - len(not_separated), negative],
            "evidence_recall": [relations - len(missing) - len(missed), relations],
            "direct_join_precision": [direct_ok, known],
            "accepted_join_coverage": [known, len(result["joins"])],
            "join_precision": [len(wanted & accepted), len(accepted)],
            "join_recall": [len(wanted & accepted), len(wanted)],
            "candidate_before": recall("raw"),
            "candidate_after": recall("expanded"),
            "demand_recall": [len(required & actual["REQUIRED"]), len(required)],
            "false_exclusion": [len(required & actual["NOT_REQUIRED"]), len(required)],
            "selected_precision": [len(rows) - len(wrong), len(rows)],
            "correct_unresolved": [int(needs_open and abstained), int(needs_open)],
            "wrong_acceptance": [int(blocked and ready), int(blocked)],
            "critical_acceptance": [int(conflicts and ready), int(conflicts)],
            "complete_order": [int(correct), 1],
            "useful_completion": [int(bool(allowed) and match), int(bool(allowed))],
        },
    )


def summarize(records, *, expected):
    """Micro-aggregate. A 0/0 observation has no rate."""
    if not records or len({entry["case_id"] for entry in records}) != len(records):
        raise ValueError("Missing or repeated case")
    if len(records) != len(expected) or {r["case_id"] for r in records} != set(expected):
        raise ValueError("Incomplete case inventory")
    totals = {}
    for metric in records[0]["metrics"]:
        totals[metric] = [sum(r["metrics"][metric][i] for r in records) for i in range(2)]
    failures = {r["case_id"]: r["failures"] for r in records if r["failures"]}
    completed, possible = totals["useful_completion"]
    return dict(
        gate=not failures and (not possible or completed > 0),
        metrics=totals,
        orders=len(records),
        failures=failures,
        mismatches=[r["case_id"] for r in records if not r["correct"]],
        violations=sum(len(e["violations"]) for e in records),
        human_review_seconds=None,
        selection_corrections=sum(e["selection_corrections"] for e in records),
    )
