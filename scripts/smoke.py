"""Run the synthetic review demonstration or reprint an existing approval after restore."""

import argparse
import json
import sys
from pathlib import Path
from time import monotonic
from uuid import uuid4

import httpx

from busconfig.domain.contracts import (
    Approval,
    DecisionPayload,
    OrderEvidenceContext,
    ValidationReport,
)
from busconfig.domain.serialization import canonical_hash, canonical_json
from scripts.demo_api import (
    SmokeFailure,
    digest,
    identity,
    json_object,
    read_demo,
    read_file,
    release,
    require,
    require_fields,
    reviewer,
    start,
)
from scripts.demo_workbook import download

SCHEMA = "busconfig-smoke-v1"
CASES = {
    "E01": ("F-LEVEL", "PROPOSED", {"DEMAND_UNDETERMINED"}),
    "M35-r1": (
        "F-BEACON",
        "CONFLICT",
        {"SAME_FUNCTION_COMPOSITION_FORBIDDEN", "UNCOVERED_REQUIREMENT"},
    ),
    "E19": ("F-LEVEL", "CONFLICT", {"SOURCE_CONFLICT"}),
    "review-tag": ("F-TAG", "AMBIGUOUS_CHOICE", {"AMBIGUOUS_CHOICE"}),
}


def source_hashes(decision):
    values = {d["document_id"]: d["byte_hash"] for d in decision["documents"]}
    require(len(values) == len(decision["documents"]), "duplicate document identity")
    return values


def report_binding(decision):
    report = ValidationReport.model_validate_json(canonical_json(decision["report"]))
    require_fields(
        decision,
        decision_revision_id=report.decision_revision_id,
        payload_hash=report.payload_hash,
        validation_hash=report.report_hash,
        approval_eligible=report.approval_eligible,
    )
    if report.approval_eligible:
        # This demo has no issues after the reviewer resolves the tie. Only then does
        # the API's merged issue view reproduce the payload's original issue list.
        require_fields(decision, issues=[])
        payload = {field: decision[field] for field in DecisionPayload.model_fields}
        require(canonical_hash(payload) == decision["payload_hash"], "decision payload mismatch")


def source_reference(detail, target, value, role, cell):
    """Follow a resolved fact back through a current native assertion to the uploaded cell."""
    facts = [f for f in detail["facts"] if f["property"] == target]
    require(len(facts) == 1, "expected a unique scoped fact")
    fact = facts[0]
    if fact["value_state"] == "CONFLICT":
        require_fields(fact, value=None)
    else:
        require_fields(fact, value_state="KNOWN", value=value)
    (document,) = [d for d in detail["documents"] if d["role"] == role]
    context = detail["packet"]["context"]
    for assertion in context["assertions"]:
        if assertion["assertion_id"] not in fact["assertion_ids"]:
            continue
        if canonical_json(assertion["value"]) != canonical_json(value):
            continue
        require_fields(
            assertion,
            property=target,
            origin="NATIVE_DOCUMENT",
            statement_scope="CURRENT_ORDER",
            value_state="KNOWN",
        )
        for block in detail["evidence"]:
            if block["block_id"] not in assertion["source_block_ids"]:
                continue
            locator = block["locator"]
            if locator["sheet"] == role and locator["cells"] == [cell]:
                require_fields(
                    block,
                    document_id=document["document_id"],
                    document_hash=document["byte_hash"],
                    effective_status="CURRENT",
                )
                require(block["raw_text"].strip(), "missing native excerpt")
                return dict(
                    target=target,
                    fact_id=fact["fact_id"],
                    value=value,
                    assertion_id=assertion["assertion_id"],
                    block_id=block["block_id"],
                    document_id=document["document_id"],
                    business_revision=document["business_revision"],
                    location=role + "!" + cell,
                    scope=assertion["statement_scope"],
                )
    raise SmokeFailure("missing native assertion or wrong current source")


def comparison(detail, reference, option, expected, outcome):
    checks = detail["differences"] + detail["excluded_checks"].get(option, [])
    (check,) = [
        c
        for c in checks
        if c["config_revision_id"] == option and c["operands"]["target"] == reference["target"]
    ]
    require_fields(check, outcome=outcome, method="EXACT_FIELD")
    require_fields(check["operands"], order_value=reference["value"], candidate_value=expected)
    require(
        {reference["fact_id"], reference["assertion_id"]} <= set(check["evidence_ids"]),
        "comparison detached from native source",
    )


