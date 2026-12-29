"""A separate H input must never become an application input or a released answer."""

from io import BytesIO
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from busconfig.desktop.boundary import Fault

MARKER = "H_PRIVATE_SENTINEL_586"


def compare(c, folder, source=None):
    arguments = {
        "project": c.state["project"],
        "revision": c.state["revision"],
        "destination": c.pick(folder, "destination"),
    }
    if source is None:
        return c.send("compare.template", **arguments)
    return c.send("compare", **arguments, reference=c.pick(source, "reference"))


def form(c, folder, *, labels=None, blank=False):
    result = compare(c, folder)
    book = load_workbook(folder / result["folder"] / result["name"])
    sheet = book.active
    assert all(sheet.cell(n, 7).value is None for n in range(3, sheet.max_row + 1))
    rows = {}
    for line in range(3, sheet.max_row + 1):
        key = sheet.cell(line, 4).value
        rows[key] = line
        if not blank:
            function = sheet.cell(line, 2).value
            selected = (labels or {}).get(function, "A")
            sheet.cell(line, 7).value = "是" if key.endswith("-" + selected + ".1") else "否"
    sheet["H3"] = MARKER
    return book, rows


def save(book, path):
    book.save(path)
    book.close()
    return path


def outcomes(path):
    book = load_workbook(path)
    assert book.sheetnames == ["R0", "Rn"]
    rows = {s.title: {row[1]: row for row in list(s.values)[2:]} for s in book}
    assert len(rows["R0"]) == len(rows["Rn"]) == 9
    book.close()
    return rows


def change(c, prop, value):
    target = next(t for t in c.rows("targets") if t["property"] == prop)
    return c.edit(
        dict(action="clarify", target=target["fact_id"], value=value, reason="synthetic review")
    )


def test_exact_version_comparison_separates_a_fix_from_a_new_error(bound, tmp_path):
    c = bound
    root = c.run()
    change(c, "call", "text")
    child = change(c, "fan", "west")
    c.confirm(child)
    book, rows = form(c, tmp_path, labels={"F-CALL": "B"})
    book.active.cell(rows["FONT-A.1"], 7).value = "否"
    ref = save(book, tmp_path / "人工记录.xlsx")
    result = compare(c, tmp_path, ref)
    data = outcomes(tmp_path / result["folder"] / result["name"])
    assert data["R0"]["F-CALL"][5] == "版本不符"
    assert data["Rn"]["F-CALL"][5] == "版本一致"
    assert data["R0"]["F-FAN"][5] == "版本一致"
    assert data["Rn"]["F-FAN"][5] == "版本不符"
    for stage in result["counts"].values():
        assert stage["wrong"] == stage["extra"] == 1 and stage["match"] == 7
    assert c.rows("revisions")[-1] == root


def test_repaired_abstention_remains_a_miss_in_frozen_root(released, tmp_path, prism):
    c = released
    c.bind(prism, "conflict")
    c.run()
    c.confirm(change(c, "fan", "east"))
    book, _ = form(c, tmp_path)
    result = compare(c, tmp_path, save(book, tmp_path / "h.xlsx"))
    assert result["counts"]["R0"]["missed"] == 9
    assert result["counts"]["Rn"]["match"] == 9


def test_references_are_separate_from_decision_and_delivery(confirmed, tmp_path, monkeypatch):
    c = confirmed
    first = c.mutate("export.pair", destination=c.pick(tmp_path, "destination"))
    pair = tmp_path / first["folder"]
    book, rows = form(c, tmp_path)
    ref = save(book, tmp_path / "H.xlsx")
    calls = []
    original = c.grants.resolve

    def observe(handle, purpose):
        path = original(handle, purpose)
        if path == ref:
            calls.append(purpose)
        return path

    monkeypatch.setattr(c.grants, "resolve", observe)

    def state():
        return (
            c.state,
            c.rows("revisions"),
            c.rows("confirmations"),
            c.rows("events"),
            c.rows("evidence"),
            {f.name: f.read_bytes() for f in pair.iterdir()},
            set(c.app.store.objects.iterdir()),
            c.app.store.db.total_changes,
        )

    snapshot = state()
    match = compare(c, tmp_path, ref)
    assert match["counts"]["R0"]["match"] == 9 and snapshot == state()
    book = load_workbook(ref)
    book.active.cell(rows["RING-A.1"], 7).value = "否"
    save(book, ref)
    changed = compare(c, tmp_path, ref)
    assert changed["digest"] != match["digest"] and changed["counts"]["Rn"]["extra"] == 1
    assert snapshot == state() and calls == ["reference", "reference"]
    with pytest.raises(Fault, match="INVALID_DESTINATION"):
        compare(c, pair, ref)
    assert snapshot == state()
    assert not any(MARKER.encode() in f.read_bytes() for f in c.app.store.objects.iterdir())
    assert MARKER.encode() not in (c.app.store.folder / "project.sqlite").read_bytes()
    later = c.mutate("export.pair", destination=c.pick(tmp_path, "destination"))
    assert first["files"] == later["files"]
    for f in (tmp_path / later["folder"]).iterdir():
        with ZipFile(BytesIO(f.read_bytes())) as archive:
            assert not any(MARKER.encode() in archive.read(name) for name in archive.namelist())
    assert calls == ["reference", "reference"]


