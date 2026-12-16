"""Source identity through same-byte, same-parser display policy changes."""

import json
from contextlib import contextmanager
from pathlib import Path

import pytest

from busconfig.ingest import xlsx_parser
from tests.http_cases import create
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles_http import scoped_trial


@contextmanager
def _reading(monkeypatch, address, reason="changed display check"):
    # Simulate the older package's actual marker decision. Preserve the
    # worksheet, parser, native source IDs and durable PostgreSQL registry.
    check = xlsx_parser._requires_format_review

    def changed(cell, markers):
        if cell.parent.title == "logic" and cell.coordinate == address:
            markers.marked[(cell.row, cell.column)] = reason
            return True
        return check(cell, markers)

    with monkeypatch.context() as prior:
        prior.setattr(xlsx_parser, "_requires_format_review", changed)
        yield


def _upload(site, docs, key, generation=0, parent=None, *, full=False, order="TRIAL", status=201):
    files = [(d.role, (d.role + ".xlsx", Path(d.original_path).read_bytes())) for d in docs]
    meta = dict(
        expected_generation=generation,
        expected_decision_revision_id=parent,
        revisions={d.role: d.business_revision for d in docs},
        layout_profiles={d.role: d.layout_profile for d in docs},
        replace_all=full,
    )
    return site.request(
        "POST",
        f"/orders/{order}/documents",
        status,
        key=key,
        files=files,
        data={"metadata": json.dumps(meta)},
    )


def _run(site, release, generation, parent=None, *, order="TRIAL"):
    job = site.post(
        f"/orders/{order}/runs",
        f"start-{generation}",
        dict(
            expected_generation=generation,
            expected_decision_revision_id=parent,
            knowledge_snapshot_id=release.snapshot_id,
        ),
        202,
    )
    result = site.drain(job["run_id"])
    assert result["status"] in {"WAITING_REVIEW", "SUCCEEDED"}, result.get("error_code")
    return site.get("/decisions/" + result["result_revision_id"])


def _docs(preview):
    return {d["role"]: d for d in preview["documents"]}


@pytest.mark.parametrize("old,new", [("D4", None), (None, "D4"), ("A1", None), (None, "D3")])
def test_same_bytes_reimport_preserves_old_reading_and_runs_new_one(
    site, release, tmp_path, monkeypatch, old, new
):
    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    docs = scoped_trial(tmp_path)
    with _reading(monkeypatch, old):
        receipt = _upload(site, docs, "old")
        preview = site.get("/orders/TRIAL/imports/IN-1")
        assert preview["complete"] is (old is None)
        first = _run(site, release, 1)
        rid = first["decision_revision_id"]
        original = repo.evidence(rid)
        if not old:
            approval = approve_request(site, first)
    with _reading(monkeypatch, new):
        assert _upload(site, docs, "old") == receipt
        assert _upload(site, docs, "implicit", 1, rid, status=409)["code"] == "UNCHANGED_INPUT"
        assert _upload(site, docs, "refresh", 1, rid, full=True)["input_generation"] == 2
        updated = site.get("/orders/TRIAL/imports/IN-2")
        assert updated["complete"] is (new is None)
        current = _run(site, release, 2, rid)
        assert current["can_approve"] is (new is None)
        before, after = _docs(preview), _docs(updated)
        assert before["trim"] == after["trim"]
        assert before["logic"] | {"document_id": after["logic"]["document_id"]} == after["logic"]
        assert before["logic"]["document_id"] != after["logic"]["document_id"]
        assert receipt["snapshot_id"] != updated["snapshot_id"]
        second = current["decision_revision_id"]
        evidence = repo.evidence(second)

        def on_logic(record):
            return {b.block_id: b for b in record.order.source_blocks if b.locator.sheet == "logic"}

        assert on_logic(original) and on_logic(evidence)
        assert set(on_logic(original)).isdisjoint(on_logic(evidence))
        assert {b.locator.cells: b.raw_text for b in on_logic(original).values()} == {
            b.locator.cells: b.raw_text for b in on_logic(evidence).values()
        }
        assert (
            _upload(site, docs, "repeat", 2, second, full=True, status=409)["code"]
            == "UNCHANGED_INPUT"
        )
        assert site.get("/orders/TRIAL/imports/IN-1") == preview
        assert repo.evidence(rid) == original
        if not old:
            assert approve_request(site, first) == approval
            assert not site.get("/orders/TRIAL")["current_approval"]
        else:
            approve_request(site, current)


