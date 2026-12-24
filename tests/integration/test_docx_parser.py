import hashlib
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

import pytest
from docx import Document
from docx.enum.text import WD_BREAK
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from lxml.etree import Element, fromstring
from pydantic import ValidationError

from busconfig.domain.contracts import ParseResult, SourceDocument
from busconfig.ingest.docx_parser import PARSER_VERSION, load_layout_profile, parse_docx

FIXTURES = Path("tests/fixtures/docx")
NATIVE = FIXTURES / "hierarchy.docx"


def parse(path=NATIVE, *, profile_name="hierarchy.profile.json", version="docx-structure-v1"):
    profile = load_layout_profile(FIXTURES / profile_name)
    source = SourceDocument(
        document_id="DOC-DEMO-LIB",
        role="function-library",
        business_revision="library-r4",
        byte_hash="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        original_path=str(path),
        layout_profile=profile.profile_id,
        parser_version=version,
    )
    return parse_docx(source, profile)


def test_configuration_body_keeps_parent_and_nested_table():
    result = parse()
    assert result.completeness.complete
    assert not result.issues
    first, alternate, neighboring = result.configurations
    assert [(u.function_id, u.config_revision_id) for u in result.configurations] == [
        ("F-BEACON", "BEACON-PULSE-R2"),
        ("F-BEACON", "BEACON-PULSE-R1"),
        ("F-LATCH", "LATCH-HOLD-R3"),
    ]
    assert (first.configuration_id, first.revision, first.lifecycle) == ("BEACON-PULSE", "2", None)
    assert alternate.lifecycle == "historical"
    blocks = {b.block_id: b for b in result.source_blocks}
    assert blocks[first.function_heading_id].raw_text == "Beacon"
    assert blocks[first.configuration_heading_id].raw_text == "Pulsed output"
    body = [blocks[i] for i in first.body_block_ids]
    assert [(b.formatting["kind"], b.raw_text) for b in body] == [
        ("paragraph", "Pulse once on contact."),
        ("table", ""),
        ("paragraph", "Input"),
        ("paragraph", "Contacts"),
        ("table", ""),
        ("paragraph", "North"),
        ("paragraph", "South"),
        ("paragraph", "Both are awaited."),
        ("heading", "After reset"),
        ("paragraph", "Hold until released."),
    ]
    loc = body[6].locator
    assert loc.heading_path == ("Bench equipment", "Beacon", "Pulsed output")
    assert loc.table_path == (0, 0) and loc.cell == (0, 1)
    assert loc.xml_path.endswith("/w:tbl[1]/w:tr[1]/w:tc[2]/w:tbl[1]/w:tr[1]/w:tc[2]/w:p[1]")
    assert (loc.text_span.start, loc.text_span.end) == (0, 5)
    assert body[-1].locator.heading_path == (*loc.heading_path, "After reset")
    assert [blocks[i].raw_text for i in alternate.body_block_ids] == ["Wait two ticks."]
    assert [blocks[i].raw_text for i in neighboring.body_block_ids] == ["Keep the latch closed."]
    assert [b.locator.block_index for b in result.source_blocks] == list(range(len(blocks)))
    assert parse().source_blocks == result.source_blocks


def variant(tmp_path, change):
    doc = Document(NATIVE)
    change(doc)
    path = tmp_path / "variant.docx"
    doc.save(path)
    return path


def test_revision_and_embedded_evidence_stays_visible_for_review(tmp_path):
    def change(doc):
        para = doc.paragraphs[3]._p
        para.append(
            parse_xml(f"<w:del {nsdecls('w')}><w:r><w:delText>obsolete</w:delText></w:r></w:del>")
        )
        para.addnext(
            parse_xml(f"<w:ins {nsdecls('w')}><w:p><w:r><w:t>proposed</w:t></w:r></w:p></w:ins>")
        )
        doc.tables[0].cell(0, 0).paragraphs[0]._p.append(
            parse_xml(f"<w:r {nsdecls('w')}><w:object/></w:r>")
        )

    result = parse(variant(tmp_path, change))
    assert not result.completeness.complete
    assert not result.assertions
    issues = {i for issue in result.issues for i in issue.evidence_ids}
    for text in ("obsolete", "proposed", "Input"):
        (block,) = (b for b in result.source_blocks if text in b.raw_text)
        assert block.block_id in result.configurations[0].body_block_ids
        assert block.block_id in issues
        assert block.effective_status == "UNRESOLVED"
        assert block.locator.xml_path in result.completeness.unsupported_regions