def test_quarantine_ambiguous_groups_without_conflating_blanks_and_negatives(confirmed, tmp_path):
    c = confirmed
    book, rows = form(c, tmp_path)
    sheet = book.active
    sheet.cell(rows["SKY-B.1"], 7).value = "是"
    sheet.cell(rows["CALL-A.1"], 7).value = None
    sheet.cell(rows["GLOW-B.1"], 7).value = None  # Positive plus blank was accepted in v1.
    sheet.cell(rows["TRIM-A.1"], 7).value = "否"
    sheet.cell(rows["FAN-A.1"], 4).value = "UNKNOWN.1"
    sheet.cell(rows["RING-A.1"], 7).value = "maybe"
    sheet.append(list(sheet.values)[rows["PACK-A.1"] - 1])
    sheet.delete_rows(rows["WAKE-A.1"])
    result = compare(c, tmp_path, save(book, tmp_path / "ambiguous.xlsx"))
    assert result["scoring"] == "strict-comparison-v2"
    stages = outcomes(tmp_path / result["folder"] / result["name"])
    for key, groups in stages.items():
        assert result["counts"][key]["quarantined"] == 7 and result["counts"][key]["extra"] == 1
        assert groups["F-GLOW"][3:7] == (None, "GLOW-A.1", "已隔离", "未完整标注")
        assert groups["F-GLOW"][8:] == ("GLOW-A.1", "版本一致")
        assert groups["F-SKY"][6] == "同一功能多选"
        assert groups["F-PACK"][6] == "重复版本"
        assert groups["F-CALL"][6] == "未完整标注"
        assert groups["F-TRIM"][5] == "多选"
        assert groups["F-WAKE"][6] == "缺少版本行"
        assert groups["F-FAN"][6] == "版本或归属不匹配"
        assert groups["F-RING"][6] == "标记无效" and groups["F-RING"][7].startswith("独立对照!G")


def test_bad_reference_rejects_comparison_only(confirmed, tmp_path):
    c = confirmed
    original = c.state
    book, _ = form(c, tmp_path)
    book.active["C1"] = "another order"
    ref = save(book, tmp_path / "wrong.xlsx")
    for cell, value in (
        ("C1", "wrong order"),
        ("E1", "PRISM.2"),
        ("F1", "wrong pin"),
        ("G1", "other"),
        ("G3", "=3+4"),
    ):
        book, _ = form(c, tmp_path)
        book.active[cell] = value
        with pytest.raises(Fault, match="REFERENCE_MISMATCH|NON_LITERAL_ROW|UNSAFE_ROW"):
            compare(c, tmp_path, save(book, ref))
    ref.write_bytes(b"invalid")
    with pytest.raises(Fault):
        compare(c, tmp_path, ref)
    assert original == c.state and not list(tmp_path.glob("Comparison-*/独立差异.xlsx"))
    assert (
        c.mutate("export.pair", destination=c.pick(tmp_path, "destination"))["receipt"]
        == original["confirmed"]
    )


def test_grants_are_purpose_specific_and_h_cannot_be_acquired_for_other_actions(
    bound, tmp_path, prism, monkeypatch
):
    c = bound
    path = tmp_path / "H.xlsx"
    path.write_bytes(MARKER.encode())
    handle = c.pick(path, "reference")
    with pytest.raises(Fault, match="INVALID_GRANT"):
        c.mutate("library.import", handle=handle)
    original = c.grants.resolve

    def guard(token, purpose):
        assert token != handle and purpose != "reference"
        return original(token, purpose)

    monkeypatch.setattr(c.grants, "resolve", guard)
    c.bind(prism)
    c.run()
    c.confirm(change(c, "call", "text"))
    c.mutate("export.pair", destination=c.pick(tmp_path, "destination"))
    assert not any(MARKER in str(c.rows("trace", target=t)) for t in ("model", "review", "rules"))
