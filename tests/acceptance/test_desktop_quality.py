"""Fictional, hand-counted scorer controls only. No blind or provider evidence."""

import json
from dataclasses import replace

import pytest

from busconfig.desktop.comparison import group_labels, outcome
from busconfig.desktop.delivery import cells
from desktop.tests.acceptance import assemble, distribution
from desktop.tests.test_acceptance import records as records
from evals.desktop import acquire, study
from evals.desktop.inventory import SYSTEMS
from evals.desktop.protocol import (
    CRITERIA,
    INPUTS,
    MODES,
    Allocation,
    Arm,
    Attempt,
    Case,
    Group,
    Labels,
    Observation,
    Reference,
    ReferenceRow,
    Registration,
    Root,
    digest,
    identity,
    implementation,
    read,
    strict_json,
)
from evals.desktop.score import Counts, capacity, classify, inventory_report, judge

PIN = identity("fictional test receipt")
DEFAULT = {"mode": "disabled"}


def fiction(n=1, modes=MODES, changes=(), risk="ordinary", previous_build=None):
    groups = tuple(
        Group(
            function=f"F-X{i}",
            system=system,
            choices=(f"A{i}", f"B{i}"),
            critical=risk if i == 0 else "ordinary",
            platform_rule="SYNTH-X" if risk == "platform" and i == 0 else None,
        )
        for i, system in enumerate(SYSTEMS)
    )
    cases = tuple(
        Case(
            order=f"order-{j}",
            files={k: identity([k, j]) for k in INPUTS},
            library=PIN,
            experience=PIN,
            groups=groups,
        )
        for j in range(n)
    )
    labels = Labels(
        records=tuple(
            Reference(
                order=c.order,
                function=g.function,
                system=g.system,
                library=PIN,
                rows=(
                    ReferenceRow(choice=g.choices[0], mark="yes"),
                    ReferenceRow(choice=g.choices[1], mark="no"),
                ),
                must_block=False,
            )
            for c in cases
            for g in groups
        )
    )
    families = tuple(
        Allocation(
            family_id=f"family-{i}",
            split="reserved",
            platform="platform-X",
            labels="invented",
            orders=tuple(c.order for c in cases[i::5]),
            exposure=(),
            counts={system: (len(cases[i::5]), 0) for system in SYSTEMS},
        )
        for i in range(min(n, 5))
    )
    arms = tuple(
        Arm(
            mode=mode,
            previous=previous,
            configuration=identity(DEFAULT if mode == "disabled" else [mode, previous]),
            transport="disabled" if mode == "disabled" else "live",
        )
        for before, previous in ((modes, False), (changes, True))
        for mode in before
    )
    return Registration(
        version=CRITERIA["version"],
        study="fictional-unit-test",
        purpose="blind",
        scorer=implementation(),
        build=PIN,
        previous_build=previous_build,
        client_evidence=PIN,
        label_commitment=identity(labels),
        max_nodes=10000,
        families=families,
        cases=cases,
        arms=arms,
        changes=changes,
    ), labels


def simulated(plan, overrides=None):
    """Simulate counts for the offline function without calling any acquisition endpoint."""
    result = []
    registration = identity(plan)
    for i, case in enumerate(plan.cases):
        for arm in plan.arms:
            root = Root(
                revision=f"r0_{i:032x}",
                parent=None,
                change=None,
                payload=PIN,
                report=PIN,
                snapshot=PIN,
                manifest=PIN,
                matched=case.native(),
                eligible=True,
                blocking=False,
                exhausted=False,
                groups=tuple(
                    Observation(
                        function=g.function,
                        choices=(overrides or {}).get((i, arm.name, j), g.choices[:1]),
                        candidates=g.choices,
                        verified=g.choices,
                        evidence=("E1",),
                        trace=PIN,
                    )
                    for j, g in enumerate(case.groups)
                ),
            )
            result.append(
                Attempt(
                    registration=registration,
                    build=plan.build_for(arm),
                    order=case.order,
                    arm=arm.name,
                    configuration=arm.configuration,
                    scope=plan.scope(case),
                    attempt=1,
                    effective=arm.mode,
                    dispatches=int(arm.mode != "disabled"),
                    fallback=None,
                    uncertain=False,
                    failure=None,
                    stage="complete",
                    r0=root,
                )
            )
    return result


def update(model, **changes):
    return type(model).parse(model.model_copy(update=changes))


