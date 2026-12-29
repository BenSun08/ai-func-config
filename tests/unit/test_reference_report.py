"""Only invented controls. One source group must never be counted twice."""

import json
from dataclasses import replace
from itertools import product

import pytest

from evals.desktop.protocol import encode, identity, read
from evals.selection.coverage import Adjudication, Frozen, main, report
from evals.selection.reference import Catalog, read_reference
from tests.unit.test_reference_alignment import (
    BODY,
    FIRST,
    OTHER,
    PIN,
    SECOND,
    THIRD,
    catalog,
    write,
)

ROOT = "r0_" + "0" * 32
REVIEW = "rn_" + "1" * 64


def snapshot(selection="C2", *, extra=True, **updates):
    return Frozen.parse(
        {
            "order": "ORDER-A",
            "family": "FAMILY-A",
            "mode": "disabled",
            "library": PIN,
            "attempt": 1,
            "root": ROOT,
            "inputs": PIN,
            "revision": ROOT,
            "receipt": identity(["R0", selection, extra]),
            "blocking": True,
            "groups": [
                dict(
                    function="F-A",
                    choices=[selection] if selection else [],
                    candidates=["C1", "C2"],
                    verified=["C1", "C2"],
                    evidence=["fact"],
                    trace=PIN,
                ),
                dict(
                    function="F-B",
                    choices=["C3"] if extra else [],
                    candidates=["C3"],
                    verified=["C3"],
                    evidence=[],
                    trace=PIN,
                ),
            ],
            **updates,
        }
    )


def test_original_wrong_revision_repaired_but_r0_keeps_both_errors(tmp_path):
    human = read_reference(write(tmp_path, FIRST, SECOND, THIRD))
    beginning = snapshot()
    confirmed = snapshot(
        "C1",
        extra=False,
        revision=REVIEW,
        confirmation=PIN,
        blocking=False,
        receipt=identity("Rn"),
    )
    result = report(catalog(), human, beginning, confirmed)
    first, last = result["stages"]["R0"], result["stages"]["Rn"]
    assert first["strict"]["overall"] == dict(groups=2, tp=0, fp=2, fn=1, precision=0, recall=0)
    assert last["strict"]["overall"] == dict(groups=2, tp=1, fp=0, fn=0, precision=1, recall=1)
    wrong, extra = first["strict"]["rows"]
    assert (wrong["kind"], wrong["fp"], wrong["fn"], wrong["actual"]) == (
        "wrong",
        1,
        1,
        ["C2"],
    )
    assert wrong["difference"] and wrong["evidence"] == ["fact"]
    assert extra["kind"] == "extra" and extra["fp"] == 1
    assert first["blocking"] and not last["blocking"]
    assert result["decision"] == "diagnostic"
    assert report(catalog(), human, beginning)["stages"]["R0"] == first


def test_union_retains_partial_positives_missing_groups_and_missing_proposals(tmp_path):
    new = ("车身", "9.1 4路提示", "9.1.01 首次", "是", BODY)
    human = read_reference(write(tmp_path, FIRST, SECOND, new))
    result = report(catalog(), human, snapshot(None, extra=True))
    stage = result["stages"]["R0"]
    assert stage["strict"]["overall"] == dict(groups=1, tp=0, fp=0, fn=1, precision=None, recall=0)
    assert stage["strict"]["rows"][0]["kind"] == "missed"
    all_rows = stage["coverage"]["overall"]
    assert (
        all_rows["catalog_rows"],
        all_rows["reference_rows"],
        all_rows["groups"],
    ) == (3, 3, 3)
    assert all_rows["excluded"] == {"catalog_only": 1, "reference_only": 1}
    assert all_rows["catalog_only"] == all_rows["reference_only"] == 1
    assert all_rows["missing_choices"] == all_rows["extra_choices"] == 1
    assert all_rows["positive_coverage"] == 0.5 and all_rows["proposal_coverage"] == 0
    assert all_rows["positives"] == 2 and all_rows["unknown"] == 1
    assert all_rows["negatives"] == 0 and all_rows["critical_unresolved"] == 0
    assert stage["coverage"]["systems"]["车身"]["positive_coverage"] == 0.5
    assert stage["coverage"]["systems"]["通用"]["positive_coverage"] is None
    assert (
        sum(all_rows["excluded"].values()) + stage["strict"]["overall"]["groups"]
        == all_rows["groups"]
    )
    damaged = read_reference(write(tmp_path, FIRST, (*SECOND[:3], None, OTHER), THIRD))
    coverage = report(catalog(), damaged, snapshot())["stages"]["R0"]["coverage"]["overall"]
    assert coverage["negatives"] == coverage["unknown"] == 1


