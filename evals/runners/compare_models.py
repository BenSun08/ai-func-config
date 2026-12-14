"""Compare disabled M1, deterministic fixtures and explicit local Qwen on development only."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.models.client import ModelClient, ModelFailure, probe
from busconfig.models.compare import compare_family
from busconfig.models.extract import propose_links, propose_order_interpretation
from busconfig.pipeline import run_pipeline
from busconfig.settings import Settings, load_settings
from evals.runners.model_results import (
    CONTRACTS,
    arm_settings,
    experiment,
    summarize,
    validate_capture,
    validate_report,
)
from evals.runners.semantic_inputs import development_inputs


def _script(request):
    """Exercise wire formats using visible prompt inputs. Never consult references."""
    data = request.payload
    name = request.execution_settings["contract"]
    if name == CONTRACTS["extract"].name:
        readings = []
        by_ref = {c["ref"]: c for c in data["clauses"]}
        for clause in data["clauses"]:
            context = by_ref[clause.get("context_ref", clause["ref"])]
            equip = "equip" in clause["text"].lower()
            readings.append(
                dict(
                    ref=clause["ref"],
                    quote=clause["text"],
                    function_id=context["row"]["Item"] if equip else "",
                    intent="REQUIRE" if equip else "UNPARSED",
                    alternatives=[],
                )
            )
        return json.dumps({"items": readings})
    if name == CONTRACTS["link"].name:
        result = {"proposed": [], "alternatives": []}
        text = {o["ref"]: o["text"] for o in data["observations"]}
        for pair in data["pairs"]:
            words = [text.get(ref, "") for ref in pair["evidence"]]
            front = "front" in words and any("forward" in w for w in words)
            result["proposed" if front else "alternatives"].append(
                dict(pair=pair["pair"], evidence=list(pair["evidence"]))
            )
        return json.dumps(result)
    comparisons = []
    for definition in data["definitions"]:
        findings = []
        for r in data["requirements"]:
            checks = [
                c["outcome"]
                for c in definition["checks"]
                if r["requirement"] in c["requirements"] and c["role"] == "REQUIRED_CONDITION"
            ]
            outcome = (
                "DIFFERENCE"
                if "FAIL" in checks
                else ("AGREEMENT" if set(checks) == {"PASS"} else "INSUFFICIENT_EVIDENCE")
            )
            findings.append(
                dict(
                    requirement=r["requirement"],
                    outcome=outcome,
                    evidence=[r["group"], definition["group"]],
                )
            )
        advice = "SUPPORT" if definition["eligible"] else "REJECT"
        comparisons.append(
            dict(
                candidate_config_revision_id=definition["revision"],
                findings=findings,
                recommendation=advice,
            )
        )
    return json.dumps(dict(function_id=data["function_id"], comparisons=comparisons))


def _packet(case, draft):
    if case.stage == "compare":
        (packet,) = draft.preparation.packets.values()
        return packet


def _baseline(case, packet):
    # Compare only the same local labels. A passing candidate in a global
    # tie is not a selection. Unparsed text and unresolved links are open.
    if case.stage != "compare" or not packet.assessments:
        return None
    labels = {}
    for a in packet.assessments:
        if a.eligible:
            labels[a.config_revision_id] = "SUPPORT"
        elif any(c.proven_failure for c in a.checks):
            labels[a.config_revision_id] = "REJECT"
        else:
            return None
    return labels


def _advice(case, client, packet):
    order = case.order
    if case.stage == "extract":
        proposal = propose_order_interpretation(list(case.parsed), order.context, client)
        suggestion = proposal.assertions[0].property if proposal.assertions else None
    elif case.stage == "link":
        proposal = propose_links(order, order.registry, client)
        suggestion = None
        for link in proposal.proposed_links:
            suggestion = next(
                (
                    a.value
                    for a in order.assertions
                    if a.property == "Location" and a.source_block_ids[0] in link.evidence_ids
                ),
                "unknown",
            )
    else:
        proposal = compare_family(packet, client)
        suggestion = {r.candidate_config_revision_id: r.recommendation for r in proposal}
    if not client.attempts or client.attempts[-1].status != "VALID_PROPOSAL":
        raise ModelFailure(client.attempts[-1].status if client.attempts else "NO_PROPOSAL")
    return suggestion, canonical_hash(proposal)


def _run(case, knowledge, mode, settings):
    start = perf_counter()
    client = ModelClient(
        arm_settings(mode, case.name, settings), fake=_script if mode == "fake" else None
    )
    draft = run_pipeline(case.order, knowledge)
    packet = _packet(case, draft)
    suggestion = proposal_hash = error = None
    baseline_ms = round(1000 * (perf_counter() - start), 3)
    if mode == "disabled":
        suggestion = _baseline(case, packet)
        validity = "DISABLED"
    else:
        try:
            suggestion, proposal_hash = _advice(case, client, packet)
            validity = "VALID"
        except ModelFailure as failure:
            error = failure.code
            validity = "INVALID" if client.report()["calls"] else "BLOCKED"
    draft.check_binding()
    return dict(
        mode=mode,
        case=case.name,
        family=case.family,
        stage=case.stage,
        input_hash=case.input_hash,
        knowledge=knowledge.snapshot_id,
        prompt_hash=canonical_hash(CONTRACTS[case.stage].prompt),
        packet_hash=canonical_hash(packet) if packet else None,
        decision=dict(
            selection=dict(draft.plan.selections),
            eligible=draft.validation.approval_eligible,
            payload_hash=draft.decision.payload_hash,
            report_hash=draft.validation.report_hash,
            issues=sorted({i.code for i in draft.validation.issues}),
        ),
        suggestion=suggestion,
        proposal_hash=proposal_hash,
        validity=validity,
        error=error,
        telemetry=client.report(),
        baseline_ms=baseline_ms,
        wall_ms=round(1000 * (perf_counter() - start), 3),
    )


def run_cases(suite, settings, *, log=False):
    knowledge, cases = suite
    manifest = experiment(knowledge, cases, settings.model_mode == "http")
    rows = []
    for mode in manifest["modes"]:
        for case in cases:
            row = _run(case, knowledge, mode, settings)
            rows.append(row)
            if log:
                print(
                    mode,
                    case.name,
                    row["validity"],
                    row["error"] or "-",
                    row["telemetry"]["calls"],
                    row["wall_ms"],
                    flush=True,
                )
    manifest["records_hash"] = canonical_hash(rows)
    report = dict(manifest=manifest, records=rows, summary=summarize(rows))
    validate_capture(report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["dev"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", help="Only disabled and scripted arms")
    args = parser.parse_args(argv)
    try:
        if args.output.exists() or args.output.is_symlink():
            raise ValueError("Choose a fresh comparison directory")
        settings = Settings() if args.offline else load_settings()
        if not args.offline:
            if settings.model_mode != "http":
                raise ValueError("Live comparison requires explicit local HTTP configuration")
            probe(ModelClient(arm_settings("http", "probe", settings)))
        with TemporaryDirectory() as temp:
            report = run_cases(development_inputs(Path(temp)), settings, log=True)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output.parent) as stage:
            root = Path(stage)
            for name, value in report.items():
                (root / f"{name}.json").write_bytes(canonical_json(value) + b"\n")
            root.rename(args.output)
        print(json.dumps(report["summary"], sort_keys=True))
        validate_report(report, require_live=not args.offline)
        return 0
    except (OSError, ValueError) as error:
        print("Comparison failed", type(error).__name__, file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