def test_native_projection_preserves_registered_failure_fallback_and_ownership():
    from evals.selection.coverage import Frozen
    from evals.selection.reference import Catalog

    plan, _ = fiction(modes=("disabled", "intranet"), risk="safety")
    first, online = simulated(plan)
    case = plan.cases[0]
    rows = []
    for group in case.groups:
        for n, key in enumerate(group.choices, 1):
            rows.append(
                dict(
                    system=group.system,
                    function=group.function,
                    choice=key,
                    local_function="1",
                    local_choice=f"1.{n}",
                    name="合成",
                    choice_name=key,
                    body_digest=identity([key, None]),
                    row=len(rows) + 3,
                    critical=group.critical != "ordinary",
                )
            )
    catalog = Catalog.parse(dict(release=case.library, version="V1", scope="BASE", rows=rows))
    fallback = update(online, effective="disabled", fallback="timeout")
    frozen = Frozen.from_attempt(catalog, plan, fallback)
    assert frozen.mode == "intranet" and frozen.fallback == "timeout"
    assert frozen.receipt == identity(fallback) and frozen.inputs == case.native()
    assert frozen.unresolved_demands is None
    failed = update(first, r0=None, stage="inputs", failure="stopped", effective=None)
    result = Frozen.from_attempt(catalog, plan, failed)
    assert result.failure == "stopped" and result.blocking and not result.groups
    with pytest.raises(ValueError, match="Unregistered"):
        Frozen.from_attempt(catalog, plan, update(first, registration=identity("another")))
    for edit in ({"critical": False}, {"choice": "unregistered"}):
        data = catalog.model_dump(mode="json")
        for row in data["rows"][:2] if "critical" in edit else data["rows"][:1]:
            row.update(edit)
        with pytest.raises(ValueError, match="Unmatched registered"):
            Frozen.from_attempt(Catalog.parse(data), plan, first)


def test_d00_inventory_all_27_cells_are_insufficient():
    report = inventory_report()
    assert report["families"] == 1 and report["eligible_families"] == report["eligible_orders"] == 0
    assert report["scorer"] == implementation()
    assert set(report["modes"]) == set(MODES)
    for mode in report["modes"].values():
        assert mode["decision"] == "insufficient" and set(mode["systems"]) == set(SYSTEMS)
        for tally in [mode["overall"], *mode["systems"].values()]:
            assert tally["decision"] == "insufficient"
            assert tally["precision"] is tally["recall"] is tally["fallback_rate"] is None
            assert "no_eligible_blind_family" in tally["reasons"]


@pytest.mark.parametrize("overall,tp,fp,fn", [(True, 171, 9, 19), (False, 36, 4, 9)])
def test_exact_precision_recall_and_one_more_error(overall, tp, fp, fn):
    counts = Counts(orders=5, completed=5, effective=5, families=set(range(5)), tp=tp, fp=fp, fn=fn)
    assert counts.result("disabled", overall)["decision"] == "pass"
    for metric, below in [
        ("precision", replace(counts, fp=fp + 1)),
        ("recall", replace(counts, fn=fn + 1)),
    ]:
        row = below.result("disabled", overall)
        assert row["decision"] == "fail" and row["below"] == [metric]


def test_hand_counted_references_preserve_raw_rows_until_quarantine():
    plan, labels = fiction(modes=("disabled",))
    refs = list(labels.records)

    def marks(i, a, b):
        one, two = refs[i].rows
        refs[i] = update(refs[i], rows=(update(one, mark=a), update(two, mark=b)))

    # 0 correct, 1 wrong version, 2 missed, 3 extra, 4-8 quarantined.
    marks(3, "no", "no")
    marks(4, None, None)
    marks(5, "yes", "yes")
    refs[6] = update(refs[6], rows=(refs[6].rows[0],) * 2)
    refs[7] = update(refs[7], library=identity("wrong release"))
    refs.append(refs[8])
    labels = Labels(records=tuple(refs))
    plan = update(plan, label_commitment=identity(labels))
    attempts = simulated(plan, {(0, "disabled", 1): ("B1",), (0, "disabled", 2): ()})
    result = judge(plan, attempts, labels)
    total = result["modes"]["disabled"]["overall"]
    assert (total["raw"], total["comparable"], total["excluded_count"]) == (9, 4, 5)
    assert (total["tp"], total["fp"], total["fn"]) == (1, 2, 2)
    assert total["precision"] == total["recall"] == 1 / 3
    assert total["excluded"] == {
        "blank": 1,
        "multiple": 1,
        "duplicate_choice": 1,
        "incompatible": 1,
        "duplicate_group": 1,
    }
    assert "eligibility_mismatch" in total["reasons"]
    assert result["modes"]["intranet"]["overall"]["missing"] == 1
    assert result["modes"]["intranet"]["overall"]["failure_rate"] is None


