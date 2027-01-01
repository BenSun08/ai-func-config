"""Only synthetic originals go through the production commands. H stays outside the project."""

import os
import subprocess
import sys
from io import BytesIO

import pytest
from openpyxl import load_workbook

from busconfig.desktop import delivery, intake, records, runs
from busconfig.desktop.boundary import Fault
from busconfig.desktop.intake import replay
from busconfig.desktop.storage import digest, hex_digest
from busconfig.domain.order_demands import pending_negatives
from busconfig.domain.order_sources import SCHEDULE_PARSER
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.validation.order import validate_order
from evals.desktop.protocol import identity
from evals.selection.coverage import Frozen, report
from evals.selection.reference import Catalog, read_reference
from synthetic.renderers.desktop import library, order
from synthetic.renderers.quartz import SCHEDULES, experience, render, schedule
from synthetic.renderers.quartz_word import chapters
from tests.desktop.expected import QUARTZ
from tests.desktop.helpers import Client
from tests.desktop.test_comparison import MARKER
from tests.desktop.test_reference_isolation import observed_groups
from tests.unit.test_reference_alignment import write


@pytest.fixture
def quartz(tmp_path):
    return render(tmp_path / "展车原件", reviewed=True)


def test_quartz_cli_preserves_unicode_paths_on_a_legacy_console(tmp_path):
    folder = tmp_path / "展车 资料"
    result = subprocess.run(
        [sys.executable, "-m", "synthetic.renderers.quartz", "--output", str(folder)],
        env={**os.environ, "PYTHONIOENCODING": "cp1252:strict"},
        capture_output=True,
    )
    assert result.returncode == 0 and not result.stderr
    assert result.stdout.strip() == b"Quartz documents created"
    assert {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} == {
        "library.docx",
        "experience.xlsx",
        *(
            f"orders/{case}/{role}.xlsx"
            for case in ("complete", "alternative")
            for role in SCHEDULES
        ),
    }


@pytest.fixture
def author(tmp_path, quartz):
    c = Client(tmp_path)
    try:
        c.create()
        c.publish_library(quartz / "library.docx")
        c.publish_experience(c.import_experience(quartz)["draft"])
        yield c
    finally:
        c.close()


def grants(c, folder, case="complete", **changes):
    return {
        role: c.pick(changes.get(role, folder / "orders" / case / f"{role}.xlsx"), role)
        for role in SCHEDULES
    }


def preview(c, files, **options):
    params = c.expected(**files)
    params.pop("key")
    return c.send("order.preview", **(params | options))


def accept(c, files, result):
    return c.mutate("order.bind", **files, calibration=result["calibration"])


def unchanged(c):
    store = c.app.store
    return c.state, c.rows("events"), store.db.total_changes, set(store.objects.iterdir())


def test_preview_is_read_only_and_rejects_incompatible_or_incomplete_inputs(author, quartz, prism):
    c = author
    files = grants(c, quartz)
    before = unchanged(c)
    result = preview(c, files)
    assert not result["reused"] and not result["issues"] and result["requirements"] == 10
    assert str(quartz).encode() not in canonical_json(result)
    views = {v["role"]: v for v in result["layouts"]}
    assert {r: (v["rows"], v["samples"][0]["cell"]) for r, v in views.items()} == {
        "vehicle": (4, "A5"),
        "pins": (2, "A6"),
        "switches": (2, "A7"),
        "logic": (2, "A8"),
    }
    for layout in views.values():
        assert layout["ignored"] == ["填表说明"] and layout["version"] == SCHEDULE_PARSER
        assert len(layout["columns"]) == len(layout["samples"])
    assert views["pins"]["columns"][0]["statement_scope"] == "PLANNED_USE"
    assert views["logic"]["columns"][6]["unit"] == "ms"
    assert views["logic"]["samples"][6]["text"] == "0"
    assert unchanged(c) == before
    root = quartz / "orders"
    for options, code in (
        ({"project": "other"}, "WRONG_PROJECT"),
        ({"generation": 0}, "STALE_STATE"),
        ({"pins": files["logic"]}, "INVALID_GRANT"),
        ({"logic": c.pick(root / "complete/pins.xlsx", "logic")}, "DUPLICATE_INPUT"),
        ({"logic": c.pick(root / "alternative/logic.xlsx", "logic")}, "MIXED_ORDERS"),
        ({"vehicle": c.pick(prism / "orders/complete/vehicle.xlsx", "vehicle")}, "VEHICLE_"),
        ({"pins": c.pick(quartz / "library.docx", "pins")}, "PINS_"),
    ):
        with pytest.raises(Fault, match=code):
            preview(c, files, **options)
        assert unchanged(c) == before
    with pytest.raises(Fault, match="PREVIEW_CHANGED"):
        accept(c, files, result)
    with pytest.raises(Fault, match="WRONG_WORKSHEET"):
        c.bind(quartz)
    assert c.state == before[0] and "binding" not in c.state