def inspect_case(name, decision, detail):
    function, resolution, expected_issues = CASES[name]
    selections = {"F-LEVEL": "LEVEL-A.1"} if name == "E01" else {}
    require_fields(decision, selections=selections)
    require_fields(
        detail,
        function_id=function,
        order_id=decision["order_id"],
        decision_revision_id=decision["decision_revision_id"],
        current=True,
        knowledge_snapshot_id=decision["knowledge_snapshot_id"],
        documents=decision["documents"],
        selected=selections.get(function),
    )
    context = detail["packet"]["context"]
    OrderEvidenceContext.model_validate_json(canonical_json(context))
    require_fields(
        context,
        source_documents=detail["documents"],
        source_blocks=detail["evidence"],
        facts=detail["facts"],
        function_id=function,
        knowledge_snapshot_id=decision["knowledge_snapshot_id"],
    )
    require_fields(detail["assessment"], demand_state="REQUIRED", resolution=resolution)
    assessments = {a["function_id"]: a for a in decision["assessments"]}
    require(
        len(assessments) == len(decision["assessments"]) == 5
        and assessments.pop(function) == detail["assessment"],
        "invalid function inventory",
    )
    for other in assessments.values():
        require_fields(
            other,
            demand_state="NOT_REQUIRED" if name == "review-tag" else "UNDETERMINED",
            resolution="EXCLUDED" if name == "review-tag" else "NEEDS_EVIDENCE",
        )
    blockers = {
        item["code"] for item in decision["report"]["issues"] if item["severity"] == "BLOCKING"
    }
    require(expected_issues <= blockers, "expected blocking issue absent")
    eligible = {c["config_revision_id"] for c in detail["candidates"] if c["eligible"]}
    evidence = []

    def source(*args):
        ref = source_reference(detail, *args)
        evidence.append(ref)
        return ref

    if name == "E01":
        require(eligible == {"LEVEL-A.1"}, "unexpected match")
        for target, value in (
            ("binding", "DIAL-A"),
            ("mechanism", "momentary"),
            ("sequence", [0, 2, 5, 0]),
            ("awake_step", True),
            ("ignore_asleep", True),
        ):
            comparison(detail, source(target, value, "logic", "B4"), "LEVEL-A.1", value, "PASS")
    elif name == "M35-r1":
        require(not eligible, "complementary alternatives must remain unselected")
        mechanism = source("mechanism", "momentary", "logic", "B7")
        reset = source("resets_on_clear", True, "logic", "C7")
        comparison(detail, mechanism, "GLINT.1", "momentary", "PASS")
        comparison(detail, reset, "GLINT.1", False, "FAIL")
        comparison(detail, mechanism, "SHADE.1", "latching", "FAIL")
        comparison(detail, reset, "SHADE.1", True, "PASS")
    elif name == "E19":
        require(not eligible, "source disagreement was overridden")
        source("binding", "DIAL-A", "logic", "B4")
        source("binding", "DIAL-B", "pins", "B4")
        (conflict,) = [f for f in detail["facts"] if f["property"] == "binding"]
        refs = {r["assertion_id"] for r in evidence}
        require(
            len(refs) == 2 and refs == set(conflict["assertion_ids"]), "lost competing assertion"
        )
        require_fields(conflict, value_state="CONFLICT")
    else:
        require(eligible == {"INK.2", "WAX.1"}, "expected two eligible alternatives")
        socket = source("socket", "chalk", "trim", "C4")
        enabled = source("while_enabled", True, "logic", "B4")
        comparison(detail, socket, "INK.1", "slate", "FAIL")
        for option in eligible:
            comparison(detail, socket, option, "chalk", "PASS")
            comparison(detail, enabled, option, True, "PASS")
    return dict(issue_codes=sorted(blockers), evidence=evidence, eligible=sorted(eligible))


def approval_request(decision):
    return dict(
        expected_generation=decision["input_generation"],
        payload_hash=decision["payload_hash"],
        validation_hash=decision["validation_hash"],
        reason="Checked the synthetic order",
    )