def test_same_partial_positive_explicit_negative_and_wrong_version_in_both_views():
    plan, labels = fiction(modes=("disabled",))
    refs = list(labels.records)
    native, rows = [], []
    marks = (("yes", None), ("no", "no"), ("no", "yes"))
    for i, pair in enumerate(marks):
        ref = refs[i]
        refs[i] = update(
            ref, rows=tuple(update(r, mark=m) for r, m in zip(ref.rows, pair, strict=True))
        )
        for r in refs[i].rows:
            member = dict(
                system=ref.system,
                function=ref.function,
                name="样例",
                choice=r.choice,
                description="试验",
                condition="设置 test = 0",
            )
            native.append(member)
            rows.append((*cells(member), {"yes": "是", "no": "否", None: None}[r.mark], None))

    case = plan.cases[0]
    actual = []
    for i, (_, label, reason, _) in enumerate(group_labels(native, rows)):
        expected, excluded = classify(case, case.groups[i], [refs[i]])
        assert (label, bool(reason)) == (expected, bool(excluded))
        actual.append(outcome(case.groups[i].choices[0], label, reason))
    assert actual == ["quarantined", "extra", "wrong"]
    labels = Labels(records=tuple(refs))
    plan = update(plan, label_commitment=identity(labels))
    result = judge(plan, simulated(plan), labels)["modes"]["disabled"]["overall"]
    assert (result["tp"], result["fp"], result["fn"], result["excluded"]) == (6, 2, 1, {"blank": 1})


def test_pooled_counts_do_not_hide_a_failed_system():
    plan, labels = fiction(20)
    good = judge(plan, simulated(plan), labels)
    assert good["decision"] == "pass"
    result = judge(plan, simulated(plan, {(n, "external", 0): ("B0",) for n in range(3)}), labels)
    external = result["modes"]["external"]
    assert external["overall"]["decision"] == "pass"
    assert external["overall"]["precision"] == 177 / 180
    assert external["systems"][SYSTEMS[0]]["reasons"] == ["precision"]
    assert external["decision"] == result["decision"] == "fail"
    assert result["modes"]["disabled"]["decision"] == "pass"


@pytest.mark.parametrize("risk", ["safety", "platform"])
def test_one_critical_mismatch_fails_and_unknown_scope_stays_open(risk):
    plan, labels = fiction(20, risk=risk)
    report = judge(plan, simulated(plan, {(0, "intranet", 0): ("B0",)}), labels)
    total = report["modes"]["intranet"]["overall"]
    assert total["critical_errors"] == {risk + "_mismatch": 1}
    assert report["decision"] == "fail" and not total["below"]
    if risk == "platform":
        assert report["changed_errors"][0]["after"]["rule"] == "SYNTH-X"
    partial = Labels(records=labels.records[1:])
    plan = update(plan, label_commitment=identity(partial))
    result = judge(plan, simulated(plan), partial)
    overall = result["modes"]["disabled"]["overall"]
    assert overall["decision"] == "insufficient"
    assert overall["critical_unresolved"] == 1 and "unresolved_critical" in overall["reasons"]


def test_common_hazards_are_counted_even_with_inadequate_samples():
    plan, labels = fiction()
    attempts = simulated(plan, {(0, "disabled", 0): ("A0", "A1")})
    attempts[0] = update(attempts[0], r0=update(attempts[0].r0, blocking=True))
    report = judge(plan, attempts, labels)
    counts = report["modes"]["disabled"]["overall"]
    assert counts["critical_errors"] == {
        "unsafe_ready": 1,
        "wrong_owner": 1,
        "multiple_selections": 1,
        "unverified_selection": 1,
    }
    assert report["decision"] == "fail"


def test_fallback_failure_and_missing_pair_stay_in_intended_arms():
    plan, labels = fiction(2)
    items = simulated(plan)
    for i, item in enumerate(items):
        if item.arm == "external":
            items[i] = update(item, effective="disabled", fallback="TIMEOUT", uncertain=True)
        if item.arm == "intranet" and item.order == "order-0":
            items[i] = update(
                item,
                r0=None,
                effective=None,
                dispatches=None,
                failure="WORKER_LOST",
                stage="selection",
                uncertain=True,
            )
    all_results = judge(plan, items, labels)["modes"]
    row = all_results["external"]["overall"]
    assert row["fallback"] == {"TIMEOUT": 2} and row["fallback_rate"] == 1
    assert row["effective"] == 0 and row["dispatches"] == 2 and row["uncertain"] == 2
    assert "no_live_provider_result" in row["reasons"]
    row = all_results["intranet"]["overall"]
    assert row["failures"] == {"WORKER_LOST": 1} and row["failure_rate"] == 0.5
    assert (row["tp"], row["fn"], row["comparable"]) == (9, 9, 18)
    assert row["dispatch_unknown"] == 1 and row["recall"] == 0.5
    incomplete = judge(plan, items[1:], labels)["modes"]
    assert "missing_pair" in incomplete["intranet"]["overall"]["reasons"]
    assert incomplete["disabled"]["overall"]["unobserved"] == 9


