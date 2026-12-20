"""Read one pinned Mica order without opening other orders or consulting answer data."""

import json
import re
from collections.abc import Sequence
from contextlib import closing
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from busconfig.domain.contracts import (
    ArchiveLimits,
    KnowledgeSnapshot,
    LayoutProfile,
    LinkedOrder,
    OrderContext,
    ParseResult,
    ReviewState,
    SelectionInput,
    SelectionSource,
    SourceDocument,
)
from busconfig.domain.order_sources import outdated_links
from busconfig.domain.serialization import reject_duplicate_json_keys
from busconfig.ingest.file_guard import read_guarded_archive
from busconfig.ingest.xlsx_parser import PARSER_VERSION, _order_sheets, parse_xlsx
from busconfig.orders.interpreter import interpret_order
from busconfig.orders.linker import resolve_links
from busconfig.orders.mica import (
    RULE_AS_OF,
    decision_issues,
    native_order_id,
    reviewed_aliases,
    supported_layout,
    valid_native_identity,
)
from busconfig.orders.mica import (
    native_document_id as native_document_id,
)
from busconfig.orders.mica_v2 import HEADERS as V2_HEADERS

# The wheel embeds v1 below and the opt-in v2 layouts in mica_v2.
# Tests compare both sets against the reviewed profile YAML.
_COLUMNS = {
    "pins": ("Device", "Current connection", "Loom note"),
    "logic": ("Item", "Control description", "Reset on CLEAR"),
    "switches": ("Component", "Mechanism", "Preferred lens", "Switch model"),
    "trim": ("Component", "Fitted", "Socket", "Signed by"),
}
_EXTRA = {"parent-decision", "submission"}
_ARCHIVE = ArchiveLimits()
_DECISION = ("Revision", "Order", "Knowledge", "Scope", "Root demand", "Active rules")
_HISTORY = ("Parent revision", "Function", "Historical selection")
_SUBMITTED = ("Submission revision", "Function", "Submitted revision")


class ReadingChanged(ValueError):
    """A pinned alternate reading cannot be reproduced by the installed reader."""


def current_reader(source):
    return (
        source.parser_version == PARSER_VERSION
        and supported_layout(source.role, source.layout_profile)
        and valid_native_identity(source)
    )


def review_problem(order: LinkedOrder) -> str | None:
    """Compare installed source authority before a new action on a recorded decision."""
    if outdated_links(order):
        return "WORKBOOK_READER_CHANGED"
    if not order.context or order.context.language_profile != "mica-v1":
        return None
    if any(not current_reader(doc) for doc in order.source_documents) or any(
        not current_reader(table.document) for table in order.context.selection_sources
    ):
        return "WORKBOOK_READER_CHANGED"
    # Alias and completeness policy changes need not change the link version.
    if order.registry != reviewed_aliases():
        return "UNSUPPORTED_ORDER_CONTEXT"
    return None


def mica_layout(role, layout_profile=None):
    profile = f"mica-{role}-v1" if layout_profile is None else layout_profile
    if role not in _COLUMNS or not supported_layout(role, profile):
        raise ValueError("Unknown Mica role or layout")
    headers = {"CURRENT_ORDER": V2_HEADERS.get(profile, _COLUMNS[role])}
    if role == "pins":
        headers.update(
            HISTORICAL_REFERENCE=("Prior order connection",), PLANNED_USE=("Planned use",)
        )
    return LayoutProfile(
        profile_id=profile,
        role=role,
        sheet=role,
        preamble_rows=1,
        required_headers=headers,
    )


def stored_layout(source: SourceDocument) -> LayoutProfile | None:
    """External selections use fixed tables, without an order scope band."""
    if source.role in _EXTRA:
        return None
    return mica_layout(source.role, source.layout_profile)


def _rows(sheet, headers):
    if (
        sheet.sheet_state != "visible"
        or sheet.merged_cells.ranges
        or sheet.max_column != len(headers)
        or sheet.max_row < 2
        or any(d.hidden for d in sheet.column_dimensions.values())
        or any(d.hidden for d in sheet.row_dimensions.values())
    ):
        raise ValueError("Unsupported native decision layout")
    values = []
    for row in sheet.iter_rows():
        if any(
            c.data_type != "s"
            or c.hyperlink
            or c.comment
            or type(c.value) is not str
            or not c.value.strip()
            for c in row
        ):
            raise ValueError("Only literal decision cells are supported")
        values.append(tuple(c.value for c in row))
    if values[0] != headers:
        raise ValueError("Unexpected native decision headers")
    return values[1:]