def test_unmapped_configuration_closes_previous_body(tmp_path):
    def change(doc):
        heading = next(p for p in doc.paragraphs if p.text == "Earlier pulse")
        heading.text = "Unlisted heading"

    result = parse(variant(tmp_path, change))
    assert not result.completeness.complete
    assert [u.function_id for u in result.configurations] == ["F-BEACON", "F-LATCH"]
    excluded = next(b for b in result.source_blocks if b.raw_text == "Wait two ticks.")
    assert all(excluded.block_id not in u.body_block_ids for u in result.configurations)
    heading = next(b for b in result.source_blocks if b.raw_text == "Unlisted heading")
    assert any(heading.block_id in i.evidence_ids for i in result.issues)


def test_missing_parents_and_empty_bodies_are_incomplete(tmp_path):
    def change(doc):
        for p in doc.paragraphs:
            if p.text in {"Beacon", "Keep the latch closed."}:
                p._p.getparent().remove(p._p)

    result = parse(variant(tmp_path, change))
    assert not result.completeness.mandatory_sections_found
    assert not result.completeness.complete
    assert [(u.function_id, u.body_block_ids) for u in result.configurations] == [("F-LATCH", ())]


def test_wrapped_heading_cannot_extend_previous_configuration(tmp_path):
    def change(doc):
        heading = next(p._p for p in doc.paragraphs if p.text == "Earlier pulse")
        insertion = OxmlElement("w:ins")
        heading.addprevious(insertion)
        insertion.append(heading)

    result = parse(variant(tmp_path, change))
    after = next(b for b in result.source_blocks if b.raw_text == "Wait two ticks.")
    assert all(after.block_id not in u.body_block_ids for u in result.configurations)
    assert any(i.evidence_ids for i in result.issues)
    assert not result.completeness.complete


def test_word_namespace_is_independent_of_prefix(tmp_path):
    path = tmp_path / "different-prefix.docx"
    with ZipFile(NATIVE) as original, ZipFile(path, "w") as output:
        for item in original.infolist():
            data = original.read(item)
            if item.filename == "word/document.xml":
                data = data.replace(b"xmlns:w=", b"xmlns:word=").replace(b"w:", b"word:")
            output.writestr(item, data)
    result = parse(path)
    assert result.completeness.complete
    assert len(result.configurations[0].body_block_ids) == 10


def test_elements_outside_word_namespace_are_reported(tmp_path):
    def change(doc):
        body = doc.paragraphs[3]._p
        impostor = Element("r")
        text_node = Element("t")
        text_node.text = "outside the Word vocabulary"
        impostor.append(text_node)
        body.append(impostor)

    result = parse(variant(tmp_path, change))
    assert not result.completeness.complete
    assert result.issues[0].evidence_ids == (result.configurations[0].body_block_ids[0],)


def test_serialized_unit_references_are_ordered_and_resolve():
    result = parse()
    first = result.configurations[0]
    for ids in [("absent-id",), first.body_block_ids[::-1], first.body_block_ids * 2]:
        with pytest.raises(ValidationError):
            result.model_copy(
                update={"configurations": (first.model_copy(update={"body_block_ids": ids}),)}
            )
    assert ParseResult.model_validate_json(result.model_dump_json()) == result


def test_pinned_hierarchy_replays_from_native_bytes():
    saved = ParseResult.model_validate_json((FIXTURES / "hierarchy.json").read_bytes())
    assert parse() == saved


def test_breaks_and_empty_paragraphs_do_not_close_configuration(tmp_path):
    def change(doc):
        p = doc.paragraphs[3]
        p.insert_paragraph_before()
        p.add_run().add_break(WD_BREAK.PAGE)
        p.add_run("On the next page.")

    result = parse(variant(tmp_path, change))
    assert result.completeness.complete
    body = set(result.configurations[0].body_block_ids)
    texts = [b.raw_text for b in result.source_blocks if b.block_id in body]
    assert texts[:2] == ["", "Pulse once on contact.\nOn the next page."]
    assert texts[-1] == "Hold until released."


def test_unrecognized_outline_boundary_does_not_leak_ownership(tmp_path):
    def change(doc):
        p = next(p for p in doc.paragraphs if p.text == "Earlier pulse")
        p.style = "Normal"
        level = OxmlElement("w:outlineLvl")
        level.set(qn("w:val"), "1")
        p._p.get_or_add_pPr().append(level)

    result = parse(variant(tmp_path, change))
    assert not result.completeness.complete
    after = next(b for b in result.source_blocks if b.raw_text == "Wait two ticks.")
    assert all(after.block_id not in u.body_block_ids for u in result.configurations)