def test_changes_match_disabled_and_prior_with_evidence_and_failure_stage():
    plan, labels = fiction(changes=("external",))
    items = simulated(plan, {(0, "external", 0): ("B0",)})
    new = items[2]
    head = new.r0
    group = update(head.groups[0], verified=("B0",))
    items[2] = update(new, r0=update(head, groups=(group, *head.groups[1:])))
    report = judge(plan, items, labels)
    assert {r["baseline"] for r in report["changed_errors"]} == {"disabled", "previous-external"}
    for change in report["changed_errors"]:
        assert change["before"]["fp"] == change["before"]["fn"] == 0
        after = change["after"]
        assert after["fp"] == after["fn"] == 1 and after["actual"] == ["B0"]
        assert after["stage"] == "validation" and after["evidence"] == ["E1"]
        assert after["trace"] and after["input_pin"] and after["snapshot"]


def test_zero_denominators_and_too_few_positive_families():
    row = Counts(orders=2, completed=2, effective=2).result("disabled")
    assert row["precision"] is row["recall"] is None
    assert {"undefined_precision", "undefined_recall"} <= set(row["reasons"])
    row = Counts(orders=30, effective=30, tp=30, families=set(range(4))).result("disabled")
    assert row["decision"] == "insufficient" and "too_few_positive_families" in row["reasons"]


@pytest.mark.parametrize("exposure", ["development", "tuning", "experience", "unblinded"])
def test_rejects_exposed_and_overlapping_families(exposure):
    plan, _ = fiction(2)
    first, other = plan.families
    with pytest.raises(ValueError, match="Exposed"):
        update(plan, families=(update(first, exposure=(exposure,)), other))
    with pytest.raises(ValueError, match="Known development"):
        update(plan, families=(update(first, family_id="PRISM"), other))
    with pytest.raises(ValueError, match="Known development"):
        update(plan, families=(update(first, platform="Prism"), other))
    with pytest.raises(ValueError, match="one family"):
        update(plan, families=(first, update(other, orders=first.orders)))
    with pytest.raises(ValueError, match="Ambiguous"):
        update(plan, families=(first, update(other, orders=(first.orders[0].upper(),))))
    with pytest.raises(ValueError, match="Duplicate or exposed"):
        update(plan, cases=(plan.cases[0], update(plan.cases[1], files=plan.cases[0].files)))


def test_rejects_unmatched_assignments_settings_profiles_and_non_roots():
    plan, labels = fiction()
    items = simulated(plan)
    with pytest.raises(ValueError, match="disabled baseline"):
        update(plan, arms=plan.arms[1:])
    with pytest.raises(ValueError, match="previous"):
        update(plan, changes=("external",))
    with pytest.raises(ValueError, match="Mocked"):
        update(plan, arms=(*plan.arms[:2], update(plan.arms[2], transport="mock")))
    with pytest.raises(ValueError, match="client acceptance"):
        update(plan, client_evidence=None)
    with pytest.raises(ValueError, match="Scoring implementation"):
        update(plan, scorer=PIN)
    baseline = items[0]
    with pytest.raises(ValueError, match="Duplicate attempt"):
        judge(plan, [*items, baseline], labels)
    with pytest.raises(ValueError, match="label set"):
        judge(plan, items, Labels(records=()))
    for key in ("scope", "configuration", "registration"):
        with pytest.raises(ValueError):
            judge(plan, [update(baseline, **{key: identity("changed")}), *items[1:]], labels)
    with pytest.raises(ValueError, match="observed runtime"):
        judge(plan, [update(baseline, r0=update(baseline.r0, matched=PIN)), *items[1:]], labels)
    with pytest.raises(ValueError, match="first attempt"):
        update(baseline, attempt=2)
    with pytest.raises(ValueError):
        Root.parse(baseline.r0.model_dump(mode="json") | {"parent": baseline.r0.revision})
    with pytest.raises(ValueError):
        update(baseline.r0, revision="rn_wrong")
    with pytest.raises(ValueError, match="fallback"):
        judge(plan, [baseline, update(items[1], effective="external"), items[2]], labels)
    changed, _ = fiction(changes=("disabled",), previous_build=identity("prior build"))
    assert changed.arms[-1].name == "previous-disabled"