def test_confirmation_rechecks_grants_and_original_bytes_before_storage(author, quartz):
    c = author
    files = grants(c, quartz)
    result = preview(c, files)
    state, events, _, objects = unchanged(c)
    with pytest.raises(Fault, match="PREVIEW_CHANGED"):
        accept(c, grants(c, quartz), result)
    with pytest.raises(Fault, match="PREVIEW_CHANGED"):
        accept(c, files, {"calibration": identity("forged")})
    path = quartz / "orders/complete/logic.xlsx"
    book = schedule("logic")
    book.active["F8"] = "修改后提示"
    book.save(path)
    book.close()
    with pytest.raises(Fault, match="PREVIEW_CHANGED"):
        accept(c, files, result)
    result = preview(c, files)
    c.grants.clock = lambda: c.grants.entries[files["vehicle"]].expires
    for attempt in (lambda: accept(c, files, result), lambda: preview(c, files)):
        with pytest.raises(Fault, match="INVALID_GRANT"):
            attempt()
    assert c.state == state and c.rows("events") == events
    assert set(c.app.store.objects.iterdir()) == objects


def test_only_a_matching_session_can_commit_but_lost_replies_survive_reopen(author, quartz):
    c = author
    files = grants(c, quartz)
    prior = preview(c, files)
    c.reopen()
    with pytest.raises(Fault, match="PREVIEW_CHANGED"):
        accept(c, files, prior)
    files = grants(c, quartz)
    result = preview(c, files)
    request = c.expected(**files, calibration=result["calibration"])
    receipt = c.send("order.bind", **request)
    events = c.rows("events")
    c.reopen()
    c.grants.clear()
    assert c.send("order.bind", **request) == receipt and c.rows("events") == events
    with pytest.raises(Fault, match="STALE_STATE"):
        preview(c, files, generation=request["generation"])
    with pytest.raises(Fault, match="PREVIEW_CHANGED"):
        accept(c, files, result)


def test_layout_drift_needs_explicit_new_preview_and_approval(author, quartz):
    c = author
    files = grants(c, quartz)
    first = preview(c, files)
    accept(c, files, first)
    saved = c.state["binding"]["layouts"]
    c.reopen()
    second = grants(c, quartz, "alternative")
    assert preview(c, second)["reused"]
    path = quartz / "orders/alternative/pins.xlsx"
    book = schedule("pins", alternative=True)
    book.active.title = "新接线区"
    book.save(path)
    book.close()
    before = unchanged(c)
    with pytest.raises(Fault, match="PINS_LAYOUT_DRIFT"):
        preview(c, second)
    replacement = preview(c, second, recalibrate=True)
    assert unchanged(c) == before and not replacement["reused"]
    assert next(v for v in replacement["layouts"] if v["role"] == "pins")["sheet"] == "新接线区"
    accept(c, second, replacement)
    assert c.state["binding"]["layouts"] != saved
    assert preview(c, second)["reused"]
    with pytest.raises(Fault, match="PINS_LAYOUT_DRIFT"):
        preview(c, grants(c, quartz))
    assert len(replay(c.app.store)[-1].root_demands) == 9


def test_import_pins_word_bytes_and_history_follows_the_reviewed_release(author, quartz):
    c = author
    path = quartz / "library.docx"
    original = c.state["library"]
    inventory = c.rows("library")
    rules = {
        key: c.rows("experience", target=key)
        for key in ("published", "cases", "receipt", "releases")
    }
    files = grants(c, quartz)
    accept(c, files, preview(c, files))
    head = c.run()
    choice = "C-Q-S1-08_2_01.1"
    blocks = c.rows("chapters", target=choice, limit=2)
    assert any(b["raw_text"] == "旧图" and b["effective_status"] != "CURRENT" for b in blocks)
    assert all("02 2号图案" not in b["raw_text"] for b in blocks)
    assert c.rows("chapters", target="unknown") == []
    chapters(version="Q.2").save(path)
    draft = c.mutate("library.import", handle=c.pick(path, "library"))["draft"]
    assert c.rows("library", revision=head["revision"]) == inventory != c.rows("library")
    before = digest(path.read_bytes())
    chapters(version="Q.3").save(path)
    c.mutate("library.publish", draft=draft)
    c.reopen()
    assert c.state["library"] == draft != original
    assert c.app.store.load(draft)["document"]["byte_hash"] == before
    assert c.rows("library", target="published", revision=head["revision"]) == inventory
    assert c.rows("chapters")[0]["raw_text"] == "功能库 Q.2"
    book = experience(reviewed=True)
    book.active["B3"] = "2"
    book.active["G3"] = "C-Q-S4-08_2_01.2"
    book.active["H3"] = "C-Q-S6-08_2_01.2"
    book.save(quartz / "experience.xlsx")
    book.close()
    c.publish_experience(c.import_experience(quartz)["draft"])
    assert c.rows("experience", target="published") != rules["published"]
    for target, prior in rules.items():
        assert c.rows("experience", target=target, revision=head["revision"]) == prior
    assert c.rows("chapters", target=choice, revision=head["revision"]) == blocks
    assert c.rows("chapters", revision=head["revision"])[0]["raw_text"] == "功能库 Q.1"


