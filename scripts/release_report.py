"""Compose the local release report solely from verified archived results."""

from collections import Counter
from hashlib import sha256
from pathlib import Path

from evals.runners.records import equal, require
from evals.runners.references import GOLD, read_json
from evals.runners.study import REPORTS as OUT
from evals.runners.study import _artifact, first_attempt

FIRST = OUT.with_name("v0.1-first")


def _sealed(path, pin):
    """Parse exactly the bytes whose digest was checked."""
    raw = _artifact(path)
    equal(sha256(raw).hexdigest(), pin, f"Changed {path.name} seal")
    return read_json(raw)


def count(r):
    return f"{r[0]}/{r[1]}" if r[1] else "0/0"


def pretty(items):
    return ", ".join(sorted(items)) if items else "—"


def tab(columns, rows):
    return "\n".join(
        "| " + " | ".join(str(x).replace("|", r"\|") for x in row) + " |"
        for row in [columns, ["---"] * len(columns), *rows]
    )


def seconds(ns):
    return f"{ns / 1e9:,.3f}"


def link(pop, case):
    return f"[{case}](v0.1/{pop}/{case}.json)"


def _sum_scores(rows, arm, metric):
    pairs = [c["discovery"][arm]["metrics"][metric] for c in rows]
    return [sum(column) for column in zip(*pairs, strict=True)]


def families(rows, arms):
    labels = {"complete_order": "Complete", "correct_unresolved": "Abstained"}
    columns = ["Family", "Orders", *[f"{arm} · {v}" for arm in arms for v in labels.values()]]
    groups = {}
    for case in rows.values():
        groups.setdefault(case["family"], []).append(case)
    totals = []
    for name, orders in sorted(groups.items()):
        scores = [count(_sum_scores(orders, arm, key)) for arm in arms for key in labels]
        totals.append([name, len(orders), *scores])
    return tab(columns, totals)


def checked(split, manifest):
    root = OUT / split
    files = manifest["files"]
    data = _sealed(root / "summary.json", files["summary.json"])
    require(data["split"] == split and data["gate"] is True, "Unverified split")
    rows = {}
    for key in sorted(manifest["orders"]):
        name = key + ".json"
        require(Path(name).name == name, "Invalid report case")
        rows[key] = _sealed(root / name, files[name])
    require(data["orders"] == len(rows), "Population drift")
    for arm, result in data["discovery"].items():
        for metric, values in result["metrics"].items():
            equal(values, _sum_scores(rows.values(), arm, metric), "Wrong metric")
        require(not result["failures"] and not result["violations"], "Discovery gate failed")
        require(not result["resources"]["breaches"], "Resource gate failed")
        require(result["human_review_seconds"] is None, "Unregistered human study")
    return data, rows


