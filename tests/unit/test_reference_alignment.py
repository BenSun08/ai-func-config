"""Synthetic entries. The reader must not need any proposed selections."""

from itertools import permutations

import pytest
from openpyxl import Workbook

from evals.desktop.protocol import identity
from evals.selection.reference import Catalog, read_reference, reconcile

PIN = identity("catalog")
BODY = identity(["合成正文", "设置 repeat = FALSE"])
OTHER = identity(["另一正文", None])
META = ("原生对照-v2", "ORDER-A", "PLUME.1", "PLUME", PIN)
COLUMNS = ("系统", "功能", "配置版本", "人工标记", "正文摘要", "备注")
FIRST = ("车身", "8.2 4路提示", "8.2.01 首次", "是", BODY, "原始注释")
SECOND = ("车身", "8.2.02 重复", "/", "否", OTHER)
THIRD = ("通用", "8.2 4路提示", "8.2.01 首次", "否", BODY)


def catalog():
    return Catalog.parse(
        dict(
            release=PIN,
            version="PLUME.1",
            scope="PLUME",
            rows=[
                dict(
                    system=system,
                    function=group,
                    choice=choice,
                    name="4路提示",
                    local_function="8.2",
                    local_choice=local,
                    choice_name=title,
                    body_digest=body,
                    row=n,
                )
                for n, (system, group, choice, local, title, body) in enumerate(
                    (
                        ("车身", "F-A", "C1", "8.2.01", "首次", BODY),
                        ("车身", "F-A", "C2", "8.2.02", "重复", OTHER),
                        ("通用", "F-B", "C3", "8.2.01", "首次", BODY),
                    ),
                    3,
                )
            ],
        )
    )


def write(tmp_path, *rows, meta=META, merges=(), edit=None):
    book = Workbook()
    sheet = book.active
    sheet.title = "原生对照"
    for row in [meta, COLUMNS, *rows]:
        sheet.append(row)
    for ref in merges:
        sheet.merge_cells(ref)
    if edit:
        edit(sheet)
    path = tmp_path / "independent.xlsx"
    book.save(path)
    book.close()
    return path


def align(path):
    return reconcile(catalog(), read_reference(path), order="ORDER-A")


def test_numbers_before_normalizing_slash_and_cross_system_keys_are_order_invariant(tmp_path):
    for order in permutations((FIRST, SECOND, THIRD)):
        result = align(write(tmp_path, *order))
        assert [(g.system, g.local, g.label, g.reasons) for g in result] == [
            ("车身", "8.2", "C1", ()),
            ("通用", "8.2", None, ()),
        ]
        assert sorted(r.line for g in result for r in g.reference) == [3, 4, 5]
        assert [r.raw for g in result for r in g.reference if r.note] == [FIRST]
        assert all(g.structural for g in result)


def test_inherit_only_physical_merges_and_do_not_forward_fill(tmp_path):
    rows = [FIRST, (None, None, "8.2.02 重复", "否", OTHER), THIRD]
    data = align(write(tmp_path, *rows, merges=["A3:A4", "B3:B4"]))
    assert data[0].label == "C1" and data[0].reference[1].origins == ("A3", "B3")
    data = align(write(tmp_path, *rows))
    assert len(data) == 3 and "missing_choice" in data[0].reasons
    assert any("missing_system" in g.reasons and "reference_only" in g.reasons for g in data)


def test_retain_every_reason_and_both_owners_including_missing_groups(tmp_path):
    damaged = ("车身", "8.3 4路提示", "8.2.01 首次", "？", OTHER)
    groups = align(write(tmp_path, FIRST, FIRST, damaged))
    by_key = {(g.system, g.local): g for g in groups}
    car = by_key["车身", "8.2"]
    assert set(car.reasons) >= {"duplicate_choice", "multiple", "parent_conflict", "missing_choice"}
    assert car.label is None and car.primary == "parent_conflict"
    assert by_key["通用", "8.2"].primary == "catalog_only"
    outsider = by_key["车身", "8.3"]
    assert set(outsider.reasons) >= {"parent_conflict", "reference_only", "unknown_mark"}
    assert sorted(r.line for g in groups for r in g.reference) == [3, 4, 5]
    assert sum(len(g.catalog) for g in groups) == 3


@pytest.mark.parametrize(
    ("column", "value", "reason"),
    [
        (1, "8.2 同名", "function_title"),
        (2, "8.2.01 另一个", "choice_title"),
        (2, "8.2.1 首次", "extra_choice"),
        (2, "8.2.01首次", "invalid_choice"),
        (3, None, "blank"),
        (3, "/", "unknown_mark"),
        (4, OTHER, "body_mismatch"),
        (4, None, "missing_body"),
    ],
)
def test_ownership_titles_effective_text_and_marks_are_separate(tmp_path, column, value, reason):
    damaged = list(FIRST)
    damaged[column] = value
    a, b = align(write(tmp_path, damaged, SECOND, THIRD))
    assert reason in a.reasons and a.label is None
    assert not b.reasons and b.label is None