def test_changed_saved_layout_blocks_replay(author, quartz):
    c = author
    files = grants(c, quartz)
    accept(c, files, preview(c, files))
    store = c.app.store
    path = store.objects / hex_digest(c.state["binding"]["layouts"])
    path.write_bytes(b"{}")
    with pytest.raises(Fault, match="OBJECT_MISMATCH"):
        replay(store)


def annotation(pattern):
    # S1–S9 in the fixed system namespace. A zero marks both versions
    # negative. Only a dash leaves the group unlabelled and unscored.
    if len(pattern) != len(QUARTZ) or set(pattern) - set("012-"):
        raise ValueError("Invalid Quartz annotation")
    return pattern


def expected(pattern):
    return {
        f"F-Q-S{n}-08_2": f"C-Q-S{n}-08_2_0{value}.1"
        for n, value in enumerate(annotation(pattern), 1)
        if value in "12"
    }


def capture(c, head):
    revision = head["revision"]
    assert head["parent"] is None and c.rows("revisions", revision=revision) == [head]
    assert c.rows("trace", target="model", revision=revision) == [
        {"intended": "disabled", "effective": "disabled", "dispatches": 0, "fallback": None}
    ]
    [manifest] = c.rows("trace", target="manifest", revision=revision)
    assert canonical_hash(manifest) == head["manifest"]
    return Frozen.parse(
        dict(
            order=manifest["order"],
            family="quartz",
            mode="disabled",
            inputs=manifest["binding"],
            library=manifest["library"],
            attempt=1,
            root=revision,
            revision=revision,
            receipt=head["snapshot"],
            blocking=not head["eligible"],
            groups=observed_groups(c, revision),
        )
    )


def reference(folder, order_id, release, pattern):
    rows = []
    for (system, name, first, second), pick in zip(QUARTZ, annotation(pattern), strict=True):
        for i, (value, text) in enumerate((first, second), 1):
            rows.append(
                (
                    system,
                    f"08.2 {name}",
                    f"08.2.0{i} {i}号图案",
                    None if pick == "-" else "是" if pick == str(i) else "否",
                    identity([text, f"设置 pattern = {value}"]),
                    MARKER,
                )
            )
    return read_reference(
        write(folder, *reversed(rows), meta=("原生对照-v2", order_id, "Q.1", "Q", release))
    )


def score(folder, catalog, r0, pattern):
    human = reference(folder, r0.order, r0.library, pattern)
    result = report(catalog, human, r0)["stages"]["R0"]
    assert not result["critical"] and not result["strict"]["critical_unresolved"]
    values = result["strict"]["overall"]
    return values["tp"], values["fp"], values["fn"], result["coverage"]["overall"]["excluded"]


def deliver(c, folder):
    delivery_result = c.mutate("export.pair", destination=c.pick(folder, "destination"))
    assert delivery_result["receipt"] == c.state["confirmed"]
    return {p.name: p.read_bytes() for p in (folder / delivery_result["folder"]).iterdir()}


