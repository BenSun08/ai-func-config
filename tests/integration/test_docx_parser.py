import hashlib
from pathlib import Path
from zipfile import ZipFile

import pytest
from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from lxml.etree import Element
from pydantic import ValidationError

from busconfig.domain.contracts import ParseResult, SourceDocument
from busconfig.ingest.docx_parser import load_layout_profile, parse_docx

FIXTURES = Path("tests/fixtures/docx")
NATIVE = FIXTURES / "hierarchy.docx"


def parse(path=NATIVE):
    profile = load_layout_profile(FIXTURES / "hierarchy.profile.json")
    source = SourceDocument(
        document_id="DOC-DEMO-LIB",
        role="function-library",
        business_revision="library-r4",
        byte_hash="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        original_path=str(path),
        layout_profile=profile.profile_id,
        parser_version="docx-structure-v1",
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
