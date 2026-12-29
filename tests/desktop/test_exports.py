"""Reopen both public workbooks independently, including the failure boundaries."""

from io import BytesIO

import pytest
from openpyxl import load_workbook

from busconfig.desktop import delivery, exports, sheets
from busconfig.desktop.boundary import Fault
from busconfig.desktop.storage import digest
from synthetic.renderers.desktop import library
from tests.desktop.expected import COMPLETE


def request(c, folder, template=None, **fields):
    if template:
        fields["template"] = c.pick(template, "template")
    return c.expected(destination=c.pick(folder, "destination"), **fields)


def opened(folder, result, title, keys, expected):
    root = folder / result["folder"]
    assert (
        set(result["files"])
        == {delivery.AUDIT, delivery.DELIVERY}
        == {p.name for p in root.iterdir()}
    )
    for file, pin in result["files"].items():
        data = (root / file).read_bytes()
        assert digest(data) == pin
        book = load_workbook(BytesIO(data), data_only=False)
        sheet = book.active
        assert sheet["D1"].data_type == "s" and sheet["D1"].value == title
        assert all(
            c.data_type != "f" and not c.hyperlink for ws in book for line in ws for c in line
        )
        rows = list(sheet.values)[2:]
        assert len(rows) == 18
        assert all((r[6] == "是") == (expected.get(r[1]) == r[3]) for r in rows)
        selected = [(r[1], r[3]) for r in rows if r[6] == "是"]
        assert len(selected) == len(expected) and dict(selected) == expected
        if file == delivery.DELIVERY:
            assert book.sheetnames == ["功能配置"]
            assert [r[3] for r in rows] == keys
        else:
            assert book.sheetnames == [
                "配置明细",
                "候选核验",
                "订单证据",
                "待核项",
                "系统覆盖",
                "运行记录",
            ]
            assert book["系统覆盖"].max_row == 10 and book["订单证据"].max_row > 10
            evidence = list(book["订单证据"].values)
            assert evidence[0][7:9] == ("范围", "状态")
            assert ("HISTORICAL_REFERENCE", "CURRENT") in {r[7:9] for r in evidence[1:]}
            assert ("CURRENT_ORDER", "CURRENT") in {r[7:9] for r in evidence[1:]}
            assert book["运行记录"].cell(book["运行记录"].max_row, 12).value == result["receipt"]
            assert all(r[6] in ("是", "否") for r in rows)
        book.close()


def test_default_pair_is_bound_to_confirmation_and_title_after_restart(confirmed, tmp_path):
    c = confirmed
    title = c.state["binding"]["title"]
    keys = [r["choice"] for r in c.rows("library", target="published")]
    req = request(c, tmp_path)
    result = c.send("export.pair", **req)
    assert result["receipt"] == c.state["confirmed"] and result["title"] == title
    opened(tmp_path, result, title, keys, COMPLETE)
    assert c.send("export.pair", **req) == result
    c.reopen()
    assert c.rows("exports") == [result | {"stage": "committed"}]
    other = c.send("export.pair", **request(c, tmp_path))
    assert other["folder"] != result["folder"] and other["files"] == result["files"]
    opened(tmp_path, result, title, keys, COMPLETE)


def test_shuffled_template_uses_exact_keys_and_writes_formula_like_literal(confirmed, tmp_path):
    c = confirmed
    workbook = library(template=True)
    sheet = workbook.active
    rows = list(sheet.values)[2:][::-1]
    for n, fields in enumerate(rows, 3):
        for col, value in enumerate(fields, 1):
            sheet.cell(n, col).value = value
    path = tmp_path / "空白 交付模板.xlsx"
    workbook.save(path)
    workbook.close()
    title = '=HYPERLINK("https://example.org")' + "长标题 🚍" * 80
    result = c.send("export.pair", **request(c, tmp_path, path, title=title))
    assert result["template"] == digest(path.read_bytes())
    opened(tmp_path, result, title, [r[3] for r in rows], COMPLETE)
    c.reopen()
    assert c.rows("exports")[0]["title"] == title


@pytest.mark.parametrize(
    "problem", ["missing", "duplicate", "version", "description", "extra", "preselected", "owner"]
)
def test_malformed_or_incompatible_template_cannot_publish(confirmed, tmp_path, problem):
    c = confirmed
    book = library(template=True)
    sheet = book.active
    if problem == "missing":
        sheet.delete_rows(3)
    elif problem == "duplicate":
        sheet["D3"] = sheet["D4"].value
    elif problem == "extra":
        sheet.append((*list(sheet.values)[2][:3], "EXTRA.1", "extra", "设置 sky = cloud", None))
    else:
        cell, value = {
            "version": ("B1", "PRISM.2"),
            "description": ("E3", "another"),
            "preselected": ("G3", "是"),
            "owner": ("B3", "F-RING"),
        }[problem]
        sheet[cell] = value
    path = tmp_path / "模板.xlsx"
    book.save(path)
    book.close()
    with pytest.raises(
        Fault, match="TEMPLATE_MISMATCH|DUPLICATE_CONFIG|INVALID_LIBRARY_ROW|FUNCTION_OWNER"
    ):
        c.send("export.pair", **request(c, tmp_path, path))
    assert not c.rows("exports") and not list(tmp_path.glob("BusConfig-*"))


