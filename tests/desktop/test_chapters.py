"""Independent annotations for the synthetic original Word inventory and its evidence."""

import pytest
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement

from busconfig.desktop.boundary import Fault
from busconfig.desktop.intake import extract_native, link
from busconfig.desktop.library import catalog, read_library, validate_library
from busconfig.desktop.storage import digest
from busconfig.domain.invariants import SourceIdentityError, source_block_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.tabular import TabularSnapshot
from busconfig.pipeline import run_pipeline
from busconfig.retrieval.candidates import CatalogIndex
from evals.selection.reference import Catalog
from synthetic.renderers.fixtures import save_native
from synthetic.renderers.quartz import SCHEDULES, schedules
from synthetic.renderers.quartz_word import CHAPTERS, chapters, revision


def save(doc, root):
    path = root / "展车配置.DOCX"
    save_native(doc, path, zip_system=3)
    return path


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    return save(chapters(), tmp_path_factory.mktemp("chapters"))


def test_nine_complete_families_in_source_order_and_independent_inventory(library):
    with pytest.raises(Fault, match="INVALID_XLSX"):
        read_library(library, profile="library-v1")
    details = read_library(library)
    pin = canonical_hash(details)
    inventory = Catalog.from_release(details, pin)
    assert inventory.version == "Q.1" and inventory.scope == "Q"
    assert details["document"]["original_path"] == "library.docx"
    assert details["document"]["byte_hash"] == digest(library.read_bytes())
    assert len(details["blocks"]) == 115
    expected = [
        ("车身", "4路展示", "sun", "sky"),
        ("底盘", "轮廓图形", "wave", "dot"),
        ("电器", "4路展示", "wave", "dot"),
        ("热管理", "送风动画", "flash", "still"),
        ("三电", "能量面板", "pulse", "steady"),
        ("上下客", "呼叫灯光", "flash", "still"),
        ("饰件", "侧边饰图", "sun", "sky"),
        ("上退电", "欢迎界面", "pulse", "steady"),
        ("通用", "标牌底纹", "sun", "sky"),
    ]
    assert len(inventory.rows) == 18
    assert [r.row for r in inventory.rows] == sorted(r.row for r in inventory.rows)
    for n, (system, name, first, second) in enumerate(expected, 1):
        for i, value in enumerate((first, second), 1):
            pos = (n - 1) * 2 + i - 1
            entry = inventory.rows[pos]
            assert entry.key == (system, "08.2")
            assert entry.name == name and entry.choice_name == f"{i}号图案"
            assert entry.local_choice == f"08.2.0{i}"
            assert entry.function == f"F-Q-S{n}-08_2"
            assert entry.choice == f"C-Q-S{n}-08_2_0{i}.1"
            row = details["rows"][pos]
            assert row["fields"] == {"pattern": value} and not row["unknown"]
            assert details["blocks"][row["row"] - 1]["raw_text"] == f"08.2.0{i} {i}号图案"
            assert entry.body_digest == canonical_hash(
                [row["description"], f"设置 pattern = {value}"]
            )
    snapshot = catalog(pin, details)
    index = CatalogIndex(snapshot)
    assert len(index.families) == 9
    assert all(len(family) == 2 for family in index.families.values())
    assert TabularSnapshot.model_validate_json(canonical_json(snapshot)) == snapshot


