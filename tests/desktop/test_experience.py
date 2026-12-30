from datetime import date

import pytest
from openpyxl import load_workbook

from busconfig.desktop.boundary import Fault
from busconfig.desktop.experience import published, read_experience
from busconfig.desktop.experience_rules import witness
from busconfig.desktop.library import validate_library
from busconfig.domain.serialization import canonical_hash
from synthetic.renderers.desktop import experience, library


def rule(client):
    [row] = client.rows("experience")
    return row


def released_rules(client):
    store = client.app.store
    return published(store, validate_library(store, client.state["library"]))


def test_same_native_and_ui_compilation_requires_exact_test(library_client, prism):
    c = library_client
    raw = c.import_experience(prism)
    assert c.state["experience"] is None
    assert c.edit_experience(c.rows("experience"))["compiled"] == raw["compiled"]
    assert c.state["experience_draft"] == raw["draft"]
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=raw["draft"])
    c.publish_experience(raw["draft"])
    [receipt] = c.rows("experience", target="receipt")
    assert receipt["library"] == c.state["library"] and receipt["draft"] == raw["draft"]
    cases = c.rows("experience", target="cases")
    assert {row["case"] for row in cases} == {"positive", "counterexample", "missing", "regression"}
    assert all(row["passed"] for row in cases)
    assert canonical_hash(released_rules(c)) == raw["compiled"]
    c.reopen()
    assert canonical_hash(released_rules(c)) == raw["compiled"]


def test_literal_excel_draft_export_and_reimport(library_client, tmp_path):
    c = library_client
    row = read_experience_file(tmp_path) | {
        "依据": '=HYPERLINK("https://example.org")',
        "作者": "+Sample",
    }
    draft = c.edit_experience([row])
    folder = tmp_path / "规则 导出"
    folder.mkdir()
    output = c.mutate(
        "experience.export", draft=draft["draft"], destination=c.pick(folder, "destination")
    )
    file = folder / output["name"]
    with file.open("rb") as stream:
        book = load_workbook(stream, data_only=False)
        assert book.active["K3"].value == row["依据"] and book.active["K3"].data_type == "s"
        assert book.active["L3"].value == row["作者"] and not book.active["K3"].hyperlink
        book.close()
    again = c.mutate("experience.import", handle=c.pick(file, "experience"))
    assert again["draft"] == draft["draft"] and again["compiled"] == draft["compiled"]
    assert c.state["experience"] is None


def read_experience_file(tmp_path):
    file = tmp_path / "experience.xlsx"
    book = experience()
    book.save(file)
    book.close()
    return read_experience(file)[0]


@pytest.mark.parametrize(
    "field,value,code",
    [
        ("编号", "ID 1", "RULE_ID_A3"),
        ("范围", "PRISM-complete", "INVALID_SCOPE_C3"),
        ("作用", "指定答案", "UNSUPPORTED_EFFECT_E3"),
        ("触发证据", "order = 123", "UNSUPPORTED_PREDICATE_D3"),
        ("触发证据", "F-CALL.call = PRISM-complete", "UNREGISTERED_FACT_D3"),
        ("目标版本", "RING-A.1", "UNKNOWN_REVISION_G3"),
        ("前提版本", "GLOW-B.1", "INVALID_PARENT_H3"),
        ("证据缺失", "通过", "INVALID_MISSING_POLICY_J3"),
        ("依据", None, "REQUIRED_K3"),
        ("截止日期", "2025-01-01", "INVALID_DATE_N3"),
        ("例外", "MISSING.1", "INVALID_RULE_SET"),
    ],
)
def test_reject_non_general_or_unsafe_rules(library_client, prism, field, value, code):
    c = library_client
    original = c.import_experience(prism)
    with pytest.raises(Fault, match=code):
        c.edit_experience([rule(c) | {field: value}])
    assert c.state["experience_draft"] == original["draft"]


def test_formula_and_duplicate_cells_never_publish(library_client, tmp_path, prism):
    c = library_client
    book = experience()
    book.active["K3"] = "=1"
    file = tmp_path / "formula.xlsx"
    book.save(file)
    book.close()
    with pytest.raises(Fault, match="NON_LITERAL_ROW_3"):
        c.mutate("experience.import", handle=c.pick(file, "experience"))
    c.import_experience(prism)
    with pytest.raises(Fault, match="RULE_ID_A4"):
        c.edit_experience([rule(c), rule(c)])
    assert c.state["experience"] is None