def test_failed_first_attempt_is_a_miss_and_absent_groups_are_invalid(tmp_path):
    human = read_reference(write(tmp_path, FIRST, SECOND, THIRD))
    failure = snapshot(failure="timeout", groups=[], revision=None, root=None)
    result = report(catalog(), human, failure)["stages"]["R0"]
    assert result["failure"] == "timeout" and result["strict"]["overall"]["fn"] == 1
    assert result["coverage"]["unresolved_demands"] is None
    for ids in ([], ["demand-1"]):
        current = snapshot(unresolved_demands=ids)
        stage = report(catalog(), human, current)["stages"]["R0"]
        assert stage["unresolved_demands"] == ids
        assert stage["coverage"]["unresolved_demands"] == len(ids)
    with pytest.raises(ValueError):
        report(catalog(), human, snapshot(groups=[]))
    with pytest.raises(ValueError):
        report(catalog(), human, snapshot(), snapshot("C1", root="another", blocking=False))
    with pytest.raises(ValueError):
        report(catalog(), human, snapshot(), snapshot("C1", blocking=False))
    with pytest.raises(ValueError):
        report(catalog(), human, snapshot(library=identity("edit")))


@pytest.mark.parametrize(
    "changes",
    [
        {"attempt": True},
        {"attempt": 2},
        {"revision": "r0_not_a_receipt"},
        {"fallback": "timeout"},
        {"unresolved_demands": ["D1", "D1"]},
    ],
)
def test_invalid_frozen_records_are_rejected(changes):
    with pytest.raises(ValueError):
        snapshot(**changes)


def test_no_edit_confirmation_keeps_the_entire_first_observation(tmp_path):
    human = read_reference(write(tmp_path, FIRST, SECOND, THIRD))
    base = snapshot(blocking=False)
    confirmed = snapshot(blocking=False, confirmation=PIN)
    stages = report(catalog(), human, base, confirmed)["stages"]
    assert stages["R0"]["strict"] == stages["Rn"]["strict"]
    for change in (
        dict(inputs=identity("different")),
        dict(family="FAMILY-B"),
        dict(receipt=identity("other")),
        dict(groups=snapshot("C1").groups),
        dict(revision=REVIEW),  # A different revision cannot reuse this receipt.
    ):
        with pytest.raises(ValueError, match="Unmatched"):
            report(catalog(), human, base, confirmed.model_copy(update=change))
    later = snapshot(blocking=False, revision=REVIEW, receipt=identity("later"), confirmation=PIN)
    revised = report(catalog(), human, base, later)["stages"]
    assert revised["R0"]["strict"]["overall"] == revised["Rn"]["strict"]["overall"]
    assert (
        revised["R0"]["strict"]["rows"][0]["difference"]
        != revised["Rn"]["strict"]["rows"][0]["difference"]
    )


