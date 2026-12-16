"""Current source authority and row-level original evidence at the review boundary."""

from contextlib import contextmanager

import pytest

from busconfig.orders import mica, native
from tests.integration.test_export_api import approve_request
from tests.integration.test_link_policy_intake import _logic, _post
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_unassigned_rows import _sources


@contextmanager
def changed_registry(monkeypatch, *, move=False):
    registry = mica.reviewed_aliases()
    first, *rest = registry.aliases
    assert (first.label, first.layout_profile) == ("Shelf light", "mica-logic-v1")
    update = {"reviewer": "Synthetic second authority"}
    if move:
        update.update(function_id="F-TAG", entity_id="MICA-TAG", source_ref="SYNTHETIC-TAG")
    next_registry = registry.model_validate(
        dict(
            aliases=(first.model_copy(update=update), *rest),
            completeness_policies=registry.completeness_policies,
        )
    )
    with monkeypatch.context() as changed:
        for module in (mica, native):
            changed.setattr(module, "reviewed_aliases", lambda: next_registry)
        yield


def source_pair(folder, *, explicit=False):
    extra = "\nFUNCTION F-LEVEL REQUIRED" if explicit else ""
    return [scoped_trial(folder)[0], _logic(folder, extra)]


def _reconfirm(info, detail):
    [field] = [ref for ref, key in detail["correctable_facts"].items() if key == "mechanism"]
    return dict(
        kind="fact",
        fact_id=field,
        value="momentary",
        expected_generation=info["input_generation"],
        expected_decision_revision_id=info["decision_revision_id"],
        basis="Synthetic field record",
        reason="Confirm original mechanism",
    )


@pytest.mark.parametrize("explicit", [False, True])
def test_unsignable_alias_change_reopens_only_with_explicit_replacement(
    site, tmp_path, release, monkeypatch, explicit
):
    docs = source_pair(tmp_path, explicit=explicit)
    original, _, initial = run_sources(site, release, docs)
    assert initial["can_approve"]
    rid = initial["decision_revision_id"]
    path = "/decisions/" + rid
    with changed_registry(monkeypatch):
        info = site.get(path)
        stale = dict(
            expected_generation=1,
            payload_hash=initial["payload_hash"],
            validation_hash=initial["validation_hash"],
            reason="Review original interpretation",
        )
        assert (
            site.post(path + "/approvals", "before", stale, 409)["code"] == "REPORT_REPLAY_MISMATCH"
        )
        assert info["approval_eligible"] and not info["can_approve"] and info["state"] == "DRAFT"
        assert info["source_problem"] == "UNSUPPORTED_ORDER_CONTEXT"
        assert site.get("/orders/TRIAL")["current_approval"] is None
        refreshed = _post(site, docs, "replace", replace_all=True, parent=rid)
        assert refreshed["input_generation"] == 2
        assert site.get("/orders/TRIAL/imports/IN-1") == original
        history = site.get(path)
        assert history["state"] == "SUPERSEDED" and history["report"] == initial["report"]


def test_stale_alias_cannot_revoke_a_committed_signature(site, tmp_path, release, monkeypatch):
    _, _, info = run_sources(site, release, source_pair(tmp_path, explicit=True))
    rid = info["decision_revision_id"]
    path = "/decisions/" + rid
    detail = path + "/functions/F-LEVEL"
    answer = _reconfirm(info, site.get(detail))
    signed = approve_request(site, info)
    before = site.get("/orders/TRIAL")
    events = site.runner.repo.events("TRIAL")
    with changed_registry(monkeypatch, move=True):
        assert approve_request(site, info) == signed
        corrections = "/orders/TRIAL/clarifications"
        assert (
            site.post(corrections, "reconfirm", answer, 403, role="viewer")["code"] == "FORBIDDEN"
        )
        assert (
            site.post(corrections, "reconfirm", answer, 409)["code"] == "UNSUPPORTED_ORDER_CONTEXT"
        )
        view = site.get(path)
        assert view["state"] == "APPROVED" and view["approval"] == before["current_approval"]
        assert view["source_problem"] == "UNSUPPORTED_ORDER_CONTEXT"
        function = site.get(detail)
        assert function["review_problem"] == "UNSUPPORTED_ORDER_CONTEXT"
        assert function["fact_corrections_blocked"] and not function["correctable_facts"]
        assert not function["can_confirm_gap"]
        assert not any(item["manual_available"] for item in function["differences"])
        assert function["selected"] == "LEVEL-A.1" and function["evidence"]
        assert site.runner.repo.events("TRIAL") == events
        assert site.get("/orders/TRIAL") == before
    accepted = site.post(corrections, "reconfirm", answer)
    assert accepted["input_generation"] == 2
    with changed_registry(monkeypatch, move=True):
        assert site.post(corrections, "reconfirm", answer) == accepted
        assert approve_request(site, info) == signed
        assert not site.get("/orders/TRIAL")["current_approval"]


@pytest.mark.parametrize("choice", [None, "LEVEL-A.1"])
def test_alias_change_blocks_preview_and_selection_without_writes(
    site, release, tmp_path, monkeypatch, choice
):
    _, _, initial = run_sources(site, release, source_pair(tmp_path))
    data = dict(
        expected_generation=1,
        expected_decision_revision_id=initial["decision_revision_id"],
        config_revision_id=choice,
        reason="Review the current wiring",
    )
    path = "/orders/TRIAL/functions/F-LEVEL/selection"
    before = site.runner.repo.events("TRIAL")
    with changed_registry(monkeypatch):
        for method, url in (("POST", path + "/preview"), ("PUT", path)):
            result = site.request(method, url, 409, key="choose", json=data)
            assert result["code"] == "UNSUPPORTED_ORDER_CONTEXT"
    assert site.runner.repo.events("TRIAL") == before