def test_tracked_runs_and_nested_table_keep_all_locations_and_only_effective_proof(library):
    details = read_library(library)
    snapshot = catalog(canonical_hash(details), details)
    config, source = snapshot.config_revisions[0], snapshot.sources[0]
    assert (
        config.behavior
        == "共用说明 展示模式下使用\n展示日光图案\n组合动作\n先点亮\n再显示图案\n保持显示"
    )
    assert source.function_heading.raw_text == "08.2 4路展示"
    assert source.configuration_heading.locator.heading_path == (
        "车身",
        "08.2 4路展示",
        "08.2.01 1号图案",
    )
    assert [b.raw_text for b in source.function_preamble] == ["版本数 2", "共用说明 展示模式下使用"]
    assert tuple(b.block_id for b in source.function_preamble) == config.parent_block_ids
    assert (
        tuple(b.block_id for b in (source.configuration_heading, *source.body))
        == config.source_block_ids
    )
    assert all(b.block_id == source_block_id(source.document, b.locator) for b in source.body)
    deleted = details["blocks"][7]
    assert deleted["raw_text"] == "旧图" and deleted["effective_status"] == "DELETED"
    assert deleted["block_id"] not in config.definition_ids
    assert "旧图" not in canonical_json(snapshot).decode()
    [nested] = [b for b in source.body if b.raw_text == "再显示图案"]
    assert nested.locator.cell == (0, 0) and nested.locator.table_path == (0, 0)
    assert nested.locator.xml_path.count("w:tc[") == 2
    [inserted] = [b for b in source.body if b.raw_text == "日光"]
    assert inserted.formatting["revision_kind"] == "ins" and inserted.effective_status == "CURRENT"
    electric = snapshot.config_revisions[4]
    [pattern] = electric.attributes.values()
    refs = {b.block_id: b.raw_text for b in snapshot.sources[4].body}
    assert [refs[key] for key in pattern.evidence_ids] == ["设置 pattern =", "wave"]
    assert snapshot.sources[2].function_heading.locator.heading_path[1] == "08 展示分区"
    assert snapshot.sources[8].configuration_heading.formatting["heading_level"] == 4


def test_reorder_and_new_release_separate_display_from_identity(library, tmp_path):
    original = read_library(library)
    moved = read_library(save(chapters(systems=tuple(reversed(CHAPTERS))), tmp_path))
    new = read_library(save(chapters(version="Q.2"), tmp_path))
    assert moved["rows"][0]["system"] == "通用"

    def identities(d):
        return {
            (r["function"], r["choice"], r["configuration"], r["body_digest"]) for r in d["rows"]
        }

    assert identities(original) == identities(moved)
    assert len({canonical_hash(d) for d in (original, moved, new)}) == 3
    for old, changed in zip(original["rows"], new["rows"], strict=True):
        assert old["function"] == changed["function"]
        assert old["configuration"] == changed["configuration"]
        assert old["choice"] != changed["choice"]
    assert original["blocks"][0]["block_id"] != new["blocks"][0]["block_id"]


@pytest.mark.parametrize(
    "paragraph,text,reason",
    [
        (0, "功能库 Q.", "WORD_RELEASE_B1"),
        (1, "未登记", "WORD_SYSTEM_B2"),
        (2, "08.24路展示", "WORD_TITLE_B3"),
        (3, "版本数 1", "WORD_COUNT_B3_B4"),
        (4, "除非另有说明", "WORD_PREAMBLE_B3_B5"),
        (5, "08.3.01 1号图案", "WORD_PARENT_B3_B6"),
        (9, "08.2.01 2号图案", "WORD_DUPLICATE_B6_B20"),
        (9, "08.2.02 1号图案", "WORD_DUPLICATE_B6_B20"),
        (13, "车身", "WORD_DUPLICATE_B2_B24"),
        (18, "", "WORD_INCOMPLETE_VERSION_B28"),
        (18, "见图", "WORD_UNVERIFIED_B29"),
        (18, "/", "WORD_UNVERIFIED_B29"),
        (18, "本版本已作废", "WORD_UNVERIFIED_B29"),
        (19, "适用条件？", "WORD_MISPLACED_B30"),
        (20, "设置 pattern = unknown", "WORD_CONDITION_B31"),
        (20, "设置 pattern = JSON [1]", "WORD_CONDITION_B31"),
        (20, "设置 pattern = 0", "WORD_CONDITION_TYPE_B32"),
        (32, "wave 或 dot", "WORD_CONDITION_B43"),
        (104, "设置 pattern =", "WORD_INCOMPLETE_VERSION"),
    ],
)
def test_bad_boundary_ownership_missing_content_or_condition(tmp_path, paragraph, text, reason):
    doc = chapters()
    doc.paragraphs[paragraph].text = text
    with pytest.raises(Fault, match=reason):
        read_library(save(doc, tmp_path))


