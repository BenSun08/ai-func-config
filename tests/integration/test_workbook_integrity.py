"""Negative controls for the physical file, including callers who know its checksum."""

from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from busconfig.export.workbook import render_workbook, verify_workbook
from busconfig.persistence.records import Conflict
from busconfig.review.service import replace_selection
from tests.integration.test_review_service import choose
from tests.review_cases import start_order


@pytest.fixture
def saved(tmp_path, db, release, load_case):
    repo, rev = start_order(db, release, load_case("complete"))
    report = repo.report(rev.decision_revision_id)
    path = tmp_path / "decision.xlsx"
    receipt = render_workbook(rev, report, path, repo=repo)
    return repo, rev, report, path, receipt


def index_of(sheet, key):
    return next(c.column for c in sheet[5] if c.value == key)


def verify_mutation(saved, change, code=None):
    repo, rev, report, path, receipt = saved
    wb = load_workbook(path)
    try:
        change(wb)
        wb.save(path)
    finally:
        wb.close()
    # A digest supplied alongside an untrusted file cannot establish business identity.
    forged = receipt.model_copy(
        update={"file_hash": "sha256:" + sha256(path.read_bytes()).hexdigest()}
    )
    with pytest.raises(Conflict, match=code):
        verify_workbook(path, rev, report, forged, repo=repo)


@pytest.mark.parametrize("repeat", [False, True], ids=["alternate", "duplicate"])
def test_export_duplicate_selected_rows_fails(saved, repeat):
    def change(wb):
        sheet = wb.worksheets[0]
        selected = index_of(sheet, "selected")
        winner = next(r for r in range(6, sheet.max_row + 1) if sheet.cell(r, selected).value)
        if repeat:
            sheet.append([c.value for c in sheet[winner]])
        else:
            loser = next(
                r
                for r in range(6, sheet.max_row + 1)
                if sheet.cell(r, index_of(sheet, "config_revision_id")).value == "LEVEL-B.1"
            )
            sheet.cell(loser, selected, True)
            sheet.cell(loser, index_of(sheet, "candidate_status"), "SELECTED")
            sheet.cell(loser, index_of(sheet, "selection_state"), "SELECTED")

    verify_mutation(saved, change, "MULTIPLE_CONFIGS_FOR_FUNCTION")


def test_manifest_matches_revision(saved, tmp_path):
    repo, rev, report, path, receipt = saved
    verify_workbook(path, rev, report, receipt, repo=repo)
    second = tmp_path / "elsewhere.xlsx"
    repeated = render_workbook(rev, report, second, repo=repo)
    assert receipt.file_hash == repeated.file_hash and path.read_bytes() == second.read_bytes()
    for field, value in (
        ("file_hash", "sha256:" + "f" * 64),
        ("payload_hash", "sha256:" + "a" * 64),
        ("validation_hash", "sha256:" + "b" * 64),
        ("decision_revision_id", "ANOTHER-REV"),
        ("label", "APPROVED"),
    ):
        with pytest.raises(Conflict):
            verify_workbook(path, rev, report, receipt.model_copy(update={field: value}), repo=repo)
    with pytest.raises(Conflict, match="APPROVAL_REQUIRED"):
        render_workbook(rev, report, second, repo=repo, kind="APPROVED")
    assert path.read_bytes() == second.read_bytes()


@pytest.mark.parametrize(
    "field",
    [
        "label",
        "formula",
        "column",
        "reference",
        "unhide",
        "selection",
        "filter",
        "link",
        "manifest",
    ],
)
def test_tampering_does_not_revalidate(saved, field):
    def change(wb):
        sheet, evidence, issues, coverage, manifest = wb.worksheets
        if field == "label":
            issues["A1"] = "APPROVED"
        elif field == "formula":
            evidence["H6"] = "=1+1"
        elif field == "column":
            sheet["A5"] = "same-looking"
        elif field == "reference":
            evidence.cell(6, index_of(evidence, "source_locator"), "not-recorded!B42")
        elif field == "unhide":
            coverage.row_dimensions[6].hidden = True
        elif field == "selection":
            col = index_of(sheet, "selected")
            winner = next(r for r in range(6, sheet.max_row + 1) if sheet.cell(r, col).value)
            sheet.cell(winner, col, 1)
        elif field == "filter":
            coverage.auto_filter.ref = None
        elif field == "link":
            sheet["A6"].hyperlink = "https://invalid.example/unsafe"
        else:
            manifest["B6"] = "unverified label"

    verify_mutation(saved, change)