def test_wrapped_subheading_keeps_known_owner(tmp_path):
    def change(doc):
        p = next(p._p for p in doc.paragraphs if p.text == "After reset")
        wrapper = OxmlElement("w:del")
        p.addprevious(wrapper)
        wrapper.append(p)

    result = parse(variant(tmp_path, change))
    assert not result.completeness.complete
    assert len(result.configurations) == 3
    first = result.configurations[0]
    last = next(b for b in result.source_blocks if b.raw_text == "Hold until released.")
    assert last.block_id in first.body_block_ids
    assert last.locator.heading_path == ("Bench equipment", "Beacon", "Pulsed output")


def test_duplicate_catalog_label_cannot_choose_a_revision(tmp_path):
    profile = load_layout_profile(FIXTURES / "hierarchy.profile.json")
    text = profile.model_dump_json().replace('"Earlier pulse":', '"Pulsed output":')
    path = tmp_path / "ambiguous.profile.json"
    path.write_text(text)
    with pytest.raises(ValueError, match="(?i)duplicate"):
        load_layout_profile(path)


def test_unsupported_main_part_region_is_visible_outside_any_unit(tmp_path):
    def change(doc):
        extra = parse_xml(f"<w:background {nsdecls('w')}><w:drawing/></w:background>")
        doc.element.body.addprevious(extra)

    result = parse(variant(tmp_path, change))
    assert not result.completeness.complete
    block = result.source_blocks[0]
    assert block.locator.xml_path.endswith("/w:background[1]")
    assert block.locator.heading_path == ()
    assert result.issues[0].evidence_ids == (block.block_id,)
    assert len(result.configurations) == 3


def test_unresolved_revision_blocks_publication(tmp_path):
    def change(doc):
        doc.paragraphs[3]._p.append(
            parse_xml(
                f'<w:del {nsdecls("w")} w:id="21" w:author="Synthetic editor">'
                "<w:r><w:delText>obsolete pulse</w:delText></w:r></w:del>"
            )
        )

    path = variant(tmp_path, change)
    result = parse(path, version=PARSER_VERSION)
    assert any(
        i.code == "REVISION_POLICY_MISSING" and i.severity == "BLOCKING" for i in result.issues
    )
    assert not result.completeness.complete
    assert result.effective_content_policy is None
    assert not any(b.effective_status == "CURRENT" for b in result.source_blocks)
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(result.configurations[0].configuration_heading_id)


def effective_parse(path):
    return parse(path, profile_name="e21.profile.json", version=PARSER_VERSION)


@pytest.mark.parametrize(
    "properties",
    [
        "<w:pPr/><w:pPr/>",
        "<w:pPr><w:pStyle/></w:pPr>",
        '<w:pPr><w:pStyle w:val=" "/></w:pPr>',
        '<w:pPr><w:pStyle w:val="Normal"/><w:pStyle w:val="Normal"/></w:pPr>',
        '<w:pPr><w:pStyle w:val="Normal">Heading3</w:pStyle></w:pPr>',
    ],
)
def test_malformed_paragraph_style_is_not_an_implicit_default(tmp_path, properties):
    def change(doc):
        doc.paragraphs[3]._p.addnext(
            parse_xml(f"<w:p {nsdecls('w')}>{properties}<w:r><w:t>Disputed</w:t></w:r></w:p>")
        )

    path = variant(tmp_path, change)
    for result in (parse(path), effective_parse(path)):
        assert not result.completeness.complete
        block = next(b for b in result.source_blocks if b.raw_text == "Disputed")
        assert block.effective_status == "UNRESOLVED"
        assert any(
            i.evidence_ids == (block.block_id,) and i.scope == result.document.document_id
            for i in result.issues
        )


