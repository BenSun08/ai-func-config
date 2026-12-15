"""Manual conclusions about one subject cannot compete after a software rollback."""

import pytest

from busconfig.persistence.repository import PostgresRepository
from busconfig.validation import candidate
from busconfig.workflow.runner import Runner
from tests.http_cases import upload
from tests.integration.test_export_api import approve_request, export_request


def _restart(site):
    site.runner = Runner(PostgresRepository(site.runner.repo.db), site.runner.store)
    site.app.state.runner = site.runner


def _run(site, release, generation, parent=None):
    run = site.post(
        "/orders/TRIAL/runs",
        f"run-{generation}-{parent}",
        dict(
            expected_generation=generation,
            expected_decision_revision_id=parent,
            knowledge_snapshot_id=release.snapshot_id,
        ),
        202,
    )
    result = site.drain(run["run_id"])
    assert result["result_revision_id"]
    return site.get("/decisions/" + result["result_revision_id"])


def _check(site, info):
    packet = site.get(f"/decisions/{info['decision_revision_id']}/functions/F-TAG")
    return next(
        c
        for c in packet["differences"]
        if c["config_revision_id"] == "INK.1"
        and c["method"] == "MANUAL_REVIEW"
        and c["instance_id"]
    )


def _submit(site, info, verdict, *, status=200, prior_hash=None):
    check = _check(site, info)
    generation = info["input_generation"]
    return site.post(
        "/orders/TRIAL/clarifications",
        f"manual-{generation}",
        dict(
            kind="manual",
            expected_generation=generation,
            expected_decision_revision_id=info["decision_revision_id"],
            config_revision_id="INK.1",
            check_id=check["check_id"],
            expected_check_hash=prior_hash or check["check_hash"],
            conclusion=verdict,
            reason="Synthetic bench test",
            tested_scope=f"Button transitions on one tag, run {generation}",
            basis=f"Bench report {generation}: {verdict}",
        ),
        status,
    )


def _create(site, release, review_bundle):
    site.runner.repo.install(release)
    site.post(
        "/orders",
        "new",
        dict(
            order_id="TRIAL",
            schema_version="1.0",
            knowledge_snapshot_id=release.snapshot_id,
            context={"signal_ids": ["BUTTON", "LAMP"]},
        ),
        201,
    )
    upload(site, review_bundle, "review-manual")


@pytest.mark.parametrize("verdict", ["FAIL", "PASS"])
def test_only_current_manual_verification_can_authorize_approval(
    site, review_bundle, release, monkeypatch, verdict
):
    _create(site, release, review_bundle)
    first = _run(site, release, 1)
    original_check = _check(site, first)
    first_id = _submit(site, first, "PASS")["decision_revision_id"]
    signed = site.get("/decisions/" + first_id)
    original = approve_request(site, signed)
    with monkeypatch.context() as patch:
        patch.setattr(candidate, "VERSION", candidate.VERSION + "-new")
        _restart(site)
        assert site.get("/decisions/" + first_id)["validation_outdated"]
        next_view = _run(site, release, 2, first_id)
        next_check = _check(site, next_view)
        assert not next_view["can_approve"] and not next_view["selections"]
        assert next_check["check_hash"] != original_check["check_hash"]
        assert next_check["manual_available"]
        stale = _submit(
            site, next_view, "PASS", status=409, prior_hash=original_check["check_hash"]
        )
        assert stale["code"] == "INVALID_VERIFICATION"
        assert not site.get("/orders/TRIAL")["current_approval"]
        assert approve_request(site, signed) == original
        current_id = _submit(site, next_view, verdict)["decision_revision_id"]
        current = site.get("/decisions/" + current_id)
        assert current["can_approve"] is (verdict == "PASS")
        if verdict == "PASS":
            receipt = _approve(site, current, "second")
            assert receipt["decision_revision_id"] == current_id
    _restart(site)
    restored = _run(site, release, 3, current_id)
    assert not restored["can_approve"] and not restored["selections"]
    assert _approve(site, restored, "rollback", 409)["code"] == "APPROVAL_BLOCKED"
    assert not site.get("/orders/TRIAL")["current_approval"]
    assert (
        site.post(
            "/decisions/" + restored["decision_revision_id"] + "/exports",
            "unsigned",
            export_request(restored, "APPROVED"),
            409,
        )["code"]
        == "APPROVAL_REQUIRED"
    )
    assert original_check["check_id"] == next_check["check_id"]
    assert [r["conclusion"] for r in restored["review"]["manual"]] == [verdict]
    assert site.get("/decisions/" + first_id)["review"]["manual"] == signed["review"]["manual"]
    assert approve_request(site, signed) == original
    _signed_evidence(site, signed, "HISTORICAL")
    check = _check(site, restored)
    assert check["outcome"] == "UNKNOWN"
    if verdict == "FAIL":
        assert not check["manual_available"]
        assert _submit(site, restored, "PASS", status=409)["code"] == "INVALID_VERIFICATION"
    else:
        assert check["manual_available"]
        new_id = _submit(site, restored, "PASS")["decision_revision_id"]
        reviewed = site.get("/decisions/" + new_id)
        assert reviewed["can_approve"] and len(reviewed["review"]["manual"]) == 1
        assert _approve(site, reviewed, "new")["decision_revision_id"] == new_id
        _signed_evidence(site, reviewed, "CURRENT")


