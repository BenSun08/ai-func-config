"""Native schedule coverage and a separate, unchanged standardized control."""

from base64 import b64decode
from zipfile import ZipFile

import pytest
from lxml import etree
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Font
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.xml.constants import (
    DRAWING_NS,
    PKG_REL_NS,
    REL_NS,
    SHEET_DRAWING_NS,
    SHEET_MAIN_NS,
)

from busconfig.desktop import intake
from busconfig.desktop.boundary import Fault
from busconfig.desktop.runs import compute, inputs
from busconfig.desktop.storage import digest
from busconfig.domain.invariants import SourceIdentityError
from busconfig.domain.serialization import canonical_hash
from busconfig.orders.replay import replay_issue
from synthetic.renderers.desktop import CASES
from synthetic.renderers.quartz import SCHEDULES, schedule, schedules


def paths(folder):
    files = {role: folder / f"{role}.xlsx" for role in SCHEDULES}
    return {role: (path, digest(path.read_bytes())) for role, path in files.items()}


@pytest.fixture
def native(tmp_path):
    return schedules(tmp_path / "原件")


def test_visible_unparsed_request_finds_a_whole_chapter_without_activating_it(native, tmp_path):
    from busconfig.desktop import library
    from busconfig.retrieval.candidates import discover_candidates
    from busconfig.retrieval.evidence import prepare_assessments
    from synthetic.renderers.quartz_word import chapters

    book = chapters()
    for number, name, count in (("3", "舱外引导灯", 2), ("4", "备用功能说明及反馈输出", 1)):
        book.add_heading(f"08.{number} {name}", 2)
        book.add_paragraph(f"版本数 {count}")
        for i in range(1, count + 1):
            book.add_heading(f"08.{number}.0{i} 灯饰甲{i}", 3)
            book.add_paragraph("琥珀常亮")
            book.add_paragraph("适用条件")
            book.add_paragraph(f"设置 strobe = ZAB99{i}")
    path = tmp_path / "extra.docx"
    book.save(path)
    details = library.read_library(path, key=digest(path.read_bytes()))
    knowledge = library.catalog(canonical_hash(details), details)
    target, quiet = "F-Q-S9-08_3", "F-Q-S9-08_4"
    vehicle = schedule("vehicle")
    sheet = vehicle.active
    for n, text in enumerate(
        (
            "禁止点亮舱外引导灯",
            "功能 F-Q-S9-08_3 必需",
            '="舱外引导灯"',
            "舱外引导灯",
            "舱外引导灯",
            "功能 F-UNKNOWN 必需",
            "功能 F-OUT-15 必需\n设置 strobe = B7\n未知备注",
            "设置 color = blue。另需 F-Q-S9-08_3",
            "设置 color = blue。另需舱外引导灯",
            "设置 strobe = ZAB992。",
            "设置 strobe = ZABC\n设置 color = ZAB992\n待查项",
            "设置 color＝ZAB992。待查项",
            "设置 strobe = ZAB992\n待查项",
            "设置 color = blue, 安装 F-Q-S9-08_3",
            "设置 strobe = ZAB992, 待查项",
            '设置 color=JSON ["blue","ZAB992"]',
            '设置 color=JSON ["blue","ZAB992"]。另需舱外引导灯',
            '设置 color=JSON ["blue",\n"ZAB992"]',
            '设置 color=JSON ["blue",\n"ZAB992"]\n另需舱外引导灯',
            '设置 color=JSON {"x":["blue","ZAB992"]}、另需舱外引导灯',
            "设置 color = blue、设置 strobe = ZAB992",
        ),
        9,
    ):
        sheet.append((f"F-OUT-{n}", f"AUX-{n}", True, 1, "下", None, text, "备用功能说明"))
    sheet["G12"].font = Font(strike=True)
    sheet.row_dimensions[13].hidden = True
    sheet["H2"] = sheet["H2"].value + 21
    vehicle.save(native / "vehicle.xlsx")
    meta, ledger, _ = intake.extract_native(paths(native))
    order = intake.link(ledger, meta, details)
    trace = discover_candidates(order, knowledge, policy="catalog-v1", row_limit=1)
    assert trace.families[quiet].reach == "NO_CLUE"
    assert trace.families[target].reach == "LEXICAL"
    assert target not in trace.confirmed_function_ids
    gaps = {item.source_span.block_id: item for item in trace.unmatched}
    for address in (
        "G9",
        "G10",
        "G16",
        "G17",
        "G18",
        "G21",
        "G22",
        "G23",
        "G25",
        "G27",
        "G28",
        "G29",
    ):
        item = gaps[block(ledger, "vehicle", address).block_id]
        assert item.function_ids == (target,) and item.outcome == "UNRESOLVED_MAPPING"
        assert not item.requirement_id
        if address in {"G25", "G27", "G28"}:
            fields = {
                match.candidate_field
                for query in trace.queries
                for hit in query.hits
                for match in hit.matches
                if match.clause_id == item.clause_id
            }
            assert fields and "configuration/strobe" not in fields
    for address in ("G11", "G12", "G13"):
        item = gaps[block(ledger, "vehicle", address).block_id]
        assert not item.function_ids and item.outcome == "UNVERIFIED_SOURCE"
    assert gaps[block(ledger, "vehicle", "G14").block_id].outcome == "NO_MATCH_FOUND"
    assert gaps[block(ledger, "vehicle", "G15").block_id].outcome == "NO_MATCH_FOUND"
    for address in ("G19", "G20", "G24", "G26"):
        assert gaps[block(ledger, "vehicle", address).block_id].outcome == "NO_MATCH_FOUND"
    prep = prepare_assessments(order, knowledge, discovery=trace)
    assert len(prep.packets[target].assessments) == 2 and quiet not in prep.packets
    assert not prep.packets[target].context.requirements
    assert (
        next(a for a in order.root_demands if a.function_id == target).demand_state
        == "UNDETERMINED"
    )
    # “输出” and “反馈” are generic direction and role values in other devices.
    # Keep the same words searchable in a current free-text request.
    sheet["G9"] = "请核实反馈输出"
    vehicle.save(native / "vehicle.xlsx")
    vehicle.close()
    meta, ledger, _ = intake.extract_native(paths(native))
    order = intake.link(ledger, meta, details)
    trace = discover_candidates(order, knowledge, policy="catalog-v1")
    assert trace.families[quiet].reach == "LEXICAL"
    assert quiet not in trace.confirmed_function_ids
    assert {
        c.raw_text
        for query in trace.queries
        for hit in query.hits
        if hit.function_id == quiet
        for match in hit.matches
        for c in query.clauses
        if c.clause_id == match.clause_id
    } == {"请核实反馈输出"}


