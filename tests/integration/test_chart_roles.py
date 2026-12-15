"""A chart sheet cannot stand in for a required table of native records."""

import json
from contextlib import closing
from io import BytesIO
from shutil import copytree

import pytest
from openpyxl import load_workbook
from openpyxl.chart import BarChart, Reference

from busconfig.knowledge.snapshots import compile_knowledge
from tests.http_cases import create, knowledge_files, upload_items
from tests.unit.test_knowledge_visibility import ANCHORS, _edit, _inputs


def _chart(book, title):
    chart = BarChart()
    chart.add_data(Reference(book.worksheets[0], min_col=1, min_row=2, max_row=3))
    book.create_chartsheet(title).add_chart(chart)


@pytest.mark.parametrize("title", ["Rules", "ConfigAttributes", "AttributeDefinitions"])
def test_authoring_requires_a_worksheet_even_if_the_name_exists(title, tmp_path, site):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _edit(bundle, title) as sheet:
        sheet.title = title + "-data"
        _chart(sheet.parent, title)
    compiled = compile_knowledge(_inputs(bundle), directory=bundle)
    assert any(i.code == "INVALID_SHEET" and i.resolution_target == title for i in compiled.issues)
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        compiled.validated_snapshot()
    response = site.request(
        "POST", "/knowledge/imports", 201, key="chart", files=knowledge_files(tmp_path)
    )
    assert not response["releasable"]
    [issue] = [
        i
        for i in response["issues"]
        if i["resolution_target"] == title and i["code"] == "INVALID_SHEET"
    ]
    assert issue["document_id"] and "图表" in issue["message"]
    command = dict(
        import_id=response["import_id"],
        knowledge_snapshot_id=response["snapshot_id"],
        reason="Check original records",
    )
    assert (
        site.post("/knowledge/releases", "chart", command, 409)["code"]
        == "KNOWLEDGE_PUBLICATION_BLOCKED"
    )
    assert not site.get("/knowledge/releases")["releases"]


@pytest.mark.parametrize("title", ["Decision", "Selections", "Submission", "logic", "Overview"])
def test_charts_do_not_substitute_for_order_or_selection_tables(
    site, release, native_bundle, title
):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    role, order = {
        "Decision": ("parent-decision", "M42-r2"),
        "Selections": ("parent-decision", "M42-r2"),
        "Submission": ("submission", "M38-r1"),
    }.get(title, ("logic", "complete"))
    form = upload_items(native_bundle, order)
    if role != "logic":
        metadata = json.loads(form["data"]["metadata"])
        form["data"]["metadata"] = json.dumps(metadata | {"order_revision": order})
    index = next(i for i, (k, _) in enumerate(form["files"]) if k == role)
    _, (name, data) = form["files"][index]
    with closing(load_workbook(BytesIO(data))) as book:
        if role == "parent-decision":
            del book[title]
        elif title != "Overview":
            book[title].title = "Data"
        _chart(book, title)
        out = BytesIO()
        book.save(out)
    form["files"][index] = (role, (name, out.getvalue()))
    valid = title == "Overview"
    result = site.request(
        "POST", "/orders/TRIAL/documents", 201 if valid else 422, key="chart", **form
    )
    assert site.get("/orders/TRIAL")["input_generation"] == int(valid)
    if not valid:
        assert result["code"] == "INVALID_DOCUMENT"
