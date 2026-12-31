"""Calibrate one native schedule without reference to a catalog or to another order."""

from datetime import date

from busconfig.desktop.boundary import Fault
from busconfig.desktop.sheets import fits_cell
from busconfig.desktop.workbooks import TOKEN, source, stable
from busconfig.domain.contracts import (
    CURRENT_SCHEDULE_READING,
    ArchiveLimits,
    Completeness,
    ParseResult,
    SourceAssertion,
    SourceBlock,
    TextSpan,
    ValueState,
    XlsxLocator,
)
from busconfig.domain.invariants import source_block_id
from busconfig.domain.order_sources import (
    SCHEDULE_PARSER,
    SCHEDULE_UNITS,
    issue,
    order_id,
    placeholder,
    schedule_marker,
    schedule_problem,
    schedule_reference,
)
from busconfig.domain.schedule_facts import isolated_action_question
from busconfig.domain.serialization import canonical_hash
from busconfig.ingest.calibrated_xlsx import address, read_grid
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.orders.templates import parse_clause, single_demand

# Only these exact two-level paths have a reviewed meaning. Column order and sheet
# names are learned when the engineer accepts a layout, never inferred on replay.
_CURRENT = "CURRENT_ORDER"
_HISTORY = "HISTORICAL_REFERENCE"
_SCOPES = {
    "本单": _CURRENT,
    "基础订单": _HISTORY,
    "原修订": _HISTORY,
    "改前": _HISTORY,
    "规划": "PLANNED_USE",
}
_TITLES = {"vehicle": "选装清单", "pins": "端子分配", "switches": "操作面板", "logic": "低压控制"}
_FIELDS = {
    "vehicle": {
        "本单": {
            "项目": "Item",
            "设备号": "Component ID",
            "选配": "option_selected",
            "数量（件）": "count",
            "位置": "Location",
            "限定条件": "qualification",
            "订货要求": "要求",
        },
        "基础订单": {"订货要求": "要求"},
    },
    "pins": {
        "本单": {
            "功能编号": "Item",
            "设备号": "Component ID",
            "控制器": "controller",
            "端子": "pin",
            "方向": "direction",
            "对端": "peer",
            "极性": "polarity",
            "复用条件": "multiplex",
            "接线要求": "要求",
        },
        "规划": {"对端": "peer"},
        "基础订单": {"对端": "peer"},
    },
    "switches": {
        "本单": {
            "部件": "Item",
            "设备号": "Component ID",
            "位置": "Location",
            "入口类型": "entry",
            "报文角色": "message_role",
            "通道": "channel",
            "使能": "enabled",
            "操作要求": "要求",
        },
        "改前": {"通道": "channel"},
    },
    "logic": {
        "本单": {
            "功能编号": "Item",
            "主体": "Component ID",
            "前态": "prior",
            "事件": "event",
            "守卫": "guard",
            "动作": "action",
            "时窗（毫秒）": "window_ms",
            "复位": "reset",
            "例外": "exception",
            "控制要求": "要求",
        },
        "原修订": {"控制要求": "要求"},
    },
}
_RESERVED = frozenset(
    key for role in _FIELDS.values() for columns in role.values() for key in columns.values()
)
_MERGE = {"vehicle": "Item", "pins": "controller"}


def _literal(grid, pos):
    if grid.problem(pos):
        raise Fault("UNSAFE_HEADER_" + address(*pos))
    return grid.cell(pos).value


def _metadata(grid, role):
    if _literal(grid, (1, 1)) != _TITLES[role]:
        raise Fault("ROLE_A1")
    labels = ("订单号", "修订", "生效日", "明细数")
    for i, label in enumerate(labels):
        pos = 2, 2 * i + 1
        if _literal(grid, pos) != label:
            raise Fault("METADATA_" + address(*pos))
    name, revision, as_of, count = (_literal(grid, (2, c)) for c in (2, 4, 6, 8))
    if type(name) is not str or not name.strip() or len(name) > 128:
        raise Fault("ORDER_B2")
    if type(revision) is not str or not TOKEN.fullmatch(revision):
        raise Fault("REVISION_D2")
    try:
        when = date.fromisoformat(as_of)
        if when.isoformat() != as_of:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise Fault("DATE_F2") from exc
    if type(count) is not int or not 1 <= count <= 10000:
        raise Fault("COUNT_H2")
    return (name, revision, when), count