@pytest.mark.parametrize("point", ["audit_written", "before_pair_publish", "after_pair_publish"])
def test_pair_recovery_at_publication_boundaries(confirmed, tmp_path, point):
    c = confirmed
    keys = [r["choice"] for r in c.rows("library", target="published")]
    req = request(c, tmp_path, title="交付 · 恢复")

    def interrupt(where):
        if where == point:
            raise OSError("interruption")

    c.app.store.inject = interrupt
    with pytest.raises(Fault, match="STORAGE_ERROR"):
        c.send("export.pair", **req)
    assert not c.rows("exports")
    assert not list(tmp_path.glob(".pair-*"))
    assert len(list(tmp_path.glob("BusConfig-*"))) == (point == "after_pair_publish")
    c.reopen()
    [pending] = c.rows("exports", target="pending")
    assert pending["key"] == req["key"]
    result = c.mutate(
        "export.recover", original=req["key"], destination=c.pick(tmp_path, "destination")
    )
    assert c.rows("command", target=req["key"])[0]["result"] == result
    assert not c.rows("exports", target="pending")
    assert len(c.rows("exports")) == 1 and len(list(tmp_path.glob("BusConfig-*"))) == 1
    assert len([e for e in c.rows("events") if e["op"] == "export.pair"]) == 1
    opened(tmp_path, result, req["title"], keys, COMPLETE)


def test_interrupted_pair_refuses_changed_destination_and_tampered_copy(confirmed, tmp_path):
    c = confirmed

    def lost_reply(where):
        if where == "after_pair_publish":
            raise OSError("interrupted")

    c.app.store.inject = lost_reply
    req = request(c, tmp_path)
    with pytest.raises(Fault, match="STORAGE_ERROR"):
        c.send("export.pair", **req)
    c.reopen()
    other = tmp_path / "other"
    other.mkdir()
    with pytest.raises(Fault, match="EXPORT_MISMATCH"):
        c.mutate("export.recover", original=req["key"], destination=c.pick(other, "destination"))
    [folder] = tmp_path.glob("BusConfig-*")
    path = folder / delivery.AUDIT
    path.write_bytes(b"changed")
    with pytest.raises(Fault, match="OUTPUT_MISMATCH"):
        c.mutate("export.recover", original=req["key"], destination=c.pick(tmp_path, "destination"))
    assert path.read_bytes() == b"changed"
    assert not c.rows("exports") and not list(other.iterdir())


@pytest.mark.parametrize("file", [delivery.AUDIT, delivery.DELIVERY])
def test_reopen_rejects_a_renderer_lying_about_its_own_flags(
    confirmed, tmp_path, monkeypatch, file
):
    c = confirmed
    native = delivery.render

    def tampered(pair):
        data = native(pair)
        book = load_workbook(BytesIO(data[file]))
        book.active["G3"] = "否" if file == delivery.AUDIT else None
        return data | {file: sheets.encoded(book)}

    monkeypatch.setattr(delivery, "render", tampered)
    with pytest.raises(Fault, match="OUTPUT_MISMATCH"):
        c.send("export.pair", **request(c, tmp_path))
    assert not c.rows("exports") and not list(tmp_path.glob("BusConfig-*"))


def test_locked_output_and_changed_confirmation_block_publication(confirmed, tmp_path, monkeypatch):
    c = confirmed

    def locked(*args):
        raise PermissionError("locked")

    with monkeypatch.context() as m:
        m.setattr(exports, "publish", locked)
        with pytest.raises(Fault, match="STORAGE_ERROR"):
            c.send("export.pair", **request(c, tmp_path))
    [pending] = c.rows("exports", target="pending")
    stale = request(c, tmp_path)
    c.run()
    with pytest.raises(Fault, match="STALE_STATE"):
        c.send("export.pair", **stale)
    with pytest.raises(Fault, match="CONFIRM_FIRST"):
        c.send("export.pair", **request(c, tmp_path))
    c.confirm(c.rows("revisions")[0])
    with pytest.raises(Fault, match="STALE_STATE"):
        c.mutate(
            "export.recover", original=pending["key"], destination=c.pick(tmp_path, "destination")
        )
    assert not c.rows("exports") and not list(tmp_path.glob("BusConfig-*"))


def test_last_moment_staging_tamper_cannot_release_a_partial_directory(confirmed, tmp_path):
    c = confirmed

    def tamper(point):
        if point == "before_pair_publish":
            [path] = tmp_path.glob(".pair-*")
            (path / delivery.DELIVERY).write_bytes(b"changed")

    c.app.store.inject = tamper
    with pytest.raises(Fault, match="OUTPUT_MISMATCH"):
        c.send("export.pair", **request(c, tmp_path))
    assert not c.rows("exports") and not list(tmp_path.glob("BusConfig-*"))


def test_existing_delivery_folder_is_not_a_new_output_location(confirmed, tmp_path):
    c = confirmed
    first = c.send("export.pair", **request(c, tmp_path))
    folder = tmp_path / first["folder"]
    with pytest.raises(Fault, match="INVALID_DESTINATION"):
        c.send("export.pair", **request(c, folder))
    assert {p.name for p in folder.iterdir()} == set(first["files"])


def test_legacy_pending_audit_is_verified_without_rewriting(confirmed, tmp_path, monkeypatch):
    c = confirmed
    req = request(c, tmp_path)
    describe, pages = exports.describe, delivery.audit_pages

    def legacy(*args):
        info = describe(*args)
        info.pop("audit_schema")
        return info

    def interrupt(point):
        if point == "after_pair_publish":
            raise OSError("interrupted")

    with monkeypatch.context() as old:
        old.setattr(c.app.store, "inject", interrupt)
        old.setattr(exports, "describe", legacy)
        old.setattr(delivery, "audit_pages", lambda pair, **kw: pages(pair, legacy=True))
        with pytest.raises(Fault, match="STORAGE_ERROR"):
            c.send("export.pair", **req)
    [pending] = c.rows("exports", target="pending")
    assert "audit_schema" not in pending
    c.reopen()
    result = c.mutate(
        "export.recover", original=req["key"], destination=c.pick(tmp_path, "destination")
    )
    assert result["files"] == pending["files"]
    assert len(c.rows("exports")) == 1
