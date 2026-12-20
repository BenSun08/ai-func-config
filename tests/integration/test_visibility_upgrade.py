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


def test_linked_missing_formula_type_upgrade_cannot_change_the_assertion(
    site, release, tmp_path, monkeypatch
):
    from busconfig.domain.contracts import ValueState
    from busconfig.orders.native import inspect_order_sources
    from busconfig.persistence.records import Conflict
    from tests.integration.test_native_formulas import _write_cell
    from tests.integration.test_native_order_markers import _edit
    from tests.integration.test_native_strings import _link
    from tests.integration.test_scope_anchors import _repin

    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    docs = scoped_trial(tmp_path)
    path = Path(docs[1].original_path)
    with _edit(path, path) as (sheet, _):
        _write_cell(sheet, "D4", "", kind="b", expression="1-1")
        _link(sheet, "D4", "logic!A4")
    docs[1] = _repin(docs[1])
    raw = path.read_bytes()
    restore = xlsx_parser._restore_link_blanks

    def prior_decode(sheet, markers, *, data_only=False):
        restore(sheet, markers, data_only=data_only)
        if data_only and sheet.title == "logic":
            assert sheet["D4"].value is None
            sheet["D4"].value = None  # v19 reset the type when removing the link target.
            assert sheet["D4"].data_type == "n"

    def missing(blocks, kind):
        [block] = [b for b in blocks if b.locator.sheet == "logic" and b.locator.cells == ("D4",)]
        assert block.formatting["cached_data_type"] == kind
        assert block.formatting["cached_value"] is None
        assert block.formatting["formula_cell"] == "D4"
        assert block.effective_status == "UNRESOLVED"
        return block

    with monkeypatch.context() as prior:
        prior.setattr(xlsx_parser, "_restore_link_blanks", prior_decode)
        receipt = _upload(site, docs, "old")
        first = _run(site, release, 1)
    assert not first["can_approve"]
    rid = first["decision_revision_id"]
    original = repo.evidence(rid)
    before = missing(original.order.source_blocks, "n")
    _, receipts = inspect_order_sources(docs, release)
    [logic] = [r for r in receipts if r.document.role == "logic"]
    fresh = missing(logic.source_blocks, "b")
    assert before.block_id == fresh.block_id
    [claim] = [a for a in logic.assertions if fresh.block_id in a.source_block_ids]
    assert claim.value_state == "MISSING" and claim.value is None
    with repo.history() as history:
        assert history.changed_reading(logic)
        # Restoring cache metadata cannot grant permission to invent an assertion.
        changed = claim.model_copy(update={"value_state": ValueState.KNOWN, "value": False})
        with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
            history.changed_reading(
                logic.model_copy(
                    update={
                        "assertions": tuple(changed if a == claim else a for a in logic.assertions)
                    }
                )
            )
        for difference in (
            {"cached_value": False},
            {"hyperlink": "logic!B4"},
            {"formula_cell": "C4"},
            {"cached_data_type": "s"},
            {"cached_data_type": "inlineStr"},
        ):
            other = fresh.model_copy(update={"formatting": dict(fresh.formatting) | difference})
            blocks = tuple(other if b == fresh else b for b in logic.source_blocks)
            with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
                history.changed_reading(logic.model_copy(update={"source_blocks": blocks}))

    # A concurrent display correction to B4 must not authorize a changed
    # cache claim at D4, even as a new ID or with B4 as a secondary source.
    with _reading(monkeypatch, "B4"):
        _, receipts = inspect_order_sources(docs, release)
    [mixed] = [r for r in receipts if r.document.role == "logic"]
    [other] = [b for b in mixed.source_blocks if b.locator.cells == ("B4",)]
    assert missing(mixed.source_blocks, "b") == fresh
    assert claim in mixed.assertions
    injected = changed.model_copy(update={"source_block_ids": (fresh.block_id, other.block_id)})
    replacement = changed.model_copy(update={"assertion_id": "ASSERT-" + "0" * 64})
    with repo.history() as history:
        for reading in (logic, mixed):
            assert history.changed_reading(reading)
            remainder = tuple(a for a in reading.assertions if a != claim)
            for substituted in ((injected,), (replacement,), (), (claim, replacement)):
                altered = reading.model_copy(update={"assertions": remainder + substituted})
                with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
                    history.changed_reading(altered)

    assert _upload(site, docs, "old") == receipt
    assert _upload(site, docs, "implicit", 1, rid, status=409)["code"] == "UNCHANGED_INPUT"
    assert _upload(site, docs, "refresh", 1, rid, full=True)["input_generation"] == 2
    latest = _run(site, release, 2, rid)
    assert not latest["can_approve"]
    new_order = repo.evidence(latest["decision_revision_id"]).order
    after = missing(new_order.source_blocks, "b")
    assert before.document_hash == after.document_hash and before.document_id != after.document_id
    assert before.block_id != after.block_id
    [updated] = [a for a in new_order.assertions if after.block_id in a.source_block_ids]
    assert updated.value_state == "MISSING" and updated.value is None
    assert updated.assertion_id != claim.assertion_id
    assert repo.evidence(rid) == original
    assert path.read_bytes() == raw


@pytest.mark.parametrize("link", ["absent", "empty", "none", "target"])
def test_cache_type_upgrade_requires_an_original_link_record(tmp_path, link):
    from busconfig.persistence.history import _changed_evidence
    from tests.integration.test_native_formulas import _write_cell
    from tests.integration.test_native_grid import _preview
    from tests.integration.test_native_order_markers import NS, _edit
    from tests.integration.test_native_strings import _link
    from tests.integration.test_scope_anchors import _repin

    doc = scoped_trial(tmp_path)[1]
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        _write_cell(sheet, "D4", "", kind="b", expression="1-1")
        if link != "none":
            _link(sheet, "D4", "logic!A4" if link == "target" else "")
            if link == "absent":
                del sheet.find(NS + "hyperlinks")[0].attrib["location"]
    current = _preview(_repin(doc))
    [block] = [b for b in current.source_blocks if b.locator.cells == ("D4",)]
    assert block.formatting["cached_data_type"] == "b" and block.formatting["cached_value"] is None
    if link == "none":
        assert "hyperlink" not in block.formatting
    else:
        assert (
            block.formatting["hyperlink"]
            == {
                "absent": None,
                "empty": "",
                "target": "logic!A4",
            }[link]
        )
    old = block.model_copy(update={"formatting": dict(block.formatting, cached_data_type="n")})
    prior = current.model_copy(
        update={"source_blocks": tuple(old if b == block else b for b in current.source_blocks)}
    )
    assert _changed_evidence(prior, current, {old.block_id}) is (link != "none")