def test_edit_after_test_retains_prior_release_and_rejects_stale_draft(released):
    c = released
    original = c.state["experience"]
    first = rule(c)
    draft = c.edit_experience([first | {"版本": "2", "依据": "corrected"}])["draft"]
    assert not c.rows("experience", target="receipt")
    assert c.rows("experience", target="published") == [first]
    with pytest.raises(Fault, match="STALE_DRAFT"):
        c.mutate("experience.publish", draft=original)
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=draft)
    c.publish_experience(draft)
    c.mutate("experience.select", release=original)
    assert rule(c) == first
    releases = c.rows("experience", target="releases")
    assert {r["digest"] for r in releases if r["kind"] == "experience"} == {original, draft}
    c.mutate("experience.select", release=draft)
    assert rule(c)["版本"] == "2"


def test_published_version_cannot_change_meaning(released):
    c = released
    key = c.edit_experience([rule(c) | {"依据": "updated"}])["draft"]
    c.mutate("experience.test", draft=key)
    with pytest.raises(Fault, match="NEW_RULE_VERSION_REQUIRED"):
        c.mutate("experience.publish", draft=key)


def test_rule_clone_retire_and_expired_window(released):
    c = released
    old = c.state["experience"]
    key = c.mutate("experience.retire", draft=old, rule="CALL-GLOW.1", through="2026-03-01")[
        "draft"
    ]
    clone = c.mutate("experience.clone", draft=key, rule="CALL-GLOW.1", new_id="COPY", version="1")
    assert len(c.rows("experience")) == 2
    c.publish_experience(clone["draft"])
    rules = released_rules(c)
    result = witness(rules.rules[0], "blink", date(2026, 4, 1), {"F-CALL": "CALL-A.1"}, rules)
    assert not result.outcomes and not result.effects


def test_contradictory_active_rules_and_reviewed_exception(library_client, prism):
    c = library_client
    c.import_experience(prism)
    first = rule(c)
    other = first | {"编号": "EXCLUDE", "作用": "互斥"}
    conflict = c.edit_experience([first, other])["draft"]
    result = c.mutate("experience.test", draft=conflict)
    assert not result["passed"] and result["failures"]
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=conflict)
    accepted = c.edit_experience([first, other | {"例外": "CALL-GLOW.1"}])
    c.publish_experience(accepted["draft"])
    rules = released_rules(c)
    result = witness(rules.rules[0], "blink", date(2026, 4, 1), {"F-CALL": "CALL-A.1"}, rules)
    assert result.excepted_rule_revision_ids == ("CALL-GLOW.1",)
    assert [effect.rule_revision_id for effect in result.effects] == ["EXCLUDE.1"]
    first, other = [r for r in c.rows("experience", target="cases") if r["case"] == "positive"]
    assert first["observed"] == "TRUE" and not first["applied"]
    assert first["excepted_by"] == ["EXCLUDE.1"]
    assert other["applied"] and not other["excepted_by"]


def test_new_library_invalidates_receipt_and_earlier_binding_is_restorable(bound, tmp_path):
    c = bound
    before = c.state
    new = library()
    new.active["B1"] = "PRISM.2"
    path = tmp_path / "next.xlsx"
    new.save(path)
    new.close()
    c.publish_library(path)
    assert c.state["experience"] is None and "binding" not in c.state
    with pytest.raises(Fault, match="WRONG_LIBRARY"):
        c.mutate("experience.select", release=before["experience"])
    c.mutate("library.select", release=before["library"])
    c.mutate("experience.select", release=before["experience"])
    assert c.state["experience"] == before["experience"]
    assert c.app.store.load(before["binding"]["ledger"])


def test_concurrent_triggers_do_not_hide_conflicts(library_client, prism):
    c = library_client
    c.import_experience(prism)
    first = rule(c)
    other = first | {
        "编号": "BAN",
        "作用": "禁止",
        "前提版本": None,
        "触发证据": "F-TRIM.trim = jade",
        "反例": "F-TRIM.trim = birch",
    }
    draft = c.edit_experience([first, other])["draft"]
    assert not c.mutate("experience.test", draft=draft)["passed"]
    # The same effects cannot collide with disjoint dates.
    other["截止日期"] = "2025-12-31"
    other["生效日期"] = "2025-01-01"
    key = c.edit_experience([first, other])["draft"]
    c.publish_experience(key)