def test_union_and_score_conservation_across_marks_and_actual_selections(tmp_path):
    inventory = catalog()
    choices = ([], ["C1"], ["C2"], ["C1", "C2"], ["C3"], ["C1", "C1"])
    marks = (None, "？", "是", "否", False)
    # Hold the workbook fixed per pair and vary the observed stage separately.
    for left, right in product(marks, repeat=2):
        a = (*FIRST[:3], left, BODY)
        b = (*SECOND[:3], right, OTHER)
        human = read_reference(write(tmp_path, a, b, THIRD))
        valid = (left, right) in (("是", "否"), ("否", "是"), ("否", "否"))
        label = {("是", "否"): "C1", ("否", "是"): "C2"}.get((left, right))
        for actual in choices:
            data = snapshot(extra=False).model_dump(mode="json")
            data["groups"][0]["choices"] = actual
            stage = report(inventory, human, Frozen.parse(data))["stages"]["R0"]
            coverage, strict = stage["coverage"]["overall"], stage["strict"]["overall"]
            assert coverage["comparable"] == strict["groups"] == 1 + valid
            assert coverage["excluded_count"] == sum(coverage["excluded"].values()) == 1 - valid
            assert coverage["groups"] == coverage["comparable"] + coverage["excluded_count"]
            assert coverage["groups"] == sum(
                coverage[k] for k in ("positives", "negatives", "unknown")
            )
            assert coverage["proposals"] == len(actual)
            assert strict["tp"] == int(label in actual)
            assert strict["tp"] + strict["fp"] == len(actual) * valid
            assert strict["tp"] + strict["fn"] == int(label is not None)
            assert strict == stage["combined"]["overall"]
            assert sum(bool(r["difference"]) for r in stage["strict"]["rows"]) == bool(
                strict["fp"] or strict["fn"]
            )


def test_unsafe_assignment_is_critical_even_when_reference_quarantined(tmp_path):
    human = read_reference(write(tmp_path, FIRST, THIRD))
    data = snapshot().model_dump(mode="json")
    data["groups"][0]["choices"] = ["C2", "C3"]
    data["groups"][0]["trace"] = identity("quarantined")
    stage = report(catalog(), human, Frozen.parse(data))["stages"]["R0"]
    assert set(stage["critical"]["F-A"]) == {
        "wrong_owner",
        "multiple_selections",
        "unverified_selection",
    }
    assert stage["coverage"]["overall"]["proposals"] == 3
    assert stage["strict"]["overall"]["groups"] == 1
    row = stage["coverage"]["rows"][0]
    assert row["trace"] == identity("quarantined") and row["evidence"] == ["fact"]
    assert row["verified"] == row["candidates"] == ["C1", "C2"]


def mapping(human, **changes):
    return Adjudication.parse(
        {
            "mapping": "m1",
            "order": "ORDER-A",
            "scope": "PLUME",
            "reviewer": "Independent",
            "reason": "重编号，逐项核实正文",
            "without_predictions": True,
            "reference": human.pin,
            "source_release": human.release,
            "target_release": PIN,
            "source_version": human.version,
            "target_version": "PLUME.1",
            "system": "车身",
            "source": "8.3",
            "target": "F-A",
            "pairs": [
                dict(source="8.3.01", target="C1", body=BODY),
                dict(source="8.3.02", target="C2", body=OTHER),
            ],
            **changes,
        }
    )


def changed(tmp_path):
    return read_reference(
        write(
            tmp_path,
            ("车身", "8.3 4路提示", "8.3.01 首次", "是", BODY),
            ("车身", "8.3.02 重复", "/", "否", OTHER),
            (*THIRD[:3], "是", BODY),
        )
    )


def test_independent_mapping_adds_a_miss_without_rewriting_strict_result(tmp_path):
    human = changed(tmp_path)
    key = mapping(human)
    current = snapshot(None)
    before = report(catalog(), human, current)["stages"]["R0"]
    data = report(catalog(), human, current, adjudications=(key,))
    after = data["stages"]["R0"]
    assert after["strict"] == before["strict"]
    assert before["strict"]["overall"]["recall"] == 1
    assert after["added"]["overall"]["fn"] == 1 and after["combined"]["overall"]["recall"] == 0.5
    assert after["added"]["rows"][0]["mapping"] == "m1"
    assert data["adjudications"] == [key.model_dump(mode="json")]
    assert after["coverage"] == before["coverage"]
    with pytest.raises(ValueError):
        report(catalog(), human, current, adjudications=(key, key))
    with pytest.raises(ValueError):
        report(
            catalog(),
            replace(human, pin=identity("edited")),
            current,
            adjudications=(key,),
        )


