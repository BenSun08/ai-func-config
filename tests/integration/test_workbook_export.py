"""Reopen reports built from native inputs and actual PostgreSQL revisions."""

from hashlib import sha256

import pytest
from openpyxl import load_workbook

from busconfig.domain.contracts import ExportManifest
from busconfig.persistence.records import Conflict
from busconfig.review.service import replace_selection
from tests.integration.test_review_service import choose
from tests.review_cases import start_order

SHEETS = ["Configuration Results", "Match Evidence", "Open Issues", "Coverage", "Run Manifest"]


def read_tables(path, title, decision):
    wb = load_workbook(path)
    try:
        assert wb.sheetnames == SHEETS
        tables = {}
        for ws in wb:
            assert ws["A1"].value == title
            assert decision.decision_revision_id in ws["C2"].value
            assert ws.freeze_panes == "C6" and ws.auto_filter.ref.startswith("A5:")
            headers = [c.value for c in ws[5]]
            assert all(headers) and len(set(headers)) == len(headers)
            tables[ws.title] = [
                dict(zip(headers, row, strict=True))
                for row in ws.iter_rows(min_row=6, values_only=True)
            ]
        return tuple(tables.values())
    finally:
        wb.close()


def produce(repo, decision, path, **options):
    from busconfig.export.workbook import render_workbook

    report = repo.report(decision.decision_revision_id)
    receipt = render_workbook(decision, report, path, repo=repo, **options)
    assert isinstance(receipt, ExportManifest)
    assert receipt.file_hash == "sha256:" + sha256(path.read_bytes()).hexdigest()
    assert receipt.decision_revision_id == decision.decision_revision_id
    assert receipt.payload_hash == decision.payload_hash
    assert receipt.validation_hash == report.report_hash
    assert receipt.label == options.get("kind", "DRAFT")
    title = "DRAFT — UNRESOLVED" if receipt.label == "DRAFT" else "APPROVED"
    return read_tables(path, title, decision)


def test_all_functions_have_disposition(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("complete"))
    rows, evidence, issues, coverage, metadata = produce(repo, rev, tmp_path / "work.xlsx")
    assert not issues
    assert len(rows) == len(release.config_revisions) == 13
    assert {(r["function_id"], r["config_revision_id"]) for r in rows} == {
        (c.function_id, c.config_revision_id) for c in release.config_revisions
    }
    assert all(type(r["selected"]) is bool and r["decision_summary"] for r in rows)
    assert [r["config_revision_id"] for r in rows if r["selected"]] == ["LEVEL-A.1"]
    for row in rows:
        if row["selected"]:
            assert row["selection_state"] == row["candidate_status"] == "SELECTED"
            assert row["evidence_grade"] == "COMPLETE_SUPPORTED"
        elif row["function_id"] == "F-LEVEL":
            assert row["candidate_status"] == "FAILED_CHECK"
        else:
            assert row["candidate_status"] == "OUT_OF_SCOPE"
            assert row["demand_state"] == "NOT_REQUIRED"
    assert len(coverage) == 1 and coverage[0]["coverage_state"] == "VERIFIED"
    assert evidence and metadata


def test_explanation_uses_known_evidence(db, release, load_case, tmp_path):
    from busconfig.export.workbook import render_workbook

    repo, rev = start_order(db, release, load_case("complete"))
    _, evidence, *_ = produce(repo, rev, tmp_path / "source.xlsx")
    checks = [r for r in evidence if r["entry_kind"] == "CHECK"]
    assert any(
        r["config_revision_id"] == "LEVEL-A.1"
        and r["target"] == "binding"
        and r["outcome"] == "PASS"
        and r["method"] == "EXACT_FIELD"
        for r in checks
    )
    assert any(r["entry_kind"] == "EXCLUSION" and r["outcome"] == "FAIL" for r in evidence)
    assert any("logic!B4" in str(r["source_locator"]) for r in evidence)
    assert any("/word/document.xml#" in str(r["source_locator"]) for r in evidence)
    report = repo.report(rev.decision_revision_id)
    false_reference = report.model_copy(
        update={
            "report_id": "incorrect-reference",
            "report_hash": None,
            "evidence_ids": tuple(sorted((*report.evidence_ids, "SRC-not-a-known-source"))),
        }
    )
    invalid = repo.attach_report("DRAFT", false_reference)
    path = tmp_path / "invalid.xlsx"
    with pytest.raises(Conflict, match="UNKNOWN_EVIDENCE"):
        render_workbook(rev, invalid, path, repo=repo)
    assert not path.exists()