@pytest.mark.parametrize("gap", ["collective", "expiry"])
def test_joint_active_rule_windows_block_publication(library_client, prism, gap):
    c = library_client
    c.import_experience(prism)
    base = rule(c)
    ban = base | {"编号": "BAN", "作用": "禁止", "前提版本": None}
    if gap == "collective":
        rows = [
            base | {"作用": "要求", "前提版本": None, "目标版本": None},
            ban | {"触发证据": "F-TRIM.trim = jade", "反例": "F-TRIM.trim = birch"},
            ban
            | {
                "编号": "BAN2",
                "目标版本": "GLOW-B.1",
                "触发证据": "F-GLOW.glow = pulse",
                "反例": "F-GLOW.glow = steady",
            },
        ]
    else:
        rows = [
            base,
            ban,
            base
            | {"编号": "TEMP", "作用": "互斥", "例外": "CALL-GLOW.1", "截止日期": "2026-03-01"},
        ]
    key = c.edit_experience(rows)["draft"]
    result = c.mutate("experience.test", draft=key)
    assert not result["passed"] and result["failures"]
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=key)


def test_no_coincidence_for_disjoint_values_and_no_pass_on_budget_exhaustion(
    library_client, prism, monkeypatch
):
    from busconfig.desktop import experience_rules

    c = library_client
    c.import_experience(prism)
    base = rule(c)
    rows = [
        base,
        base
        | {
            "编号": "ONLY_TEXT",
            "作用": "禁止",
            "前提版本": None,
            "触发证据": "F-CALL.call = text",
            "反例": "F-CALL.call = blink",
        },
    ]
    key = c.edit_experience(rows)["draft"]
    assert c.mutate("experience.test", draft=key)["passed"]
    monkeypatch.setattr(experience_rules, "MAX_WITNESSES", 1)
    result = c.mutate("experience.test", draft=key)
    assert not result["passed"] and "INTERACTION_LIMIT" in result["failures"]
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=key)


def test_multiple_exclusions_need_a_compatible_joint_assignment(library_client, prism):
    c = library_client
    c.import_experience(prism)
    base = rule(c) | {"触发证据": "F-TRIM.trim = jade", "反例": "F-TRIM.trim = birch"}
    demand = base | {"作用": "要求", "前提版本": None, "目标版本": None}
    rows = [
        demand,
        demand | {"编号": "REQUIRE_CALL", "目标功能": "F-CALL"},
        *[
            base
            | {
                "编号": f"EX_{left}_{right}",
                "作用": "互斥",
                "前提版本": f"CALL-{left}.1",
                "目标版本": f"GLOW-{right}.1",
            }
            for left in "AB"
            for right in "AB"
        ],
    ]
    key = c.edit_experience(rows)["draft"]
    assert not c.mutate("experience.test", draft=key)["passed"]
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=key)
    key = c.edit_experience(rows[:-1])["draft"]
    c.publish_experience(key)  # CALL-B and GLOW-B remain jointly feasible.


def test_legacy_draft_migrates_only_with_a_reviewed_distinguishing_case(library_client, tmp_path):
    c = library_client
    old = read_experience_file(tmp_path)
    key = c.edit_experience([old])["draft"]
    assert "反例" not in rule(c)
    for op in ("experience.test", "experience.publish"):
        with pytest.raises(Fault, match="COUNTEREXAMPLE_REQUIRED"):
            c.mutate(op, draft=key)
    # A batch can be edited one row at a time. An omitted value in any
    # other row must keep the entire release unpublishable.
    entry = old | {"反例": "F-CALL.call = text"}
    other = old | {"编号": "COPY"}
    mixed = c.edit_experience([entry, other])["draft"]
    failed = c.mutate("experience.test", draft=mixed)
    assert not failed["passed"] and failed["failures"] == ["COPY.1/counterexample"]
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=mixed)
    assert c.state["experience"] is None
    done = c.edit_experience([entry, other | {"反例": entry["反例"]}])
    c.publish_experience(done["draft"])
    [receipt] = c.rows("experience", target="receipt")
    assert receipt["compiler"] == "experience-v2"
    assert receipt["passed"] and receipt["tests"] == 8
    cases = c.rows("experience", target="cases")
    negatives = [r for r in cases if r["case"] == "counterexample"]
    assert len(negatives) == 2
    assert all(r["inputs"] == [{"F-CALL.call": "text"}] for r in negatives)
    assert all(r["expected"] == r["observed"] == "FALSE" for r in negatives)
    assert all(r.source_ref.endswith(f":O{n}") for n, r in enumerate(released_rules(c).rules, 3))