@pytest.mark.parametrize(
    "value", ["设置 pattern = sky", "适用条件\n设置 pattern = sky", " 适用条件 ", "08.2.03 3号图案"]
)
def test_lost_boundaries_cannot_be_swallowed_as_descriptions(tmp_path, value):
    doc = chapters()
    doc.paragraphs[7].insert_paragraph_before(value)
    with pytest.raises(Fault, match="WORD_MISPLACED_B18"):
        read_library(save(doc, tmp_path))


@pytest.mark.parametrize(
    "damage,reason",
    [
        ("table", "WORD_MISPLACED_B12"),
        ("missing", "INCOMPLETE_SYSTEMS"),
        ("nested", "WORD_NESTED_VERSION"),
        ("duplicate", "WORD_REPEATED_CONDITION_B19_B20"),
        ("strike", "WORD_UNRESOLVED_B29"),
        ("hidden", "WORD_UNRESOLVED_B29"),
        ("drawing", "WORD_UNRESOLVED_B29"),
        ("deleted", "WORD_INCOMPLETE_VERSION_B28"),
        ("split", "WORD_CONTINUATION"),
        ("orphan", "WORD_ORPHAN_B2"),
        ("link", "UNSAFE_OFFICE_PACKAGE"),
    ],
)
def test_invalid_evidence_never_publishes(tmp_path, damage, reason):
    doc = chapters()
    p = doc.paragraphs
    if damage == "table":
        doc.tables[0].cell(0, 0).text = "设置 pattern = sky"
    elif damage == "missing":
        doc = chapters(systems=CHAPTERS[:-1])
    elif damage == "nested":
        p[8].insert_paragraph_before("08.2.01.01 新增", style="Heading 4")
    elif damage == "duplicate":
        p[8].insert_paragraph_before("设置 pattern = sky")
    elif damage == "strike":
        p[18].runs[0].font.strike = True
    elif damage == "hidden":
        p[18].runs[0].font.hidden = True
    elif damage == "drawing":
        p[18].runs[0]._r.append(OxmlElement("w:drawing"))
    elif damage == "deleted":
        p[18].clear()
        revision(p[18], "del", "已删除的说明")
    elif damage == "split":
        revision(p[32].insert_paragraph_before(), "del", "旧条件")
    elif damage == "orphan":
        p[1].insert_paragraph_before("无归属的说明")
    elif damage == "link":
        doc.part.relate_to("https://example.invalid/external", RT.HYPERLINK, is_external=True)
    with pytest.raises(Fault, match=reason):
        read_library(save(doc, tmp_path))


@pytest.mark.parametrize("before", [True, False])
def test_omitted_ancestor_is_only_safe_if_genuinely_absent(tmp_path, before):
    doc = chapters()
    parent = doc.paragraphs[95]

    def add(text, style=None):
        if before:
            parent.insert_paragraph_before(text, style=style)
        else:
            doc.add_paragraph(text, style=style)

    add("08.2.03 另一功能", "Heading 2")
    add("版本数 1")
    add("08.2.03.1 第三子项", "Heading 3")
    add("其他说明")
    add("适用条件")
    add("设置 pattern = sky")
    with pytest.raises(Fault, match=r"WORD_PARENT_B\d+_B\d+"):
        read_library(save(doc, tmp_path))