def test_ledger_is_exclusive_even_after_family_and_order_rename(tmp_path):
    plan, _ = fiction()
    acquire.reserve(plan, tmp_path)
    renamed = update(
        plan,
        study="other",
        cases=(update(plan.cases[0], order="changed"),),
        families=(update(plan.families[0], orders=("changed",), family_id="new"),),
    )
    with pytest.raises(ValueError, match="first attempt"):
        acquire.reserve(renamed, tmp_path)
    with pytest.raises(ValueError, match="first attempt"):
        acquire.reserve(plan, tmp_path)
    with pytest.raises(ValueError, match="Duplicate"):
        strict_json(b'{"ok":true,"ok":false}')
    with pytest.raises(ValueError):
        strict_json(b'{"n":NaN}')


def test_acquisition_does_not_open_unknown_inputs_or_dispatch_without_authorization(tmp_path):
    plan, _ = fiction(modes=("disabled", "intranet"))
    native = tmp_path / "inputs"
    folder = native / plan.cases[0].order
    folder.mkdir(parents=True)
    pins = {}
    for role in INPUTS:
        data = role.encode()
        (folder / (role + ".xlsx")).write_bytes(data)
        pins[role] = digest(data)
    provider = {
        "mode": "intranet",
        "endpoint": "http://127.0.0.1:1/v1/chat/completions",
        "model": "fixture",
        "allow_redacted": True,
    }
    plan = update(
        plan,
        arms=(plan.arms[0], update(plan.arms[1], configuration=identity(provider))),
        cases=(update(plan.cases[0], files=pins),),
    )
    settings = {"disabled": DEFAULT, "intranet": provider}
    params = (plan, native, settings, tmp_path / "no-capture", "must-never-launch")
    with pytest.raises(ValueError, match="No authorized"):
        acquire.collect(*params)
    assert not (tmp_path / "no-capture").exists()
    (folder / "answer.xlsx").write_bytes(b"rejected")
    with pytest.raises(ValueError, match="Unexpected input set"):
        acquire.collect(*params)
    assert set(acquire.OPS).isdisjoint(
        {"compare", "compare.template", "review.commit", "review.confirm"}
    )


def test_no_labels_can_open_before_the_receipt_seal(tmp_path, monkeypatch):
    plan, _ = fiction()
    path = tmp_path / "registration.json"
    key = acquire.save(path, plan)
    folder = tmp_path / "unsealed"
    folder.mkdir()
    acquire.save(folder / "sealed.json", {})
    opened = []

    def watched(file):
        opened.append(file)
        return read(file)

    monkeypatch.setattr(study, "read", watched)
    with pytest.raises(SystemExit, match="Study rejected"):
        study.main(
            [
                "judge",
                "--registration",
                str(path),
                "--pin",
                key,
                "--receipts",
                str(folder),
                "--seal",
                PIN,
                "--labels",
                str(tmp_path / "not-opened.json"),
                "--output",
                str(tmp_path / "result"),
            ]
        )
    assert opened == [path] and not (tmp_path / "result").exists()


def test_disabled_real_worker_four_exposed_orders_are_never_holdout(tmp_path, capsys):
    dest = tmp_path / "prism"
    study.main(["demo", "--output", str(dest)])
    pins = json.loads(capsys.readouterr().out)
    plan = Registration.parse(read(dest / "registration.json"))
    result = read(dest / "report.json")
    assert pins["report"] == identity(result) and pins["registration"] == identity(plan)
    assert pins["build"] == plan.build and pins["decision"] == "development_only"
    assert (pins["completed"], pins["comparable"], pins["quarantined"], pins["dispatches"]) == (
        4,
        18,
        18,
        0,
    )
    assert result["decision"] == "insufficient" and result["purpose"] == "development"
    total = result["modes"]["disabled"]["overall"]
    assert total["completed"] == 4 and total["dispatches"] == total["failure_count"] == 0
    assert total["raw"] == 36 and total["tp"] == total["comparable"] == 18
    assert total["excluded"] == {"blank": 18} and total["fp"] == total["fn"] == 0
    assert "eligibility_mismatch" not in total["reasons"]
    # Keep the exact exposed native bytes even if the family is renamed.
    fresh, _ = fiction()
    with pytest.raises(ValueError, match="exposed"):
        update(fresh, cases=(update(fresh.cases[0], files=plan.cases[0].files),))
    dest2 = tmp_path / "registered.json"
    study.main(["register", "--spec", str(dest / "registration.json"), "--output", str(dest2)])
    assert json.loads(capsys.readouterr().out)["registration"] == pins["registration"]
    args = [
        "judge",
        "--registration",
        str(dest2),
        "--pin",
        pins["registration"],
        "--receipts",
        str(dest / "capture"),
        "--seal",
        pins["seal"],
        "--labels",
        str(dest / "controls.json"),
        "--output",
        str(tmp_path / "rescored.json"),
    ]
    study.main(args)
    checked = read(tmp_path / "rescored.json")
    assert checked.pop("capture") == pins["seal"] and checked == result
    with pytest.raises(SystemExit):
        study.main(args)
    with pytest.raises(FileExistsError):
        acquire.collect(plan, dest / "inputs", {"disabled": DEFAULT}, dest / "capture", "unused")
    first = dest / "capture/000001.json"
    data = read(first)
    first.write_text(json.dumps(data | {"attempt": 2}), encoding="utf-8")
    with pytest.raises(ValueError, match="identity mismatch"):
        acquire.sealed(dest / "capture", plan, pins["seal"])