@pytest.mark.parametrize("kind", ["plain", "inline", "ins", "del", "table"])
def test_competing_paragraph_styles_cannot_transfer_body_ownership(tmp_path, kind):
    def change(doc):
        content = "<w:r><w:t>Disputed</w:t></w:r>"
        if kind == "inline":
            content += '<w:del w:id="17"><w:r><w:delText>Earlier</w:delText></w:r></w:del>'
        elif kind == "del":
            content = "<w:r><w:delText>Disputed</w:delText></w:r>"
        xml = (
            '<w:p><w:pPr><w:pStyle w:val="Normal"/><w:pStyle w:val="Heading2"/></w:pPr>'
            f"{content}</w:p>"
        )
        if kind in {"ins", "del"}:
            xml = f'<w:{kind} w:id="18">{xml}</w:{kind}>'
        location = doc.tables[0].cell(0, 0).paragraphs[0] if kind == "table" else doc.paragraphs[3]
        location._p.addnext(parse_xml(f"<w:body {nsdecls('w')}>{xml}</w:body>")[0])

    result = effective_parse(variant(tmp_path, change))
    assert not result.completeness.complete
    block = next(b for b in result.source_blocks if b.raw_text == "Disputed")
    path = block.formatting.get("paragraph_path") or block.locator.xml_path
    assert any(
        i.resolution_target == path
        and block.block_id in i.evidence_ids
        and i.scope == result.document.document_id
        for i in result.issues
    )
    if kind == "inline":
        removed = next(b for b in result.source_blocks if b.raw_text == "Earlier")
        assert removed.effective_status == "DELETED"
        assert removed.formatting["revision_id"] == "17"
    if kind in {"ins", "del"}:
        assert block.formatting["revision_id"] == "18"
        assert block.formatting["revision_kind"] == kind
    first = result.configurations[0]
    after = next(b for b in result.source_blocks if b.raw_text == "Hold until released.")
    assert (after.block_id in first.body_block_ids) == (kind == "table")
    assert (block.block_id in first.body_block_ids) == (kind == "table")
    if kind == "table":
        assert block.locator.table_path == (0,) and block.locator.cell == (0, 0)
    else:
        assert not any(u.config_revision_id == "BEACON-PULSE-R1" for u in result.configurations)
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(first.configuration_heading_id)


def test_a_repeated_style_cannot_inflate_the_physical_heading_count(tmp_path):
    def change(doc):
        p = next(p for p in doc.paragraphs if p.text == "Earlier pulse")
        style = p._p.get_or_add_pPr().find(qn("w:pStyle"))
        style.addnext(deepcopy(style))

    result = effective_parse(variant(tmp_path, change))
    counts = result.completeness.docx_structure
    assert counts.source_configuration_headings == 3
    assert counts.extracted_configuration_units == 2
    assert not result.completeness.complete
    after = next(b for b in result.source_blocks if b.raw_text == "Wait two ticks.")
    assert all(after.block_id not in unit.body_block_ids for unit in result.configurations)


def test_single_paragraph_properties_with_optional_style_are_supported(tmp_path):
    def change(doc):
        for label, style in (("A", ""), ("B", '<w:pStyle w:val="Normal"/>')):
            doc.paragraphs[3]._p.addnext(
                parse_xml(
                    f"<w:p {nsdecls('w')}><w:pPr>{style}<w:keepLines/></w:pPr>"
                    f'<w:ins w:id="17"><w:r><w:t>{label}</w:t></w:r></w:ins></w:p>'
                )
            )

    result = effective_parse(variant(tmp_path, change))
    assert result.completeness.complete
    body = result.effective_configuration_body(result.configurations[0].configuration_heading_id)
    assert [b.raw_text for b in body[1:3]] == ["B", "A"]


def test_deleted_clause_is_not_current():
    result = effective_parse(FIXTURES / "e21.docx")
    assert result.completeness.complete
    assert not result.issues
    assert result.effective_content_policy == "WORD_FINAL"
    unit, alternate, neighbor = result.configurations
    blocks = {b.block_id: b for b in result.source_blocks}
    body = [blocks[i] for i in unit.body_block_ids]
    assert [(b.raw_text, b.effective_status) for b in body[:5]] == [
        ("On contact, ", "CURRENT"),
        ("pulse twice", "DELETED"),
        ("pulse once", "CURRENT"),
        (".", "CURRENT"),
        ("Wait for the return signal.", "CURRENT"),
    ]
    assert body[1].formatting["revision_id"] == "21"
    assert body[2].formatting["revision_author"] == "Fixture editor"
    assert body[4].formatting["revision_date"] == "2001-01-01T00:00:00Z"
    assert body[4].locator.xml_path.endswith("/w:ins[1]/w:p[1]")
    removed = next(b for b in body if b.raw_text == "West")
    assert removed.effective_status == "DELETED"
    assert removed.locator.table_path == (0, 0) and removed.locator.cell == (0, 1)
    current = result.effective_configuration_body(unit.configuration_heading_id)
    assert [b for b in body if b.effective_status == "CURRENT"] == list(current)
    assert body[1] not in current and removed not in current
    assert {b.raw_text for b in current}.isdisjoint({"Wait two ticks.", "Keep the latch closed."})
    assert alternate.lifecycle == "historical"
    assert neighbor.function_id == "F-LATCH"
    assert ParseResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("style", ["strike", "dstrike", "color"])