def test_cross_release_mapping_resolves_only_the_signed_group(tmp_path):
    old = identity("older release")
    human = read_reference(
        write(
            tmp_path, FIRST, SECOND, THIRD, meta=("原生对照-v2", "ORDER-A", "PLUME.0", "PLUME", old)
        )
    )
    decision = mapping(
        human,
        source="8.2",
        pairs=[
            dict(source="8.2.01", target="C1", body=BODY),
            dict(source="8.2.02", target="C2", body=OTHER),
        ],
    )
    stage = report(catalog(), human, snapshot("C1"), adjudications=[decision])["stages"]["R0"]
    assert stage["strict"]["overall"]["groups"] == 0
    assert stage["coverage"]["overall"]["excluded"] == {"different_version": 2}
    assert (
        stage["added"]["overall"]
        == stage["combined"]["overall"]
        == dict(groups=1, tp=1, fp=0, fn=0, precision=1, recall=1)
    )


@pytest.mark.parametrize(
    "change",
    [
        {"without_predictions": False},
        {"without_predictions": 1},
        {"scope": "OTHER"},
        {"source": "8.2"},
        {"target": "F-B"},
        {"reviewer": " "},
        {"target_release": identity("wrong")},
        {"source_version": "PLUME.0"},
        {"pairs": [dict(source="8.3.01", target="C1", body=BODY)]},
        {
            "pairs": [
                dict(source="8.3.01", target="C1", body=BODY),
                dict(source="8.3.02", target="C1", body=OTHER),
            ]
        },
        {
            "pairs": [
                dict(source="8.3.01", target="C1", body=OTHER),
                dict(source="8.3.02", target="C2", body=OTHER),
            ]
        },
    ],
)
def test_incomplete_ambiguous_or_unverified_adjudication_is_rejected(tmp_path, change):
    human = changed(tmp_path)
    with pytest.raises(ValueError):
        report(catalog(), human, snapshot(), adjudications=(mapping(human, **change),))


def test_same_release_cannot_name_two_different_publication_versions(tmp_path):
    human = replace(changed(tmp_path), version="PLUME.0")
    with pytest.raises(ValueError):
        report(catalog(), human, snapshot(), adjudications=[mapping(human)])


@pytest.mark.parametrize("targets", [("C1", "C2"), ("C2", "C1")])
def test_indistinguishable_bodies_cannot_prove_a_renumbering(tmp_path, targets):
    human = read_reference(
        write(
            tmp_path,
            ("车身", "8.3 4路提示", "8.3.01 首次", "是", BODY),
            ("车身", "8.3.02 重复", "/", "否", BODY),
            THIRD,
        )
    )
    data = catalog().model_dump(mode="json")
    data["rows"][1]["body_digest"] = BODY
    decision = mapping(
        human,
        pairs=[
            dict(source=f"8.3.0{i}", target=target, body=BODY)
            for i, target in enumerate(targets, 1)
        ],
    )
    with pytest.raises(ValueError):
        report(Catalog.parse(data), human, snapshot("C1"), adjudications=[decision])


def command(tmp_path, path, target):
    args = []
    for field, data in [("catalog", catalog()), ("r0", snapshot())]:
        file = tmp_path / (field + ".json")
        file.write_bytes(encode(data))
        args += ["--" + field, str(file), "--" + field + "-pin", identity(data)]
    args += [
        "--reference",
        str(path),
        "--reference-pin",
        read_reference(path).pin,
        "--output",
        str(target),
    ]
    return args