def check_pair(files, selections, manifest):
    book = load_workbook(BytesIO(files[delivery.DELIVERY]))
    assert book.sheetnames == ["功能配置"]
    rows = list(book.active.values)[2:]
    assert len(rows) == 18 and {r[1]: r[3] for r in rows if r[6] == "是"} == selections
    book.close()
    book = load_workbook(BytesIO(files[delivery.AUDIT]))
    orders = list(book["版式定位"].values)[1:]
    chapters = list(book["章节证据"].values)[1:]
    origins = list(book["证据关联"].values)[1:]
    checks = list(book["候选核验"].values)[1:]
    assert {r[0] for r in origins} == {r[6] for r in checks if r[6]}
    assert all(r[6] and r[7] and r[8] and r[9] for r in origins)
    assert {r[6] for r in origins} <= {r[0] for r in orders + chapters}
    facts = {r[0]: r for r in origins if r[1] == "事实"}
    body = [facts[r[6]] for r in checks if r[1] == "C-Q-S1-08_2_01.1" and r[6] in facts]
    assert len({r[2] for r in body}) == 2 and {r[9] for r in body} == {"G5", "G6"}
    assert all(r[3] == "pattern" and r[4] and r[8] == "整车项目" for r in body)
    assert len(orders) == 94 and len(chapters) == 115
    assert {r[0] for r in orders} == {r[0] for r in list(book["订单证据"].values)[1:]}
    assert {r[1] for r in orders} == {d["layout_profile"] for d in manifest["sources"]}
    inherited = next(r for r in orders if r[2:4] == ("整车项目", "A6"))
    assert inherited[8:12] == ("A4", None, "A5:A6", "A5")
    assert [r[2] for r in chapters] == [f"B{i}" for i in range(1, 116)]
    assert {r[1] for r in chapters} == {manifest["library_source"]["byte_hash"]}
    assert any(r[3] == "C-Q-S1-08_2_01.1" and r[9:] == ("DELETED", "del", "旧图") for r in chapters)
    assert any(r[5] and r[6] and r[7] and r[-1] == "再显示图案" for r in chapters)
    assert all(
        cell.data_type != "f" and not cell.hyperlink and MARKER not in str(cell.value)
        for sheet in book
        for row in sheet
        for cell in row
    )
    book.close()


@pytest.mark.parametrize(
    ("case", "pattern", "opposite"),
    [
        ("complete", "111111111", "222222222"),
        ("alternative", "222222222", "111111111"),
        ("mixed", "121212212", "212121121"),
    ],
)
def test_native_r0_matches_offline_labels_and_delivery_survives_restore(
    author, quartz, tmp_path, case, pattern, opposite
):
    c = author
    if case == "mixed":
        for role, updates in {
            "vehicle": {"G7": "sky", "G8": "sky"},
            "pins": {"J6": "dot"},
            "switches": {"I7": "still", "I8": "still"},
        }.items():
            book = schedule(role)
            for cell, text in updates.items():
                current = book.active[cell].value
                book.active[cell] = current.split(" = ")[0] + " = " + text
            book.active["B2"] = "QUARTZ-MIX"
            book.save(quartz / f"orders/complete/{role}.xlsx")
            book.close()
        book = schedule("logic")
        book.active["B2"] = "QUARTZ-MIX"
        book.save(quartz / "orders/complete/logic.xlsx")
        book.close()
    files = grants(c, quartz, case if case != "mixed" else "complete")
    result = preview(c, files)
    receipt = accept(c, files, result)
    # A confirmed copy must have no dependence on the original filesystem.
    quartz.rename(tmp_path / "moved")
    binding, ledger, details, linked = replay(c.app.store)
    assert receipt["issues"] == 0 and len(linked.root_demands) == 9
    assert binding["layouts"] == canonical_hash(c.app.store.load(binding["layouts"]))
    assert len(ledger.source_blocks) == 94 and len(details["blocks"]) == 115
    head = c.run()
    assert head["eligible"] and c.selections() == expected(pattern)
    r0 = capture(c, head)
    assert (
        r0.order == {"complete": "QUARTZ-1", "alternative": "QUARTZ-2", "mixed": "QUARTZ-MIX"}[case]
    )
    [manifest] = c.rows("trace", target="manifest")
    assert manifest["version"] == 2 and manifest["layouts"] == binding["layouts"]
    assert manifest["parser"] == SCHEDULE_PARSER
    assert manifest["library_source"] == details["document"]
    assert {d["byte_hash"] for d in manifest["sources"]} == {d["source"] for d in result["layouts"]}
    assert c.confirm(head)["revision"] == head["revision"]
    original = deliver(c, tmp_path)
    check_pair(original, expected(pattern), manifest)

    catalog = Catalog.from_release(details, c.state["library"])
    before = unchanged(c)
    assert score(tmp_path, catalog, r0, pattern) == (9, 0, 0, {})
    if case == "complete":
        # A parser that changed only one behavior should also lose alignment,
        # even when the order and version keys still produce the same picks.
        first, *others = catalog.rows
        changed = first.model_copy(update={"body_digest": identity(["不同的组合动作", "sun"])})
        drift = catalog.model_copy(update={"rows": (changed, *others)})
        assert score(tmp_path, drift, r0, pattern) == (8, 0, 0, {"body_mismatch": 1})
    assert score(tmp_path, catalog, r0, opposite) == (0, 9, 9, {})
    (tmp_path / "independent.xlsx").rename(tmp_path / "withdrawn.xlsx")
    assert unchanged(c) == before and capture(c, head) == r0
    assert deliver(c, tmp_path) == original
    copy = c.backup(tmp_path)
    restored = c.send("project.restore", key="copy", handle=c.pick(copy, "restore"))
    assert restored["confirmed"] == before[0]["confirmed"] and c.reopen() == c.state
    assert c.rows("trace", target="manifest") == [manifest]
    assert capture(c, head) == r0 and deliver(c, tmp_path) == original