def _signed_evidence(site, view, scope):
    import json
    from io import BytesIO

    from busconfig.export.worker import ExportWorker
    from tests.integration.test_export_worker import job_for
    from tests.integration.test_workbook_export import read_tables

    repo = site.runner.repo
    url = job_for(site, view, kind="APPROVED", scope=scope, key="proof-" + scope)
    assert ExportWorker(repo, site.runner.store).run_once().status == "READY"
    response = site.client.get(url + "?download=true", headers=site.headers(role="viewer"))
    assert response.status_code == 200
    rev = repo.revision(view["decision_revision_id"])
    rows, evidence, issues, coverage, _ = read_tables(BytesIO(response.content), "APPROVED", rev)
    assert [r["config_revision_id"] for r in rows if r["selected"]] == ["INK.1"]
    assert not issues and {c["coverage_state"] for c in coverage} == {"VERIFIED"}
    (entry,) = [e for e in evidence if e["entry_kind"] == "HUMAN"]
    (record,) = view["review"]["manual"]
    assert entry["record_id"] == record["request_hash"]
    assert entry["version"] == record["source_revision_id"]
    detail = json.loads(entry["detail"])
    assert detail["conclusion"] == "PASS"
    assert detail["expected_check_hash"] == record["expected_check_hash"]
    assert detail["tested_scope"] == record["tested_scope"]


def _approve(site, info, key, status=200):
    return site.post(
        "/decisions/" + info["decision_revision_id"] + "/approvals",
        key,
        dict(
            expected_generation=info["input_generation"],
            payload_hash=info["payload_hash"],
            validation_hash=info["validation_hash"],
            reason="Verify after a software change",
        ),
        status,
    )


def legacy_decision(site, review_bundle, release, monkeypatch):
    _create(site, release, review_bundle)
    with monkeypatch.context() as old:
        # Write genuine events, generations and reports using the former
        # version-based subject keys and independent per-ID replay.
        old.setattr(
            candidate,
            "_apply_manual",
            lambda checks, ctx, cfg: [candidate.reviewed_check(c, ctx) for c in checks],
        )
        first = _run(site, release, 1)
        positive = _submit(site, first, "PASS")["decision_revision_id"]
        with monkeypatch.context() as upgrade:
            name = candidate.VERSION + "-old-upgrade"
            upgrade.setattr(candidate, "VERSION", name)
            upgrade.setattr(candidate, "_MANUAL_SUBJECT_NAMESPACE", name)
            changed = _run(site, release, 2, positive)
            negative = _submit(site, changed, "FAIL")["decision_revision_id"]
        legacy = _run(site, release, 3, negative)
        assert legacy["approval_eligible"] and legacy["selections"] == {"F-TAG": "INK.1"}

    _restart(site)
    return legacy["decision_revision_id"]