def block(ledger, role, cell):
    doc = next(d for d in ledger.source_documents if d.role == role)
    return next(
        b
        for b in ledger.source_blocks
        if b.document_id == doc.document_id and b.locator.cells == (cell,)
    )


def _prism_receipts(released, prism):
    # Fixed request ID, generation sequence and node budget. No clocks or model calls.
    receipts = []
    for case in CASES:
        binding = released.bind(prism, case)
        context = inputs(released.app.store, "fixed", 10000)
        draft, _ = compute(context, lambda stage: None)
        receipts.append(
            [
                case,
                binding["ledger"],
                context.manifest["linked"],
                context.knowledge.snapshot_id,
                canonical_hash(draft.decision),
                canonical_hash(draft.validation),
            ]
        )
    return canonical_hash(receipts)


def test_unchanged_prism_receipts_on_ec3b47f(library_client, tmp_path, monkeypatch):
    from busconfig.desktop import experience
    from synthetic.renderers.desktop import render

    # Construct the original v1 project under its historical authoring
    # policy. Replay, validation, source bytes and the frozen pin are real.
    c = library_client
    prism = render(tmp_path / "legacy")
    with monkeypatch.context() as prior:
        prior.setattr(experience, "require_reviewed", lambda store, key: None)
        key = c.import_experience(prism)["draft"]
        c.publish_experience(key)
        result = _prism_receipts(c, prism)
        c.bind(prism, "complete")
        head = c.run()
        confirmation = c.confirm(head)
    assert result == "sha256:412a05a8b1df4511800d706fb10b196f1c789dc8943dcb0c4229443a034775ec"
    c.reopen()
    assert c.rows("confirmations")[0]["receipt"] == confirmation["receipt"]
    assert c.rows("rule_checks")[0]["rule"] == "CALL-GLOW.1"
    before = c.state
    for action in (
        lambda: c.run(),
        lambda: c.bind(prism),
        lambda: c.mutate("experience.publish", draft=key),
    ):
        with pytest.raises(Fault, match="COUNTEREXAMPLE_REQUIRED"):
            action()
        assert c.state == before


