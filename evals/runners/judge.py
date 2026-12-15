"""Independent grading of observations. This module never calls the matcher."""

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
    for key in ("raw", "expanded", "issues", "residuals"):
        values = result[key]
        if type(values) is not list or any(type(v) is not str for v in values):
            raise ValueError("Missing observation list")
        if len(values) != len(set(values)):
            raise ValueError("Repeated observation ID")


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
    corrections = (
        min(sum(choices.get(k) != p.get(k) for k in set(choices) | set(p)) for p in plans)
        + len(rows)
        - len(choices)
    )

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
    problems = set(result["issues"])
    reason = set(reference.get("required_issues", [])) <= problems
    if needs_open and not problems and not result["residuals"]:
        reason = False
    abstained = (
        not ready
        and not unresolved.intersection(choices)
        and unresolved <= stated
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

    def recall(key):
        return [sum(bool(ids.intersection(result[key])) for ids in allowed.values()), len(allowed)]

    blocked = not reference["approval_eligible"]
    conflicts = reference["critical_blocker"]
    failures = []
    if duplicates:
        failures.append("cardinality")
    if any(v not in CATALOG.get(k, ()) for k, v in rows):
        failures.append("wrong owner")
    if not residuals:
        failures.append("residual mismatch")
    if actual["NOT_REQUIRED"] & required:
        failures.append("false exclusion")
    if not set(choices.values()) <= set(result.get("checked", result["expanded"])):
        failures.append("outside checked pool")
        correct = False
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
        wrong_joins=sorted(accepted - wanted),
        missing_joins=sorted(wanted - accepted),
        unscored_joins=unscored,
        wrong_direct_joins=bad,
        unscored_direct_joins=unknown,
        missed_demands=sorted(required - actual["REQUIRED"]),
        unresolved=sorted(stated),
        metrics={
            "evidence_recall": [len(evidence) - len(missing), len(evidence)],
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


def summarize(records):
    """Micro-aggregate. A 0/0 observation has no rate."""
    if not records or len({entry["case_id"] for entry in records}) != len(records):
        raise ValueError("Missing or repeated case")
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
