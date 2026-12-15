"""Offline discovery and identical-hit decision experiments on invented orders."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from busconfig.domain.contracts import CandidateCheck, SearchBudget
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest.xlsx_parser import PARSER_VERSION
from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from busconfig.orders.native import load_native_order
from busconfig.pipeline import run_pipeline
from busconfig.retrieval.candidates import DiscoveryTrace, score_row_hits
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.selection.planner import plan_selection
from busconfig.validation.candidate import VERSION as FIELD_VERSION
from busconfig.validation.order import VERSION as VALIDATOR_VERSION
from busconfig.validation.order import validate_order
from evals.types import build_anchor_suite
from synthetic.renderers.demo import render_demo

POLICIES = ("row", "function", "hybrid")
# Predeclared at family level. The shelf cutoff is deliberately narrow.
SMOKE_LIMITS = {"shelf-dial": 1, "paired-beacons": 2}
SMOKE = ("E01", "E01.three-table", "E04", "E04.positive")


def _json(value):
    return json.loads(canonical_json(value))


def _matches(case, choices, issues, assessment, complete, fixed):
    target = case.outcome
    allowed = {"DEMAND_UNDETERMINED", *case.expected_issues}
    if target.kind == "abstain":
        allowed.update(("MISSING_REQUIRED_SELECTION", "INCOMPLETE_SELECTION"))
    if fixed:
        allowed.update(
            (
                "REPLAY_ONLY",
                "INCOMPLETE_CANDIDATE_POOL",
                "INCOMPLETE_PREPARATION",
                "INCOMPLETE_SELECTION",
            )
        )
    if not set(issues) <= allowed or (
        complete is not True and not (fixed and "INCOMPLETE_CANDIDATE_POOL" in issues)
    ):
        return False
    if not set(case.expected_issues) <= set(issues):
        return False
    if target.kind == "select":
        return choices in target.acceptable_plans
    if target.kind == "abstain":
        return not choices and assessment.get(target.function_id) == target.resolution
    if target.kind == "exclude":
        return not choices and assessment.get(target.function_id) == "EXCLUDED"
    return target.kind == "reject" and not choices


def _resources(start, trace, preparation, plan):
    return dict(
        elapsed_ms=round((perf_counter_ns() - start) / 1e6, 3),
        model_calls=0,
        total_input_tokens=0,
        total_output_tokens=0,
        peak_input_tokens=0,
        splits=0,
        service_cost=0,
        review_seconds=None,
        corrections=None,
        row_queries=len(trace.queries),
        zero_hit_queries=sum(not q.hits for q in trace.queries),
        considered_definitions=len(plan.search.searched_revision_ids),
        candidate_checks=sum(
            len(a.checks) for group in preparation.assessments.values() for a in group
        ),
        nodes=plan.search.nodes_visited,
        incomplete_comparisons=sum(
            c.outcome == "UNKNOWN" and c.decision_role == "REQUIRED_CONDITION"
            for group in preparation.assessments.values()
            for a in group
            for c in a.checks
        ),
    )


def _checked(case, order, trace, preparation, plan, report, start):
    resources = _resources(start, trace, preparation, plan)
    choices = dict(plan.selections)
    issues = sorted({i.code for i in report.issues})
    assessments = {a.function_id: a.resolution for a in plan.assessments}
    return dict(
        policy=trace.policy,
        order_hash=trace.order_content_hash,
        knowledge_snapshot_id=trace.knowledge_snapshot_id,
        trace_hash=canonical_hash(trace),
        row_hit_hash=canonical_hash(trace.queries),
        raw_ids=list(trace.raw_revision_ids),
        expanded_ids=list(trace.expanded_revision_ids),
        checked_ids=list(plan.search.searched_revision_ids),
        evidence_links=[link.model_dump(mode="json") for link in order.links],
        residuals=[r.clause_id for r in order.residual_demands],
        checks={
            a.config_revision_id: [c.model_dump(mode="json") for c in a.checks]
            for group in preparation.assessments.values()
            for a in group
        },
        assessments=assessments,
        selections=choices,
        issues=issues,
        approval_eligible=report.approval_eligible,
        matches_reference=_matches(
            case,
            choices,
            issues,
            assessments,
            plan.search.complete,
            plan.candidate_pool is not None,
        ),
        search_complete=plan.search.complete,
        preparation_hash=preparation.preparation_hash,
        report_hash=report.report_hash,
        decision_hash=report.payload_hash,
        resources=resources,
    )


def score_only(trace, case):
    """Hypothetical choices. No call to the planner, no decision or approval write."""
    start = perf_counter_ns()
    scores = score_row_hits(trace.queries)
    if scores != dict(trace.scores):
        raise ValueError("Signed score replay differs from the row trace")
    owners = defaultdict(set)
    counts = Counter()
    for query in trace.queries:
        for hit in query.hits:
            owners[hit.function_id].add(hit.config_revision_id)
            counts[hit.function_id] += 1
    choices = {}
    for owner, ids in owners.items():
        top = max(scores[k] for k in ids)
        winners = [k for k in ids if scores[k] == top]
        if top > 0 and len(winners) == 1:
            choices[owner] = winners[0]
    elapsed = round((perf_counter_ns() - start) / 1e6, 3)
    expected = case.outcome
    correct = choices in expected.acceptable_plans if expected.kind == "select" else not choices
    return dict(
        row_hit_hash=canonical_hash(trace.queries),
        pool=list(trace.raw_revision_ids),
        order_hash=trace.order_content_hash,
        knowledge_snapshot_id=trace.knowledge_snapshot_id,
        scores=scores,
        selections=choices,
        raw_proposal_counts=dict(counts),
        duplicate_functions=sorted(k for k, v in owners.items() if len(v) > 1),
        repeated_function_hits=sorted(k for k, v in counts.items() if v > 1),
        wrong_selection=bool(choices) and not correct,
        missed_abstention=expected.kind == "abstain" and bool(choices),
        matches_choice_only=correct,
        elapsed_ms=elapsed,
        model_calls=0,
    )


def fixed_replay(case, order, knowledge, raw):
    # Each arm decodes its own immutable copy. Neither receives the expanded checked result.
    trace = DiscoveryTrace.model_validate_json(raw)
    hypothetical = score_only(trace, case)
    start = perf_counter_ns()
    trace = DiscoveryTrace.model_validate_json(raw)
    preparation = prepare_assessments(order, knowledge, discovery=trace, freeze_row_pool=True)
    plan = plan_selection(order, preparation, knowledge)
    report = validate_order(order, plan, knowledge)
    checked = _checked(case, order, trace, preparation, plan, report, start)
    missing = sorted(
        {
            ref
            for p in preparation.packets.values()
            for ref in p.candidates.search.searched_revision_ids
        }
        - set(trace.raw_revision_ids)
    )
    checked.update(pool=list(preparation.candidate_pool), missing_ids=missing)
    hypothetical["missing_ids"] = missing
    hypothetical["hard_failures"] = _hard_failures(hypothetical, checked)
    return dict(score_only=hypothetical, checked=checked)


def _hard_failures(hypothetical, checked):
    return {
        owner: [
            c["operands"]["target"] if c.get("operands") else c.get("reason")
            for c in checked["checks"].get(ref, ())
            if c["outcome"] == "FAIL"
            and c.get("decision_role", "REQUIRED_CONDITION") == "REQUIRED_CONDITION"
        ]
        for owner, ref in hypothetical["selections"].items()
    }


def paired_case(case, order, knowledge, limit):
    runs = {}
    traces = {}
    for policy in POLICIES:
        start = perf_counter_ns()
        draft = run_pipeline(order, knowledge, policy=policy, row_limit=limit)
        trace = draft.discovery
        runs[policy] = _checked(
            case, order, trace, draft.preparation, draft.plan, draft.validation, start
        )
        traces[policy] = _json(trace)
    raw = canonical_json(traces["row"])
    fixed = fixed_replay(case, order, knowledge, raw)
    manifest = dict(
        schema_version="1.0",
        case_id=case.case_id,
        family=case.family_id,
        split=case.split_id,
        reference_hash=canonical_hash(case),
        order_hash=canonical_hash(order),
        order_snapshot_id=order.order_snapshot_id,
        knowledge_snapshot_id=knowledge.snapshot_id,
        knowledge_hash=canonical_hash(knowledge),
        parser_version=PARSER_VERSION,
        index=trace.index_version,
        scoring=trace.scoring_version,
        weights={"match": 1, "mismatch": -1, "unknown": 0},
        row_limit=limit,
        planner_version="bounded-selection-v1",
        comparator_version=FIELD_VERSION,
        validator_version=VALIDATOR_VERSION,
        search_budget=SearchBudget().model_dump(),
        preparation_limit=500,
        mode="disabled",
        cache="off",
        raw_artifact_hash=canonical_hash(traces["row"]),
    )
    record = dict(
        case_id=case.case_id, manifest=manifest, discovery=runs, traces=traces, fixed=fixed
    )
    validate_pair(record)
    return record


def _check_result(case, output, *, fixed=False):
    resources = output["resources"]
    if (
        any(
            type(resources[name]) is not int or resources[name] != 0
            for name in (
                "model_calls",
                "total_input_tokens",
                "total_output_tokens",
                "peak_input_tokens",
                "splits",
                "service_cost",
            )
        )
        or output["checked_ids"] != output["raw_ids" if fixed else "expanded_ids"]
        or resources["considered_definitions"] != len(output["checked_ids"])
        or resources["candidate_checks"] != sum(len(rows) for rows in output["checks"].values())
        or output["residuals"] != []
        or set(output["checks"]) != set(output["checked_ids"])
        or not set(output["selections"].values()) <= set(output["checked_ids"])
        or output["approval_eligible"] is not False
        or output["matches_reference"]
        is not _matches(
            case,
            output["selections"],
            output["issues"],
            output["assessments"],
            output["search_complete"],
            fixed,
        )
    ):
        raise ValueError("Incorrect reference comparison, check scope or usage")
    for ref, rows in output["checks"].items():
        checks = [CandidateCheck.model_validate_json(canonical_json(c)) for c in rows]
        hard = [c for c in checks if c.decision_role == "REQUIRED_CONDITION"]
        if (
            not hard
            or len({c.check_id for c in checks}) != len(checks)
            or any(c.config_revision_id != ref for c in checks)
            or (
                ref in output["selections"].values()
                and not all(c.independently_supported for c in hard)
            )
            or (case.outcome.kind == "abstain" and not any(c.proven_failure for c in hard))
        ):
            raise ValueError("Missing or contradictory engineering checks")


def _expected_smoke(manifest):
    case = next((c for c in build_anchor_suite().cases if c.case_id == manifest["case_id"]), None)
    if case is None or case.case_id not in SMOKE or case.split_id != "development":
        raise ValueError("Unknown development case")
    expected = dict(
        schema_version="1.0",
        family=case.family_id,
        split=case.split_id,
        reference_hash=canonical_hash(case),
        parser_version=PARSER_VERSION,
        weights={"match": 1, "mismatch": -1, "unknown": 0},
        row_limit=SMOKE_LIMITS[case.family_id],
        planner_version="bounded-selection-v1",
        comparator_version=FIELD_VERSION,
        validator_version=VALIDATOR_VERSION,
        search_budget=SearchBudget().model_dump(),
        preparation_limit=500,
        cache="off",
    )
    if canonical_hash(expected) != canonical_hash({k: manifest[k] for k in expected}):
        raise ValueError("Changed reference or protocol settings")
    return case


def validate_pair(record):
    """Fail closed on missing policies, changed pins, differing hits or an expanded replay."""
    try:
        measured_result(record)
        manifest = record["manifest"]
        case = _expected_smoke(manifest)
        discovery = record["discovery"]
        if (
            record["case_id"] != manifest["case_id"]
            or set(discovery) != set(POLICIES)
            or set(record["traces"]) != set(POLICIES)
            or manifest["mode"] != "disabled"
        ):
            raise ValueError("Unpaired experiment")
        for policy, output in discovery.items():
            _check_result(case, output)
            doc = record["traces"][policy]
            trace = DiscoveryTrace.model_validate_json(canonical_json(doc))
            if (
                trace.policy != policy
                or trace.order_snapshot_id != manifest["order_snapshot_id"]
                or trace.index_version != manifest["index"]
                or trace.scoring_version != manifest["scoring"]
                or output["policy"] != policy
                or canonical_hash(trace) != output["trace_hash"]
                or canonical_hash(trace.queries) != output["row_hit_hash"]
                or trace.order_content_hash != manifest["order_hash"]
                or output["order_hash"] != manifest["order_hash"]
                or trace.knowledge_snapshot_id != manifest["knowledge_snapshot_id"]
                or output["knowledge_snapshot_id"] != manifest["knowledge_snapshot_id"]
                or list(trace.raw_revision_ids) != output["raw_ids"]
                or list(trace.expanded_revision_ids) != output["expanded_ids"]
                or trace.row_limit != manifest["row_limit"]
                or output["resources"]["model_calls"] != 0
            ):
                raise ValueError("Discovery identity or budget changed")
        row = discovery["row"]
        if any(output["checks"] != row["checks"] for output in discovery.values()):
            raise ValueError("Discovery policies disagree on identical candidate checks")
        if row["trace_hash"] != manifest["raw_artifact_hash"]:
            raise ValueError("Unpinned row artifact")
        checked = record["fixed"]["checked"]
        score = record["fixed"]["score_only"]
        _check_result(case, checked, fixed=True)
        trace = DiscoveryTrace.model_validate_json(canonical_json(record["traces"]["row"]))
        replayed = score_only(trace, case)
        replayed.pop("elapsed_ms")
        if canonical_hash({k: score[k] for k in replayed}) != canonical_hash(replayed):
            raise ValueError("Incorrect signed-score replay")
        if (
            score["hard_failures"] != _hard_failures(score, checked)
            or checked["checks"] != {k: row["checks"][k] for k in row["raw_ids"]}
            or not set(checked["checks"]) <= set(row["raw_ids"])
            or checked["approval_eligible"]
            or checked["policy"] != "row"
            or checked["raw_ids"] != row["raw_ids"]
            or checked["expanded_ids"] != row["expanded_ids"]
            or checked["missing_ids"] != sorted(set(row["checked_ids"]) - set(row["raw_ids"]))
            or checked["trace_hash"] != row["trace_hash"]
            or checked["missing_ids"] != score["missing_ids"]
            or "REPLAY_ONLY" not in checked["issues"]
        ):
            raise ValueError("Invalid fixed candidate scope")
        for arm in (checked, score):
            if (
                arm["row_hit_hash"] != row["row_hit_hash"]
                or arm["pool"] != row["raw_ids"]
                or arm["order_hash"] != row["order_hash"]
                or arm["knowledge_snapshot_id"] != row["knowledge_snapshot_id"]
                or not set(arm["selections"].values()) <= set(arm["pool"])
            ):
                raise ValueError("Row replay changed identity or pool")
    except (KeyError, TypeError) as exc:
        raise ValueError("Missing paired case data") from exc


def measured_result(record):
    """Comparable domain output, omitting only the five wall-clock observations."""
    from math import isfinite

    result = _json(record)
    measured = [v["resources"] for v in result["discovery"].values()]
    measured += [result["fixed"]["checked"]["resources"], result["fixed"]["score_only"]]
    for resource in measured:
        ms = resource.pop("elapsed_ms", None)
        if type(ms) not in (float, int) or not isfinite(ms) or ms < 0:
            raise ValueError("Invalid measurement")
    return canonical_json(result)


def _summary(records):
    lines = [
        "# M1 paired smoke report",
        "",
        "Development orders only. All comparisons ran locally with zero model calls.",
        "The checked discovery runs complete known families. The separate fixed replay",
        "shares the raw shortlist and cannot issue an approval.",
        "",
        "| Case | Row | Function | Hybrid | Raw pool | Missing | Score-only | Checked replay |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in records:
        score = r["fixed"]["score_only"]
        checked = r["fixed"]["checked"]
        cells = [
            r["case_id"],
            *("Pass" if r["discovery"][p]["matches_reference"] else "Fail" for p in POLICIES),
            ", ".join(score["pool"]) or "Empty",
            ", ".join(score["missing_ids"]) or "None",
            ", ".join(score["selections"].values()) or "Abstain",
            ", ".join(checked["selections"].values()) or "Abstain",
        ]
        lines.append("| " + " | ".join(cells) + " |")
    denominator = len(records)
    lines += ["", "## Measured results", ""]
    for p in POLICIES:
        results = [r["discovery"][p] for r in records]
        elapsed = sum(t["resources"]["elapsed_ms"] for t in results)
        passed = sum(t["matches_reference"] for t in results)
        lines.append(
            f"- {p.capitalize()} matched {passed}/{denominator} reference outcomes "
            f"in {elapsed / 1000:.3f} seconds across these orders."
        )
    scores = [r["fixed"]["score_only"] for r in records]
    wrong = sum(s["wrong_selection"] for s in scores)
    missed = sum(s["missed_abstention"] for s in scores)
    lines += [
        f"- Score-only replay proposed a wrong choice on {wrong}/{denominator} orders "
        f"and missed {missed}/2 required abstentions.",
        "",
        "The three-table shelf control loses its compatible revision at cutoff one.",
        "Family completion restores it. The positive beacon variant gives GLINT.1 two",
        "points even though it fails required reset behavior. SHADE.1 fails mechanism.",
        "The two alternatives share a single function slot and cannot be combined.",
        "",
        "The checked outcomes cover the reference scope. Undeclared functions elsewhere",
        "in these narrow orders still need review before approval. Review time and",
        "corrections were not measured. Retain function discovery as the default.",
        "This smoke test supplies no held-out estimate or adoption decision.",
        "",
    ]
    return "\n".join(lines)


def run_smoke(bundle, knowledge, output):
    if output.exists() or output.is_symlink():
        raise FileExistsError("Choose a new paired output directory")
    inputs = json.loads((bundle / "manifest.json").read_bytes())["files"]
    folders = {
        e["business_revision"]: (bundle / e["path"]).parent for e in inputs if e["role"] == "logic"
    }
    cases = {c.case_id: c for c in build_anchor_suite().cases if c.split_id == "development"}
    records = []
    for key in SMOKE:
        case = cases[key]
        directory = folders[case.order_id]
        if directory.parent != bundle / "orders":
            raise ValueError("Unexpected order path")
        records.append(
            paired_case(
                case,
                load_native_order(directory, knowledge),
                knowledge,
                SMOKE_LIMITS[case.family_id],
            )
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        folder = Path(staging) / "report"
        folder.mkdir()
        files = {}
        for record in records:
            name = record["case_id"] + ".json"
            data = canonical_json(record) + b"\n"
            (folder / name).write_bytes(data)
            files[name] = "sha256:" + hashlib.sha256(data).hexdigest()
        summary = _summary(records).encode()
        (folder / "summary.md").write_bytes(summary)
        files["summary.md"] = "sha256:" + hashlib.sha256(summary).hexdigest()
        manifest = dict(
            split="development",
            cases=SMOKE,
            default_policy="function",
            model_calls=0,
            files=files,
            knowledge_snapshot_id=knowledge.snapshot_id,
        )
        (folder / "manifest.json").write_bytes(canonical_json(manifest) + b"\n")
        folder.rename(output)
    if not all(r["matches_reference"] for rec in records for r in rec["discovery"].values()):
        raise ValueError("Checked smoke gate failed. Inspect the recorded cases.")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--split", choices=("dev", "development", "study-dev", "validation"), default="dev"
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.split in {"study-dev", "validation"}:
        from evals.runners.study import run_paired

        return run_paired("development" if args.split == "study-dev" else args.split, args.output)
    if args.output is None:
        parser.error("--output is required for the M1 smoke run")
    with TemporaryDirectory() as temp:
        directory = Path(temp) / "native"
        render_demo(directory)
        src = directory / "knowledge"
        knowledge = compile_knowledge(
            KnowledgeInputs.model_validate_json((src / "knowledge-inputs.json").read_bytes()),
            directory=src,
        ).validated_snapshot()
        run_smoke(directory, knowledge, args.output)
    print(args.output / "summary.md")


if __name__ == "__main__":
    main()