def test_cli_verifies_separate_pins_and_never_overwrites(tmp_path, capsys):
    path = write(tmp_path, FIRST, SECOND, THIRD)
    target = tmp_path / "out.json"
    args = command(tmp_path, path, target)
    main(args)
    assert read(target)["stages"]["R0"]["strict"]["overall"]["fp"] == 2
    assert "原始注释" not in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(args)
    args[-1] = str(tmp_path / "other.json")
    write(tmp_path, THIRD)
    with pytest.raises(SystemExit):
        main(args)
    assert not (tmp_path / "other.json").exists()


def test_cli_verifies_all_inputs_and_retains_original_pins_before_defaults(tmp_path, capsys):
    path = tmp_path / "independent.xlsx"
    human = changed(tmp_path)
    target = tmp_path / "out.json"
    data = catalog().model_dump(mode="json")
    for row in data["rows"]:
        row.pop("critical")
    inputs = {
        "catalog": data,
        "r0": snapshot(None),
        "rn": snapshot(
            "C1", revision=REVIEW, receipt=identity("later"), confirmation=PIN, blocking=False
        ),
        "adjudications": [mapping(human).model_dump(mode="json")],
    }
    args = ["--reference", str(path), "--reference-pin", human.pin, "--output", str(target)]
    for field, record in inputs.items():
        file = tmp_path / (field + ".json")
        file.write_bytes(encode(record))
        args += ["--" + field, str(file), "--" + field + "-pin", identity(record)]
    main(args)
    result = read(target)
    assert result["input_pins"] == {
        "reference": human.pin,
        **{field: identity(record) for field, record in inputs.items()},
    }
    assert result["input_pins"]["catalog"] != result["catalog"] == identity(catalog())
    assert result["stages"]["R0"]["added"]["overall"]["fn"] == 1
    assert result["stages"]["Rn"]["added"]["overall"]["tp"] == 1
    assert json.loads(capsys.readouterr().out) == {
        "version": "native-comparison-v2",
        "report": identity(result),
    }
    for field in result["input_pins"]:
        attempt = args.copy()
        attempt[attempt.index("--" + field + "-pin") + 1] = identity("changed")
        other = target.with_name(field + "-rejected.json")
        attempt[attempt.index("--output") + 1] = str(other)
        with pytest.raises(SystemExit):
            main(attempt)
        assert not other.exists()


def test_cli_detects_changed_destination_before_publishing(tmp_path, monkeypatch):
    import evals.selection.coverage as cli

    path = write(tmp_path, FIRST, SECOND, THIRD)
    folder = tmp_path / "out"
    folder.mkdir()
    target = folder / "report.json"

    def moved(*args, **kwargs):
        result = report(*args, **kwargs)
        folder.rename(tmp_path / "moved")
        folder.mkdir()
        return result

    monkeypatch.setattr(cli, "report", moved)
    with pytest.raises(SystemExit):
        main(command(tmp_path, path, target))
    assert not target.exists() and not (tmp_path / "moved" / target.name).exists()


@pytest.mark.parametrize("field", ["r0", "reference", "output"])
def test_cli_refuses_symlink_ancestors(tmp_path, field):
    path = write(tmp_path, FIRST, SECOND, THIRD)
    link = tmp_path / "shortcut"
    try:
        link.symlink_to(tmp_path, target_is_directory=True)
    except OSError:
        pytest.skip("Symlinks are unavailable to this account")
    target = tmp_path / "out.json"
    args = command(tmp_path, path, target)
    i = args.index("--" + field) + 1
    args[i] = args[i].replace(str(tmp_path), str(link))
    with pytest.raises(SystemExit):
        main(args)
    assert not target.exists()