def _selection_source(doc, book):
    parent = doc.role == "parent-decision"
    required = {"Decision", "Selections"} if parent else {"Submission"}
    if book.chartsheets or {sheet.title for sheet in book.worksheets} != required:
        raise ValueError("Unexpected native decision worksheet")
    meta = {}
    if parent:
        [record] = _rows(book["Decision"], _DECISION)
        if record[0] != doc.business_revision or record[3] != "HISTORICAL_REFERENCE":
            raise ValueError("Unpinned parent decision revision or scope")
        rules = json.loads(record[5])
        if not isinstance(rules, list):
            raise ValueError("Expected parent rule IDs")
        meta = dict(
            parent_order=record[1],
            parent_knowledge=record[2],
            parent_demand=record[4],
            parent_rules=tuple(rules),
        )
    sheet = "Selections" if parent else "Submission"
    rows = _rows(book[sheet], _HISTORY if parent else _SUBMITTED)
    if any(r[0] != doc.business_revision for r in rows):
        raise ValueError("Mixed native decision revisions")
    return SelectionSource(
        document=doc,
        sheet=sheet,
        scope="HISTORICAL_REFERENCE" if parent else "SUBMITTED",
        rows=tuple(SelectionInput(function_id=r[1], config_revision_id=r[2]) for r in rows),
        **meta,
    )


def _check_native_title(data, source):
    sheets, _ = _order_sheets(
        data, _ARCHIVE, dense_rows=True, require_visible=source.role in _EXTRA
    )
    if source.role in _EXTRA:
        return None
    if source.role not in sheets:
        raise ValueError("Missing declared worksheet")
    # Editable worksheets may synthesize a missing value from a hyperlink.
    # Bind the declared revision to the original literal before using that view.
    title = sheets[source.role].literal_a1
    if title != f"{source.business_revision}  ·  {source.role}":
        raise ValueError("Unexpected native title, revision or preamble")
    return title


def _parse(source, display_name=None):
    if not current_reader(source) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", source.business_revision
    ):
        raise ValueError("Invalid native order revision or profile")
    data = read_guarded_archive(source, _ARCHIVE)
    title = _check_native_title(data, source)
    stable = source.model_copy(update={"original_path": display_name or source.role + ".xlsx"})
    with closing(load_workbook(BytesIO(data), keep_links=False, data_only=False)) as book:
        if source.role in _EXTRA:
            return _selection_source(stable, book)
        if source.role not in {sheet.title for sheet in book.worksheets}:
            raise ValueError("Missing declared worksheet")
        sheet = book[source.role]
        if (
            sheet["A1"].data_type != "s"
            or sheet["A1"].value != title
            or any(
                cell.value is not None or cell.hyperlink or cell.comment for cell in sheet[1][1:]
            )
        ):
            raise ValueError("Unexpected native title, revision or preamble")
    # parse_xlsx rechecks the content hash before it consumes any bytes.
    parsed = parse_xlsx(source, mica_layout(source.role, source.layout_profile))
    if not valid_native_identity(source, parsed.source_blocks):
        raise ReadingChanged("Workbook interpretation changed")
    return parsed.model_copy(update={"document": stable})


def read_order_sources(
    sources: Sequence[SourceDocument],
    knowledge: KnowledgeSnapshot,
    *,
    signal_ids: tuple[str, ...] = (),
    review: ReviewState | None = None,
    display_names: dict[str, str] | None = None,
) -> LinkedOrder:
    """Accept explicit, pinned local files. Callers choose paths, never workbook contents."""
    order, _ = inspect_order_sources(
        sources, knowledge, signal_ids=signal_ids, review=review, display_names=display_names
    )
    return order