def _layout(grid, role, count):
    positions = grid.cells.keys() | grid.formulas.keys() | grid.images.keys() | grid.caches
    band = min((r for r, _ in positions if r > 2), default=0)
    if not 3 <= band <= 10:
        raise Fault("SCOPE_A3")
    top = band + 1
    expected = {
        (s, name): key for s, fields in _FIELDS[role].items() for name, key in fields.items()
    }
    width = len(expected)
    for pos, (anchor, _) in sorted(grid.merges.items()):
        row, col = pos
        if not (
            row == anchor[0] == band
            and col <= width
            or top < anchor[0] <= row <= top + count
            and anchor[1] == col <= width
        ):
            raise Fault("MERGE_" + address(*pos))
    columns = []
    for c in range(1, width + 1):
        pos = (band, c)
        origin, region = grid.merges.get(pos, (pos, None))
        _literal(grid, pos)
        scope = _literal(grid, origin)
        label = _literal(grid, (top, c))
        key = expected.pop((scope, label), None)
        if not key:
            raise Fault("HEADER_" + address(top, c))
        columns.append(
            {
                "header": key,
                "label": label,
                "header_cell": address(top, c),
                "scope_text": scope,
                "scope_cell": address(*origin),
                "scope_range": region,
                "statement_scope": _SCOPES[scope],
                "unit": SCHEDULE_UNITS.get(key),
            }
        )
    for pos, (anchor, _) in grid.merges.items():
        if pos[0] > top and columns[pos[1] - 1]["header"] != _MERGE.get(role):
            raise Fault("MERGE_" + address(*anchor))
    rows = set()
    for row, col in sorted(positions):
        if row > top:
            rows.add(row)
        if (row <= 2 and col > (1 if row == 1 else 8)) or (row > 2 and col > width):
            raise Fault("OUTSIDE_" + address(row, col))
    if rows != set(range(top + 1, top + count + 1)):
        raise Fault("EXTENT_H2")
    return {
        "role": role,
        "version": SCHEDULE_PARSER,
        "sheet": grid.sheet,
        "header_row": top,
        "columns": columns,
        "ignored": grid.ignored,
        "inherit": _MERGE.get(role),
        "row_count_cell": "H2",
    }


def _check_value(key, value, pos):
    try:
        return schedule_problem(key, value)
    except ValueError:
        raise Fault("VALUE_" + address(*pos)) from None


def _requirement_review(values):
    # A heading, question or exception may govern all subsequent lines. Never
    # promote a recognizable fragment of an unrecognized paragraph.
    text = values.get("要求")
    if not text or schedule_marker(text):
        return None
    for line in text.splitlines():
        if not line.strip():
            continue
        clause = parse_clause(line.strip(), frozenset())
        if not clause or line != line.lstrip():
            return "unverified context"
        if clause.kind == "FACT" and (
            placeholder(clause.value)
            or (isinstance(clause.value, str) and schedule_marker(clause.value))
        ):
            return "unverified value"
        if clause.kind == "DEMAND":
            if clause.key != values.get("Item"):
                return "conflicting demand"
            if clause.value and (
                values.get("option_selected") is False
                or values.get("enabled") is False
                or values.get("count") == 0
            ):
                return "conflicting demand"
    return None


def _local_question(observations, values):
    """Only a typed action can be isolated, never an uncertain requirement."""
    problems = [
        (meta["header"], cell.value, reason)
        for _, meta, cell, reason in observations
        if reason and meta["statement_scope"] == _CURRENT
    ]
    if len(problems) != 1:
        return False
    key, text, reason = problems[0]
    return (
        key == "action"
        and reason == "unresolved wording"
        and isolated_action_question(text, values)
        and single_demand(values.get("要求"), values.get("Item"), _RESERVED)
    )