def test_reviewed_prism_receipts_have_their_own_pin(released, prism):
    assert _prism_receipts(released, prism) == (
        "sha256:550f0808e769dcf5a80f49e913ff262324519946ad833c4931f52c471ea962a8"
    )


def test_distinct_layouts_do_not_silently_enter_the_standard_reader(native):
    for role, (file, pin) in paths(native).items():
        with pytest.raises(Fault, match="WRONG_WORKSHEET"):
            intake.read_order(file, role, pin)


def test_calibrated_variants_identity_history_and_spans(native, tmp_path):
    metadata, ledger, layouts = intake.extract_native(paths(native))
    assert metadata["order"] == "QUARTZ-1" and not ledger.issues
    assert not ledger.context.catalog_function_ids and len(ledger.requirements) == 10
    assert replay_issue(ledger) is None
    assert set(layouts) == set(SCHEDULES)
    assert {layout["header_row"] for layout in layouts.values()} == {4, 5, 6, 7}
    assert all(layout["ignored"] == ["填表说明"] for layout in layouts.values())
    assert block(ledger, "vehicle", "A6").formatting["inherited_from"] == "A5"
    assert block(ledger, "vehicle", "A6").raw_text == "F-Q-S1-08_2"
    assert block(ledger, "pins", "E6").raw_text == "首行\n次行"
    assert block(ledger, "logic", "I8").raw_text == "再按不重复"
    assert block(ledger, "logic", "G8").formatting["unit"] == "ms"
    assert block(ledger, "switches", "E7").raw_text == "事件"
    assert block(ledger, "switches", "E8").raw_text == "反馈"
    assert block(ledger, "pins", "C6").raw_text == "001"
    assert block(ledger, "pins", "C7").raw_text == "001"
    assert {a.value for a in ledger.assertions if a.property == "controller"} == {"MAIN", "AUX"}
    prior = [c for c in ledger.clauses if c.statement_scope != "CURRENT_ORDER"]
    assert len(prior) == 12
    assert all(c.disposition == "IRRELEVANT" and not c.requirement_id for c in prior)
    assert {c.statement_scope for c in prior} == {"HISTORICAL_REFERENCE", "PLANNED_USE"}
    assert all(a.value != "old" for a in ledger.assertions)
    for c in ledger.clauses:
        b = next(b for b in ledger.source_blocks if b.block_id == c.source_span.block_id)
        span = c.source_span.text_span
        assert b.raw_text[span.start : span.end] == c.raw_text
    other = paths(schedules(tmp_path / "另一单", alternative=True))
    info, changed, reused = intake.extract_native(other, profiles=layouts)
    assert reused == layouts and info["order"] == "QUARTZ-2"
    assert changed.order_snapshot_id != ledger.order_snapshot_id
    with pytest.raises(Fault, match="MIXED_ORDERS"):
        intake.extract_native(paths(native) | {"logic": other["logic"]}, profiles=layouts)


def save(folder, role, book):
    book.save(folder / f"{role}.xlsx")
    book.close()
    return paths(folder)


def test_reordered_columns_need_new_calibration_and_recheck_field_types(native):
    _, _, original = intake.extract_native(paths(native))
    book = schedule("pins")
    sheet = book.active
    for n in (5, 6, 7):
        sheet[f"C{n}"].value, sheet[f"D{n}"].value = sheet[f"D{n}"].value, sheet[f"C{n}"].value
    moved = save(native, "pins", book)
    with pytest.raises(Fault, match="PINS_LAYOUT_DRIFT"):
        intake.extract_native(moved, profiles=original)
    _, ledger, calibrated = intake.extract_native(moved)
    assert calibrated["pins"] != original["pins"]
    assert block(ledger, "pins", "D7").formatting["header"] == "pin"
    book.active["C6"] = "供应商"
    with pytest.raises(Fault, match="PINS_VALUE_C6"):
        intake.extract_native(save(native, "pins", book), profiles=calibrated)