def test_struck_text_not_silently_active(tmp_path, style):
    def change(doc):
        run = doc.paragraphs[3].add_run("unreviewed clause")
        marker = OxmlElement(f"w:{style}")
        if style == "color":
            marker.set(qn("w:val"), "FF0000")
        run._r.get_or_add_rPr().append(marker)

    result = effective_parse(variant(tmp_path, change))
    (block,) = (b for b in result.source_blocks if "unreviewed clause" in b.raw_text)
    assert block.effective_status == "UNRESOLVED"
    assert any(i.severity == "BLOCKING" and block.block_id in i.evidence_ids for i in result.issues)
    assert not result.completeness.complete
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(result.configurations[0].configuration_heading_id)


def test_strike_in_one_configuration_preserves_other_resolved_bodies(tmp_path):
    def change(doc):
        doc.paragraphs[3].runs[0].font.strike = True

    result = effective_parse(variant(tmp_path, change))
    first, alternate, _ = result.configurations
    assert not result.completeness.complete
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(first.configuration_heading_id)
    assert [
        b.raw_text for b in result.effective_configuration_body(alternate.configuration_heading_id)
    ] == ["Wait two ticks."]


@pytest.mark.parametrize("target", ["default", "paragraph", "table"])
def test_inherited_strike_cannot_supply_current_evidence(tmp_path, target):
    def change(doc):
        if target == "default":
            props = (
                doc.styles.element.find(qn("w:docDefaults"))
                .find(qn("w:rPrDefault"))
                .find(qn("w:rPr"))
            )
            props.append(OxmlElement("w:dstrike"))
        else:
            name = "Normal" if target == "paragraph" else "Table Grid"
            doc.styles[name].font.strike = True

    result = effective_parse(variant(tmp_path, change))
    assert not result.completeness.complete
    assert any(i.code == "REVISION_UNRESOLVED" and "style" in i.message for i in result.issues)
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(result.configurations[0].configuration_heading_id)


def test_unused_style_and_explicit_strike_off_allow_plain_text(tmp_path):
    def change(doc):
        doc.styles["Quote"].font.strike = True
        doc.paragraphs[3].runs[0].font.strike = False

    result = effective_parse(variant(tmp_path, change))
    assert result.completeness.complete
    assert (
        result.effective_configuration_body(result.configurations[0].configuration_heading_id)[
            0
        ].raw_text
        == "Pulse once on contact."
    )


def test_tracked_row_deletion_is_visible_and_cannot_supply_current_text(tmp_path):
    def change(doc):
        doc.tables[0].rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:del"))

    result = effective_parse(variant(tmp_path, change))
    assert not result.completeness.complete
    assert any("trPr" in r for r in result.completeness.unsupported_regions)
    (target,) = (b for b in result.source_blocks if b.raw_text == "South")
    assert target.effective_status == "UNRESOLVED"
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(result.configurations[0].configuration_heading_id)


def test_mixed_revision_runs_retain_one_native_paragraph():
    result = effective_parse(FIXTURES / "e21.docx")
    body = result.effective_configuration_body(result.configurations[0].configuration_heading_id)
    assert [b.formatting["kind"] for b in body[:4]] == ["run", "run", "run", "paragraph"]
    assert len({b.formatting["paragraph_path"] for b in body[:3]}) == 1
    assert "".join(b.raw_text for b in body[:3]) == "On contact, pulse once."


def test_structural_parser_rejects_an_effective_profile():
    source = parse().document.model_copy(update={"layout_profile": "demo-library-final-v1"})
    with pytest.raises(ValueError, match="policy"):
        parse_docx(source, load_layout_profile(FIXTURES / "e21.profile.json"))


def test_tracked_plain_paragraph_with_explicit_normal_style_keeps_its_owner(tmp_path):
    def change(doc):
        p = doc.paragraphs[3]._p
        p.addnext(
            parse_xml(
                f'<w:ins {nsdecls("w")} w:id="31"><w:p><w:pPr><w:pStyle w:val="Normal"/>'
                "</w:pPr><w:r><w:t>Use the relay.</w:t></w:r></w:p></w:ins>"
            )
        )

    result = effective_parse(variant(tmp_path, change))
    unit = result.configurations[0]
    assert result.completeness.complete
    assert (
        result.effective_configuration_body(unit.configuration_heading_id)[1].raw_text
        == "Use the relay."
    )