def scenarios(api, pin, inputs):
    results = {}
    prefix = "M4-" + uuid4().hex[:12] + "-"
    for name, (function, _, _) in CASES.items():
        run, decision = start(api, prefix + name, pin, name, inputs[name])
        report_binding(decision)
        revision = decision["decision_revision_id"]
        path = "/decisions/" + revision
        detail = api.get(f"{path}/functions/{function}")
        checks = inspect_case(name, decision, detail)
        blocked = api.post(path + "/approvals", approval_request(decision), 409)
        require_fields(blocked, code="APPROVAL_BLOCKED")
        results[name] = dict(
            order_id=decision["order_id"],
            revision_id=revision,
            run_id=run["run_id"],
            status=run["status"],
            stages=[a["stage"] for a in run["attempts"]],
            model_pin=run["model_pin"],
            source_hashes=source_hashes(decision),
            selections=decision["selections"],
            approval_rejection=blocked["code"],
            **checks,
        )
        if name == "review-tag":
            review = decision
    return results, review


def verify_current(api, decision):
    order = api.get("/orders/" + identity(decision["order_id"]))
    require_fields(
        order,
        order_id=decision["order_id"],
        input_generation=1,
        working_revision_id=decision["decision_revision_id"],
        current_revision_id=decision["decision_revision_id"],
        documents=decision["documents"],
        knowledge_snapshot_id=decision["knowledge_snapshot_id"],
        current_approval=decision["approval"],
    )


def replace(api, parent, option):
    path = "/orders/" + identity(parent["order_id"]) + "/functions/F-TAG/selection"
    base = parent["decision_revision_id"]
    command = dict(
        expected_generation=1,
        expected_decision_revision_id=base,
        config_revision_id=option,
        reason="Reviewed the chalk socket and driver options",
    )
    choice = {"F-TAG": option}
    impact = api.post(path + "/preview", command)
    require_fields(impact, before=parent["selections"], after=choice, approval_eligible=True)
    verify_current(api, parent)
    child = api.request("PUT", path, json=command)
    require_fields(child, selections=choice, input_generation=1, impact=impact)
    require("F-TAG" in child["affected_function_ids"], "missing selection impact")
    revision = identity(child["decision_revision_id"])
    result = api.get("/decisions/" + revision)
    require_fields(
        result,
        decision_revision_id=revision,
        state="REVIEW_READY",
        current=True,
        approval_eligible=True,
        can_approve=True,
        approval=None,
        parent_revision_id=base,
        order_id=parent["order_id"],
        knowledge_snapshot_id=parent["knowledge_snapshot_id"],
        input_generation=1,
        documents=parent["documents"],
        selections=choice,
        payload_hash=child["payload_hash"],
    )
    report_binding(result)
    require(
        all(
            result[k] != parent[k]
            for k in ("decision_revision_id", "payload_hash", "validation_hash")
        ),
        "a changed choice needs a new decision and fresh validation",
    )
    verify_current(api, result)
    return result


def approved(api, decision, knowledge, choice):
    require_fields(
        decision,
        state="APPROVED",
        current=True,
        can_approve=False,
        approval_eligible=True,
        input_generation=1,
        knowledge_snapshot_id=knowledge["snapshot_id"],
        selections={"F-TAG": choice},
    )
    report_binding(decision)
    verify_current(api, decision)
    Approval.model_validate_json(canonical_json(decision["approval"]))
    (choice_record,) = decision["review"]["choices"]
    require_fields(
        choice_record,
        function_id="F-TAG",
        config_revision_id=choice,
        reviewer="reviewer",
        source_revision_id=decision["parent_revision_id"],
        previous_revision_id="INK.2" if choice == "WAX.1" else None,
    )
    require_fields(
        decision["approval"],
        reviewer="reviewer",
        decision_revision_id=decision["decision_revision_id"],
        payload_hash=decision["payload_hash"],
        validation_hash=decision["validation_hash"],
    )
    return dict(
        order_id=decision["order_id"],
        revision_id=decision["decision_revision_id"],
        parent_revision_id=decision["parent_revision_id"],
        input_generation=1,
        order_snapshot_id=decision["order_snapshot_id"],
        selections=decision["selections"],
        payload_hash=decision["payload_hash"],
        validation_hash=decision["validation_hash"],
        approval=decision["approval"],
        source_hashes=source_hashes(decision),
        knowledge_import_id=knowledge["import_id"],
        knowledge_snapshot_id=knowledge["snapshot_id"],
        knowledge_hashes=knowledge["inventory"],
    )


def sign(api, decision):
    path = "/decisions/" + identity(decision["decision_revision_id"])
    receipt = api.post(path + "/approvals", approval_request(decision))
    result = api.get(path)
    require_fields(
        result,
        decision_revision_id=decision["decision_revision_id"],
        order_id=decision["order_id"],
        payload_hash=decision["payload_hash"],
        validation_hash=decision["validation_hash"],
        documents=decision["documents"],
    )
    require(
        receipt == {**result["approval"], "input_generation": 1, "affected_function_ids": []},
        "approval receipt mismatch",
    )
    return result