def test_published_example_preserves_strict_denominator_after_adjudication(tmp_path):
    """Ten positives, eight comparable, six correct, one wrong, one missed, one extra."""
    slots, rows, observations = [], [], []
    for n in range(1, 12):
        owner = f"F-X{n}"
        local = f"1.{n}"
        raw = local if n <= 9 else f"2.{n}"
        a, b = f"A{n}", f"B{n}"
        selected = {7: [b], 8: [], 10: [], 11: []}.get(n, [a])
        observations.append(
            dict(
                function=owner,
                choices=selected,
                candidates=[a, b],
                verified=[a, b],
                evidence=[f"fact{n}"],
                trace=PIN,
            )
        )
        for suffix, choice, title, body in [
            ("01", a, "首次", BODY),
            ("02", b, "重复", OTHER),
        ]:
            slots.append(
                dict(
                    system="车身",
                    function=owner,
                    choice=choice,
                    name="提示",
                    local_function=local,
                    local_choice=f"{local}.{suffix}",
                    choice_name=title,
                    body_digest=body,
                    row=len(slots) + 3,
                )
            )
            yes = choice == a and n != 9
            rows.append(
                (
                    "车身",
                    raw + " 提示",
                    f"{raw}.{suffix} {title}",
                    "是" if yes else "否",
                    body,
                )
            )
    data = catalog().model_dump(mode="json")
    data["rows"] = slots
    human = read_reference(write(tmp_path, *rows))
    m = mapping(
        human,
        source="2.10",
        target="F-X10",
        pairs=[
            dict(source="2.10.01", target="A10", body=BODY),
            dict(source="2.10.02", target="B10", body=OTHER),
        ],
    )
    result = report(
        Catalog.parse(data),
        human,
        snapshot(groups=observations),
        adjudications=iter([m]),
    )
    stage = result["stages"]["R0"]
    assert stage["strict"]["overall"] == dict(
        groups=9, tp=6, fp=2, fn=2, precision=0.75, recall=0.75
    )
    assert stage["coverage"]["overall"]["positive_coverage"] == 0.8
    assert stage["coverage"]["overall"]["proposal_coverage"] == 1
    assert stage["added"]["overall"]["fn"] == 1
    assert stage["combined"]["overall"]["recall"] == 6 / 9
    assert result["adjudications"] == [m.model_dump(mode="json")]


def test_conflicting_labels_do_not_count_as_a_known_positive(tmp_path):
    conflict = (*FIRST[:3], "否", BODY)
    human = read_reference(write(tmp_path, FIRST, conflict, SECOND, THIRD))
    stage = report(catalog(), human, snapshot())["stages"]["R0"]
    full = stage["coverage"]["overall"]
    assert (full["positive_marks"], full["positives"], full["unknown"]) == (1, 0, 1)
    assert full["positive_coverage"] is None
    assert stage["strict"]["overall"]["groups"] == 1


@pytest.mark.parametrize(
    "ambiguous",
    [
        (None, *FIRST[1:]),
        ("未知", *FIRST[1:]),
        ("车身", "无编号", *FIRST[2:]),
        ("车身", FIRST[1], "无编号", "是", BODY),
        ("车身", "8.3 提示", *FIRST[2:]),
    ],
)
def test_unidentifiable_positive_marks_cannot_inflate_group_denominators(tmp_path, ambiguous):
    rows = [ambiguous, THIRD]
    if ambiguous[0] in (None, "未知"):
        rows.append(ambiguous)
    human = read_reference(write(tmp_path, *rows))
    coverage = report(catalog(), human, snapshot())["stages"]["R0"]["coverage"]
    totals = coverage["overall"]
    assert totals["positive_marks"] == len(rows) - 1
    assert totals["positives"] == 0 and totals["positive_coverage"] is None
    assert totals["unknown"] + totals["negatives"] == totals["groups"]
    if len(rows) == 3:
        assert coverage["systems"]["unassigned"]["unknown"] == 2