def grades(summary, rows):
    name = summary["split"]
    title = name.capitalize()
    available = [k for k in ("function", "row", "hybrid") if k in summary["discovery"]]
    results = summary["discovery"]
    lines = [
        f"### {title}",
        (
            f"[{summary['orders']} orders and their outcomes](v0.1/{name}/summary.md) · "
            f"[Full counts and resources](v0.1/{name}/summary.json) · "
            f"[Acquisition record](v0.1/{name}/manifest.json)"
        ),
    ]
    keys = [
        ("Complete order", "complete_order"),
        ("Useful plan", "useful_completion"),
        ("Correct abstention", "correct_unresolved"),
        ("Ready on disqualified orders", "wrong_acceptance"),
        ("Critical readiness", "critical_acceptance"),
        ("Evidence recall", "evidence_recall"),
        ("Scoped cell coverage", "cell_coverage"),
        ("Required relationships", "relationship_recall"),
        ("Confirmed separations", "separations"),
        ("Join precision", "join_precision"),
        ("Join recall", "join_recall"),
        ("Direct link precision", "direct_join_precision"),
        ("Direct links scored", "accepted_join_coverage"),
        ("Candidate recall before expansion", "candidate_before"),
        ("After expansion", "candidate_after"),
        ("After assessment", "candidate_checked"),
        ("Demand recall", "demand_recall"),
        ("False exclusion", "false_exclusion"),
        ("Proposed choice precision", "selected_precision"),
    ]
    lines.append(
        tab(
            ["Metric", *available],
            [
                [label, *[count(results[arm]["metrics"][key]) for arm in available]]
                for label, key in keys
            ]
            + [
                ["Single-choice violations", *[results[arm]["violations"] for arm in available]],
                [
                    "Minimum map edits",
                    *[results[arm]["selection_corrections"] for arm in available],
                ],
            ],
        )
    )
    lines.append(families(rows, available))
    usage = []
    for arm in available:
        res = results[arm]["resources"]
        total = res["totals"]
        maxima = res["maxima"]
        usage.append(
            [
                arm,
                total["row_queries"],
                total["zero_hits"],
                total["truncated_queries"],
                total["unique_definitions"],
                total["candidate_checks"],
                total["incomplete_comparisons"],
                total["nodes"],
                seconds(total["elapsed_ns"]),
                seconds(maxima["elapsed_ns"]),
                seconds(total["process_ns"]),
            ]
        )
    lines.append(
        tab(
            [
                "Policy",
                "Rows queried",
                "No hits",
                "Truncated",
                "Definitions",
                "Checks",
                "Open checks",
                "Nodes",
                "Pipeline s",
                "Peak s",
                "Process s",
            ],
            usage,
        )
    )
    misses = []
    for identifier, case in rows.items():
        for arm in available:
            grade = case["discovery"][arm]
            if not grade["correct"]:
                obs = case["observations"][arm]
                why = {i["code"] for i in obs["issues"] if i["severity"] == "BLOCKING"}
                misses.append(
                    [
                        link(name, identifier),
                        arm,
                        case["family"],
                        obs["complete"],
                        obs["eligible"],
                        pretty(why),
                    ]
                )
    if misses:
        lines += [
            (
                "A finished search can still miss a required choice. These orders lost "
                "full credit. The codes describe observed "
                "blockers. Each linked case preserves the evidence needed to distinguish a safe "
                "stop from a wrong choice."
            ),
            tab(
                [
                    "Order",
                    "Policy",
                    "Family",
                    "Search complete",
                    "Approval ready",
                    "Blocking codes",
                ],
                misses,
            ),
        ]
    else:
        lines.append("Every measured order met its reference outcome on this split.")
    if "diagnostic" in summary:
        changes = summary["candidates"]
        lines.append(
            tab(
                [
                    "Compared with function",
                    "Gains",
                    "Losses",
                    "Lost abstentions",
                    "New critical errors",
                ],
                [
                    [
                        a,
                        *[
                            pretty(changes[a][k])
                            for k in ("gains", "losses", "lost_abstentions", "new_critical")
                        ],
                    ]
                    for a in ("row", "hybrid")
                ],
            )
        )
    return "\n\n".join(lines)


def replay(name, summary, cases):
    diag = summary["diagnostic"]
    title = name.capitalize()
    controls = summary["controls"]
    dups = diag["duplicate_alternatives"]
    raw = diag["raw_hits"]
    counts = sum(map(len, dups.values()))
    n = summary["orders"]
    lines = [
        f"### {title} controls",
        (
            f"The raw search returned {raw} proposals. {counts} order–function pairs had "
            f"multiple alternatives across {len(dups)}/{n} orders. Both replays used the "
            f"same pool. {len(diag['incomplete'])}/{n} retained an incomplete comparison."
        ),
        tab(
            [
                "Replay",
                "Choice map matched",
                "Wrong choices",
                "Missed abstentions",
                "Elapsed s",
                "Unmatched maps",
            ],
            [
                [
                    label,
                    count(diag[arm]["matches_plan"]),
                    count(diag[arm]["wrong_choices"]),
                    count(diag[arm]["missed_abstentions"]),
                    seconds(diag[arm]["elapsed_ns"]),
                    pretty(diag[arm]["wrong_orders"]),
                ]
                for label, arm in [("Signed scores", "score"), ("Hard checks", "checked")]
            ],
        ),
    ]
    if diag["incomplete"]:
        lines.append(
            tab(
                ["Incomplete order", "Missing candidates", "Missing dependency"],
                [
                    [
                        link(name, k),
                        pretty(diag["missing"].get(k, [])),
                        "yes" if k in diag["missing_dependencies"] else "no",
                    ]
                    for k in sorted(diag["incomplete"])
                ],
            )
        )
    norm = controls["normalization"]
    lines.append(
        tab(
            ["Vocabulary", "Clauses", "Unparsed", "Assertions", "Requirements", "Elapsed s"],
            [
                [
                    key,
                    *[norm[key][k] for k in ("clauses", "unparsed", "assertions", "requirements")],
                    seconds(norm[key]["elapsed_ns"]),
                ]
                for key in ("with", "without")
            ],
        )
    )
    checks = controls["order_check"]
    lines.append(
        (
            "The planner alone returned a positive outcome for "
            f"{count(checks['planner_only'])}. Independent order validation accepted "
            f"{count(checks['validated'])}. On the coverage-removal controls these counts "
            f"were {count(checks['damaged_planner_only'])} and "
            f"{count(checks['damaged_validated'])}, respectively."
        )
    )
    lines.extend(knowledge_controls(name, controls, cases))
    return "\n\n".join(lines)