def test_type_union_keeps_unproved_conditions_instead_of_wildcards(tmp_path):
    doc = chapters()
    paragraphs = doc.paragraphs
    for line in ("设置 count = 0", "设置 enabled = FALSE", "设置 unused = NOT_APPLICABLE"):
        paragraphs[9].insert_paragraph_before(line)
    paragraphs[12].text = "设置 pattern = UNKNOWN"
    details = read_library(save(doc, tmp_path))
    a, b = details["rows"][:2]
    assert type(a["fields"]["enabled"]) is bool and a["fields"]["enabled"] is False
    assert type(a["fields"]["count"]) is int and a["fields"]["count"] == 0
    assert a["unknown"] == [] and b["unknown"] == ["count", "enabled", "pattern", "unused"]
    snapshot = catalog(canonical_hash(details), details)
    first, second = snapshot.config_revisions[:2]
    assert sorted(v.value_state for v in first.attributes.values()) == ["KNOWN"] * 3 + [
        "NOT_APPLICABLE"
    ]
    assert all(v.value_state == "MISSING" for v in second.attributes.values())
    assert all(v.evidence_ids for v in second.attributes.values())


def test_unreviewed_or_changed_sources_cannot_replace_a_published_library(library_client, tmp_path):
    client = library_client
    original = client.state
    path = save(chapters(), tmp_path)
    key = digest(path.read_bytes())
    draft = client.mutate("library.import", handle=client.pick(path, "library"))["draft"]
    save(chapters(version="Q.2"), tmp_path)
    with pytest.raises(SourceIdentityError, match="SOURCE_HASH_MISMATCH"):
        read_library(path, key=key)
    # Publication replays the stored original, never the newly edited path.
    client.mutate("library.publish", draft=draft)
    assert client.state["library"] == draft != original["library"]
    data = validate_library(client.app.store, draft)
    assert data["version"] == "Q.1" and data["document"]["byte_hash"] == key
    data["rows"][0]["description"] = "版本被改写"
    with pytest.raises(Fault, match="LIBRARY_CHANGED"):
        catalog(draft, data)
    broken = chapters(systems=CHAPTERS[:-1])
    with pytest.raises(Fault, match="INCOMPLETE_SYSTEMS"):
        client.publish_library(save(broken, tmp_path))
    assert client.state["library"] == client.state["library_draft"] == draft


def test_new_digest_and_revision_required_for_changed_published_meaning(library_client, tmp_path):
    client = library_client
    first = client.publish_library(save(chapters(), tmp_path))
    doc = chapters()
    doc.paragraphs[18].text = "新图案"
    with pytest.raises(Fault, match="WORD_VERSION_CONFLICT_B28_B28"):
        client.publish_library(save(doc, tmp_path))
    assert client.state["library"] == first
    doc.paragraphs[0].text = "功能库 Q.2"
    second = client.publish_library(save(doc, tmp_path))
    assert second != first
    assert validate_library(client.app.store, second)["rows"][2]["description"] == "新图案"


def test_old_and_new_snapshots_reopen_by_their_own_profiles(library_client, library, tmp_path):
    client = library_client

    def current():
        pin = client.state["library"]
        return pin, canonical_json(catalog(pin, validate_library(client.app.store, pin)))

    pins = [current()]
    client.publish_library(library)
    pins.append(current())
    client.publish_library(save(chapters(version="Q.2"), tmp_path))
    pins.append(current())
    assert len({p for p, _ in pins}) == 3
    assert client.reopen() == client.state
    for key, record in pins:
        details = validate_library(client.app.store, key)
        assert canonical_json(catalog(key, details)) == record
        assert canonical_hash(details) == key
    assert len(client.rows("library", limit=2)) == 18


