"""Validate what was saved, before either a rename or a durable file attachment."""

import re
import zlib
from collections import defaultdict
from io import BytesIO
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

from lxml import etree
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from busconfig.domain.invariants import SelectionInvariantError, validate_selection_rows
from busconfig.export.columns import EVIDENCE, RESULTS, SHEETS
from busconfig.export.layout import banner, build_book
from busconfig.export.report import Report
from busconfig.export.text import decode, wrapped
from busconfig.persistence.records import Conflict
from busconfig.workflow.files import MAX_OBJECT


def package(report: Report, matrices) -> bytes:
    """Pin ZIP headers and the writer's wall clock to make replays byte stable."""
    book = build_book(report, matrices)
    modified = book.properties.created.isoformat(timespec="seconds").encode() + b"Z"
    raw = BytesIO()
    try:
        book.save(raw)
    finally:
        book.close()
    out = BytesIO()
    with ZipFile(raw) as source, ZipFile(out, "w") as target:
        for name in sorted(source.namelist()):
            data = source.read(name)
            if name == "docProps/core.xml":
                data, count = re.subn(
                    rb"(<dcterms:modified [^>]*>)[^<]+", lambda m: m[1] + modified, data
                )
                if count != 1:
                    raise Conflict("WORKBOOK_METADATA")
            entry = ZipInfo(name)
            entry.create_system = 3
            target.writestr(entry, data, compress_type=ZIP_DEFLATED)
    if out.tell() > MAX_OBJECT:
        raise Conflict("WORKBOOK_LIMIT")
    return out.getvalue()


def _diagnose_selection(data: bytes):
    # A different archive will always be rejected. Inspect only a bounded,
    # fixed member for the duplicate-choice diagnostic. Never open this file
    # as a workbook, follow relationships or load an untrusted styles table.
    try:
        with ZipFile(BytesIO(data)) as z:
            member = z.getinfo("xl/worksheets/sheet1.xml")
            if member.file_size > 8 * 1024 * 1024 or member.compress_type != ZIP_DEFLATED:
                return
            xml = z.read(member)
        parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
        sheet = etree.fromstring(xml, parser=parser)
        if sheet.getroottree().docinfo.doctype:
            return
        selected = get_column_letter(RESULTS.keys.index("selected") + 1)
        seen = set()
        for row in sheet.iterfind("{*}sheetData/{*}row"):
            number = row.get("r")
            if int(number) < 6:
                continue
            flag = row.find(f"{{*}}c[@r='{selected}{number}']")
            if flag is None or flag.get("t") != "b" or flag.findtext("{*}v") != "1":
                continue
            owner = row.findtext(f"{{*}}c[@r='A{number}']/{{*}}is/{{*}}t")
            if owner and owner in seen:
                return "MULTIPLE_CONFIGS_FOR_FUNCTION"
            seen.add(owner)
    except (
        BadZipFile,
        LookupError,
        TypeError,
        ValueError,
        SyntaxError,
        RuntimeError,
        OSError,
        zlib.error,
        EOFError,
        OverflowError,
    ):
        return
    return None


def _verify_selections(ws, report, continuations):
    selected = []
    dispositions = set()
    required = set()
    unresolved = set()
    for values in ws.iter_rows(min_row=6, values_only=True):
        row = dict(zip(RESULTS.keys, values, strict=True))
        owner = decode(row["function_id"], continuations)
        cid = decode(row["config_revision_id"], continuations)
        if row["selected"] is True:
            selected.append(dict(function_id=owner, config_revision_id=cid))
        dispositions.add((owner, cid))
        if row["demand_state"] == "REQUIRED":
            required.add(owner)
        if row["selection_state"] == "UNRESOLVED":
            unresolved.add(owner)
    try:
        checked = validate_selection_rows(selected)
    except SelectionInvariantError as exc:
        raise Conflict(exc.code) from None
    data = report.snapshot.artifacts
    payload = data.decision.payload
    expected = {(c.function_id, c.config_revision_id) for c in data.knowledge.config_revisions}
    if (
        checked != dict(payload.selections)
        or dispositions != expected
        or len(dispositions) != ws.max_row - 5
    ):
        raise Conflict("SELECTION_MISMATCH")
    expected_required = {r.function_id for r in payload.assessments if r.demand_state == "REQUIRED"}
    expected_unresolved = {
        r.function_id
        for r in payload.assessments
        if r.demand_state != "NOT_REQUIRED" and r.function_id not in checked
    }
    if required != expected_required or unresolved != expected_unresolved:
        raise Conflict("DISPOSITION_MISMATCH")
    return dict(
        required_count=len(required), selected_count=len(selected), unresolved_count=len(unresolved)
    )


