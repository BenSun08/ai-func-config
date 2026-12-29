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
            ban | {"触发证据": "F-TRIM.trim = jade"},
            ban | {"编号": "BAN2", "目标版本": "GLOW-B.1", "触发证据": "F-GLOW.glow = pulse"},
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
        | {"编号": "ONLY_TEXT", "作用": "禁止", "前提版本": None, "触发证据": "F-CALL.call = text"},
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
    base = rule(c) | {"触发证据": "F-TRIM.trim = jade"}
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