@pytest.mark.parametrize("alternative,version", [(False, "01"), (True, "02")])
def test_original_chapter_choices_in_the_shared_disabled_pipeline(
    library, tmp_path, alternative, version
):
    details = read_library(library)
    snapshot = catalog(canonical_hash(details), details)
    folder = schedules(tmp_path / "原件", alternative=alternative)
    files = {role: folder / f"{role}.xlsx" for role in SCHEDULES}
    meta, ledger, _ = extract_native(
        {r: (path, digest(path.read_bytes())) for r, path in files.items()}
    )
    assert ledger.context.catalog_function_ids == ()
    result = run_pipeline(link(ledger, meta, details), snapshot, decision_revision_id="fixed")
    assert result.validation.approval_eligible and not result.validation.issues
    assert dict(result.decision.payload.selections) == {
        f"F-Q-S{n}-08_2": f"C-Q-S{n}-08_2_{version}.1" for n in range(1, 10)
    }


def test_changed_inventory_cannot_reuse_a_published_revision(library_client, tmp_path):
    first = library_client.publish_library(save(chapters(), tmp_path))
    doc = chapters()
    doc.paragraphs[3].text = "版本数 3"
    anchor = doc.paragraphs[13]
    anchor.insert_paragraph_before("08.2.03 3号图案", style="Heading 3")
    for text in ("第三图案", "适用条件", "设置 pattern = stars"):
        anchor.insert_paragraph_before(text)
    with pytest.raises(Fault, match="WORD_NEW_VERSION_REQUIRED"):
        library_client.publish_library(save(doc, tmp_path))
    assert library_client.state["library"] == first
    doc.paragraphs[0].text = "功能库 Q.2"
    second = library_client.publish_library(save(doc, tmp_path))
    assert len(validate_library(library_client.app.store, second)["rows"]) == 19


@pytest.mark.parametrize("change", ["parent", "status", "body"])
def test_snapshot_rejects_removed_or_ineffective_candidate_evidence(library, change):
    details = read_library(library)
    snap = catalog(canonical_hash(details), details)
    data = snap.model_dump(mode="json")
    src = data["sources"][0]
    if change == "parent":
        src["function_preamble"].pop()
    elif change == "status":
        src["body"][0]["effective_status"] = "DELETED"
    elif change == "body":
        src["body"].pop()
    with pytest.raises(ValueError, match="(evidence|native source)"):
        TabularSnapshot.model_validate_json(canonical_json(data))


@pytest.mark.parametrize("side", ["prefix", "value"])
def test_inline_history_does_not_split_adjacent_condition_paragraphs(tmp_path, side):
    doc = chapters()
    if side == "prefix":
        revision(doc.paragraphs[31], "del", " old")
    else:
        value = doc.paragraphs[32]
        value.clear()
        revision(value, "del", "old")
        revision(value, "ins", "wave")
    details = read_library(save(doc, tmp_path))
    row = details["rows"][4]
    assert row["condition"] == "设置 pattern = wave"
    proof = [details["blocks"][i] for i in row["evidence"]["pattern"]]
    assert [b["raw_text"] for b in proof] == ["设置 pattern =", "wave"]
    assert all(b["effective_status"] == "CURRENT" for b in proof)
    assert any(
        b["effective_status"] == "DELETED" and b["raw_text"].strip() == "old"
        for b in details["blocks"]
    )


@pytest.mark.parametrize("fragment", ["旧" * 32768, "🚍" * 16384])
def test_withdrawn_word_evidence_must_fit_one_literal_audit_cell(tmp_path, fragment):
    document = chapters()
    revision(document.paragraphs[6], "del", fragment)
    with pytest.raises(Fault, match=r"WORD_TEXT_LIMIT_B[0-9]+"):
        read_library(save(document, tmp_path))


def test_audit_cell_boundary_keeps_unabridged_withdrawn_text(tmp_path):
    document = chapters()
    fragment = "🚍" * 16383 + "旧"
    revision(document.paragraphs[6], "del", fragment)
    details = read_library(save(document, tmp_path))
    assert any(
        block["effective_status"] == "DELETED" and block["raw_text"] == fragment
        for block in details["blocks"]
    )