def test_overlapping_revision_marks_require_review(tmp_path):
    def change(doc):
        doc.paragraphs[3]._p.append(
            parse_xml(
                f'<w:ins {nsdecls("w")} w:id="32"><w:del w:id="33">'
                "<w:r><w:delText>overlap</w:delText></w:r></w:del></w:ins>"
            )
        )

    result = effective_parse(variant(tmp_path, change))
    (block,) = (b for b in result.source_blocks if b.raw_text == "overlap")
    assert block.effective_status == "UNRESOLVED"
    assert any(block.block_id in i.evidence_ids for i in result.issues)
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(result.configurations[0].configuration_heading_id)


def test_duplicate_applied_style_cannot_override_inherited_strike(tmp_path):
    def change(doc):
        style = doc.styles["Normal"]
        second = deepcopy(style.element)
        style.font.strike = True
        style.element.addnext(second)

    result = effective_parse(variant(tmp_path, change))
    assert not result.completeness.complete
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(result.configurations[0].configuration_heading_id)


def test_style_diagnostics_preserve_main_part_source_ids(tmp_path):
    def change(doc):
        doc.styles["Normal"].font.strike = True

    result = effective_parse(variant(tmp_path, change))
    profile = load_layout_profile(FIXTURES / "hierarchy.profile.json")
    source = result.document.model_copy(update={"layout_profile": profile.profile_id})
    unresolved = parse_docx(source, profile)
    assert [
        b.block_id
        for b in result.source_blocks
        if b.locator.xml_path.startswith("/word/document.xml#")
    ] == [b.block_id for b in unresolved.source_blocks]


def test_external_style_relationship_requires_review(tmp_path):
    def change(doc):
        doc.part.relate_to(
            "https://example.invalid/unavailable-styles", RT.STYLES, is_external=True
        )

    result = effective_parse(variant(tmp_path, change))
    assert not result.completeness.complete
    assert any(i.code == "REVISION_UNRESOLVED" and "style" in i.message for i in result.issues)


def test_default_table_style_is_checked_when_table_has_no_explicit_style(tmp_path):
    def change(doc):
        table = doc.tables[0]
        table.style = None
        style = doc.styles["Light Shading"]
        style.font.strike = True
        settings = doc.settings.element
        default = settings.find(qn("w:defaultTableStyle"))
        if default is None:
            default = OxmlElement("w:defaultTableStyle")
            settings.append(default)
        default.set(qn("w:val"), style.style_id)

    result = effective_parse(variant(tmp_path, change))
    assert not result.completeness.complete
    assert any(i.code == "REVISION_UNRESOLVED" for i in result.issues)


def test_local_formatting_cannot_hide_an_unresolved_move_range(tmp_path):
    def change(doc):
        p = doc.paragraphs[3]
        p.runs[0].font.strike = True
        p._p.append(OxmlElement("w:moveFromRangeStart"))

    result = effective_parse(variant(tmp_path, change))
    assert any(
        i.scope == result.document.document_id and "moveFromRangeStart" in i.message
        for i in result.issues
    )
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(result.configurations[1].configuration_heading_id)


def test_duplicate_config_id_is_reported(tmp_path):
    def repeat_heading(doc):
        before = next(p for p in doc.paragraphs if p.text == "Earlier pulse")
        before.insert_paragraph_before("Pulsed output", style="Heading 3")
        before.insert_paragraph_before("Repeat on the other edge.")

    result = effective_parse(variant(tmp_path, repeat_heading))
    first, repeated, historical, neighbor = result.configurations
    conflicts = [i for i in result.issues if i.code == "DUPLICATE_CONFIG_ID"]
    assert {ref for i in conflicts for ref in i.evidence_ids} == {
        first.configuration_heading_id,
        repeated.configuration_heading_id,
    }
    assert not result.completeness.complete
    for unit in (first, repeated):
        with pytest.raises(ValueError, match="unresolved"):
            result.effective_configuration_body(unit.configuration_heading_id)
    assert historical.lifecycle == "historical"
    for unit in (historical, neighbor):
        assert result.effective_configuration_body(unit.configuration_heading_id)