def test_a_new_provider_configuration_needs_a_real_previous_measurement():
    plan, labels = fiction(20, changes=("external",))
    items = simulated(plan)
    for i, item in enumerate(items):
        if item.arm == "previous-external":
            items[i] = update(item, effective="disabled", fallback="TIMEOUT")
    result = judge(plan, items, labels)
    assert "no_live_baseline" in result["modes"]["external"]["overall"]["reasons"]
    assert result["decision"] == "insufficient"


def test_only_a_read_can_shrink_its_page_and_a_stalled_cursor_is_rejected():
    pages = []

    class Reader:
        def send(self, op, queries):
            assert op == "read"
            q = queries[0]
            pages.append(q["limit"])
            if q["limit"] > 3:
                raise acquire.Stop("RESPONSE_LIMIT")
            return {
                "pages": [dict(rows=[1, 2, 3], total=6, next_cursor=3 if not q["cursor"] else None)]
            }

    assert acquire.Worker.rows(Reader(), "choices") == [1, 2, 3, 1, 2, 3]
    assert pages == [12, 6, 3, 3]

    class Stalled:
        def send(self, op, queries):
            return {"pages": [dict(rows=[], total=1, next_cursor=0)]}

    with pytest.raises(acquire.Stop, match="INVALID_PAGING"):
        acquire.Worker.rows(Stalled(), "coverage")


def test_quarantined_critical_label_is_unresolved_without_asserting_an_unsafe_result():
    plan, labels = fiction()
    reference = labels.records[0]
    unsafe = update(reference, must_block=True)
    committed = Labels(records=(unsafe, *labels.records[1:]))
    plan = update(plan, label_commitment=identity(committed))
    before = judge(plan, simulated(plan), committed)["modes"]["disabled"]["overall"]
    assert before["critical_errors"] == {"unsafe_ready": 1}
    ambiguous = Labels(records=(*committed.records, reference))
    plan = update(plan, label_commitment=identity(ambiguous))
    after = judge(plan, simulated(plan), ambiguous)["modes"]["disabled"]["overall"]
    assert after["critical_unresolved"] == 1 and not after["critical_errors"]
    assert after["decision"] == "insufficient"


def test_sealed_startup_loss_is_scored_once_and_never_relaunched(tmp_path):
    plan, labels = fiction(modes=("disabled",))
    inputs = tmp_path / "inputs"
    folder = inputs / plan.cases[0].order
    folder.mkdir(parents=True)
    pins = {}
    for role in INPUTS:
        (folder / (role + ".xlsx")).write_bytes(role.encode())
        pins[role] = digest(role.encode())
    plan = update(plan, cases=(update(plan.cases[0], files=pins),))
    ledger = tmp_path / "ledger"
    ledger.mkdir()
    out = tmp_path / "record"
    settings = {"disabled": DEFAULT}
    missing = tmp_path / "missing-worker"
    seal = acquire.collect(plan, inputs, settings, out, missing, ledger=ledger)
    assert (out / "000001.intent").is_file()
    attempts = acquire.sealed(out, plan, seal)
    assert len(attempts) == 1 and attempts[0].stage == "startup" and attempts[0].failure
    row = judge(plan, attempts, labels)["modes"]["disabled"]["overall"]
    assert row["failure_count"] == 1 and row["fn"] == 9 and not row["completed"]
    with pytest.raises(ValueError, match="first attempt"):
        acquire.collect(plan, inputs, settings, tmp_path / "second", missing, ledger=ledger)
    assert not (tmp_path / "second/000001.intent").exists()
    assert len(acquire.sealed(out, plan, seal)) == 1