def test_eligible_alternative_and_human_basis(db, release, review_case, tmp_path):
    repo, base = start_order(db, release, review_case("review-tag"))
    choice = choose(base, "INK.2")
    rev = replace_selection(choice, repo)
    rows, evidence, _, _, metadata = produce(repo, rev, tmp_path / "human.xlsx")
    tag = {r["config_revision_id"]: r for r in rows if r["function_id"] == "F-TAG"}
    assert tag["INK.2"]["selected"] and tag["WAX.1"]["candidate_status"] == "NOT_CHOSEN"
    assert tag["INK.1"]["candidate_status"] == "FAILED_CHECK"
    assert any(choice.reason in str(r.values()) for r in evidence + metadata)
    assert {"linear", "switched"}.issubset({r["excerpt"] for r in evidence})


def test_composition_keeps_two_owners_and_the_derived_requirement(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M40-r1"))
    rows, evidence, _, coverage, _ = produce(repo, rev, tmp_path / "owners.xlsx")
    assert {r["config_revision_id"] for r in rows if r["selected"]} == {"SEND.1", "PULSE.1"}
    assert len(coverage) == 2
    original = next(r for r in coverage if r["entry_kind"] == "ORIGINAL")
    assert original["coverage_state"] == "VERIFIED"
    assert {"SEND.1", "PULSE.1"}.issubset(original["config_revision_ids"].splitlines())
    assert any(r["entry_kind"] == "DERIVED" for r in coverage)
    assert any("RELAY.1" in str(r.values()) for r in evidence)


def test_historical_inputs_are_no_current_choice(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M42-r2"))
    rows, evidence, *_ = produce(repo, rev, tmp_path / "parent.xlsx")
    historical = [r for r in evidence if r["entry_kind"] == "INPUT_SELECTION"]
    assert {r["config_revision_id"] for r in historical} == {"SEND.1", "PULSE.1"}
    assert all(
        r["scope"] == "HISTORICAL_REFERENCE" and "Selections!" in r["source_locator"]
        for r in historical
    )
    assert [r["config_revision_id"] for r in rows if r["selected"]] == ["STORE.1"]


@pytest.mark.parametrize(
    "name,issue,unresolved",
    [
        ("E19", "SOURCE_CONFLICT", "F-LEVEL"),
        ("review-missing", "UNKNOWN_REQUIRED_FIELD", "F-TAG"),
        ("M38-r1", "MULTIPLE_CONFIGS_FOR_FUNCTION", "F-TAG"),
    ],
)
def test_unresolved_inputs_remain_actionable(
    db, release, review_case, tmp_path, name, issue, unresolved
):
    repo, rev = start_order(db, release, review_case(name))
    rows, _, issues, _, _ = produce(repo, rev, tmp_path / "open.xlsx")
    assert any(i["code"] == issue and i["resolution_target"] and i["message"] for i in issues)
    assert not any(r["selected"] for r in rows)
    assert all(r["selection_state"] == "UNRESOLVED" for r in rows if r["function_id"] == unresolved)
    wanted = {
        i.issue_id for i in (*rev.payload.issues, *repo.report(rev.decision_revision_id).issues)
    }
    assert len(issues) == len(wanted) and wanted == {r["issue_id"] for r in issues}


def test_submitted_rows_never_collapse_into_a_choice(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M38-r1"))
    rows, ev, *_ = produce(repo, rev, tmp_path / "submission.xlsx")
    inputs = [r for r in ev if r["entry_kind"] == "INPUT_SELECTION"]
    source = repo.evidence(rev.decision_revision_id).order.context.selection_sources[0]
    assert len(inputs) == 2
    assert [(r["function_id"], r["config_revision_id"]) for r in inputs] == [
        (r.function_id, r.config_revision_id) for r in source.rows
    ]
    for i, r in enumerate(inputs, 2):
        assert r["scope"] == "SUBMITTED" and f"Submission!A{i}:C{i}" in r["source_locator"]
        assert r["document_id"] == source.document.document_id
    assert all(r["selected"] is False for r in rows)


def test_references_reach_the_pinned_documents_and_assertions(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("E19"))
    rows, ev, issues, cov, manifest = produce(repo, rev, tmp_path / "scope.xlsx")
    order = repo.evidence(rev.decision_revision_id).order
    actual = {r["record_id"]: r for r in ev if r["entry_kind"] == "ASSERTION"}
    for claim in order.assertions:
        record = actual[claim.assertion_id]
        assert (
            record["scope"] == claim.statement_scope and record["order_state"] == claim.value_state
        )
        assert record["excerpt"] == claim.raw_text or claim.raw_text == ""
        assert record["source_locator"]
    lookup = {r["evidence_key"]: r["record_id"] for r in ev if r["evidence_key"]}
    for item in issues:
        proof = next(
            i
            for i in (*rev.payload.issues, *repo.report(rev.decision_revision_id).issues)
            if i.issue_id == item["issue_id"]
        )
        assert {lookup[k] for k in (item["evidence_keys"] or "").split()} == set(proof.evidence_ids)
    assert any(r["code"] == "SOURCE_CONFLICT" and r["link_count"] >= 2 for r in issues)
    assert all(r["coverage_state"] != "VERIFIED" for r in cov)
    assert any(r["candidate_status"] == "NOT_ASSESSED" for r in rows)
    full = str(manifest)
    for doc in order.source_documents:
        assert doc.document_id in full and doc.byte_hash in full and doc.parser_version in full


def test_unconfirmed_connected_result_never_becomes_full_coverage(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M40-r1"))
    original = repo.report(rev.decision_revision_id)
    remaining = tuple(
        c
        for c in original.checks
        if not (c.method == "EVENT_TRACE" and c.config_revision_id == "PULSE.1")
    )
    assert len(remaining) == len(original.checks) - 1
    repo.attach_report(
        "DRAFT",
        original.model_copy(
            update={
                "report_id": "incomplete-connection",
                "report_hash": None,
                "checks": remaining,
                "approval_eligible": False,
            }
        ),
    )
    _, _, _, coverage, _ = produce(repo, rev, tmp_path / "partial.xlsx")
    item = next(c for c in coverage if c["entry_kind"] == "ORIGINAL")
    assert item["coverage_state"] == "PARTIAL"
    assert item["covered_revisions"] == "SEND.1"
    assert set(item["config_revision_ids"].splitlines()) == {"SEND.1", "PULSE.1"}


def test_unparsed_tail_stays_in_coverage(db, release, native_bundle, tmp_path):
    from busconfig.orders.native import load_native_order
    from tests.integration.test_native_demo import mutate_native

    suffix = " 仍需核实尾段要求。"

    def extra(sheet, _):
        sheet["B4"] = sheet["B4"].value + suffix

    mutate_native(native_bundle, tmp_path, "E01", "logic", extra)
    order = load_native_order(tmp_path / "orders" / "E01", release)
    assert len(order.residual_demands) == 1 and not order.requirements
    repo, rev = start_order(db, release, order)
    _, _, issues, coverage, _ = produce(repo, rev, tmp_path / "residual.xlsx")
    (row,) = coverage
    assert row["entry_kind"] == "RESIDUAL" and row["coverage_state"] == "UNKNOWN"
    assert row["action"].endswith(suffix.strip()) and "logic!B4" in row["source_locator"]
    assert row["extraction_status"] == "UNPARSED_REQUIREMENT"
    assert any(r["code"] == "RESIDUAL_DEMAND" for r in issues)


def test_planned_scope_and_literal_states_survive_reload(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M32-r1"))
    _, evidence, *_ = produce(repo, rev, tmp_path / "planned.xlsx")
    data = {
        (r["target"], r["scope"], r["excerpt"]) for r in evidence if r["entry_kind"] == "ASSERTION"
    }
    assert ("Prior order connection", "HISTORICAL_REFERENCE", "DIAL-B") in data
    assert ("Planned use", "PLANNED_USE", "spare input") in data
    attributes = {
        (r["config_revision_id"], r["target"]): r["candidate_value"]
        for r in evidence
        if r["entry_kind"] == "ATTRIBUTE"
    }
    assert attributes["GLINT.1", "resets_on_clear"] == "false"
    assert attributes["SEND.1", "emit_delay_ms"] == "0"
    assert any(r["order_state"] == "MISSING" and r["order_value"] == "null" for r in evidence)