@pytest.mark.parametrize(
    "counter", ["F-CALL.call = blink", "F-TRIM.trim = jade", "F-CALL.call = unknown", "order = 1"]
)
def test_counterexample_must_change_exactly_the_registered_predicate(
    library_client, prism, counter
):
    c = library_client
    prior = c.import_experience(prism)
    with pytest.raises(Fault, match="INVALID_COUNTEREXAMPLE"):
        c.edit_experience([rule(c) | {"反例": counter}])
    assert c.state["experience_draft"] == prior["draft"]


def test_publication_rejects_dependency_cycles_on_overlapping_inclusive_dates(
    library_client, prism
):
    c = library_client
    c.import_experience(prism)
    forward = rule(c) | {"截止日期": "2026-03-31"}
    back = forward | {
        "编号": "GLOW-CALL",
        "目标功能": "F-CALL",
        "目标版本": "CALL-A.1",
        "前提版本": "GLOW-A.1",
        "生效日期": "2026-03-31",
        "截止日期": None,
    }
    for negative in (back["反例"], None):
        with pytest.raises(Fault, match="INVALID_RULE_SET"):
            c.edit_experience([forward, back | {"反例": negative}])
    adjacent = c.edit_experience([forward, back | {"生效日期": "2026-04-01"}])
    c.publish_experience(adjacent["draft"])
    assert c.state["experience"] == adjacent["draft"]


def test_reviewed_counterexample_cannot_be_removed_by_labelling_a_sheet_legacy(
    library_client, prism, tmp_path
):
    book = load_workbook(prism / "experience.xlsx")
    book.active["B1"] = "experience-v1"
    path = tmp_path / "changed.xlsx"
    book.save(path)
    book.close()
    with pytest.raises(Fault, match="EXPERIENCE_PROFILE"):
        library_client.mutate("experience.import", handle=library_client.pick(path, "experience"))
    assert library_client.state["experience"] is None


@pytest.mark.parametrize("effect", ["依赖", "互斥"])
@pytest.mark.parametrize("side", ["parent", "target"])
def test_paired_rule_requires_possible_endpoints(library_client, prism, effect, side):
    c = library_client
    c.import_experience(prism)
    original = rule(c)
    before = c.state, c.rows("events"), c.rows("experience")
    if side == "target":
        positive = original | {"触发证据": "F-GLOW.glow = pulse", "反例": "F-GLOW.glow = steady"}
        bad = {"目标版本": "GLOW-B.1"}
        code = "INCOMPATIBLE_TARGET_G3"
    else:
        positive = original
        bad = {"前提版本": "CALL-B.1"}
        code = "INCOMPATIBLE_PARENT_H3"
    with pytest.raises(Fault, match=code):
        c.edit_experience([positive | {"作用": effect} | bad])
    c.reopen()
    assert (c.state, c.rows("events"), c.rows("experience")) == before
    c.publish_experience(c.edit_experience([positive | {"作用": effect}])["draft"])
    if effect == "依赖":
        c.bind(prism)
        assert c.run()["eligible"] and len(c.selections()) == 9


@pytest.mark.parametrize("crossed", [False, True])
def test_reviewed_exceptions_must_also_be_tested_when_all_false(
    library_client, prism, tmp_path, crossed
):
    c = library_client
    if crossed:
        # Two true predicates can use each other as their negative example.
        # A third registered value is still needed to exclude them both.
        book = library()
        sheet = book.active
        fan = next(r for r in sheet.values if r[3] == "FAN-A.1")
        sheet.append((*fan[:3], "FAN-C.1", "备用出风", "设置 fan = north", None))
        path = tmp_path / "extra.xlsx"
        book.save(path)
        book.close()
        c.publish_library(path)
    c.import_experience(prism)
    first = rule(c) | {"编号": "A"}
    second = first | {
        "编号": "B",
        "触发证据": "F-TRIM.trim = jade",
        "反例": "F-TRIM.trim = birch",
        "目标版本": "GLOW-B.1",
    }
    exception = first | {
        "编号": "EX",
        "作用": "禁止",
        "前提版本": None,
        "例外": "A.1",
        "触发证据": "F-FAN.fan = west",
        "反例": "F-FAN.fan = north" if crossed else "F-FAN.fan = east",
    }
    rows = [first, second, exception]
    if crossed:
        rows.append(
            exception | {"编号": "EY", "触发证据": exception["反例"], "反例": exception["触发证据"]}
        )
    draft = c.edit_experience(rows)["draft"]
    result = c.mutate("experience.test", draft=draft)
    assert not result["passed"]
    assert any(f.startswith("DEPENDENCY_CONFLICT/") for f in result["failures"])
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=draft)
    assert not c.state["experience"]
    # Remove only the opposing dependency. The same exceptions are safe.
    safe = c.edit_experience([first, *rows[2:]])["draft"]
    c.publish_experience(safe)
    [proof] = [
        r
        for r in c.rows("experience", target="cases")
        if r["rule"] == "A.1" and r["case"] == "positive"
    ]
    assert proof["applied"] and proof["inputs"][0]["F-FAN.fan"] == "east"
    c.bind(prism)
    assert c.run()["eligible"] and len(c.selections()) == 9