def _row(grid, document, layout, row, *, current):
    subject = order_id(
        "ROW", document.document_id, document.byte_hash, document.business_revision, grid.sheet, row
    )
    observations = []
    values = {}
    for col, field in enumerate(layout["columns"], 1):
        pos = (row, col)
        origin, region = grid.merges.get(pos, (pos, None))
        cell = grid.cell(origin)
        key = field["header"]
        meta = dict(
            field,
            data_type=cell.kind,
            row_hidden=row in grid.markers.hidden_rows,
            column_hidden=col in grid.markers.hidden_columns,
            schedule=SCHEDULE_PARSER,
        )
        if region:
            meta["merged_range"] = region
            if origin != pos:
                meta["inherited_from"] = address(*origin)
        if origin in grid.formulas:
            meta["formula_cell"] = grid.formulas[origin]
        if pos in grid.images:
            meta["images"] = grid.images[pos]
        problem = grid.problem(origin) or grid.problem(pos)
        if problem and origin != pos:
            meta["origin_review"] = grid.problem(origin)
        if not problem and field["statement_scope"] == _CURRENT:
            problem = _check_value(key, cell.value, pos)
            if not problem:
                values[key] = cell.value
        observations.append((pos, meta, cell, problem))

    # Never let an orphaned demand outlive its identity or override an explicit
    # negative. A row on the option list by itself supplies no demand.
    review = _requirement_review(values)
    uncertain = any(p and m["statement_scope"] == _CURRENT for _, m, _, p in observations)
    local = current and uncertain and not review and _local_question(observations, values)
    for pos, meta, cell, problem in observations:
        if meta["header"] == "要求" and meta["statement_scope"] == _CURRENT:
            problem = problem or review or ("unverified row" if uncertain else None)
        if problem:
            meta["review"] = problem
        text = cell.text
        # The audit workbook also retains unresolved, historical and planned
        # cells. Reject a lossy source before the engineer approves the layout.
        if not fits_cell(text):
            raise Fault("TEXT_LIMIT_" + address(*pos))
        locator = XlsxLocator(
            sheet=grid.sheet, cells=(address(*pos),), text_span=TextSpan(start=0, end=len(text))
        )
        block = SourceBlock(
            block_id=source_block_id(document, locator),
            document_id=document.document_id,
            document_hash=document.byte_hash,
            locator=locator,
            raw_text=text,
            formatting=meta,
            effective_status="UNRESOLVED" if problem else "CURRENT",
        )
        if problem:
            # Neither the question nor its associated requirement supplies
            # an assertion. Keep both unresolved, with their original spans.
            scoped = local and meta["statement_scope"] == _CURRENT
            yield block, None, "UNKNOWN_REQUIRED_FIELD" if scoped else "PARSE_INCOMPLETE"
            continue
        state = schedule_marker(text) or ValueState.KNOWN
        yield (
            block,
            SourceAssertion(
                assertion_id=order_id(
                    "ASSERT", document.parser_version, document.layout_profile, block.block_id
                ),
                subject_id=subject,
                property=meta["header"],
                source_block_ids=(block.block_id,),
                statement_scope=meta["statement_scope"],
                value_state=state,
                value=cell.value if state == ValueState.KNOWN else None,
                raw_text=text,
                origin="NATIVE_DOCUMENT",
            ),
            None,
        )


def read_schedule(path, role, key, expected=None, *, reading):
    doc = source(path, role, SCHEDULE_PARSER, key)
    try:
        grid = read_grid(doc)
    except ArchiveGuardError as exc:
        raise Fault(exc.code) from exc
    info, count = _metadata(grid, role)
    layout = _layout(grid, role, count)
    if expected is not None and canonical_hash(layout) != canonical_hash(expected):
        raise Fault("LAYOUT_DRIFT")
    profile = f"{role}-{canonical_hash(layout)[7:]}"
    doc = stable(doc, info[1]).model_copy(
        update={"layout_profile": profile, "parser_version": SCHEDULE_PARSER}
    )
    blocks, assertions, problems = [], [], []
    start = layout["header_row"] + 1
    for number in range(start, start + count):
        for b, assertion, code in _row(
            grid, doc, layout, number, current=reading == CURRENT_SCHEDULE_READING
        ):
            blocks.append(b)
            if assertion:
                assertions.append(assertion)
            elif not schedule_reference(b) or b.formatting.get("images"):
                # A drawing is an overlay. Its anchor alone cannot prove that
                # it stays within a historical or planned field.
                location = f"{grid.sheet}!{b.locator.cells[0]}"
                problems.append(
                    issue(
                        code,
                        doc.document_id,
                        location,
                        [b.block_id],
                        f"{location}: {b.formatting['review']}",
                    )
                )
    return (
        info,
        ParseResult(
            document=doc,
            archive_limits=ArchiveLimits(),
            source_blocks=tuple(blocks),
            assertions=tuple(assertions),
            issues=tuple(problems),
            completeness=Completeness(
                complete=not problems,
                mandatory_sections_found=True,
                supported_regions=(
                    f"{grid.sheet}!A{start}:{address(start + count - 1, len(layout['columns']))}",
                ),
                unsupported_regions=tuple(p.resolution_target for p in problems),
                mapped_columns=tuple(field["header_cell"] for field in layout["columns"]),
                unmapped_columns=(),
            ),
        ),
        layout,
    )