def inspect_order_sources(
    sources: Sequence[SourceDocument],
    knowledge: KnowledgeSnapshot,
    *,
    signal_ids: tuple[str, ...] = (),
    review: ReviewState | None = None,
    display_names: dict[str, str] | None = None,
    prior_context: OrderContext | None = None,
) -> tuple[LinkedOrder, tuple[ParseResult, ...]]:
    """Retain the native parsing receipts used to build the linked ledger."""
    if prior_context is not None and signal_ids:
        raise ValueError("Prior context already specifies the active signal inventory")
    roles = {d.role for d in sources}
    revisions = {d.business_revision for d in sources if d.role in _COLUMNS}
    if (
        not roles <= (_COLUMNS.keys() | _EXTRA)
        or len(roles) != len(sources)
        or len(revisions) != 1
        or len({d.document_id for d in sources}) != len(sources)
    ):
        raise ValueError("Expected unique known roles and one business revision")
    parsed, decisions = [], []
    for source in sorted(sources, key=lambda d: d.role):
        result = _parse(source, (display_names or {}).get(source.role))
        if isinstance(result, SelectionSource):
            decisions.append(result)
        else:
            parsed.append(result)
    snapshot = native_order_id([p.document for p in parsed], decisions)
    context = OrderContext(
        order_snapshot_id=snapshot,
        catalog_function_ids=knowledge.function_ids,
        signal_ids=prior_context.signal_ids if prior_context else signal_ids,
        review=review,
        language_profile=prior_context.language_profile if prior_context else "mica-v1",
        rule_scope=prior_context.rule_scope if prior_context else "mica",
        rule_as_of=prior_context.rule_as_of if prior_context else RULE_AS_OF,
        baselines=prior_context.baselines if prior_context else (),
        behavior_domain=prior_context.behavior_domain if prior_context else None,
        selection_sources=tuple(decisions),
    )
    return link_order_receipts(parsed, context), tuple(parsed)


def link_order_receipts(parsed: Sequence[ParseResult], context: OrderContext) -> LinkedOrder:
    """Apply a pinned context to parsed bytes without opening a workbook a second time."""
    order = interpret_order(list(parsed), context)
    issues = [
        *order.issues,
        *decision_issues(context.order_snapshot_id, context.selection_sources),
    ]
    order = order.model_copy(
        update={
            "issues": tuple(issues),
            "unresolved_items": tuple(i.issue_id for i in issues if i.severity == "BLOCKING"),
        }
    )
    return resolve_links(order, reviewed_aliases())


def _inventory(directory):
    if (
        directory.parent.name != "orders"
        or directory.is_symlink()
        or directory.parent.is_symlink()
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", directory.name)
    ):
        raise ValueError("Expected a direct native order directory")
    manifest = directory.parent.parent / "manifest.json"
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError("Expected a regular order inventory")
    with manifest.open("rb") as stream:
        data = stream.read(_ARCHIVE.max_file_bytes + 1)
    if len(data) > _ARCHIVE.max_file_bytes:
        raise ValueError("Inventory too large")
    reject_duplicate_json_keys(data)
    inventory = json.loads(data)
    if not isinstance(inventory, dict) or not isinstance(inventory.get("files"), list):
        raise ValueError("Invalid order inventory")
    prefix = "orders/" + directory.name + "/"
    records = {}
    for entry in inventory["files"]:
        if not isinstance(entry, dict) or type(entry.get("path")) is not str:
            raise ValueError("Invalid file inventory record")
        if not entry["path"].startswith(prefix):
            continue
        role = entry.get("role")
        if (
            type(role) is not str
            or role not in (_COLUMNS.keys() | _EXTRA)
            or role in records
            or entry["path"] != prefix + role + ".xlsx"
            or any(
                type(entry.get(k)) is not str
                for k in ("layout_profile", "business_revision", "sha256")
            )
        ):
            raise ValueError("Unexpected inventory role, path or duplicate entry")
        records[role] = entry
    actual = list(directory.iterdir())
    if {p.name for p in actual} != {role + ".xlsx" for role in records} or any(
        p.is_symlink() or not p.is_file() for p in actual
    ):
        raise ValueError("Order inventory and native files differ")
    return records


def load_native_order(directory: Path, knowledge: KnowledgeSnapshot) -> LinkedOrder:
    records = _inventory(directory)
    revisions = {e["business_revision"] for r, e in records.items() if r in _COLUMNS}
    sources = []
    for role, entry in records.items():
        if role in _EXTRA and (
            entry.get("order_id") not in revisions
            or (role == "parent-decision" and entry.get("scope") != "HISTORICAL_REFERENCE")
        ):
            raise ValueError("Mismatched parent or submission context")
        sources.append(
            SourceDocument(
                document_id=native_document_id(
                    role,
                    entry["business_revision"],
                    "sha256:" + entry["sha256"],
                    PARSER_VERSION,
                    entry["layout_profile"],
                ),
                role=role,
                business_revision=entry["business_revision"],
                byte_hash="sha256:" + entry["sha256"],
                parser_version=PARSER_VERSION,
                layout_profile=entry["layout_profile"],
                original_path=str(directory / (role + ".xlsx")),
            )
        )
    return read_order_sources(sources, knowledge)