def demo(api, root):
    knowledge_files, inputs = read_demo(root)
    knowledge = release(api, knowledge_files)
    cases, parent = scenarios(api, knowledge["snapshot_id"], inputs)
    first = sign(api, replace(api, parent, "INK.2"))
    previous = approved(api, first, knowledge, "INK.2")
    first_job, _ = download(api, first, knowledge)

    revised = replace(api, first, "WAX.1")
    prior = "/decisions/" + first["decision_revision_id"]
    stale = api.post(prior + "/approvals", approval_request(first), 409)
    require_fields(stale, code="STALE_REVISION")
    invalid = {**approval_request(revised), "validation_hash": first["validation_hash"]}
    blocked = api.post("/decisions/" + revised["decision_revision_id"] + "/approvals", invalid, 409)
    require_fields(blocked, code="STALE_VALIDATION")
    verify_current(api, revised)
    final = sign(api, revised)
    receipt = approved(api, final, knowledge, "WAX.1")
    job, content = download(api, final, knowledge)
    require_fields(
        api.get(prior),
        current=False,
        state="SUPERSEDED",
        approval=first["approval"],
        selections=first["selections"],
    )
    require_fields(
        api.get("/exports/" + first_job["export_id"]),
        current=False,
        status="READY",
        manifest_hash=first_job["manifest_hash"],
    )
    history = dict(**previous, **first_job, rejections=[stale["code"], blocked["code"]])
    return dict(mode="demo", **receipt, **job, scenarios=cases, history=history), content


def reproduce(api, path):
    # Use only the restored receipts. No source upload, run, approval or model path is needed.
    previous = json_object(read_file(path))
    require_fields(previous, schema=SCHEMA)
    require(previous["mode"] in ("demo", "reproduce"), "unsupported smoke report")
    decision = api.get("/decisions/" + identity(previous["revision_id"]))
    knowledge = api.get("/knowledge/imports/" + identity(previous["knowledge_import_id"]))
    receipt = approved(api, decision, knowledge, "WAX.1")
    require_fields(previous, **receipt)
    original, _ = download(api, decision, knowledge, previous=previous)
    job, content = download(api, decision, knowledge)
    require(job["export_id"] != original["export_id"], "reused an existing export job")
    # The receipt includes the content hash and object name, but no job ID.
    # Compare all typed cells, including the signature and versions, independently of ZIP dates.
    require_fields(
        job,
        sheet_hashes=original["sheet_hashes"],
        workbook_semantic_hash=original["workbook_semantic_hash"],
    )
    verify_current(api, decision)
    return dict(
        mode="reproduce", previous_export_id=original["export_id"], **receipt, **job
    ), content


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument(
        "--input", type=Path, required=True, help="Rendered review directory (demo only)"
    )
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--reproduce", type=Path, help="Read an existing report and reprint after restore"
    )
    args = parser.parse_args(argv)
    start_time = monotonic()
    output = args.output
    workbook = output.parent / "approved.xlsx"
    try:
        require(
            output.suffix == ".json"
            and output.parent.is_dir()
            and all(not p.exists() and not p.is_symlink() for p in (output, workbook)),
            "choose a fresh .json report and approved.xlsx in an existing directory",
        )
        with reviewer(args.url, args.token_file) as api:
            if args.reproduce is None:
                result, data = demo(api, args.input)
            else:
                result, data = reproduce(api, args.reproduce)
        result.update(schema=SCHEMA, elapsed_seconds=round(monotonic() - start_time, 3))
        with workbook.open("xb") as stream:
            stream.write(data)
        require(
            digest(read_file(workbook)) == result["file_hash"], "saved workbook digest mismatch"
        )
        with output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
    except SmokeFailure as exc:
        print(f"Smoke check failed. {exc}", file=sys.stderr)
    except httpx.HTTPError:
        print("Smoke check failed. Check API availability and timeouts.", file=sys.stderr)
    except OSError:
        print("Smoke check failed. Check local input and output files.", file=sys.stderr)
    except Exception as exc:
        print(
            f"Smoke check failed. Invalid demo data or service response ({type(exc).__name__}).",
            file=sys.stderr,
        )
    else:
        print("Verified synthetic approval and five-sheet workbook.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
