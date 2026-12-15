"""Keep losing branches, residual links and native file labels usable offline."""

import json

from busconfig.orders.native import load_native_order
from tests.http_cases import start
from tests.integration.test_workbook_export import produce
from tests.review_cases import start_order


def test_failed_combination_is_separate_from_current_issues(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M41-r1"))
    rows, evidence, issues, _, _ = produce(repo, rev, tmp_path / "alternatives.xlsx")
    results = {r["config_revision_id"]: r for r in rows}
    assert results["DC.1"]["selected"] and results["STORE.1"]["selected"]
    assert not results["SEND.1"]["selected"]
    (branch,) = [e for e in evidence if e["entry_kind"] == "REJECTED_BRANCH"]
    assert branch["outcome"] == "REJECTED" and branch["reason"] == "DEPENDENCY_CONFLICT"
    assert branch["target"] == "F-LAMP"
    assert json.loads(branch["candidate_value"]) == [
        {"function_id": "F-LAMP", "config_revision_id": "DC.1"},
        {"function_id": "F-CALL", "config_revision_id": "SEND.1"},
    ]
    assert not any(i["code"] == "DEPENDENCY_CONFLICT" for i in issues)
    definitions = {
        e["config_revision_id"]: e["evidence_key"]
        for e in evidence
        if e["entry_kind"] == "DEFINITION"
    }
    assert set(branch["evidence_keys"].split()) == {definitions["DC.1"], definitions["SEND.1"]}
    for cid in ("SEND.1", "DC.1"):
        assert branch["evidence_key"] in results[cid]["evidence_keys"].split()
    assert branch["evidence_key"] not in results["STORE.1"]["evidence_keys"].split()
    for term in ("DEPENDENCY_CONFLICT", "DC.1", "SEND.1", "F-LAMP"):
        assert term in results["SEND.1"]["decision_summary"]
    assert "DEPENDENCY_CONFLICT" not in results["DC.1"]["decision_summary"]


def test_display_only_unknown_is_visible_but_not_a_critical_difference(
    db, release, load_case, tmp_path
):
    repo, rev = start_order(db, release, load_case("M41-r1"))
    rows, evidence, *_ = produce(repo, rev, tmp_path / "display.xlsx")
    assert any(
        e["target"] == "emit_delay_ms" and e["role"] == "DISPLAY_ONLY" and e["outcome"] == "UNKNOWN"
        for e in evidence
    )
    results = {r["config_revision_id"]: r for r in rows}
    for cid in ("SEND.1", "DC.1", "STORE.1"):
        assert not results[cid]["critical_differences"]
    assert "steady_supply" in results["PULSE.1"]["critical_differences"]


def test_empty_rejected_choice_list_is_still_explainable(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M35-r1"))
    rows, evidence, *_ = produce(repo, rev, tmp_path / "gap.xlsx")
    (branch,) = [e for e in evidence if e["entry_kind"] == "REJECTED_BRANCH"]
    assert branch["candidate_value"] == "[]" and branch["target"] == "F-BEACON"
    assert "SAME_FUNCTION_COMPOSITION_FORBIDDEN" in branch["reason"]
    assert not branch["evidence_keys"]
    for row in rows:
        if row["function_id"] == "F-BEACON":
            assert not row["selected"] and branch["evidence_key"] in row["evidence_keys"].split()


def test_residual_issues_and_results_share_only_the_known_owner(
    db, release, review_bundle, tmp_path
):
    order = load_native_order(review_bundle / "orders" / "review-manual", release)
    repo, rev = start_order(db, release, order)
    rows, evidence, issues, coverage, _ = produce(repo, rev, tmp_path / "unparsed.xlsx")
    (residual,) = [r for r in coverage if r["entry_kind"] == "RESIDUAL"]
    assert residual["source_locator"] == "logic!B4 [77,116)"
    assert residual["function_id"] == "F-TAG"
    clause = next(
        r
        for r in evidence
        if r["entry_kind"] == "CLAUSE" and r["source_locator"] == residual["source_locator"]
    )
    assert clause["evidence_key"] in residual["evidence_keys"].split()
    local = [r for r in issues if r["resolution_target"] == clause["record_id"]]
    assert {r["code"] for r in local} == {"UNPARSED_REQUIREMENT", "RESIDUAL_DEMAND"}
    keys = {r["issue_key"] for r in local}
    assert all(r["function_id"] == "F-TAG" for r in local)
    assert set(residual["issue_keys"].split()) == keys
    for row in rows:
        attached = set((row["issue_keys"] or "").split()) & keys
        assert attached == (keys if row["function_id"] == "F-TAG" else set())


def test_manifest_pairs_native_filename_and_document_id(site, release, review_bundle, tmp_path):
    info = start(site, release, review_bundle, "complete")
    repo = site.runner.repo
    rev = repo.revision(info["decision_revision_id"])
    _, evidence, _, _, meta = produce(repo, rev, tmp_path / "names.xlsx")
    documents = {}
    for record in meta:
        if record["section"].startswith("Document "):
            documents.setdefault(record["section"], {})[record["key"]] = record["value"]
    by_id = {d["document_id"]: d["original_filename"] for d in documents.values()}
    sources = [r for r in evidence if r["entry_kind"] == "DOCUMENT"]
    assert {by_id[r["document_id"]] for r in sources} == {
        "合成记录 · logic.xlsx",
        "合成记录 · trim.xlsx",
    }
    assert len(by_id) == len(sources) + 4
    assert all("/" not in n and "\\" not in n for n in by_id.values())


def test_unmapped_residual_keeps_issue_links_without_borrowing_an_owner(
    db, release, native_bundle, tmp_path
):
    from tests.integration.test_native_demo import mutate_native

    def orphan(sheet, _):
        sheet.append((None, True, None, "trim desk"))

    mutate_native(native_bundle, tmp_path, "complete", "trim", orphan)
    order = load_native_order(tmp_path / "orders" / "complete", release)
    (residual,) = order.residual_demands
    assert not residual.function_id
    repo, rev = start_order(db, release, order)
    rows, _, issues, coverage, _ = produce(repo, rev, tmp_path / "no-owner.xlsx")
    (entry,) = [r for r in coverage if r["entry_kind"] == "RESIDUAL"]
    affected = [i for i in issues if i["resolution_target"] == residual.clause_id]
    assert not entry["function_id"] and affected and not any(i["function_id"] for i in affected)
    keys = {i["issue_key"] for i in affected}
    assert set(entry["issue_keys"].split()) == keys
    assert all(keys.isdisjoint((r["issue_keys"] or "").split()) for r in rows)