@pytest.mark.parametrize(
    "role,cell,value,reason",
    [
        ("vehicle", "C4", "安装", "VEHICLE_HEADER_C4"),
        ("vehicle", "D5", False, "VEHICLE_VALUE_D5"),
        ("vehicle", "H2", 3, "VEHICLE_EXTENT_H2"),
        ("vehicle", "H2", True, "VEHICLE_COUNT_H2"),
        ("logic", "G7", "时窗（秒）", "LOGIC_HEADER_G7"),
        ("logic", "B2", "=1", "LOGIC_UNSAFE_HEADER_B2"),
        ("logic", "F2", "2026-02-29", "LOGIC_DATE_F2"),
        ("logic", "L9", "未登记", "LOGIC_OUTSIDE_L9"),
        ("pins", "B4", "基础订单", "PINS_HEADER_B5"),
        ("pins", "C7", 1, "PINS_VALUE_C7"),
        ("switches", "E7", "其他", "SWITCHES_VALUE_E7"),
        ("switches", "D2", "R2", "MIXED_ORDERS"),
        ("switches", "F2", "2026-05-02", "MIXED_ORDERS"),
    ],
)
def test_unsafe_metadata_drift_truncation_and_mixed_inputs(native, role, cell, value, reason):
    book = schedule(role)
    book.active[cell] = value
    with pytest.raises(Fault, match=reason):
        intake.extract_native(save(native, role, book))


def test_merges_only_inherit_the_registered_parent_in_its_actual_range(native):
    book = schedule("vehicle")
    book.active["A7"] = None
    _, ledger, _ = intake.extract_native(save(native, "vehicle", book))
    assert block(ledger, "vehicle", "A7").effective_status == "UNRESOLVED"
    assert block(ledger, "vehicle", "G7").effective_status == "UNRESOLVED"
    assert len(ledger.requirements) == 9
    book = schedule("vehicle")
    book.active.merge_cells("B5:B6")
    with pytest.raises(Fault, match="VEHICLE_MERGE_B5"):
        intake.extract_native(save(native, "vehicle", book))
    book = schedule("vehicle")
    book.active.row_dimensions[5].hidden = True
    _, ledger, _ = intake.extract_native(save(native, "vehicle", book))
    assert block(ledger, "vehicle", "A6").formatting["origin_review"] == "hidden"
    assert len(ledger.requirements) == 8


def test_unknown_explicit_negative_zero_absent_and_not_applicable_do_not_collapse(native):
    book = schedule("vehicle")
    sheet = book.active
    sheet["C5"], sheet["D5"], sheet["F5"] = False, 0, "未知"
    sheet["F6"], sheet["F7"] = "不适用", "功能 F-INJECT 必需"
    sheet["G8"] = None
    _, ledger, _ = intake.extract_native(save(native, "vehicle", book))
    assert replay_issue(ledger) is None

    def assertion(address):
        b = block(ledger, "vehicle", address)
        return next(a for a in ledger.assertions if a.source_block_ids == (b.block_id,))

    assert assertion("C5").value is False
    assert type(assertion("D5").value) is int and assertion("D5").value == 0
    assert assertion("F5").value_state == assertion("F8").value_state == "MISSING"
    assert assertion("F5").raw_text == "未知" and assertion("F8").raw_text == ""
    assert assertion("F6").value_state == "NOT_APPLICABLE"
    assert not any(c.function_id == "F-INJECT" for c in ledger.clauses)
    assert block(ledger, "vehicle", "G5").formatting["review"] == "conflicting demand"
    assert len(ledger.requirements) == 8


@pytest.mark.parametrize("damage", ["formula", "strike", "rich", "hidden", "question", "image"])
def test_uncertain_logic_remains_located_and_cannot_supply_positive_proof(native, damage):
    book = schedule("logic")
    cell = book.active["J8"]
    if damage == "formula":
        cell.value = '="功能 F-Q-S5-08_2 必需"'
    elif damage == "strike":
        cell.font = Font(strike=True)
    elif damage == "rich":
        cell.value = CellRichText([TextBlock(InlineFont(strike=True), cell.value), "？"])
    elif damage == "hidden":
        book.active.row_dimensions[8].hidden = True
    elif damage == "question":
        cell.value = "再按是否重复？"
    elif damage == "image":
        cell.value = "见图 1"
    _, ledger, _ = intake.extract_native(save(native, "logic", book))
    b = block(ledger, "logic", "J8")
    assert any(b.block_id in i.evidence_ids for i in ledger.issues)
    assert not any(c.requirement_id for c in ledger.clauses if c.source_span.block_id == b.block_id)
    if damage == "formula":
        assert b.raw_text.startswith("=") and b.formatting["formula_cell"] == "J8"
    if damage == "image":
        assert b.formatting["review"] == "missing image"
    assert replay_issue(ledger) is None