def use_first_schedule_reading(monkeypatch):
    # Recreate a project saved before the wording change.
    extract = intake.extract_native
    monkeypatch.setattr(
        intake,
        "extract_native",
        lambda *a, **kw: extract(*a, **(kw | {"reading": "scoped-schedules-v1"})),
    )
    monkeypatch.setattr(runs.Inputs, "require_current_reading", lambda self: None)


def test_original_strategy_replays_after_the_native_catalog_scan(author, quartz, monkeypatch):
    c = author
    files = grants(c, quartz)
    accept(c, files, preview(c, files))
    inputs = runs.inputs
    with monkeypatch.context() as old:
        old.setattr(runs, "inputs", lambda *a, **kw: inputs(*a, **(kw | {"policy": "function"})))
        previous = c.run()
    c.reopen()
    assert c.confirm(previous)["revision"] == previous["revision"]
    head = c.run()
    [manifest] = c.rows("trace", target="manifest")
    assert manifest["policy"] == "catalog-v1"
    assert manifest["index_version"] == "catalog-lexical-v1"
    assert head["eligible"] and c.selections() == expected("111111111")
    assert c.selections(previous["revision"]) == c.selections()
    before = records.load_draft(c.app.store, previous["revision"])
    current = records.load_draft(c.app.store, head["revision"])
    assert (
        before.order == current.order and before.plan.knowledge_hash == current.plan.knowledge_hash
    )
    assert before.discovery.policy == "function" and not before.discovery.families
    assert before.preparation.discovery_hash != current.preparation.discovery_hash
    assert before.preparation.assessments == current.preparation.assessments
    assert [r["candidate_count"] for r in c.rows("coverage")] == [2] * 9
    assert all(
        r["comparison"] == "COMPARED" and r["registered_count"] == 2 for r in c.rows("coverage")
    )
    assert not any("comparison" in r for r in c.rows("coverage", revision=previous["revision"]))
    assert any(r["section"] == "families" for r in c.rows("trace", target="discovery"))
    c.edit({"action": "clear", "target": "F-Q-S9-08_2", "reason": "复核标牌底纹"})
    c.reopen()
    child = records.load_draft(c.app.store, c.state["revision"])
    assert child.discovery.policy == manifest["policy"]
    assert child.discovery.families == current.discovery.families
    assert not child.validation.approval_eligible
    assert records.load_draft(c.app.store, head["revision"]) == current


def test_resume_rejects_a_valid_earlier_strategy_without_its_start_receipt(
    author, quartz, monkeypatch
):
    from busconfig.desktop.schema import transaction

    c = author
    files = grants(c, quartz)
    accept(c, files, preview(c, files))

    def unavailable(**kwargs):
        raise RuntimeError("thread unavailable")

    with monkeypatch.context() as fault:
        fault.setattr(runs, "Thread", unavailable)
        start = c.mutate("run.start")
    run = start["run"]
    store = c.app.store
    other = runs.inputs(store, run, 10000, policy="function")
    assert canonical_hash(other.manifest) != start["manifest"]
    with transaction(store.db):
        store.db.execute("UPDATE runs SET manifest=? WHERE id=?", (store.save(other.manifest), run))
    c.reopen()
    with pytest.raises(Fault, match="RUN_INPUTS_CHANGED"):
        c.mutate("run.resume", run=run)
    assert not c.rows("revisions")
    assert c.send("run.status", run=run)["status"] == "interrupted"