def knowledge_controls(name, controls, cases):
    totals, failures = [], []
    for removed in ("rules", "attributes"):
        arm = controls[removed]
        grades = {order: case["controls"][removed] for order, case in cases.items()}
        observed = {k: g["failures"] for k, g in grades.items() if g["failures"]}
        equal(arm["failures"], observed, "Control failures differ from case grades")
        metrics = arm["metrics"]
        for key in ("complete_order", "wrong_acceptance", "useful_completion"):
            pairs = [grade["metrics"][key] for grade in grades.values()]
            sums = [sum(col) for col in zip(*pairs, strict=True)]
            equal(metrics[key], sums, "Control metric differs from case grades")
        useful, possible = metrics["useful_completion"]
        passed = not observed and (not possible or useful > 0)
        equal(arm["gate"], passed, "Control gate differs from case grades")
        totals.append(
            [
                removed,
                count(metrics["complete_order"]),
                count(metrics["wrong_acceptance"]),
                count(metrics["useful_completion"]),
                "pass" if passed else "fail",
                pretty(arm["gains"]),
                pretty(arm["losses"]),
            ]
        )
        for order, problems in observed.items():
            failures.append(
                [
                    removed,
                    link(name, order),
                    cases[order]["observations"][removed]["eligible"],
                    bool(grades[order]["metrics"]["wrong_acceptance"][1]),
                    pretty(problems),
                ]
            )
    yield tab(
        [
            "Removed",
            "Complete order",
            "Ready on disqualified orders",
            "Useful plan",
            "Control gate",
            "Gains",
            "Losses",
        ],
        totals,
    )
    if failures:
        yield tab(
            ["Removed", "Order", "Approval ready", "Reference disqualified", "Failed checks"],
            failures,
        )


def invariant_report(receipt):
    matrix = _sealed(GOLD / "mandatory.json", receipt["manifest_sha256"])
    require(
        receipt["gate"] and set(receipt["scenarios"]) == set(matrix), "Mandatory group mismatch"
    )
    require(len(receipt["nodes"]) == 127 and len(matrix) == 52, "Mandatory inventory changed")
    require(
        all(
            x == dict(setup="passed", call="passed", teardown="passed")
            for x in receipt["nodes"].values()
        ),
        "Unverified mandatory phase",
    )
    rows = []
    for key in sorted(matrix, key=lambda k: ("EOC".index(k[0]), k)):
        case = matrix[key]
        total = len(case["nodes"])
        item = receipt["scenarios"][key]
        require(
            item["count"] == total and item["passed"] and not item["failures"],
            "Unverified scenario",
        )
        require(all(n in receipt["nodes"] for n in case["nodes"]), "Missing test results")
        rows.append([key, case["owner"], case["scenario"], case["expected"], f"{total}/{total}"])
    return "\n\n".join(
        [
            "## Mandatory scenarios and faults",
            (
                f"All {len(rows)} scenario groups passed. Their "
                f"{sum(len(c['nodes']) for c in matrix.values())} test assignments share "
                f"{len(receipt['nodes'])} distinct tests. Every test passed setup, execution and "
                "teardown. Counts describe assigned tests. One parameterized test can exercise "
                "several orders."
            ),
            (
                "[Scenario ownership and test identities](../gold/release-v1/mandatory.json) · "
                "[Recorded test phases](v0.1/mandatory.json)"
            ),
            tab(["ID", "Owner", "Scenario", "Expected outcome", "Passed"], rows),
        ]
    )