def test_unknown_embedded_content_is_reported(tmp_path):
    def add_objects(doc):
        p = doc.tables[0].cell(0, 1).tables[0].cell(0, 0).paragraphs[0]
        p._p.append(
            parse_xml(
                f'<w:r {nsdecls("w")} xmlns:v="urn:schemas-microsoft-com:vml">'
                "<w:pict><v:rect><v:textbox><w:txbxContent><w:p><w:pPr>"
                '<w:pStyle w:val="Heading3"/></w:pPr><w:r>'
                "<w:t>Wait for amber.</w:t></w:r></w:p></w:txbxContent></v:textbox>"
                "</v:rect></w:pict><w:object/></w:r>"
            )
        )

    result = effective_parse(variant(tmp_path, add_objects))
    (block,) = (b for b in result.source_blocks if "Wait for amber." in b.raw_text)
    issues = [i for i in result.issues if i.code == "UNSUPPORTED_EMBEDDED_CONTENT"]
    assert {i.resolution_target for i in issues} == {
        block.locator.xml_path + "/w:r[2]/w:pict[1]",
        block.locator.xml_path + "/w:r[2]/w:object[1]",
    }
    assert all(i.severity == "BLOCKING" and block.block_id in i.evidence_ids for i in issues)
    assert block.block_id in result.configurations[0].body_block_ids
    assert block.effective_status == "UNRESOLVED"
    assert result.completeness.docx_structure.source_configuration_headings == 3
    assert not result.completeness.complete
    with pytest.raises(ValueError, match="unresolved"):
        result.effective_configuration_body(result.configurations[0].configuration_heading_id)


def test_structural_loss_matches_native_anchor_inventory():
    # Native paragraph positions counted in the fixture, including the unmapped heading.
    path = FIXTURES / "structural-loss.docx"
    with ZipFile(path) as package:
        root = fromstring(package.read("word/document.xml"))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    headings = root.xpath("//w:body/w:p[w:pPr/w:pStyle]", namespaces=ns)
    assert [
        (
            p.xpath("string(w:pPr/w:pStyle/@w:val)", namespaces=ns),
            p.xpath("string(w:r/w:t)", namespaces=ns),
        )
        for p in headings
    ] == [
        ("Heading1", "Bench equipment"),
        ("Heading2", "Beacon"),
        ("Heading3", "Pulsed output"),
        ("Heading4", "After reset"),
        ("Heading3", "Pulsed output"),
        ("Heading3", "Unmapped bench mode"),
        ("Heading3", "Earlier pulse"),
        ("Heading2", "Latch"),
        ("Heading3", "Latched output"),
    ]
    result = effective_parse(path)
    report = result.completeness.model_dump().get("docx_structure")
    assert report == {
        "source_function_headings": 2,
        "source_configuration_headings": 5,
        "extracted_configuration_units": 4,
    }
    blocks = {b.block_id: b for b in result.source_blocks}
    assert [
        (
            blocks[u.configuration_heading_id].locator.xml_path.split("/")[-1],
            u.function_id,
            u.config_revision_id,
        )
        for u in result.configurations
    ] == [
        ("w:p[3]", "F-BEACON", "BEACON-PULSE-R2"),
        ("w:p[7]", "F-BEACON", "BEACON-PULSE-R2"),
        ("w:p[12]", "F-BEACON", "BEACON-PULSE-R1"),
        ("w:p[15]", "F-LATCH", "LATCH-HOLD-R3"),
    ]
    heading = next(b for b in result.source_blocks if b.raw_text == "Unmapped bench mode")
    assert any(heading.block_id in i.evidence_ids for i in result.issues)
    assert any(i.code == "CONFIGURATION_COUNT_MISMATCH" for i in result.issues)
    orphan = next(b for b in result.source_blocks if b.raw_text == "Await manual inspection.")
    assert all(orphan.block_id not in u.body_block_ids for u in result.configurations)
    first, repeated, _, _ = result.configurations
    first_body = [blocks[i] for i in first.body_block_ids]
    assert [
        (b.raw_text, b.effective_status) for b in first_body if b.effective_status == "DELETED"
    ] == [("pulse twice", "DELETED"), ("West", "DELETED")]
    assert any(b.raw_text == "Wait for the return signal." for b in first_body)
    assert [blocks[i].raw_text for i in repeated.body_block_ids] == [
        "Repeat on the other edge.",
        "Wait for amber.",
    ]
    assert not result.completeness.complete
    assert ParseResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("conflict", ["revision_id", "version", "owner", "active_id"])