def test_native_link_coverage_is_independent_of_order_history_and_option_listing(native):
    metadata, ledger, _ = intake.extract_native(paths(native))
    details = {"scope": "Q", "types": {f"F-Q-S{n}-08_2": {} for n in range(1, 10)}}
    linked = intake.link(ledger, metadata, details)
    assert len(linked.instances) == 10 and len(linked.root_demands) == 9 and not linked.issues
    assert all(f.value not in ("未来", "旧灯", "00", "old") for f in linked.facts)
    assert replay_issue(linked) is None
    book = schedule("vehicle")
    book.active["G8"] = None
    metadata, ledger, _ = intake.extract_native(save(native, "vehicle", book))
    result = intake.link(ledger, metadata, details)
    assert sum(d.demand_state == "REQUIRED" for d in result.root_demands) == 8
    assert [d.function_id for d in result.root_demands if d.demand_state == "UNDETERMINED"] == [
        "F-Q-S9-08_2"
    ]


@pytest.mark.parametrize(
    "role,cell,value",
    [
        ("pins", "C6", " / "),
        ("pins", "B6", " unknown "),
        ("logic", "I8", "是否重复"),
        ("logic", "I8", "按下不重复？"),
        ("logic", "F8", "动作已取消。"),
        ("logic", "F8", "已停用"),
        ("logic", "F8", "已失效"),
        ("logic", "F8", "已废止"),
        ("logic", "J8", '功能 F-Q-S5-08_2 必需\n设置 pattern = JSON {"x":["UNKNOWN"]}'),
        ("logic", "J8", "若未安装\n  功能 F-Q-S5-08_2 必需\n  设置 pattern = pulse"),
        ("logic", "J8", "功能 F-Q-S5-08_2 必需\n设置 pattern = UNKNOWN"),
        ("logic", "J8", "功能 F-Q-S8-08_2 必需"),
        ("switches", "G7", False),
    ],
)
def test_unproved_scope_does_not_promote_a_fragment(native, role, cell, value):
    book = schedule(role)
    book.active[cell] = value
    _, ledger, _ = intake.extract_native(save(native, role, book))
    assert block(ledger, role, cell).raw_text == str(value)
    assert ledger.issues and len(ledger.requirements) == 9
    assert sum(a.property == "pattern" for a in ledger.assertions) == 9
    assert replay_issue(ledger) is None


@pytest.mark.parametrize("role,cell", [("logic", "K8"), ("pins", "A6")])
def test_history_and_plans_retain_formula_evidence_without_blocking_current_cells(
    native, role, cell
):
    book = schedule(role)
    book.active[cell] = '="功能 F-INJECT 必需"'
    metadata, ledger, _ = intake.extract_native(save(native, role, book))
    item = block(ledger, role, cell)
    assert item.effective_status == "UNRESOLVED" and item.formatting["review"] == "formula"
    assert not any(item.block_id in a.source_block_ids for a in ledger.assertions)
    assert {c.disposition for c in ledger.clauses if c.source_span.block_id == item.block_id} == {
        "IRRELEVANT"
    }
    details = {"scope": "Q", "types": {f"F-Q-S{n}-08_2": {} for n in range(1, 10)}}
    linked = intake.link(ledger, metadata, details)
    assert not linked.issues and len(linked.root_demands) == 9
    assert replay_issue(linked) is None


def test_not_applicable_and_unknown_requirements_have_distinct_diagnostics(native):
    book = schedule("logic")
    book.active["J8"], book.active["J9"] = "不适用", "未知"
    _, ledger, _ = intake.extract_native(save(native, "logic", book))
    assert len(ledger.issues) == 1 and len(ledger.requirements) == 8
    assert block(ledger, "logic", "J9").block_id in ledger.issues[0].evidence_ids
    assert replay_issue(ledger) is None