@pytest.mark.parametrize(
    "values", [("east", "west"), ("0", "1"), ("FALSE", "TRUE")], ids=["string", "integer", "bool"]
)
def test_exception_coverage_depends_on_the_order_operand_type(
    library_client, prism, tmp_path, values
):
    c = library_client
    book = library()
    for row in book.active.iter_rows(min_row=3):
        if row[1].value == "F-FAN":
            row[5].value = "设置 fan = " + (values[0] if row[3].value == "FAN-A.1" else values[1])
    path = tmp_path / "typed.xlsx"
    book.save(path)
    book.close()
    c.publish_library(path)
    c.import_experience(prism)
    first = rule(c) | {"编号": "A"}
    second = first | {
        "编号": "B",
        "触发证据": "F-TRIM.trim = jade",
        "反例": "F-TRIM.trim = birch",
        "目标版本": "GLOW-B.1",
    }
    exceptions = [
        first
        | {
            "编号": f"EX{i}",
            "作用": "禁止",
            "前提版本": None,
            "例外": "A.1",
            "触发证据": f"F-FAN.fan = {value}",
            "反例": f"F-FAN.fan = {values[1 - i]}",
        }
        for i, value in enumerate(values)
    ]
    key = c.edit_experience([first, second, *exceptions])["draft"]
    result = c.mutate("experience.test", draft=key)
    if values[0] == "FALSE":
        # A boolean has no third known value. Neither missing nor an
        # ill-typed field can activate A when both exceptions are unresolved.
        assert result["passed"]
        c.mutate("experience.publish", draft=key)
        return
    # The order may carry a known string such as north or an integer 2.
    # This makes both exceptions false, unlike a missing field.
    assert not result["passed"]
    assert any(f.startswith("DEPENDENCY_CONFLICT/") for f in result["failures"])
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=key)
    c.publish_experience(c.edit_experience([first, *exceptions])["draft"])
    [proof] = [
        r
        for r in c.rows("experience", target="cases")
        if r["rule"] == "A.1" and r["case"] == "positive"
    ]
    other = proof["inputs"][0]["F-FAN.fan"]
    assert type(other) is (str if values[0] == "east" else int) and str(other) not in values
    assert proof["applied"] and not proof["excepted_by"]


def test_demand_cannot_rely_on_a_revision_contradicted_by_the_trigger(library_client, prism):
    c = library_client
    c.import_experience(prism)
    first = rule(c) | {"目标功能": "F-CALL", "前提版本": None}
    demand = first | {"作用": "要求", "目标版本": None}
    ban = first | {"编号": "BAN", "作用": "禁止", "目标版本": "CALL-A.1"}
    # blink requires CALL, yet the only remaining revision is text.
    conflict = c.edit_experience([demand, ban])["draft"]
    assert not c.mutate("experience.test", draft=conflict)["passed"]
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=conflict)
    c.publish_experience(c.edit_experience([demand, ban | {"目标版本": "CALL-B.1"}])["draft"])
    c.bind(prism)
    assert c.run()["eligible"] and len(c.selections()) == 9


def test_unreachable_dependency_parent_cannot_create_a_joint_conflict(library_client, prism):
    c = library_client
    c.import_experience(prism)
    first = rule(c)
    dependency = first | {"触发证据": "F-TRIM.trim = jade", "反例": "F-TRIM.trim = birch"}
    ban = first | {"编号": "BAN", "作用": "禁止", "前提版本": None}
    conflict = c.edit_experience([dependency, ban])["draft"]
    assert not c.mutate("experience.test", draft=conflict)["passed"]
    # CALL-A is impossible under text. The same ban and dependency can
    # coexist because the dependency only applies to that parent.
    other = ban | {"触发证据": first["反例"], "反例": first["触发证据"]}
    c.publish_experience(c.edit_experience([dependency, other])["draft"])
    c.bind(prism)
    assert c.run()["eligible"] and len(c.selections()) == 9
    c.bind(prism, "alternative")
    assert c.run()["eligible"] and len(c.selections()) == 9