def test_cross_order_concurrency_and_third_reading(site, release, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from busconfig.orders.mica import valid_native_identity
    from busconfig.orders.native import ReadingChanged, inspect_order_sources
    from tests.integration.test_link_policy_intake import _logic

    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    docs = [scoped_trial(tmp_path)[0], _logic(tmp_path)]
    _upload(site, docs, "original")
    prior = _run(site, release, 1)
    approve_request(site, prior)
    names = ("LEFT", "RIGHT")
    for name in names:
        site.post(
            "/orders",
            "new-" + name,
            dict(
                order_id=name,
                context={},
                schema_version="1.0",
                knowledge_snapshot_id=release.snapshot_id,
            ),
            201,
        )

    with _reading(monkeypatch, "B4"):

        def send(name):
            return _upload(site, docs, "upload", order=name)

        with ThreadPoolExecutor(max_workers=2) as pool:
            left, right = pool.map(send, names)
        assert left["snapshot_id"] == right["snapshot_id"] != prior["order_snapshot_id"]
        evidence = []
        for name in names:
            result = _run(site, release, 1, order=name)
            assert not result["can_approve"]
            evidence.append(repo.evidence(result["decision_revision_id"]).order)
        assert evidence[0].source_blocks == evidence[1].source_blocks
        [doc] = [d for d in evidence[0].source_documents if d.role == "logic"]
        assert doc.document_id.startswith("DOC-READ1-")
        assert valid_native_identity(doc, evidence[0].source_blocks)
        forged = doc.model_copy(
            update={"document_id": "DOC-READ1-" + "0" * 64, "original_path": docs[1].original_path}
        )
        assert not valid_native_identity(forged, evidence[0].source_blocks)
        with pytest.raises(ReadingChanged):
            inspect_order_sources([forged], release)

    # A different marker must not re-use either registered interpretation.
    parent = result["decision_revision_id"]
    with _reading(monkeypatch, "B4", "different display rule"):
        assert (
            _upload(site, docs[:1], "partial", 1, parent, order=name, status=409)["code"]
            == "WORKBOOK_READER_CHANGED"
        )
        third = _upload(site, docs, "third", 1, parent, full=True, order=name)
        assert third["snapshot_id"] not in (left["snapshot_id"], prior["order_snapshot_id"])
        blocked = _run(site, release, 2, parent, order=name)
        assert not blocked["can_approve"]
    # Return to the original reading. Reuse its stable source IDs.
    rid = blocked["decision_revision_id"]
    assert (
        _upload(site, docs, "original-again", 2, rid, order=name, status=409)["code"]
        == "UNCHANGED_INPUT"
    )
    back = _upload(site, docs, "back", 2, rid, full=True, order=name)
    assert back["snapshot_id"] == prior["order_snapshot_id"]
    assert _run(site, release, 3, rid, order=name)["can_approve"]


@pytest.mark.parametrize("kind", ["source_blocks", "assertions"])
def test_conflicting_registration_without_a_witness_is_not_rekeyed(site, release, tmp_path, kind):
    from busconfig.domain.serialization import canonical_json
    from busconfig.orders.native import inspect_order_sources

    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    docs = scoped_trial(tmp_path)
    _, receipts = inspect_order_sources(docs, release)
    [logic] = [r for r in receipts if r.document.role == "logic"]
    record = getattr(logic, kind)[0].model_dump()
    record["raw_text"] = "Not the original"
    with repo.db.connect() as conn:
        conn.execute(
            "SELECT register_identities('decision_evidence',%s)",
            (canonical_json({"order": {kind: [record]}}),),
        )
    assert _upload(site, docs, "invalid", status=409)["code"] == "IDENTITY_CONFLICT"
    assert site.get("/orders/TRIAL")["input_generation"] == 0


@pytest.mark.parametrize("kind", ["source_blocks", "assertions"])
def test_unrelated_identity_at_alternate_reading_preserves_approval(
    site, release, tmp_path, monkeypatch, kind
):
    from busconfig.domain.serialization import canonical_json
    from busconfig.orders.mica import reading_id
    from busconfig.orders.native import inspect_order_sources

    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    docs = scoped_trial(tmp_path)
    _upload(site, docs, "initial")
    prior = _run(site, release, 1)
    rid = prior["decision_revision_id"]
    approval = approve_request(site, prior)
    before = site.get("/orders/TRIAL")
    assert before["current_approval"]
    with _reading(monkeypatch, "D4"):
        _, receipts = inspect_order_sources(docs, release)
        [logic] = [r for r in receipts if r.document.role == "logic"]
        alternate = reading_id(logic.document, logic.source_blocks)
        renamed = docs[1].model_copy(update={"document_id": alternate})
        _, fresh = inspect_order_sources([docs[0], renamed], release)
        [changed] = [r for r in fresh if r.document.role == "logic"]
        record = getattr(changed, kind)[0].model_dump()
        record["raw_text"] = "Independent registration"
        with repo.db.connect() as conn:
            conn.execute(
                "SELECT register_identities('decision_evidence',%s)",
                (canonical_json({"order": {kind: [record]}}),),
            )
        for key in ("replace", "retry"):
            error = _upload(site, docs, key, 1, rid, full=True, status=409)
            assert error["code"] == "IDENTITY_CONFLICT"
            assert site.get("/orders/TRIAL") == before
        assert approve_request(site, prior) == approval


def test_one_display_change_cannot_mask_an_unrelated_source_conflict(
    site, release, tmp_path, monkeypatch
):
    from busconfig.orders.native import inspect_order_sources
    from busconfig.persistence.records import Conflict

    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    docs = scoped_trial(tmp_path)
    _upload(site, docs, "initial")
    _run(site, release, 1)
    with _reading(monkeypatch, "D4"):
        _, receipts = inspect_order_sources(docs, release)

    [logic] = [r for r in receipts if r.document.role == "logic"]
    [label] = [b for b in logic.source_blocks if b.locator.cells == ("A4",)]
    claims = tuple(
        a.model_copy(update={"raw_text": "Changed assertion"})
        if label.block_id in a.source_block_ids
        else a
        for a in logic.assertions
    )
    assert claims != logic.assertions
    with repo.history() as history:
        assert history.changed_reading(logic)
        altered = tuple(
            a.model_copy(update={"raw_text": "Not the original"}) if a.property == "Location" else a
            for a in logic.assertions
        )
        assert altered != logic.assertions
        with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
            history.changed_reading(logic.model_copy(update={"assertions": altered}))
        with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
            history.changed_reading(logic.model_copy(update={"assertions": claims}))
        with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
            history.changed_reading(
                logic.model_copy(
                    update={
                        "source_blocks": tuple(
                            b.model_copy(update={"raw_text": "Changed original"})
                            if b == label
                            else b
                            for b in logic.source_blocks
                        )
                    }
                )
            )