@pytest.mark.parametrize("historical", [True, False], ids=["v1", "current"])
def test_uncertain_action_withholds_group_and_measures_unaffected_groups(
    author, quartz, tmp_path, monkeypatch, historical
):
    if historical:
        use_first_schedule_reading(monkeypatch)
    c = author
    for role in SCHEDULES:
        book = schedule(role)
        book.active["B2"] = "QUARTZ-CHECK"
        if role == "logic":
            book.active["F8"] = "是否提示？"
        book.save(quartz / f"orders/complete/{role}.xlsx")
        book.close()
    files = grants(c, quartz)
    result = preview(c, files)
    assert result["issues"] and result["requirements"] == 9
    assert accept(c, files, result)["issues"]
    head = c.run()
    assert not head["eligible"]
    assert c.selections() == ({} if historical else expected("111101111"))
    assert any(r["severity"] == "BLOCKING" for r in c.rows("issues"))
    r0 = capture(c, head)
    assert r0.order == "QUARTZ-CHECK"
    if not historical:
        draft = records.load_draft(c.app.store, head["revision"])
        knowledge = runs.inputs(c.app.store, "fixed", 10000).knowledge
        for changes in ({"issues": ()}, {"issues": (), "selections": expected("111111111")}):
            forged = draft.plan.model_copy(update=changes)
            report_check = validate_order(draft.order, forged, knowledge)
            assert not report_check.approval_eligible
            assert {"UNKNOWN_REQUIRED_FIELD", "UNPARSED_REQUIREMENT"} <= {
                i.code for i in report_check.issues
            }
    catalog = Catalog.from_release(c.app.store.load(r0.library), r0.library)
    assert score(tmp_path, catalog, r0, "1111-1111") == (
        (0, 0, 8, {"blank": 1}) if historical else (8, 0, 0, {"blank": 1})
    )
    other = reference(tmp_path, "QUARTZ-1", r0.library, "111111111")
    wrong = report(catalog, other, r0)["stages"]["R0"]
    assert wrong["coverage"]["overall"]["excluded"] == {"different_order": 9}
    assert wrong["strict"]["overall"]["groups"] == 0
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        c.confirm(head)
    assert not c.state["confirmed"] and not c.rows("exports")


def test_explicit_negative_with_opposite_history_is_unselected_but_still_pending(
    author, quartz, tmp_path
):
    c = author
    for role in SCHEDULES:
        book = schedule(role)
        book.active["B2"] = "QUARTZ-NEG"
        if role == "vehicle":
            book.active["C8"] = False
            book.active["D8"] = 0
            book.active["G8"] = "功能 F-Q-S9-08_2 缺席"
            book.active["H8"] = "功能 F-Q-S9-08_2 必需\n设置 pattern = sky"
        book.save(quartz / f"orders/complete/{role}.xlsx")
        book.close()
    files = grants(c, quartz)
    accept(c, files, preview(c, files))
    head = c.run()
    r0 = capture(c, head)
    assert r0.order == "QUARTZ-NEG" and r0.blocking
    # A parsed negative is evidence. Without a signed completeness policy
    # for every instance it cannot prove the whole function is excluded.
    linked = replay(c.app.store)[-1]
    pending = pending_negatives(linked)["F-Q-S9-08_2"]
    cells = {b.locator.cells[0] for b in linked.source_blocks if b.block_id in pending}
    assert cells == {"G8"}
    assert c.selections() == expected("111111110")
    [item] = [r for r in c.rows("coverage") if r["function"] == "F-Q-S9-08_2"]
    assert (item["demand"], item["status"]) == ("UNDETERMINED", "NEEDS_EVIDENCE")
    catalog = Catalog.from_release(c.app.store.load(r0.library), r0.library)
    with pytest.raises(ValueError, match="Invalid Quartz annotation"):
        reference(tmp_path, r0.order, r0.library, "11111111X")
    assert score(tmp_path, catalog, r0, "111111110") == (8, 0, 0, {})
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        c.confirm(head)


def standard_books(folder):
    # Same nine groups on the supported, pre-calibration order format.
    for role, items in {
        "vehicle": ((1, "sun"), (1, "sun"), (7, "sun"), (9, "sun")),
        "pins": ((2, "wave"), (3, "wave")),
        "switches": ((4, "flash"), (6, "flash")),
        "logic": ((5, "pulse"), (8, "pulse")),
    }.items():
        book = order(role, "complete")
        sheet = book.active
        sheet.delete_rows(4, sheet.max_row)
        for i, (system, value) in enumerate(items):
            key = f"F-Q-S{system}-08_2"
            sheet.append((key, f"Q-{role}-{i}", f"功能 {key} 必需\n设置 pattern = {value}", None))
        book.save(folder / f"orders/complete/{role}.xlsx")
        book.close()