@pytest.mark.parametrize(
    ("index", "value", "reason"),
    [
        (1, "ORDER-B", "different_order"),
        (2, "PLUME.2", "different_version"),
        (3, "BASE", "different_scope"),
        (4, None, "unverified_release"),
        (4, identity("replacement"), "different_release"),
    ],
)
def test_header_and_release_must_match_even_when_structure_matches(tmp_path, index, value, reason):
    meta = list(META)
    meta[index] = value
    groups = align(write(tmp_path, FIRST, SECOND, THIRD, meta=meta))
    assert all(g.structural and g.primary == reason and g.label is None for g in groups)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda s: setattr(s["D3"], "value", "=1+1"),
        lambda s: setattr(s.row_dimensions[3], "hidden", True),
        lambda s: s.merge_cells("D3:D4"),
        lambda s: setattr(s["A3"], "hyperlink", "https://invalid.example/"),
        lambda s: s.parent.create_sheet(),
    ],
)
def test_reject_unsafe_or_ambiguous_workbooks(tmp_path, mutate):
    with pytest.raises(ValueError):
        read_reference(write(tmp_path, FIRST, SECOND, THIRD, edit=mutate))


def test_structural_only_not_strictly_comparable(tmp_path):
    groups = align(write(tmp_path, FIRST[:4], SECOND[:4], THIRD[:4], meta=META[:-1]))
    assert all(g.structural and g.reasons == ("unverified_release", "missing_body") for g in groups)


def test_compare_both_exact_ownership_and_body_before_projecting_published_data():
    rows = catalog().model_dump(mode="json")["rows"]
    for row in rows:
        row.update(description="合成正文", condition="设置 repeat = FALSE")
        row["body_digest"] = BODY
    data = dict(profile="chapters-v1", rows=rows, version="PLUME.1", scope="PLUME")
    release = identity(data)
    assert Catalog.from_release(data, release, critical=["F-A"]).rows[0].critical
    with pytest.raises(ValueError, match="Unpinned"):
        Catalog.from_release(data, identity("wrong"))
    rows[0]["condition"] = "设置 repeat = TRUE"
    with pytest.raises(ValueError, match="Inconsistent"):
        Catalog.from_release(data, identity(data))


@pytest.mark.parametrize(
    "bad",
    [
        {"function": "F-B"},
        {"row": 4},
        {"choice": "C2"},
        {"local_choice": "8.3.01"},
        {"local_choice": "8.2.02"},
        {"name": "另一名称"},
        {"critical": True},
    ],
)
def test_catalog_never_overwrites_a_conflicting_row(bad):
    data = catalog().model_dump(mode="json")
    data["rows"][0].update(bad)
    with pytest.raises(ValueError):
        Catalog.parse(data)


def test_malformed_or_cross_system_rows_cannot_fill_a_group(tmp_path):
    unknown = ("错误系统", *THIRD[1:])
    groups = align(write(tmp_path, FIRST, SECOND, unknown))
    assert groups[1].primary == "catalog_only" and groups[2].primary == "unknown_system"
    with pytest.raises(ValueError, match="crosses"):
        read_reference(write(tmp_path, FIRST, THIRD, merges=["B3:B4"]))


def test_orphan_active_content_in_reference_is_refused(tmp_path):
    from zipfile import ZipFile

    path = write(tmp_path, FIRST, SECOND, THIRD)
    with ZipFile(path, "a") as z:
        z.writestr("xl/vbaProject.bin", b"inert test data")
    with pytest.raises(ValueError, match="UNSAFE_OFFICE_PACKAGE"):
        read_reference(path)


@pytest.mark.parametrize(
    ("description", "condition"),
    [(None, None), (" ", ""), ([], 7), ("valid", False), (3, "设置 count = 3")],
)
def test_release_digest_cannot_supply_missing_or_nonliteral_text(description, condition):
    rows = catalog().model_dump(mode="json")["rows"]
    for row in rows:
        row.update(
            description=description,
            condition=condition,
            body_digest=identity([description, condition]),
        )
    details = dict(profile="chapters-v1", rows=rows, version="PLUME.1", scope="PLUME")
    with pytest.raises(ValueError, match="published text"):
        Catalog.from_release(details, identity(details))


@pytest.mark.parametrize("system", [None, "未分区"])
def test_unknown_system_cannot_coalesce_bare_numbers(tmp_path, system):
    unknown = [(system, *row[1:]) for row in (FIRST, THIRD)]
    data = align(write(tmp_path, FIRST, SECOND, THIRD, *unknown))
    assert len(data) == 4
    assert not data[0].reasons and not data[1].reasons
    assert all(len(g.reference) == 1 and g.reference[0].local == "8.2" for g in data[2:])
    assert all("duplicate_choice" not in g.reasons for g in data[2:])


def test_identical_function_and_child_numbers_in_one_system_are_ambiguous():
    data = catalog().model_dump(mode="json")
    data["rows"][-1].update(system="车身", local_function="8.2.01", local_choice="8.2.01.01")
    with pytest.raises(ValueError, match="catalog ownership"):
        Catalog.parse(data)