def test_critical_mismatch_and_failed_first_attempt_stay_distinct(tmp_path):
    data = catalog().model_dump(mode="json")
    for row in data["rows"]:
        row["critical"] = row["function"] == "F-A"
    catalog_with_risk = Catalog.parse(data)
    human = changed(tmp_path)
    added = report(catalog_with_risk, human, snapshot(), adjudications=[mapping(human)])["stages"][
        "R0"
    ]
    assert added["strict"]["critical_mismatches"] == []
    assert added["coverage"]["overall"]["critical_unresolved"] == 1
    assert added["added"]["critical_mismatches"] == ["F-A"]
    assert added["combined"]["critical_mismatches"] == ["F-A"]
    assert added["combined"]["critical_unresolved"] == []
    failed = snapshot(failure="timeout", groups=[], revision=None, root=None)
    full = read_reference(write(tmp_path, FIRST, SECOND, THIRD))
    failure = report(catalog_with_risk, full, failed)["stages"]["R0"]
    assert failure["strict"]["overall"]["fn"] == 1
    assert failure["strict"]["critical_mismatches"] == []
    assert failure["strict"]["critical_unresolved"] == ["F-A"]


def test_invalid_proposal_precedes_selection_in_error_attribution(tmp_path):
    human = read_reference(write(tmp_path, FIRST, SECOND, THIRD))
    data = snapshot().model_dump(mode="json")
    data["groups"][1]["verified"] = []
    bad = report(catalog(), human, Frozen.parse(data))["stages"]["R0"]
    assert bad["critical"] == {"F-B": ["unverified_selection"]}
    assert bad["strict"]["rows"][1]["stage"] == "validation"
    assert "unverified_selection" in bad["strict"]["rows"][1]["tags"]


@pytest.mark.parametrize(
    "field,stage,tag",
    [
        ("candidates", "candidate_coverage", "expected_not_retrieved"),
        ("verified", "validation", "expected_not_verified"),
    ],
)
def test_missed_positive_retains_fallback_and_first_visible_gap(tmp_path, field, stage, tag):
    human = read_reference(write(tmp_path, FIRST, SECOND, THIRD))
    data = snapshot(None, extra=False, mode="intranet", fallback="timeout").model_dump(mode="json")
    data["groups"][0][field] = ["C2"]
    result = report(catalog(), human, Frozen.parse(data))["stages"]["R0"]
    missed, negative = result["strict"]["rows"]
    assert missed["fn"] == 1 and missed["stage"] == stage
    assert set(missed["tags"]) == {"blocked", "fallback", tag}
    assert not negative["tags"] and negative["difference"] is None


@pytest.mark.parametrize("option", ["rn", "adjudications"])
def test_explicit_null_optional_file_is_an_error_before_reading_h(tmp_path, monkeypatch, option):
    import evals.selection.coverage as cli

    human = write(tmp_path, FIRST, SECOND, THIRD)
    monkeypatch.setattr(
        cli, "read_reference", lambda *args, **kwargs: pytest.fail("Unexpected access to H")
    )
    args = command(tmp_path, human, tmp_path / "out.json")
    invalid = tmp_path / "bad.json"
    invalid.write_text("null")
    with pytest.raises(SystemExit):
        main([*args, "--" + option, str(invalid), "--" + option + "-pin", identity(None)])
    assert not (tmp_path / "out.json").exists()


@pytest.mark.parametrize(
    "folder,marker",
    [
        ("project", "project.sqlite"),
        ("backup", "project.sqlite"),
        ("BusConfig-x", "审核明细.xlsx"),
        ("renamed", "交付配置.xlsx"),
        (".pair-00", None),
        ("checkout", ".git/HEAD"),
        ("linked_checkout", ".git"),
    ],
)
def test_report_cannot_enter_projects_or_delivery_even_in_a_subfolder(
    tmp_path, monkeypatch, folder, marker
):
    import evals.selection.coverage as cli

    target = tmp_path / folder / "inner" / "out.json"
    target.parent.mkdir(parents=True)
    if marker:
        path = tmp_path / folder / marker
        path.parent.mkdir(exist_ok=True)
        path.touch()
    human = write(tmp_path, FIRST, SECOND, THIRD)
    args = command(tmp_path, human, target)
    monkeypatch.setattr(
        cli, "read_reference", lambda *args, **kwargs: pytest.fail("Unexpected access to H")
    )
    with pytest.raises(SystemExit):
        main(args)
    assert not target.exists()