def test_native_schedules_use_the_original_guarded_bytes(native):
    old = paths(native)
    book = schedule("vehicle")
    book.active["G5"].hyperlink = "https://example.invalid/external"
    new = save(native, "vehicle", book)
    with pytest.raises(SourceIdentityError, match="SOURCE_HASH_MISMATCH"):
        intake.extract_native(old)
    with pytest.raises(Fault, match="VEHICLE_UNSAFE_OFFICE_PACKAGE"):
        intake.extract_native(new)
    book = schedule("vehicle")
    book.create_sheet("未登记")
    with pytest.raises(Fault, match="VEHICLE_NATIVE_WORKSHEETS"):
        intake.extract_native(save(native, "vehicle", book))


def test_cached_array_followers_are_not_promoted_to_literal_evidence(native):
    book = schedule("logic")
    book.active["J8"] = ArrayFormula("J8:J9", "=A1")
    # J9 still contains a valid-looking demand. It is owned by the formula.
    _, ledger, _ = intake.extract_native(save(native, "logic", book))
    for location in ("J8", "J9"):
        item = block(ledger, "logic", location)
        assert item.formatting["formula_cell"] == "J8"
        assert item.effective_status == "UNRESOLVED"
    assert len(ledger.requirements) == 8


def add_image(file, start, end=None):
    def marker(name, pos):
        row, col = pos
        return f"<{name}><row>{row - 1}</row><col>{col - 1}</col></{name}>"

    anchor = "twoCellAnchor" if end else "oneCellAnchor"
    extent = marker("to", end) if end else '<ext cx="9525" cy="9525"/>'
    with ZipFile(file) as z:
        parts = {name: z.read(name) for name in z.namelist()}
    image = b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )

    def relation(kind, target):
        return (
            f'<Relationships xmlns="{PKG_REL_NS}"><Relationship Id="rId1" '
            f'Type="{REL_NS}/{kind}" Target="{target}"/></Relationships>'
        ).encode()

    xml = etree.fromstring(parts["xl/worksheets/sheet1.xml"])
    etree.SubElement(xml, f"{{{SHEET_MAIN_NS}}}drawing", {f"{{{REL_NS}}}id": "rId1"})
    parts["xl/worksheets/sheet1.xml"] = etree.tostring(xml)
    parts["xl/worksheets/_rels/sheet1.xml.rels"] = relation("drawing", "../drawings/figure.xml")
    parts["xl/drawings/figure.xml"] = (
        f'<wsDr xmlns="{SHEET_DRAWING_NS}" xmlns:a="{DRAWING_NS}" xmlns:r="{REL_NS}">'
        f"<{anchor}>{marker('from', start)}{extent}"
        f'<pic><blipFill><a:blip r:embed="rId1"/></blipFill></pic></{anchor}></wsDr>'
    ).encode()
    parts["xl/drawings/_rels/figure.xml.rels"] = relation("image", "../media/one.png")
    parts["xl/media/one.png"] = image
    with ZipFile(file, "w") as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return image


def test_anchored_picture_is_retained_as_unresolved_evidence_without_image_decoding(native):
    image = add_image(native / "logic.xlsx", (8, 6))
    _, ledger, _ = intake.extract_native(paths(native))
    item = block(ledger, "logic", "F8")
    assert item.raw_text == "提示" and item.effective_status == "UNRESOLVED"
    assert item.model_dump(mode="json")["formatting"]["images"] == [
        {"anchor": "F8", "digest": digest(image)}
    ]
    assert len(ledger.requirements) == 9
    assert replay_issue(ledger) is None


def test_drawing_starting_in_a_plan_obscures_every_current_cell_it_covers(native):
    image = add_image(native / "pins.xlsx", (6, 1), (7, 10))
    _, ledger, _ = intake.extract_native(paths(native))
    assert len(ledger.requirements) == 8 and ledger.issues
    for row in (6, 7):
        for col in "ABCDEFGHIJ":
            b = block(ledger, "pins", f"{col}{row}")
            assert b.effective_status == "UNRESOLVED"
            assert b.model_dump(mode="json")["formatting"]["images"] == [
                {"anchor": "A6", "range": "A6:J7", "digest": digest(image)}
            ]
            assert not any(b.block_id in a.source_block_ids for a in ledger.assertions)
        assert block(ledger, "pins", f"K{row}").effective_status == "CURRENT"
    assert replay_issue(ledger) is None