def test_reference_cannot_reuse_a_revision_as_another_parent(tmp_path):
    child = ("车身", "8.2.01 附加", "8.2.01.1 子项", "是", BODY)
    first, other_system, extra = align(write(tmp_path, FIRST, SECOND, THIRD, child))
    assert first.primary == extra.primary == "parent_conflict"
    assert first.conflicts == (3,) and extra.conflicts == (6,)
    assert first.label is None and not other_system.reasons


def test_inherited_title_cannot_switch_from_version_to_function(tmp_path):
    extra = ("车身", None, "8.2.02.01 子项", "否", BODY)
    with pytest.raises(ValueError, match="role"):
        read_reference(write(tmp_path, FIRST, SECOND, extra, THIRD, merges=["B4:B5"]))


def test_cached_formula_string_is_not_a_literal_even_if_the_formula_is_gone(tmp_path):
    from lxml import etree

    from tests.unit.test_passive_ooxml import replace

    path = write(tmp_path, FIRST, SECOND, THIRD)

    def edit(data):
        root = etree.fromstring(data)
        cell = root.find(".//{*}c[@r='D3']")
        cell.remove(cell[0])
        cell.set("t", "str")
        etree.SubElement(cell, "{" + etree.QName(cell).namespace + "}v").text = "是"
        return etree.tostring(root)

    path.write_bytes(replace(path.read_bytes(), "xl/worksheets/sheet1.xml", edit))
    with pytest.raises(ValueError):
        read_reference(path)


@pytest.mark.parametrize("mark", [False, True, 0, 1, 0.5, "√", "×", " "])
def test_unexpected_labels_never_become_implicit_negatives(tmp_path, mark):
    bad = (*FIRST[:3], mark, BODY)
    a, b = align(write(tmp_path, bad, SECOND, THIRD))
    assert not b.reasons and a.reasons == ("unknown_mark",)
    assert type(a.reference[0].mark) is type(mark) and a.reference[0].mark == mark


@pytest.mark.parametrize("formula", ["1+1", "'[other.xlsx]comparison'!$B$2", None])
def test_reference_disallows_auxiliary_formulas(tmp_path, formula):
    from openpyxl.workbook.defined_name import DefinedName
    from openpyxl.worksheet.datavalidation import DataValidation

    def edit(sheet):
        if formula:
            sheet.parent.defined_names.add(DefinedName("Hidden", attr_text=formula, hidden=True))
        else:
            validation = DataValidation(type="custom", formula1="1+1=2")
            validation.add("D3")
            sheet.add_data_validation(validation)

    with pytest.raises(ValueError):
        read_reference(write(tmp_path, FIRST, SECOND, THIRD, edit=edit))


def test_duplicate_version_across_conflicting_parents_retains_both_reasons(tmp_path):
    wrong = ("车身", "8.3 4路提示", "8.2.01 首次", "是", OTHER)
    groups = align(write(tmp_path, FIRST, SECOND, THIRD, wrong))
    assert groups[0].primary == groups[2].primary == "parent_conflict"
    assert all("duplicate_choice" in g.reasons for g in (groups[0], groups[2]))
    assert "body_mismatch" in groups[2].reasons and not groups[1].reasons
    assert sum(len(g.reference) for g in groups) == 4


def test_missing_and_added_revision_keys_stay_visible_even_when_whole_group_is_absent(tmp_path):
    drift = ("车身", "8.2 4路提示", "8.2.03 额外", "否", OTHER)
    unknown = ("通用", "7.2 另一组", "7.2.01 额外", "是", BODY)
    a, b, c = align(write(tmp_path, FIRST, drift, unknown))
    assert (a.missing, a.extra) == (("8.2.02",), ("8.2.03",))
    assert (b.missing, b.extra) == (("8.2.01",), ())
    assert (c.missing, c.extra) == ((), ("7.2.01",))
    assert all(group.primary and not group.label for group in (a, b, c))


@pytest.mark.parametrize("column", [1, 2, 3])
def test_whitespace_does_not_establish_order_version_or_scope(tmp_path, column):
    meta = list(META)
    meta[column] = " "
    with pytest.raises(ValueError, match="profile"):
        read_reference(write(tmp_path, FIRST, SECOND, THIRD, meta=meta))


@pytest.mark.parametrize("empty", [(None, None), ("", None), (None, ""), ("", "")])
def test_projection_rejects_known_empty_body_digests(empty):
    data = catalog().model_dump(mode="json")
    data["rows"][0]["body_digest"] = identity(empty)
    with pytest.raises(ValueError, match="Empty body"):
        Catalog.parse(data)


def test_precommitted_reference_is_checked_before_decoding(tmp_path, monkeypatch):
    from evals.selection import reference

    path = write(tmp_path, FIRST, SECOND, THIRD)
    pin = read_reference(path).pin
    assert read_reference(path, expected_pin=pin).pin == pin
    monkeypatch.setattr(
        reference, "authoring_book", lambda *_: pytest.fail("unregistered H opened")
    )
    write(tmp_path, THIRD)
    with pytest.raises(ValueError):
        read_reference(path, expected_pin=pin)