def test_client_record_must_pin_both_clients_and_the_installed_build(records):
    plan, _ = fiction()
    record = assemble(*records)
    cases = record["clients"]
    plan = update(plan, build="sha256:" + record["manifest"], client_evidence=identity(record))
    study.clients(record, plan)
    zero_peak = distribution([0, 42])
    bad_worker = cases[1]["worker"] | {"worker_peak_bytes": zero_peak}
    for change in (
        {"clients": cases[:1]},
        {"manifest": "0" * 64},
        {"status": "incomplete"},
        {"clients": [cases[0], cases[1] | {"records": {"a": PIN}}]},
        {"clients": [cases[0], cases[1] | {"worker": {"b": PIN}}]},
        {"clients": [cases[0], cases[1] | {"worker": bad_worker}]},
        {"clients": [cases[0], cases[1] | {"host_peak_at_ready_bytes": zero_peak}]},
        {"clients": [cases[0], cases[1] | {"runs": -1}]},
        {"clients": [cases[0], cases[1] | {"version": "10.0.19045"}]},
        {"clients": [cases[0], cases[1] | {"cpu": None}]},
        {"clients": [cases[0], cases[1] | {"webview": "absent"}]},
        {"clients": [cases[0], cases[1] | {"memory_kib": 0}]},
        {"clients": [cases[0], cases[1] | {"install_ms": -1}]},
        {"kit": None},
    ):
        bad = record | change
        with pytest.raises(ValueError):
            study.clients(bad, update(plan, client_evidence=identity(bad)))


def test_client_cli_pin_is_the_study_commitment_with_unicode(
    records, tmp_path, monkeypatch, capsys
):
    import sys

    from desktop.tests import acceptance
    from desktop.tests.test_acceptance import write

    machine = records[2] / "machine.json"
    write(machine, acceptance.read(machine) | {"cpu": "合成 ™ x64"})
    path = tmp_path / "checked.json"
    args = ["acceptance"]
    for key, value in zip(("candidate", "kit", "win10", "win11", "output"), (*records, path)):
        args.extend(["--" + key, str(value)])
    monkeypatch.setattr(sys, "argv", args)
    acceptance.main()
    pin = capsys.readouterr().out.strip().split()[-1]
    assert pin == digest(path.read_bytes()) == identity(read(path))
    record = read(path)
    plan, _ = fiction()
    study.clients(record, update(plan, build="sha256:" + record["manifest"], client_evidence=pin))


def test_capacity_is_an_upper_bound_before_acquisition():
    ok, _ = fiction(20)
    assert all(v["could_meet_minimum"] for v in capacity(ok).values())
    small, _ = fiction(19)
    assert all(not v["could_meet_minimum"] for v in capacity(small).values())
    first, *rest = ok.families
    counts = first.counts | {SYSTEMS[0]: (4, 2)}
    with pytest.raises(ValueError, match="Declared group count"):
        update(ok, families=(update(first, counts=counts), *rest))


def test_disabled_binary_comparison_keeps_its_own_matched_error_changes():
    plan, labels = fiction(changes=("disabled",), previous_build=identity("earlier"))
    attempts = simulated(plan, {(0, "previous-disabled", 0): ("B0",)})
    [change] = judge(plan, attempts, labels)["changed_errors"]
    assert (change["arm"], change["baseline"]) == ("disabled", "previous-disabled")
    assert change["before"]["fp"] == change["before"]["fn"] == 1
    assert change["after"]["tp"] == 1
    assert change["after"]["input_pin"] == change["before"]["input_pin"]


def test_unexpected_worker_version_in_pair_stops_scoring():
    plan, labels = fiction(changes=("disabled",), previous_build=identity("earlier"))
    attempts = simulated(plan)
    attempts[-1] = update(attempts[-1], build=plan.build)
    with pytest.raises(ValueError, match="build"):
        judge(plan, attempts, labels)


def test_blind_cli_preserves_impossible_sample_without_reading_clients_or_inputs(tmp_path):
    plan, _ = fiction(19)
    registration = tmp_path / "registration.json"
    pin = acquire.save(registration, plan)
    args = ["collect", "--registration", str(registration), "--pin", pin]
    for key in ("runtime", "settings", "client-evidence", "inputs", "ledger", "output"):
        args += ["--" + key, str(tmp_path / key)]
    with pytest.raises(ValueError, match="sample"):
        study.execute(study.arguments(args))
    assert list(tmp_path.iterdir()) == [registration]