def test_recover_v1_standard_orders_and_word_confirmation_then_create_v2(
    author, quartz, tmp_path, monkeypatch
):
    c = author
    standard_books(quartz)
    c.bind(quartz)
    inputs = runs.inputs

    def previous(*args, **kwargs):
        return inputs(*args, **(kwargs | {"legacy": True}))

    def interrupt(point):
        if point == "after_pair_publish":
            raise OSError("after publication")

    with monkeypatch.context() as old:
        old.setattr(runs, "inputs", previous)
        head = c.run()
        [manifest] = c.rows("trace", target="manifest")
        assert manifest["version"] == 1 and "library_source" not in manifest
        confirmation = c.confirm(head)
        request = c.expected(destination=c.pick(tmp_path, "destination"))
        old.setattr(c.app.store, "inject", interrupt)
        with pytest.raises(Fault, match="STORAGE_ERROR"):
            c.send("export.pair", **request)
    [pending] = c.rows("exports", target="pending")
    assert pending["audit_schema"] == 2
    c.reopen()
    assert c.state["confirmed"] == confirmation["receipt"]
    backup = c.backup(tmp_path)
    result = c.mutate(
        "export.recover", original=request["key"], destination=c.pick(tmp_path, "destination")
    )
    assert result["files"] == pending["files"]
    book = load_workbook(tmp_path / result["folder"] / delivery.AUDIT)
    assert len(book.sheetnames) == 6 and "章节证据" not in book.sheetnames
    book.close()
    restored = c.send("project.restore", key="restored", handle=c.pick(backup, "restore"))
    assert restored["confirmed"] == confirmation["receipt"] and c.selections() == expected(
        "111111111"
    )
    new = c.run()
    assert new["revision"] != head["revision"] and c.selections() == expected("111111111")
    [manifest] = c.rows("trace", target="manifest")
    assert manifest["version"] == 2 and "library_source" in manifest and "layouts" not in manifest
    c.confirm(new)
    book = load_workbook(BytesIO(deliver(c, tmp_path)[delivery.AUDIT]))
    assert "章节证据" in book.sheetnames and "版式定位" not in book.sheetnames
    book.close()


def test_long_withdrawn_fragments_page_without_losing_native_locations(tmp_path):
    from synthetic.renderers.quartz_word import revision

    c = Client(tmp_path)
    try:
        c.create()
        doc = chapters()
        for i in range(14):
            revision(doc.paragraphs[6], "del", "旧" * 32760 + str(i))
        path = tmp_path / "历史.docx"
        doc.save(path)
        c.publish_library(path)
        page = c.send("read", queries=[{"resource": "chapters", "limit": 100}])["pages"][0]
        assert 0 < page["next_cursor"] < 100
        original = c.app.store.load(c.state["library"])["blocks"]
        assert c.rows("chapters", limit=100) == original
    finally:
        c.close()


@pytest.mark.parametrize(("role", "address"), [("pins", "A6"), ("logic", "K8"), ("vehicle", "H5")])
def test_preview_rejects_unexportable_noncurrent_text_before_binding(author, quartz, role, address):
    c = author
    book = schedule(role)
    book.active[address] = "🚌" * 16384
    book.save(quartz / f"orders/complete/{role}.xlsx")
    book.close()
    files = grants(c, quartz)
    before = unchanged(c)
    with pytest.raises(Fault, match=f"{role.upper()}_TEXT_LIMIT_{address}"):
        preview(c, files)
    assert unchanged(c) == before


def test_native_history_at_excel_limit_pages_and_exports_without_clipping(author, quartz, tmp_path):
    c = author
    text = "旧" * 32765 + "🚌"
    for role, cells in {
        "vehicle": ("H5", "H6", "H7", "H8"),
        "pins": ("A6", "A7", "K6", "K7"),
        "switches": ("A7", "A8"),
        "logic": ("K8", "K9"),
    }.items():
        book = schedule(role)
        for address in cells:
            book.active[address] = text
        book.save(quartz / f"orders/complete/{role}.xlsx")
        book.close()
    files = grants(c, quartz)
    result = preview(c, files)
    assert not result["issues"]
    accept(c, files, result)
    evidence = c.rows("evidence", limit=100)
    assert len(evidence) == 94 and sum(b["raw_text"] == text for b in evidence) == 12
    head = c.run()
    assert head["eligible"] and c.selections() == expected("111111111")
    assert c.rows("evidence", revision=head["revision"], limit=100) == evidence
    c.confirm(head)
    audit = load_workbook(BytesIO(deliver(c, tmp_path)[delivery.AUDIT]))
    assert sum(r[-1] == text for r in audit["订单证据"].values) == 12
    audit.close()


def test_last_preview_supersedes_an_older_order_with_an_identical_layout(author, quartz):
    c = author
    old = grants(c, quartz)
    new = grants(c, quartz, "alternative")
    a = preview(c, old)
    b = preview(c, new)
    assert a["order"] != b["order"]
    assert [item["digest"] for item in a["layouts"]] == [item["digest"] for item in b["layouts"]]
    state = c.state
    with pytest.raises(Fault, match="PREVIEW_CHANGED"):
        accept(c, old, a)
    assert c.state == state
    assert accept(c, new, b)["title"] == b["title"]