def test_unbound_legacy_answers_cannot_authorize_a_new_signature_or_reprint(
    site, review_bundle, release, monkeypatch, tmp_path
):
    from busconfig.export.workbook import render_workbook
    from busconfig.persistence.records import Conflict

    rid = legacy_decision(site, review_bundle, release, monkeypatch)
    visible = site.get("/decisions/" + rid)
    assert {m["conclusion"] for m in visible["review"]["manual"]} == {"FAIL", "PASS"}
    assert not visible["can_approve"] and visible["manual_mismatch"]
    assert _approve(site, visible, "legacy", 409)["code"] == "REPORT_REPLAY_MISMATCH"
    assert not site.get("/orders/TRIAL")["current_approval"]
    repo = site.runner.repo
    path = tmp_path / "misleading.xlsx"
    with pytest.raises(Conflict, match="CHECK_MISMATCH"):
        render_workbook(repo.revision(rid), repo.report(rid), path, repo=repo)
    assert not path.exists()
    retry = _run(site, release, 3, rid)
    assert not retry["can_approve"] and not retry["selections"]
    assert len(retry["review"]["manual"]) == 2
    assert not _check(site, retry)["manual_available"]
    assert _submit(site, retry, "PASS", status=409)["code"] == "INVALID_VERIFICATION"


def signed_legacy_export(site, review_bundle, release, monkeypatch):
    from busconfig.export import proof
    from busconfig.export.worker import ExportWorker
    from busconfig.persistence import approvals
    from tests.integration.test_export_worker import job_for

    with monkeypatch.context() as old:
        # The previous service accepted the internally consistent but incomplete
        # report. Preserve that exact receipt across application restarts.
        old.setattr(approvals, "manual_report_mismatch", lambda *_: False)
        old.setattr(proof, "manual_report_mismatch", lambda *_: False)
        rid = legacy_decision(site, review_bundle, release, old)
        path = "/decisions/" + rid
        old.setattr(
            candidate,
            "_apply_manual",
            lambda checks, ctx, cfg: [candidate.reviewed_check(c, ctx) for c in checks],
        )
        previous = site.get(path)
        signed = approve_request(site, previous)
        url = job_for(site, previous, kind="APPROVED", key="preupgrade-export")
        assert ExportWorker(site.runner.repo, site.runner.store).run_once().status == "READY"
        original = site.get(url)
        assert original["current"] and site.get("/orders/TRIAL")["exports"][0]["current"]
    _restart(site)
    return previous, signed, url, original


def test_signed_legacy_conflict_is_historical_only(site, review_bundle, release, monkeypatch):
    from hashlib import sha256

    previous, signed, url, original = signed_legacy_export(
        site, review_bundle, release, monkeypatch
    )
    rid = previous["decision_revision_id"]
    path = "/decisions/" + rid
    current = site.get(path)
    assert current["manual_mismatch"] and current["signed_manual_mismatch"]
    assert not current["can_approve"]
    assert site.runner.repo.approval(rid).validation_hash == signed["validation_hash"]
    assert approve_request(site, previous) == signed
    assert not site.get("/orders/TRIAL")["current_approval"]
    assert current["state"] == "DRAFT" and current["approval_superseded"]
    (listed,) = site.get("/orders/TRIAL")["exports"]
    assert not listed["current"] and listed["scope"] == "CURRENT"
    assert site.get(url) == {**original, "current": False}
    raw = site.client.get(url + "?download=true", headers=site.headers(role="viewer"))
    assert raw.status_code == 200
    assert (
        original["file_hash"] == listed["file_hash"] == "sha256:" + sha256(raw.content).hexdigest()
    )
    assert (
        site.post(
            path + "/exports", "conflicting-signed", export_request(current, "APPROVED"), 409
        )["code"]
        == "APPROVAL_REQUIRED"
    )
