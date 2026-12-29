"""Native readers apply a second gate to bounded, hash-checked archives."""

from io import BytesIO
from zipfile import ZipFile

import pytest
from docx import Document
from lxml import etree
from openpyxl import Workbook

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.passive_ooxml import check_passive


def package(factory=Workbook):
    stream = BytesIO()
    factory().save(stream)
    return stream.getvalue()


def replace(data, name, edit):
    stream = BytesIO()
    with ZipFile(BytesIO(data)) as original, ZipFile(stream, "w") as copy:
        for member in original.namelist():
            if member != name:
                copy.writestr(member, original.read(member))
        prior = original.read(name) if name in original.namelist() else b""
        copy.writestr(name, edit(prior))
    return stream.getvalue()


@pytest.mark.parametrize("factory", [Workbook, Document])
def test_word_and_workbook_have_internal_relationships(factory):
    assert check_passive(package(factory)) is None


@pytest.mark.parametrize(
    "member,edit",
    [
        ("xl/vbaProject.bin", lambda _: b"inert synthetic bytes"),
        ("xl/externalLinks/link.xml", lambda _: b"<externalLink/>"),
        ("xl/media/image.png", lambda _: b"<package/>"),
        ("xl/embeddings/item.xml", lambda _: b"<object/>"),
        ("xl/connections.xml", lambda _: b"<connections/>"),
        ("xl/worksheets/sheet1.xml", lambda data: b"<!DOCTYPE sheet>" + data),
        ("xl/worksheets/sheet1.xml", lambda _: "<!DOCTYPE x><x/>".encode("utf-16")),
        ("xl/worksheets/sheet1.xml", lambda _: b"<broken>"),
        ("xl/worksheets/sheet1.xml", lambda _: b"<worksheet><oleObjects/></worksheet>"),
        ("[Content_Types].xml", lambda data: data.replace(b"sheet.main", b"macroEnabled.main")),
        ("XL/WORKBOOK.xml", lambda _: b"<duplicate/>"),
    ],
)
def test_active_or_ambiguous_parts_fail_before_the_document_reader(member, edit):
    with pytest.raises(ArchiveGuardError, match="UNSAFE_OFFICE_PACKAGE"):
        check_passive(replace(package(), member, edit))


@pytest.mark.parametrize(
    "updates",
    [
        {"TargetMode": "External"},
        {"Target": "https://example.invalid/sheet.xml"},
        {"Target": "//example.invalid/sheet.xml"},
        {"Target": "/../xl/worksheets/sheet1.xml"},
        {"Target": "../../xl/worksheets/sheet1.xml"},
        {"Target": "/xl/worksheets/missing.xml"},
        {"Target": "%2e%2e/x.xml"},
        {"Id": "rId2"},
        {"Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/control"},
    ],
)
def test_reject_external_ambiguous_or_unresolved_relationships(updates):
    def edit(data):
        root = etree.fromstring(data)
        root[0].attrib.update(updates)
        return etree.tostring(root)

    with pytest.raises(ArchiveGuardError, match="UNSAFE_OFFICE_PACKAGE"):
        check_passive(replace(package(), "xl/_rels/workbook.xml.rels", edit))
