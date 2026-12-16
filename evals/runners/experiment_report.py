"""Denominators and symmetric adoption criteria. Never choose a policy from test."""

from evals.runners.comparison import DISCOVERY, FACTORS, require
from evals.runners.judge import summarize
from evals.runners.observations import verify_clocks

RESOURCE_LIMITS = dict(
    process_ns=300_000_000_000,
    elapsed_ns=120_000_000_000,
    nodes=10_000,
    row_queries=1024,
    unique_definitions=500,
    model_calls=0,
    total_input_tokens=0,
    total_output_tokens=0,
)
COUNTERS = (
    "row_queries",
    "replayed_queries",
    "unique_retrieved",
    "truncated_queries",
    "zero_hits",
    "unique_hits",
    "unique_expanded",
    "unique_definitions",
    "candidate_checks",
    "incomplete_comparisons",
    "model_calls",
    "total_input_tokens",
    "total_output_tokens",
    "splits",
    "service_cost",
    "input_ns",
    "elapsed_ns",
    "process_ns",
    "nodes",
)


def _resources(cases, arm):
    used = {n: c["resources"][arm] for n, c in cases.items()}
    breaches = {
        n: [k for k, v in RESOURCE_LIMITS.items() if u[k] > v]
        + (["search_exhausted"] if u["search_exhausted"] else [])
        for n, u in used.items()
    }
    return dict(
        totals={k: sum(u[k] for u in used.values()) for k in COUNTERS},
        maxima={k: max(u[k] for u in used.values()) for k in (*COUNTERS, "peak_input_tokens")},
        breaches={n: v for n, v in breaches.items() if v},
    )


def _compare(cases, summary, arm):
    base = "function"
    before = summary[base]
    after = summary[arm]
    pairs = {n: (c["discovery"][base], c["discovery"][arm]) for n, c in cases.items()}
    gains = [n for n, (a, b) in pairs.items() if not a["correct"] and b["correct"]]
    losses = [n for n, (a, b) in pairs.items() if a["correct"] and not b["correct"]]
    lost_abstentions = [
        n
        for n, (a, b) in pairs.items()
        if a["metrics"]["correct_unresolved"][0] > b["metrics"]["correct_unresolved"][0]
    ]
    new_critical = [
        n
        for n, (a, b) in pairs.items()
        if a["metrics"]["critical_acceptance"][0] < b["metrics"]["critical_acceptance"][0]
    ]
    reasons = []
    if not before["gate"] or not after["gate"] or new_critical:
        reasons.append("invariant gate")
    if after["resources"]["breaches"]:
        reasons.append("resource ceiling")
    if lost_abstentions:
        reasons.append("lost correct abstention")
    if len(gains) < len(losses):
        reasons.append("lower complete-order correctness")
    # There is no human timing study in this protocol. Do not infer elapsed
    # work from search time, clicks, or minimum selection edits.
    reasons.append("human review seconds and corrections unavailable")
    if len(gains) == len(losses):
        reasons.append("no demonstrated gain")
    return dict(
        gains=gains,
        losses=losses,
        lost_abstentions=lost_abstentions,
        new_critical=new_critical,
        qualified=not reasons,
        reasons=reasons,
    )


def _diagnostic(cases):
    rows = {n: c["diagnostic"] for n, c in cases.items()}
    result = dict(
        missing={n: v["missing"] for n, v in rows.items() if v["missing"]},
        missing_dependencies=[n for n, v in rows.items() if v["missing_dependency"]],
        incomplete=[n for n, v in rows.items() if not v["complete"]],
        duplicate_alternatives={
            n: v["score"]["duplicate_owners"]
            for n, v in rows.items()
            if v["score"]["duplicate_owners"]
        },
        raw_hits=sum(sum(v["score"]["raw_proposals"].values()) for v in rows.values()),
    )
    for k in ("checked", "score"):
        result[k] = dict(
            matches_plan=[sum(v[k]["matches_plan"] for v in rows.values()), len(rows)],
            wrong_choices=[
                sum(len(v[k]["wrong"]) for v in rows.values()),
                sum(len(v[k]["selections"]) for v in rows.values()),
            ],
            missed_abstentions=[
                sum(len(v[k]["missed"]) for v in rows.values()),
                sum(len(c["unresolved"]) for c in cases.values()),
            ],
            wrong_orders=[n for n, v in rows.items() if not v[k]["matches_plan"]],
            elapsed_ns=sum(v[k + "_ns"] for v in rows.values()),
        )
    return result


def _controls(cases):
    tests = {n: c["controls"] for n, c in cases.items()}
    for name, control in tests.items():
        verify_clocks(cases[name]["resources"]["audit"], control["normalization"])
    normalization = {
        arm: {
            k: sum(v["normalization"][arm][k] for v in tests.values())
            for k in ("clauses", "unparsed", "requirements", "assertions", "elapsed_ns")
        }
        for arm in ("with", "without")
    }
    orders = [v["order_check"] for v in tests.values()]
    gaps = [v["coverage_removed"] for v in orders if "coverage_removed" in v]
    marginal = {k: [sum(c[k] for c in orders), len(orders)] for k in ("planner_only", "validated")}
    marginal["damaged_planner_only"] = [sum(c["planner_only"] for c in gaps), len(gaps)]
    marginal["damaged_validated"] = [sum(c["validated"] for c in gaps), len(gaps)]
    results = {}
    for arm in FACTORS:
        grades = [v[arm] for v in tests.values()]
        results[arm] = summarize(grades, expected=cases.keys())
        results[arm]["resources"] = _resources(cases, arm)
        results[arm]["losses"] = [
            n
            for n, c in cases.items()
            if c["discovery"]["function"]["correct"] and not tests[n][arm]["correct"]
        ]
        results[arm]["gains"] = [
            n
            for n, c in cases.items()
            if not c["discovery"]["function"]["correct"] and tests[n][arm]["correct"]
        ]
    return dict(normalization=normalization, order_check=marginal, **results)