def advice_report(data):
    rows = []
    counts = []
    outcomes = []
    for pop in ("development", "validation"):
        totals = data[pop]["totals"]
        n = totals["orders"]
        require(
            totals["confirmed"] and totals["changed"] == 0 and totals["service_cost"] == 0,
            "Unverified model run",
        )
        pairs = data[pop]["pairs"].values()
        attempts = [a for pair in pairs for a in pair["usage"]["attempts"]]
        no_packet = sum(pair["packet"] is None for pair in pairs)
        rejected = sum(
            pair["packet"] is not None and not pair["usage"]["attempts"] for pair in pairs
        )
        sent = sum(attempt["sent"] for attempt in attempts)
        blocked = len(attempts) - sent
        equal(
            [totals["no_packet"], totals["blocked"], totals["calls"]],
            [no_packet, blocked, sent],
            "Model dispatch counts differ from recorded attempts",
        )
        stops = [no_packet, rejected, blocked, sent]
        equal(sum(stops), n, "Model dispatch counts disagree with the order inventory")
        rows.append([pop, n, *stops, totals["confirmed"], totals["valid"], totals["changed"]])
        counts.append(
            [
                pop,
                *[
                    totals[key]
                    for key in (
                        "provider_in_observed",
                        "provider_out_observed",
                        "unknown_usage",
                        "peak_request",
                        "splits",
                    )
                ],
                seconds(totals["model_ns"]),
            ]
        )
        categories = Counter(pair["status"] for pair in data[pop]["pairs"].values())
        require(sum(categories.values()) == n, "Wrong model population")
        outcomes.append(
            f"{pop.capitalize()} recorded "
            + ", ".join(f"{v} × `{k}`" for k, v in sorted(categories.items()))
            + "."
        )
    return "\n\n".join(
        [
            "## Optional local comparison",
            (
                "The optional run paired function discovery with at most one local "
                "comparison where a packet was available. The limit was one attempt, 30 seconds "
                "and 512 reserved output tokens within 8,192 tokens. A metered reply can be "
                "invalid. Only a valid proposal counts as a usable suggestion. A reply cannot "
                "change the decision. Each order had no packet, failed the packet check "
                "before a client attempt, had a blocked attempt or sent one request."
            ),
            tab(
                [
                    "Split",
                    "Orders",
                    "No packet",
                    "Rejected before attempt",
                    "Blocked attempts",
                    "Sent",
                    "Confirmed replies",
                    "Valid",
                    "Decision changes",
                ],
                rows,
            ),
            tab(
                [
                    "Split",
                    "Observed input",
                    "Observed output",
                    "Unknown usage",
                    "Peak reserved request",
                    "Splits",
                    "Model s",
                ],
                counts,
            ),
            *outcomes,
            (
                "Provider counts include known usage on late responses. Local service fees were "
                "zero. Hardware, energy and staff cost remain UNKNOWN. See the "
                "[attempt journal](v0.1/advisory/attempt.jsonl), "
                "[per-order usage](v0.1/advisory/summary.json) and "
                "[endpoint settings](../../docs/model-endpoint.md)."
            ),
        ]
    )


def _controls(pins):
    protocol = _sealed(OUT / "protocol.json", pins["protocol"])
    equal(protocol["measurement_version"], 2, "Unregistered measurement version")
    earlier = first_attempt()
    equal(protocol["first_attempt"], earlier, "Unbound earlier measurement")
    original = _sealed(FIRST / "protocol.json", earlier["protocol.json"])
    # Only the execution code, written protocol and registration history can change.
    current = {
        k: v
        for k, v in protocol.items()
        if k not in {"source", "measurement_version", "first_attempt"}
    }
    equal(
        current,
        {k: v for k, v in original.items() if k != "source"},
        "Changed measurement controls",
    )
    equal(sorted(protocol["source"]), sorted(original["source"]), "Changed source inventory")
    equal(protocol["source"]["lock"], original["source"]["lock"], "Changed measurement controls")
    return protocol, original["source"]["runtime"]