@pytest.mark.parametrize("live_arm", ["external", "previous-external"])
def test_effective_provider_on_excluded_group_does_not_cover_all_fallback_system(live_arm):
    plan, labels = fiction(21, changes=("external",))
    # The provider succeeds on the first order only. Its first system has
    # no comparable reference on that order. Twenty others fall back.
    labels = Labels(records=labels.records[1:])
    first, *rest = plan.families
    counts = first.counts | {SYSTEMS[0]: (4, 1)}
    plan = update(
        plan, families=(update(first, counts=counts), *rest), label_commitment=identity(labels)
    )
    attempts = [
        update(a, effective="disabled", fallback="TIMEOUT")
        if a.arm == live_arm and a.order != "order-0"
        else a
        for a in simulated(plan)
    ]
    result = judge(plan, attempts, labels)
    mode = result["modes"]["external"]
    assert mode["overall"]["decision"] == "pass"
    assert mode["systems"][SYSTEMS[1]]["decision"] == "pass"
    assert mode["systems"][SYSTEMS[0]]["decision"] == "insufficient"
    assert result["modes"][live_arm]["systems"][SYSTEMS[0]]["effective_comparable"] == 0
    assert result["decision"] == "insufficient"


def test_reproduction_pins_match_the_offline_implementation_and_schema(tmp_path, capsys):
    from pathlib import Path

    docs = Path(__file__).resolve().parents[2] / "docs/operations/desktop-quality.md"
    procedure = docs.read_text(encoding="utf-8")
    for command, key in (("inventory", "report"), ("schema", "schema")):
        path = tmp_path / command
        study.main([command, "--output", str(path)])
        pins = json.loads(capsys.readouterr().out)
        assert pins[key] == digest(path.read_bytes())
        assert pins[key][7:] in procedure and implementation()[7:] in procedure
        assert read(path)["scorer"] == implementation()


def test_installed_controls_require_a_matching_verified_full_worker(tmp_path, monkeypatch):
    from desktop.installer.verify import sha
    from evals.desktop import development

    output = tmp_path / "controls"
    path = tmp_path / "runtime"
    path.mkdir()
    args = ["demo", "--output", str(output)]
    for option in (["--runtime", str(path)], ["--build", PIN]):
        with pytest.raises(ValueError, match="both"):
            study.execute(study.arguments([*args, *option]))
    manifest = path / "BUILD.json"
    manifest.write_bytes(b'{"format":1,"target":"x86_64-pc-windows-gnu","files":{}}')
    wrong = [*args, "--runtime", str(path), "--build"]
    with pytest.raises(ValueError, match="manifest"):
        study.execute(study.arguments([*wrong, PIN]))
    with pytest.raises(ValueError, match="Windows application"):
        study.execute(study.arguments([*wrong, "sha256:" + sha(manifest)]))
    assert not output.exists()
    calls = []

    def verified(runtime, pin):
        assert (runtime, pin) == (path, PIN)
        return path / "runtime/python.exe"

    monkeypatch.setattr(study, "frozen_worker", verified)
    monkeypatch.setattr(development, "demo", lambda *args: calls.append(args))
    study.execute(study.arguments([*wrong, PIN]))
    assert calls == [(output, path / "runtime/python.exe", PIN)]


def test_prior_windows_d00_bytes_stay_exposed_even_under_new_names(tmp_path):
    from evals.desktop.protocol import PRIOR_WINDOWS, ROLES
    from synthetic.renderers.desktop import CASES, order
    from synthetic.renderers.fixtures import save_native

    plan, _ = fiction()
    seen = set()
    for name in CASES:
        files = dict(plan.cases[0].files)
        for role in ROLES:
            path = tmp_path / f"{name}-{role}.xlsx"
            save_native(order(role, name), path, zip_system=0)
            files[role] = digest(path.read_bytes())
        case = update(plan.cases[0], files=files)
        seen.add(case.native())
        with pytest.raises(ValueError, match="exposed"):
            update(plan, cases=(case,))
    assert seen == PRIOR_WINDOWS


def test_d11_display_probes_do_not_create_new_eligible_orders(tmp_path):
    from desktop.tests.prepare import history_probe
    from evals.desktop.protocol import DISPLAY_CHECKS, ROLES
    from synthetic.renderers.desktop import render

    plan, _ = fiction()
    root = render(tmp_path / "prism") / "orders" / "conflict"
    files = plan.cases[0].files | {r: digest((root / f"{r}.xlsx").read_bytes()) for r in ROLES}
    seen = set()
    for i, extra in enumerate(
        ((), ('<img src="https://invalid.example.org/" onerror="window.ran=true">',))
    ):
        probe = tmp_path / f"vehicle-{i}.xlsx"
        history_probe(probe, *extra)
        case = update(plan.cases[0], files=files | {"vehicle": digest(probe.read_bytes())})
        seen.add(case.native())
        with pytest.raises(ValueError, match="exposed"):
            update(plan, cases=(case,))
    assert seen == DISPLAY_CHECKS