def test_identity_conflicts_follow_catalog_ids_across_different_labels(conflict):
    profile = load_layout_profile(FIXTURES / "e21.profile.json")
    data = profile.model_dump()
    beacon = data["functions"]["Beacon"]["configurations"]["Pulsed output"]
    other = data["functions"]["Latch"]["configurations"]["Latched output"]
    if conflict == "revision_id":
        other["config_revision_id"] = beacon["config_revision_id"]
    elif conflict == "owner":
        other["configuration_id"] = beacon["configuration_id"]
    else:
        other = data["functions"]["Beacon"]["configurations"]["Earlier pulse"]
        if conflict == "version":
            other["revision"] = beacon["revision"]
        else:
            beacon["lifecycle"] = other["lifecycle"] = "active"
    result = parse_docx(effective_parse(NATIVE).document, type(profile).model_validate(data))
    assert not result.completeness.complete
    conflicts = {
        ref for i in result.issues if i.code == "DUPLICATE_CONFIG_ID" for ref in i.evidence_ids
    }
    first, historical, neighbor = result.configurations
    affected = {
        "revision_id": [first, neighbor],
        "owner": [first, historical, neighbor],
        "version": [first, historical],
        "active_id": [first, historical],
    }
    assert conflicts == {u.configuration_heading_id for u in affected[conflict]}
    for heading in conflicts:
        with pytest.raises(ValueError, match="unresolved"):
            result.effective_configuration_body(heading)


@pytest.mark.parametrize("second", ["active", "\tAcTiVe ", "\u3000ACTIVE\u00a0"])
def test_both_active_headings_are_blocked_regardless_of_spacing(second):
    profile = load_layout_profile(FIXTURES / "e21.profile.json")
    data = profile.model_dump()
    configs = data["functions"]["Beacon"]["configurations"]
    configs["Pulsed output"]["lifecycle"] = " Active"
    configs["Earlier pulse"]["lifecycle"] = second
    result = parse_docx(effective_parse(NATIVE).document, type(profile).model_validate(data))
    first, prior, neighbor = result.configurations
    assert [first.lifecycle, prior.lifecycle] == [" Active", second]
    conflicts = [i for i in result.issues if i.code == "DUPLICATE_CONFIG_ID"]
    assert len(conflicts) == 2
    assert {i.evidence_ids for i in conflicts} == {
        (first.configuration_heading_id,),
        (prior.configuration_heading_id,),
    }
    assert not result.completeness.complete
    assert result.effective_configuration_body(neighbor.configuration_heading_id)
    for unit in (first, prior):
        with pytest.raises(ValueError, match="unresolved"):
            result.effective_configuration_body(unit.configuration_heading_id)


def test_structural_counts_survive_report_replay_without_allowing_false_completeness():
    result = effective_parse(NATIVE)
    completeness = result.completeness
    counts = completeness.docx_structure
    assert (
        counts.source_function_headings,
        counts.source_configuration_headings,
        counts.extracted_configuration_units,
    ) == (2, 3, 3)
    with pytest.raises(ValidationError):
        completeness.model_copy(
            update={
                "docx_structure": counts.model_copy(update={"source_configuration_headings": 4})
            }
        )
    with pytest.raises(ValidationError):
        result.model_copy(update={"configurations": result.configurations[:-1]})
    old = result.model_dump()
    del old["completeness"]["docx_structure"]
    restored = ParseResult.model_validate(old)
    assert restored.configurations == result.configurations
    assert "docx_structure" not in restored.model_dump()["completeness"]


def test_outline_level_from_applied_style_cannot_transfer_configuration_body(tmp_path):
    def change(doc):
        paragraph = next(p for p in doc.paragraphs if p.text == "Earlier pulse")
        paragraph.style = "Subtitle"
        level = OxmlElement("w:outlineLvl")
        level.set(qn("w:val"), "2")
        doc.styles["Subtitle"].element.get_or_add_pPr().append(level)

    result = effective_parse(variant(tmp_path, change))
    first = result.configurations[0]
    blocks = {b.block_id: b for b in result.source_blocks}
    assert "Wait two ticks." not in {blocks[i].raw_text for i in first.body_block_ids}
    assert not result.completeness.complete


def test_complete_docx_replay_rejects_omitted_body_reference():
    result = effective_parse(NATIVE)
    missing = next(b.block_id for b in result.source_blocks if b.raw_text == "Hold until released.")
    payload = result.model_dump(mode="json")
    payload["configurations"][0]["body_block_ids"].remove(missing)
    import json

    with pytest.raises(ValidationError):
        ParseResult.model_validate_json(json.dumps(payload))