def test_image_without_cell_extent_cannot_be_dismissed_as_planned(native):
    add_image(native / "pins.xlsx", (6, 1))
    _, ledger, _ = intake.extract_native(paths(native))
    b = block(ledger, "pins", "A6")
    assert any(b.block_id in issue.evidence_ids for issue in ledger.issues)


@pytest.mark.parametrize("end", [(5, 10), (6, 0), (1048576, 16384), (6, 16385)])
def test_invalid_or_oversized_image_extent_is_rejected_before_expansion(native, end):
    add_image(native / "pins.xlsx", (6, 1), end)
    with pytest.raises(Fault, match="PINS_INVALID_XLSX"):
        intake.extract_native(paths(native))


def test_hand_labelled_current_facts_and_all_native_locations(native):
    # Independent development annotations. All ten rows matter, including the
    # second vehicle, cross-controller terminal and same-channel feedback row.
    _, ledger, _ = intake.extract_native(paths(native))
    cells = {(b.document_id, b.locator.cells[0]): b for b in ledger.source_blocks}
    assert len(cells) == len(ledger.source_blocks) == 94
    by_role = {d.document_id: d.role for d in ledger.source_documents}
    columns = {
        "vehicle": (
            "Item",
            "Component ID",
            "option_selected",
            "count",
            "Location",
            "qualification",
            "要求",
        ),
        "pins": (
            "controller",
            "pin",
            "direction",
            "peer",
            "Component ID",
            "polarity",
            "multiplex",
            "Item",
            "要求",
        ),
        "switches": (
            "Item",
            "entry",
            "Location",
            "message_role",
            "channel",
            "enabled",
            "Component ID",
            "要求",
        ),
        "logic": (
            "Component ID",
            "Item",
            "prior",
            "event",
            "guard",
            "action",
            "window_ms",
            "reset",
            "exception",
            "要求",
        ),
    }
    expected = {}

    def annotate(role, row, n, pattern, *values):
        owner = f"F-Q-S{n}-08_2"
        start = 2 if role in {"pins", "switches"} else 1
        fields = (*values, f"功能 {owner} 必需\n设置 pattern = {pattern}")
        for col, (key, value) in enumerate(zip(columns[role], fields, strict=True), start):
            expected[role, f"{chr(64 + col)}{row}"] = key, owner if key == "Item" else value

    annotate("vehicle", 5, 1, "sun", None, "ART-1", True, 1, "前", None)
    annotate("vehicle", 6, 1, "sun", None, "ART-2", True, 1, "后", None)
    annotate("vehicle", 7, 7, "sun", None, "EDGE", True, 1, "左", None)
    annotate("vehicle", 8, 9, "sun", None, "FONT", True, 1, "中", None)
    annotate("pins", 6, 2, "wave", "MAIN", "001", "输出", "首行\n次行", "LIGHT-2", "高", None, None)
    annotate("pins", 7, 3, "wave", "AUX", "001", "输出", "首行\n次行", "LIGHT-3", "高", None, None)
    annotate("switches", 7, 4, "flash", None, "总线", "左", "事件", "01", True, "KEY-4")
    annotate("switches", 8, 6, "flash", None, "总线", "右", "反馈", "01", True, "KEY-6")
    for row, n in ((8, 5), (9, 8)):
        annotate(
            "logic",
            row,
            n,
            "pulse",
            f"PANEL-{n}",
            None,
            "静止",
            "首次按下",
            "门关闭",
            "提示",
            0,
            "开门",
            "再按不重复",
        )
    primary = {
        a.source_block_ids[0]: a
        for a in ledger.assertions
        if a.property != "pattern" and a.statement_scope == "CURRENT_ORDER"
    }
    actual = {
        (by_role[doc], pos): (primary[b.block_id].property, primary[b.block_id].value)
        for (doc, pos), b in cells.items()
        if b.block_id in primary
    }
    assert len(primary) == len(actual) == 82
    assert sum(value is None for _, value in actual.values()) == 6
    # Compare typed JSON so that true/1 and false/0 cannot pass as equivalent.
    assert {pos: canonical_hash(row) for pos, row in actual.items()} == {
        pos: canonical_hash(row) for pos, row in expected.items()
    }