def render():
    receipts = _artifact(OUT / "receipts.json")
    pins = read_json(receipts)
    protocol, prior_runtime = _controls(pins)
    decision = _sealed(OUT / "decision.json", pins["decision"])
    equal(decision["k"], protocol["cutoffs"]["default"], "Unbound decision cutoff")
    require(
        decision["policy"] == "function" and decision["model"] == "disabled", "Unexpected policy"
    )
    require(
        decision["runtime"] == protocol["source"]["runtime"]
        and decision["protocol"] == pins["protocol"]
        and decision["validation_sha256"] == pins["validation"]
        and decision["mandatory"] == protocol["mandatory"]
        and decision["freeze"] == protocol["freeze"],
        "Unbound decision",
    )
    manifests = {}
    splits = {}
    for split in ("development", "validation", "test"):
        manifest = _sealed(OUT / split / "manifest.json", pins[split])
        require(
            manifest["split"] == split
            and manifest["gate"] is True
            and manifest["policy"] == decision["policy"]
            and manifest["freeze"] == protocol["freeze"]
            and manifest["mandatory"] == protocol["mandatory"],
            "Unbound split",
        )
        source = {k: manifest["software"][k] for k in protocol["source"]}
        equal(source, protocol["source"], "Unbound acquisition software")
        manifests[split] = manifest
        splits[split] = checked(split, manifest)
    test = splits["test"][0]["discovery"]["function"]
    require(list(splits["test"][0]["discovery"]) == ["function"], "Unexpected held-out arm")
    require(
        not any(x["qualified"] for x in splits["validation"][0]["candidates"].values()),
        "Comparison changed",
    )
    counts = test["metrics"]
    conflicts = [
        sum(
            i["code"] == "ALLOCATION_FIELD_CONFLICT"
            for i in c["observations"]["function"]["issues"]
        )
        for c in splits["validation"][1].values()
    ]
    header = f"""# Mica v0.1 evaluation decision

Keep **function-led retrieval** with model assistance disabled. On the first held-out run,
this configuration met the full order reference for **{count(counts["complete_order"])}**
orders. It matched the useful choice map on **{count(counts["useful_completion"])}**, left
the required decisions open on **{count(counts["correct_unresolved"])}** and marked
**{count(counts["critical_acceptance"])}** critical cases ready.
Single-choice violations totaled **{test["violations"]}**.

## Why keep this default

The [validation decision](v0.1/decision.json) preceded the held-out measurement. Neither
alternative met all the [registered adoption conditions](v0.1/protocol.json). Human review
time and actual corrections are **UNKNOWN** for every policy. A result on complete orders
alone cannot establish that human review effort did not increase. The validation tables give
the gains and losses by order. The minimum count of edits to the proposed map is a separate
diagnostic. The [case notes](../../docs/decisions.md#where-the-selected-policy-still-fails)
explain why [kite-62](v0.1/test/kite-62.json) lost credit. The search finished and the draft
correctly refused to combine alternatives for F-LEVEL.
It also missed the independent F-BEACON choice SHADE.1.

The evaluation uses invented Mica orders only. It cannot estimate field accuracy, staffing
effort or production latency. It makes no deployment or publication decision.

## Measurement history

The [first validation attempt failed](v0.1-first/validation/manifest.json).
All 72 observations were saved. On eight orders the scorer treated an optional list of
diagnostic codes as mandatory. On the ninth it required a workbook mismatch to remain the same
failure after a joint assignment introduced a conflicting value. It also missed
the resulting stop in preparation. No validation score was issued for that attempt.

Development and validation reused the original orders in measurement version 2.
The [first protocol](v0.1-first/protocol.json),
[development results](v0.1-first/development/summary.md)
and [validation journal](v0.1-first/validation/attempt.jsonl) are preserved. The corrected
reader checks both evidence stages, the scope of the stop and the original failure archive.
The frozen inputs, answers, dependency lock, limits and adoption criteria stayed fixed.
Neither attempt used the held-out orders for policy selection.

In the corrected application, `ALLOCATION_FIELD_CONFLICT` identifies the affected field,
the order value and the joint requirement. Both participants receive the question.
In function-led validation the field conflict count was **{sum(conflicts)}** and the affected
order count was **{sum(map(bool, conflicts))}**. This clarification does not make an
incomplete search complete or earn automatic credit for an abstention.

The earlier development run used 98 processes and 246.106 process seconds, including
82.358 pipeline seconds. The failed validation used 63 processes and 270.537 process
seconds, including 150.121 pipeline seconds. Score-only work took an additional 0.027 and
0.217 seconds respectively. Those attempts used no model calls. These costs are separate
from the repeat measurements below.

| Application | SHA-256 |
| --- | --- |
| First runtime | `{prior_runtime}` |
| Current runtime | `{protocol["source"]["runtime"]}` |

## How to read the counts

Every fraction keeps its own denominator. A zero denominator means the rate is unavailable. A
complete order requires a correct plan or a supported unresolved outcome and a complete
search. A correct abstention can still be an incomplete order. A useful plan measures
agreement with an acceptable choice map where a positive choice is available. The two
populations can overlap.

Evidence recall includes required cell and relationship evidence. The direct-link coverage
row states how many accepted joins had a reference label. The join rows score the claimed
relationships. A raw candidate count precedes family expansion. Function discovery has no row
shortlist. A family can still be assessed when the raw count is zero.

Each linked order record contains the measured resources, checks, selection, outstanding
issues and metric denominators. The nearby compressed file preserves the full observations.
Definition counts are distinct per order and summed across orders. Pipeline seconds exclude
reading and compiling the inputs. Process time includes startup and instrumentation. The OS
cache was uncontrolled. All deterministic arms used zero model calls, tokens and service
fees. The [protocol](../../docs/evaluation-protocol.md) defines the cutoffs, budgets and
controls."""
    why = """## What the fixed pool changes

The two replays see identical row hits. One deduplicates and compares signed scores. The
other checks the frozen pool with engineering constraints, planning and independent
validation. The tables show errors before correction. Both verdicts are diagnostic. The full
discovery paths above may complete known families. The fixed replay cannot restore a missing
member.

Vocabulary, rule and attribute ablations are separate controls against function discovery.
The coverage-removal control deliberately removes evidence from the same plan. These controls
did not compete to become the default.

The readiness fraction counts orders marked ready among those whose reference requires
a block. A different failure can occur on an order that has a valid solution. The proposed
plan can omit a dependency and still be marked ready. The tables below list the failed
checks separately, including cases outside that denominator. Removing FOLLOW.1 leaves
the RELAY.1 connection in place but loses the required receiver rule. Removing attributes
left no correct nonempty plan in either population. Each control needs at least one such
plan where positive cases exist, as well as zero failed checks.

In the run without rules, M40-r1 checked PULSE.1 but the initial expansion lacked it.
Without FOLLOW.1 the dependency could no longer justify adding it to the allowed pool.
The draft stayed blocked. The order alder-67 included PULSE.1 from the start. The draft
marked the order ready despite the missing dependency. The reference allowed approval
with the dependency present, so this error falls outside the disqualified denominator."""
    data = [header]
    for pop in splits:
        data.append(grades(*splits[pop]))
    data.extend(
        [
            why,
            *[replay(p, *splits[p]) for p in ("development", "validation")],
            advice_report(_sealed(OUT / "advisory/summary.json", pins["advisory"]["summary.json"])),
            invariant_report(_sealed(OUT / "mandatory.json", protocol["mandatory"])),
        ]
    )
    software = manifests["test"]["software"]
    platform = f"Python {software['python']} on {software['system']} {software['architecture']}"
    appendix = f"""## Reproduce the checks

Use the locked checkout, the isolated test database and the local browser described in the
[environment guide](../../docs/environment.md). Run the following at the repository root.

~~~sh
uv run --frozen pytest tests/acceptance/test_release_gates.py -q
uv run --frozen python -m scripts.check_artifacts
uv run --frozen python -m evals.runners.run_suite --split test
~~~

The latter two commands check the recorded results. The sealed test command does not acquire
another observation. Preserve the original report directory. The
[measurement procedure](../../docs/evaluation-protocol.md) explains development and
validation replays. Any future reuse of these held-out families must be disclosed.

[Release receipts](v0.1/receipts.json) · [First held-out manifest](v0.1/test/manifest.json) ·
[Advice snapshot](v0.1/advisory/observations.json.gz)

| Input | Recorded value |
| --- | --- |
| Acquisition commit for test | `{software["commit"]}` |
| Interpreter and platform | {platform} |
| Runtime digest | `{software["runtime"]}` |
| Dependency lock | `{software["lock"]}` |
| Protocol | `{pins["protocol"]}` |
| Candidate decision | `{pins["decision"]}` |
| Held-out manifest | `{pins["test"]}` |
| Receipt file | `{sha256(receipts).hexdigest()}` |"""
    data.append(appendix)
    return "\n\n".join(data) + "\n"


def verify(path):
    require(_artifact(path) == render().encode("utf-8"), "Release report differs from records")


if __name__ == "__main__":
    print(render(), end="")