def _continuations(ws):
    chunks = defaultdict(list)
    for values in ws.iter_rows(min_row=6, values_only=True):
        if values[0] == "TEXT":
            cell = dict(zip(EVIDENCE.keys, values, strict=True))
            chunks[cell["record_id"]].append(cell["excerpt"])
    return {key: "".join(values) for key, values in chunks.items()}


def _verify_sheet(ws, spec, expected, report):
    width = len(spec.keys)
    last = 5 + len(expected)
    if (
        ws.sheet_state != "visible"
        or ws.freeze_panes != "C6"
        or ws.auto_filter.ref != f"A5:{get_column_letter(width)}{last}"
        or ws.auto_filter.filterColumn
        or ws.max_column != width
        or ws.max_row != last
        or tuple(c.value for c in ws[5]) != spec.keys
        or tuple(c.value for c in ws[4]) != tuple(caption for _, caption, _ in spec.fields)
        or any(col.hidden for col in ws.column_dimensions.values())
        or any(row.hidden for row in ws.row_dimensions.values())
    ):
        raise Conflict("WORKBOOK_STRUCTURE")
    _, _, labels = banner(spec, report)
    if any(
        (ws.cell(n, 1).value, ws.cell(n, 3).value) != expected
        for n, expected in enumerate(labels, 1)
    ):
        raise Conflict("WORKBOOK_LABEL")
    for row in ws.iter_rows():
        for cell in row:
            if cell.data_type in ("f", "e") or cell.hyperlink or cell.comment:
                raise Conflict("ACTIVE_CONTENT")
    for n, (row, values) in enumerate(zip(ws.iter_rows(min_row=6), expected, strict=True), 6):
        for cell, value, (_, _, size) in zip(row, values, spec.fields, strict=True):
            if type(cell.value) is not type(value) or cell.value != value:
                raise Conflict("WORKBOOK_CONTENT")
            if value is not None and (
                not cell.alignment.wrap_text
                or ws.row_dimensions[n].height < 18 * wrapped(value, size)
            ):
                raise Conflict("WORKBOOK_LAYOUT")


def workbook_mismatch(data: bytes) -> Conflict:
    return Conflict(_diagnose_selection(data) or "WORKBOOK_MISMATCH")


def reopen(data: bytes, expected: bytes, report: Report, matrices):
    if data != expected:
        raise workbook_mismatch(data)
    book = load_workbook(BytesIO(data), data_only=False, keep_links=False)
    try:
        snapshot = report.snapshot
        pin = snapshot.artifacts
        if book.sheetnames != [s.title for s in SHEETS]:
            raise Conflict("WORKBOOK_STRUCTURE")
        for ws, spec, values in zip(book, SHEETS, matrices, strict=True):
            _verify_sheet(ws, spec, values, report)
        results, evidence, issues, coverage, manifest = book.worksheets
        tails = _continuations(evidence)
        counts = _verify_selections(results, report, tails)
        wanted = {i.issue_id for i in (*pin.decision.payload.issues, *pin.report.issues)}
        issue_index = SHEETS[2].keys.index("issue_id")
        actual = {
            decode(row[issue_index], tails) for row in issues.iter_rows(min_row=6, values_only=True)
        }
        if actual != wanted or len(actual) != issues.max_row - 5:
            raise Conflict("ISSUE_MISMATCH")
        identity = dict(
            counts,
            issue_count=len(wanted),
            coverage_count=coverage.max_row - 5,
            label=snapshot.title,
            scope=snapshot.request.scope,
            decision_revision_id=pin.decision.decision_revision_id,
            order_snapshot_id=pin.decision.payload.order_snapshot_id,
            knowledge_snapshot_id=pin.knowledge.snapshot_id,
            payload_hash=pin.decision.payload_hash,
            validation_hash=pin.report.report_hash,
        )
        if snapshot.request.kind == "APPROVED":
            identity.update(
                signed_payload_hash=pin.approval.payload_hash,
                signed_validation_hash=pin.approval.validation_hash,
            )
        recorded = {
            key: decode(value, tails)
            for _, key, value, _ in manifest.iter_rows(min_row=6, values_only=True)
            if key in identity
        }
        if identity != recorded:
            raise Conflict("MANIFEST_MISMATCH")
        return identity
    finally:
        book.close()