def test_history_inputs_and_requirements_never_mix_two_generations(author, quartz):
    c = author
    first = grants(c, quartz)
    accept(c, first, preview(c, first))
    head = c.run()
    root = head["revision"]
    r0 = capture(c, head)
    reads = (
        ("inputs", None),
        ("inputs", "links"),
        ("inputs", "root_demands"),
        ("requirements", None),
        ("requirements", "clauses"),
        ("evidence", None),
    )
    before = [c.rows(resource, target=target) for resource, target in reads]
    second = grants(c, quartz, "alternative")
    accept(c, second, preview(c, second))
    for (resource, target), prior in zip(reads, before, strict=True):
        assert c.rows(resource, target=target, revision=root) == prior
    assert c.rows("inputs") != before[0] and c.rows("requirements") != before[3]
    later = capture(c, c.run())
    assert later.inputs != r0.inputs and later.groups != r0.groups
    assert capture(c, head) == r0
    with pytest.raises(Fault, match="UNKNOWN_REVISION"):
        c.rows("inputs", revision="unknown")


@pytest.mark.parametrize(
    ("native", "sheet", "cell"),
    [
        (False, "引脚定义", "C4"),
        (True, "接线明细", "J6"),
    ],
)
def test_confirmed_human_fact_links_the_typed_change_and_unedited_source(
    author, quartz, tmp_path, native, sheet, cell
):
    c = author
    if native:
        files = grants(c, quartz)
        accept(c, files, preview(c, files))
    else:
        standard_books(quartz)
        c.bind(quartz)
    root = c.run()
    function = "F-Q-S2-08_2"
    [target] = [f for f in c.rows("targets", target=function) if f["property"] == "pattern"]
    reason = "按展台复核记录改用点状"
    edit = dict(action="clarify", target=target["fact_id"], value="dot", reason=reason)
    child = c.edit(edit)
    assert c.selections(root["revision"])[function] == "C-Q-S2-08_2_01.1"
    assert c.selections()[function] == "C-Q-S2-08_2_02.1"
    if native:
        previous = child
        child = c.edit(edit | {"value": "wave", "reason": "复测为波状"})
        assert c.selections()[function] == "C-Q-S2-08_2_01.1"
    c.confirm(child)
    c.reopen()
    audit = load_workbook(BytesIO(deliver(c, tmp_path)[delivery.AUDIT]))
    origins = list(audit["证据关联"].values)[1:]
    [correction] = [r for r in origins if r[1] == "人工补证"]
    assert correction[2:4] == (target["subject_id"], "pattern")
    assert correction[6] in target["blocks"] and correction[8:10] == (sheet, cell)
    assert correction[10] == target["fact_id"] and correction[11] == correction[0]
    assert {r[11] for r in origins if r[0] == target["fact_id"]} == {correction[0]}
    checks = list(audit["候选核验"].values)[1:]
    chosen = c.selections()[function]
    assert any(r[1] == chosen and r[4] == "PASS" and r[6] == correction[0] for r in checks)
    [source] = [r for r in list(audit["订单证据"].values)[1:] if r[0] == correction[6]]
    assert "pattern = wave" in source[-1] and "dot" not in source[-1]
    history = list(audit["运行记录"].values)
    assert history[2][2] == root["revision"] and history[2][5] == reason
    assert history[2][12:] == ('"dot"', None if native else correction[0])
    assert history[-1][1] == child["revision"]
    if native:
        assert history[2][1] == previous["revision"] == history[3][2]
        assert history[3][5] == "复测为波状" and history[3][12:] == ('"wave"', correction[0])
    audit.close()


def publish_conditions(c, quartz, conditions):
    """Republish the same synthetic library with selected extra prerequisites."""
    book = library()
    book.active["B1"] = "Q.1"
    for i, row in enumerate(c.rows("library", target="published"), 3):
        if extra := conditions.get(row["choice"], conditions.get(row["function"])):
            key, value = extra
            row["condition"] += f"\n设置 {key} = {value}"
        for column, text in enumerate(delivery.cells(row), 1):
            book.active.cell(i, column).value = text
    path = quartz / "library.xlsx"
    book.save(path)
    book.close()
    c.publish_library(path)


def test_calibrated_orders_can_reuse_an_equivalent_standard_catalog(author, quartz, tmp_path):
    c = author
    publish_conditions(c, quartz, {})
    c.publish_experience(c.import_experience(quartz)["draft"])
    files = grants(c, quartz)
    accept(c, files, preview(c, files))
    head = c.run()
    assert head["eligible"] and c.selections() == expected("111111111")
    [manifest] = c.rows("trace", target="manifest")
    assert manifest["version"] == 2 and "layouts" in manifest and "library_source" not in manifest
    assert not c.rows("chapters", revision=head["revision"])
    c.confirm(head)
    audit = load_workbook(BytesIO(deliver(c, tmp_path)[delivery.AUDIT]))
    assert "版式定位" in audit.sheetnames and "章节证据" not in audit.sheetnames
    origins = list(audit["证据关联"].values)[1:]
    assert {r[9] for r in origins if r[8] == "功能配置"} == {f"F{i}" for i in range(3, 21)}
    audit.close()