def aggregate(split, cases, *, expected, policy="function"):
    require(bool(cases) and sorted(cases) == sorted(expected), "Incomplete population")
    paired = split != "test"
    summary = {}
    for arm in DISCOVERY if paired else (policy,):
        grades = [c["discovery"][arm] for c in cases.values()]
        summary[arm] = summarize(grades, expected=expected)
        summary[arm]["resources"] = _resources(cases, arm)
    result = dict(
        split=split,
        orders=len(cases),
        discovery=summary,
        policy=policy,
        model="disabled",
        resource_limits=RESOURCE_LIMITS,
        gate=all(s["gate"] and not s["resources"]["breaches"] for s in summary.values()),
    )
    if paired:
        result.update(
            candidates={arm: _compare(cases, summary, arm) for arm in ("row", "hybrid")},
            comparison="retain function" if split == "validation" else "development only",
            diagnostic=_diagnostic(cases),
            controls=_controls(cases),
        )
    return result


def _count(x):
    return f"{x[0]}/{x[1]}" if x[1] else "0/0 (unavailable)"


def markdown(summary, cases):
    policy = summary["policy"]
    split = summary["split"]
    lines = [
        f"# {split.capitalize()} · Mica v0.1",
        "",
        f"{len(cases)} synthetic orders. The invariant and resource gate "
        + ("passed." if summary["gate"] else "failed.")
        + " Model assistance was disabled.",
        "",
        "## Checked discovery",
        "",
        "| Policy | Complete | Plan matches | Abstentions | Wrong acceptances | Violations |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for arm, result in summary["discovery"].items():
        m = result["metrics"]
        cells = [
            arm,
            *(
                _count(m[k])
                for k in (
                    "complete_order",
                    "useful_completion",
                    "correct_unresolved",
                    "wrong_acceptance",
                )
            ),
            str(result["violations"]),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Order outcomes",
        "",
        "| Order | Family | " + " | ".join(summary["discovery"]) + " |",
        "| --- | --- |" + " --- |" * len(summary["discovery"]),
    ]
    for name, case in cases.items():
        values = [f"[{name}]({name}.json)", case["family"]]
        for arm in summary["discovery"]:
            grade = case["discovery"][arm]
            values.append("matched" if grade["correct"] else "miss")
        lines.append("| " + " | ".join(values) + " |")
    lines += [
        "",
        "A match includes the addressed unresolved outcome where required.",
        "A missing denominator has no rate. Human time and actual corrections were not observed.",
        "The selection edit count in the summary is a lower bound on changes to the map.",
        "See [counts and resources](summary.json) and [source and run pins](manifest.json).",
    ]
    if "diagnostic" in summary:
        d = summary["diagnostic"]
        lines += [
            "",
            "## Fixed row pool",
            "",
            "This comparison only measures a choice map. Neither replay can authorize review.",
            "",
            "| Replay | Whole map | Wrong choices | Missed abstentions |",
            "| --- | --- | --- | --- |",
        ]
        for arm in ("score", "checked"):
            x = d[arm]
            lines.append(
                f"| {arm} | {_count(x['matches_plan'])} | {_count(x['wrong_choices'])} | "
                f"{_count(x['missed_abstentions'])} |"
            )
        lines += [
            "",
            f"{len(d['incomplete'])} checked searches were incomplete. "
            "The raw alternatives remain in each compressed observation.",
            "",
            "## Separate controls",
            "",
        ]
        c = summary["controls"]
        for arm in FACTORS:
            lines.append(
                f"- No {arm}, {_count(c[arm]['metrics']['complete_order'])} orders matched."
            )
        norm = c["normalization"]
        lines.extend(
            [
                f"- The same sources yielded {norm['with']['requirements']} requirements "
                f"with normalization and {norm['without']['requirements']} without it.",
                f"- After removing coverage, {_count(c['order_check']['damaged_planner_only'])} "
                "plans cleared the planner-only screen. "
                f"{_count(c['order_check']['damaged_validated'])} passed validation.",
                "",
                "## Default decision",
                "",
            ]
        )
        lines.append(
            "This development trial cannot choose a release policy."
            if split == "development"
            else "Retain function discovery. Human effort is unknown for both alternatives."
        )
        for arm, item in summary["candidates"].items():
            lines.append(
                f"- {arm} gained {len(item['gains'])} and lost {len(item['losses'])} "
                "complete orders. Reasons include " + ", ".join(item["reasons"]) + "."
            )
    else:
        lines += [
            "",
            f"Only the previously chosen {policy} policy was evaluated. "
            "Re-verifying this report does not repeat inference or matching.",
        ]
    return "\n".join(lines) + "\n"