@pytest.mark.parametrize("label", ["Pond-Nozzle", "F-WATER", None])
def test_residuals_reveal_only_their_own_current_row(site, release, tmp_path, label):
    docs = _sources(tmp_path, label, mixed=True, current="SHELF-X7", duplicate=True)
    _, _, decision = run_sources(site, release, docs)
    deny_signature(site, decision)
    residuals = decision["residual_demands"]
    assert len(residuals) == 2
    evidence = decision["residual_evidence"]
    assert len(evidence) == 2
    residuals = {r["clause_id"]: r for r in residuals}
    rows = set()
    for row in evidence:
        [record] = row["clauses"]
        target = record["clause"]["clause_id"]
        residual = residuals.pop(target)
        [issue] = [
            i
            for i in decision["issues"]
            if i["resolution_target"] == target and i["code"] == residual["code"]
        ]
        assert issue["issue_id"] in record["issue_ids"]
        cells = {b["locator"]["cells"][0]: b for b in row["blocks"]}
        [number] = {cell[1:] for cell in cells}
        assert set(cells) == {"A" + number, "B" + number}
        assert cells["A" + number]["raw_text"] == (label or "")
        assert cells["B" + number]["raw_text"] == "SHELF-X7"
        for block in cells.values():
            assert block["block_id"] in issue["evidence_ids"]
            assert block["document_id"] == docs[-1].document_id
            assert block["locator"]["sheet"] == "pins"
            assert block["formatting"]["statement_scope"] == "CURRENT_ORDER"
        rows.add(number)
    assert rows == {"4", "5"} and not residuals


def test_multiline_residuals_share_their_original_cells_and_retain_spans(site, release, tmp_path):
    from tests.integration.test_native_profiles import workbook

    phrase = "FUNCTION F-WATER REQUIRED\nCheck April\nCheck May"
    fields = {"Item": "F-WATER", "Control description": phrase, "Reset on CLEAR": False}
    docs = [scoped_trial(tmp_path)[0], workbook(tmp_path, "logic", fields, version="v1")]
    _, _, info = run_sources(site, release, docs)
    deny_signature(site, info)
    [evidence] = info["residual_evidence"]
    cells = {b["locator"]["cells"][0]: b for b in evidence["blocks"]}
    assert len(evidence["blocks"]) == len(cells) == 3
    assert cells["A4"]["raw_text"] == "F-WATER"
    assert cells["B4"]["raw_text"] == phrase
    assert cells["C4"]["raw_text"] == "False"
    assert len(evidence["clauses"]) == len(info["residual_demands"]) == 3
    assert {record["clause"]["raw_text"] for record in evidence["clauses"]} == set(
        phrase.splitlines()
    )
    for record in evidence["clauses"]:
        clause = record["clause"]
        assert clause["source_span"]["block_id"] == cells["B4"]["block_id"]
        span = clause["source_span"]["text_span"]
        assert phrase[span["start"] : span["end"]] == clause["raw_text"]
        assert set(record["issue_ids"]) == {
            i["issue_id"] for i in info["issues"] if i["resolution_target"] == clause["clause_id"]
        }


@pytest.mark.parametrize(
    "next_stage,signed,move",
    [
        ("INGEST", False, False),
        ("ASSESS", True, True),
        ("PLAN", False, True),
        ("VALIDATE", True, False),
        ("ATTACH", True, True),
    ],
)
def test_worker_cannot_replace_review_evidence_after_registry_drift(
    site, tmp_path, release, monkeypatch, next_stage, signed, move
):
    from busconfig.persistence.records import Conflict
    from busconfig.workflow import jobs

    docs = source_pair(tmp_path, explicit=True)
    imported, _, info = run_sources(site, release, docs)
    rid = info["decision_revision_id"]
    receipt = approve_request(site, info) if signed else None
    before = site.get("/orders/TRIAL")
    assert before["working_revision_id"] == rid
    version = jobs.execution_version()
    command = dict(
        expected_generation=1,
        expected_decision_revision_id=rid,
        knowledge_snapshot_id=release.snapshot_id,
    )
    path = "/orders/TRIAL/runs"
    run = site.post(path, "again", command, 202)
    endpoint = "/runs/" + run["run_id"]
    for stage in ("INGEST", "ASSESS", "PLAN", "VALIDATE"):
        assert site.get(endpoint)["stage"] == stage
        if stage == next_stage:
            break
        if stage == "VALIDATE":
            attempt = site.runner.claim()
            output = site.runner.process(attempt)
        else:
            assert site.runner.run_once()

    with changed_registry(monkeypatch, move=move):
        if next_stage == "ATTACH":
            with pytest.raises(Conflict, match="VERSION_MISMATCH"):
                site.runner.finish(attempt, output)
            site.runner.fail(attempt, "VERSION_MISMATCH")
        result = site.drain(run["run_id"])
        current = site.get("/orders/TRIAL")
        assert current["working_revision_id"] == rid
        assert current["current_approval"] == before["current_approval"]
        assert result["status"] == "FAILED"
        assert result["error_code"] == "VERSION_MISMATCH"
        assert result["result_revision_id"] is None
        assert jobs.execution_version() != version
        assert site.get("/orders/TRIAL/imports/IN-1") == imported
        if signed:
            assert approve_request(site, info) == receipt
    assert jobs.execution_version() == version