@pytest.mark.parametrize("reason", ["=1+1", "+4", "-42", "@SUM(A1:A2)", "#N/A", "00123", "FALSE"])
def test_formula_like_text_is_literal(db, release, review_case, tmp_path, reason):
    repo, base = start_order(db, release, review_case("review-tag"))
    rev = replace_selection(choose(base, "INK.2").model_copy(update={"reason": reason}), repo)
    path = tmp_path / "literal.xlsx"
    report = repo.report(rev.decision_revision_id)
    render_workbook(rev, report, path, repo=repo)
    book = load_workbook(path, data_only=False)
    try:
        exact = [c for ws in book for row in ws.iter_rows() for c in row if c.value == reason]
        assert exact and all(c.data_type == "s" for c in exact)
    finally:
        book.close()
    with ZipFile(path) as z:
        for name in z.namelist():
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                sheet = ElementTree.fromstring(z.read(name))
                assert not sheet.findall(".//{*}f")
            if name.endswith(".rels"):
                assert all(
                    n.get("TargetMode") != "External" for n in ElementTree.fromstring(z.read(name))
                )


def test_failed_write_does_not_publish_partial_export(saved, monkeypatch):
    from openpyxl import Workbook

    repo, rev, report, path, _ = saved
    previous = path.read_bytes()
    other = path.with_name("absent.xlsx")

    def fail(book, destination):
        if hasattr(destination, "write"):
            destination.write(b"partial")
        else:
            Path(destination).write_bytes(b"partial")
        raise OSError("temporary test fault")

    monkeypatch.setattr(Workbook, "save", fail)
    for dest in (path, other):
        with pytest.raises(OSError):
            render_workbook(rev, report, dest, repo=repo)
        assert path.read_bytes() == previous and not other.exists()
        assert set(path.parent.iterdir()) == {path}
    assert repo.current_approval("DRAFT") is None


def test_corrupt_temporary_file_cannot_replace_a_prior_export(saved, monkeypatch):
    from openpyxl import Workbook

    repo, rev, report, path, _ = saved
    original = path.read_bytes()
    save = Workbook.save

    def write_wrong_label(book, target):
        book["Open Issues"]["A1"] = "APPROVED"
        save(book, target)

    monkeypatch.setattr(Workbook, "save", write_wrong_label)
    with pytest.raises(Conflict):
        render_workbook(rev, report, path, repo=repo)
    assert path.read_bytes() == original and list(path.parent.iterdir()) == [path]


def test_symlink_is_not_an_export_destination(saved):
    repo, rev, report, path, _ = saved
    other = path.with_name("prior.xlsx")
    other.write_bytes(b"prior")
    link = path.with_name("link.xlsx")
    link.symlink_to(other)
    with pytest.raises(Conflict):
        render_workbook(rev, report, link, repo=repo)
    assert link.is_symlink() and other.read_bytes() == b"prior"


@pytest.mark.parametrize("spot", ["C2", "A3", "C3"])
def test_spoofed_header_before_save_is_rejected(saved, monkeypatch, spot):
    from openpyxl import Workbook

    repo, rev, report, path, _ = saved
    original = path.read_bytes()
    save = Workbook.save

    def changed(book, target):
        book["Configuration Results"][spot] = "different version"
        save(book, target)

    monkeypatch.setattr(Workbook, "save", changed)
    with pytest.raises(Conflict, match="WORKBOOK_LABEL"):
        render_workbook(rev, report, path, repo=repo)
    assert path.read_bytes() == original


def test_current_label_is_rechecked_after_writing_before_publish(saved, monkeypatch):
    from openpyxl import Workbook

    repo, rev, report, path, _ = saved
    prior = path.read_bytes()
    save = Workbook.save

    def supersede(book, target):
        save(book, target)
        newer = report.model_copy(
            update={"report_id": "new-report", "report_hash": None, "approval_eligible": False}
        )
        repo.attach_report("DRAFT", newer)

    monkeypatch.setattr(Workbook, "save", supersede)
    with pytest.raises(Conflict, match="STALE_VALIDATION"):
        render_workbook(rev, report, path, repo=repo)
    assert path.read_bytes() == prior


def test_local_replay_checks_guard_the_receipt_destination(saved):
    repo, rev, report, path, receipt = saved
    forged = receipt.model_copy(update={"destination": "substituted.xlsx"})
    with pytest.raises(Conflict, match="MANIFEST_MISMATCH"):
        verify_workbook(path, rev, report, forged, repo=repo)
    with pytest.raises(Conflict):
        verify_workbook(path, rev, report, receipt, repo=repo, scope="HISTORICAL")