@pytest.mark.parametrize(
    "field,expected,opposite",
    [("F-CALL.call", "blink", "text"), ("F-GLOW.glow", "pulse", "steady")],
)
def test_positive_witness_cannot_contradict_a_fixed_endpoint_to_avoid_an_exception(
    library_client, prism, field, expected, opposite
):
    c = library_client
    c.import_experience(prism)
    first = rule(c) | {"编号": "A", "触发证据": "F-TRIM.trim = jade", "反例": "F-TRIM.trim = birch"}
    exception = first | {
        "编号": "EX",
        "作用": "禁止",
        "前提版本": None,
        "例外": "A.1",
        "触发证据": f"{field} = {expected}",
        "反例": f"{field} = {opposite}",
    }
    key = c.edit_experience([first, exception])["draft"]
    result = c.mutate("experience.test", draft=key)
    if field == "F-CALL.call":
        assert result["passed"]
        c.mutate("experience.publish", draft=key)
    else:
        # The non-suppressed dependency would force pulse under steady.
        assert any(f.startswith("DEPENDENCY_CONFLICT/") for f in result["failures"])
        with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
            c.mutate("experience.publish", draft=key)
    [case] = [
        r
        for r in c.rows("experience", target="cases")
        if r["rule"] == "A.1" and r["case"] == "positive"
    ]
    assert case["inputs"] == [{"F-TRIM.trim": "jade", field: expected}]
    assert not case["applied"] and case["excepted_by"] == ["EX.1"]


def test_boundary_regression_reports_the_operands_used_for_a_scope_mismatch(library_client, prism):
    c = library_client
    c.import_experience(prism)
    c.publish_experience(c.edit_experience([rule(c) | {"生效日期": "0001-01-01"}])["draft"])
    [case] = [r for r in c.rows("experience", target="cases") if r["case"] == "regression"]
    assert case["observed"] is None and case["inputs"] == [{}]


def test_exception_nonmatches_can_require_different_target_versions(
    library_client, prism, tmp_path
):
    c = library_client
    book = library()
    sheet = book.active
    glow = next(r for r in sheet.values if r[3] == "GLOW-A.1")
    sheet.append((*glow[:3], "GLOW-C.1", "备用照明", "设置 glow = spare", None))
    path = tmp_path / "glow.xlsx"
    book.save(path)
    book.close()
    c.publish_library(path)
    c.import_experience(prism)
    first = rule(c)
    exception = first | {
        "编号": "EX",
        "作用": "禁止",
        "前提版本": None,
        "例外": "CALL-GLOW.1",
        "触发证据": "F-GLOW.glow = spare",
        "反例": "F-GLOW.glow = pulse",
    }
    # Both pulse and steady avoid EX. Only pulse fits the required GLOW-A.
    key = c.edit_experience([first, exception])["draft"]
    result = c.mutate("experience.test", draft=key)
    assert any(f.startswith("DEPENDENCY_CONFLICT/") for f in result["failures"])
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.mutate("experience.publish", draft=key)


@pytest.mark.parametrize("extra", [None, "设置 call = UNKNOWN"])
def test_missing_revision_properties_are_not_counterevidence(
    library_client, prism, tmp_path, extra
):
    c = library_client
    book = library()
    sheet = book.active
    call = next(r for r in sheet.values if r[3] == "CALL-A.1")
    sheet.append((*call[:3], "CALL-C.1", "备用显示", extra, None))
    path = tmp_path / "call.xlsx"
    book.save(path)
    book.close()
    c.publish_library(path)
    c.import_experience(prism)
    base = rule(c) | {"目标功能": "F-CALL", "前提版本": None}
    demand = base | {"作用": "要求", "目标版本": None}
    ban = base | {"编号": "BAN", "作用": "禁止", "目标版本": "CALL-A.1"}
    # The release test can rule out B but cannot prove C impossible.
    # The actual order still cannot certify the unknown version.
    c.publish_experience(c.edit_experience([demand, ban])["draft"])
    c.bind(prism)
    assert not c.run()["eligible"]
