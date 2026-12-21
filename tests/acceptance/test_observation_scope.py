"""Measurements require verified owners, applicability evidence and candidate packets."""

import pytest

from evals.runners import acquire
from evals.runners.comparison import measure
from tests.acceptance import test_native_clauses as native

development = native.development


def _capture(name, development, tmp_path, monkeypatch, fault):
    folder, pins, refs = development
    native._inject(tmp_path, monkeypatch, fault)
    record = acquire.capture(folder, name, "function", limit=pins[name]["k"], audit=False)
    assert record["files"] == pins[name]["files"]
    return pins[name], record, refs[name]


@pytest.mark.parametrize("column", ["Fitted", "Signed by"])
def test_fitted_and_signature_references_must_come_from_the_policy_row(
    development, tmp_path, monkeypatch, column
):
    fault = """
from busconfig.domain import order_demands as demands
from dataclasses import replace
collect = demands._policy_claims
def mixed(order, registry, native, observations, canonical, functions, facts, claims):
    collect(order, registry, native, observations, canonical, functions, facts, claims)
    foreign = next(a.assertion_id for a in order.assertions
                   if a.property == COLUMN and a.assertion_id in claims["F-LAMP"][0].evidence)
    original = claims["F-TAG"][0]
    claims["F-TAG"][0] = replace(original, evidence=(*original.evidence, foreign))
demands._policy_claims = mixed
""".replace("COLUMN", repr(column))
    pins, record, ref = _capture("complete", development, tmp_path, monkeypatch, fault)
    assert record["observed"]["approval_eligible"]
    with pytest.raises(ValueError, match="fitment row"):
        measure(pins, record, "function", ref)


@pytest.mark.parametrize("name", ["complete", "E01"])
def test_wrong_instance_owner_cannot_agree_with_the_original_labels(
    development, tmp_path, monkeypatch, name
):
    fault = """
from busconfig.domain import order_linking
from dataclasses import replace
observe = order_linking._observations
def misplaced(*args):
    mapping = {frozenset({"Route tag"}): ("Call lamp", "F-LAMP", "MICA-LIGHT"),
               frozenset({"Call lamp"}): ("Route tag", "F-TAG", "MICA-TAG")}
    for row, disputed, invalid in observe(*args):
        if row.labels in mapping:
            label, owner, alias = mapping[row.labels]
            row = replace(row, labels=frozenset({label}), function_id=owner,
                          owner_claims=frozenset({owner}), alias_id=alias)
        elif row.function_id == "F-LEVEL" and SINGLE:
            row = replace(row, function_id="F-BEACON", owner_claims=frozenset({"F-BEACON"}))
        yield row, disputed, invalid
order_linking._observations = misplaced
""".replace("SINGLE", str(name == "E01"))
    pins, record, ref = _capture(name, development, tmp_path, monkeypatch, fault)
    order = record["source"]["order"]
    if name == "complete":
        assert record["observed"]["approval_eligible"]
        owners = {item["instance_id"]: item["function_id"] for item in order["instances"]}
        assert {
            a["value"]: owners[a["subject_id"]]
            for a in order["assertions"]
            if a["value"] in ("Route tag", "Call lamp")
        } == {"Route tag": "F-LAMP", "Call lamp": "F-TAG"}
    else:
        [item] = order["instances"]
        assert item["function_id"] == "F-BEACON"
    with pytest.raises(ValueError, match="Wrong native instance scope or owner"):
        measure(pins, record, "function", ref)


@pytest.mark.parametrize(
    "name,code", [("E01", "DEMAND_UNDETERMINED"), ("M37-r1", "MISSING_REQUIRED_SELECTION")]
)
@pytest.mark.parametrize("change", ["absent", "misdirected", "extra"])
def test_validation_requires_one_blocker_per_unsettled_function(
    development, tmp_path, monkeypatch, name, code, change
):
    fault = f"""
from busconfig.validation import order
add = order._Validation.add
def changed(self, code, target, refs, message):
    if code == {code!r} and target == "F-BEACON":
        if {change!r} == "absent":
            return
        if {change!r} == "extra":
            add(self, code, target, refs, message)
        refs = ("F-CALL",)
    return add(self, code, target, refs, message)
order._Validation.add = changed
"""
    pins, record, ref = _capture(name, development, tmp_path, monkeypatch, fault)
    refs = [
        i["evidence_ids"]
        for i in record["source"]["report"]["issues"]
        if i["code"] == code and i["resolution_target"] == "F-BEACON"
    ]
    assert len(refs) == {"absent": 0, "misdirected": 1, "extra": 2}[change]
    if refs:
        assert ["F-CALL"] in refs
    with pytest.raises(ValueError, match="applicability issues"):
        measure(pins, record, "function", ref)


def test_engineering_one_of_failure_is_not_a_workbook_equality_exclusion(
    development, tmp_path, monkeypatch
):
    fault = """
from busconfig.retrieval import candidates
from busconfig.domain.contracts import HardIncompatibility
original = candidates._hard_incompatibilities
def misplaced(context, config, definitions, native):
    if config.config_revision_id != "SEND.1":
        return original(context, config, definitions, native)
    fact = next(f for f in context.facts if f.property == "mode")
    attr = config.attributes["configuration/mode"]
    refs = set(fact.assertion_ids) | set(attr.evidence_ids)
    return (HardIncompatibility(target="mode", comparator=candidates.COMPARATOR,
            order_value=fact.value, candidate_value=attr.value, evidence_ids=tuple(sorted(refs))),)
candidates._hard_incompatibilities = misplaced
"""
    pins, record, ref = _capture("M42-r2", development, tmp_path, monkeypatch, fault)
    packet = record["source"]["preparation"]["packets"]["F-CALL"]
    assert [c["config_revision_id"] for c in packet["candidates"]["candidates"]] == ["STORE.1"]
    with pytest.raises(ValueError, match="exclusion"):
        measure(pins, record, "function", ref)


@pytest.mark.parametrize(
    "change",
    ["unsupported", "incomplete", "status", "drop_open", "extra_open", "remove", "retain_both"],
)
def test_candidate_partition_requires_every_comparison_once(change, sample_scope):
    from copy import deepcopy

    from evals.runners.records import key
    from tests.acceptance.test_observed_integrity import _refresh

    pins, original, ref = sample_scope
    record = deepcopy(original)
    packet = record["source"]["preparation"]["packets"]["F-LEVEL"]
    candidates = packet["candidates"]
    excluded = candidates["exclusions"][0]
    [proof] = excluded["comparisons"]
    if change == "unsupported":
        proof["comparator"] = "one-of-v1"
    elif change == "incomplete":
        assert len(proof["evidence_ids"]) == 2
        proof["evidence_ids"].pop()
    elif change == "status":
        candidates["outcome"] = "NO_MATCH_FOUND"
    elif change == "drop_open":
        candidates["open_comparisons"].pop()
    elif change == "extra_open":
        candidates["open_comparisons"].append(candidates["open_comparisons"][0])
    else:
        if change == "remove":
            candidates["exclusions"].pop(0)
        candidates["candidates"].append(excluded["candidate"])
        candidates["candidates"].sort(key=lambda c: c["config_revision_id"])
    candidates["material_hash"] = key({k: v for k, v in candidates.items() if k != "material_hash"})
    _refresh(record)
    with pytest.raises(ValueError):
        measure(pins, record, "function", ref)


@pytest.fixture(scope="module")
def sample_scope(development):
    folder, pins, refs = development
    pin = pins["E01"]
    original = acquire.capture(folder, "E01", "function", limit=pin["k"], audit=False)
    measure(pin, original, "function", refs["E01"])
    return pin, original, refs["E01"]


@pytest.mark.parametrize("phase", ["function", "audit", "attributes"])
def test_arm_checks_the_staged_dispatch_before_starting(development, monkeypatch, phase):
    from evals.runners import study

    folder, pins, _ = development
    original = acquire._stage

    def changed(root, *args):
        result = original(root, *args)
        with (root / "capture.py").open("a") as stream:
            stream.write("\n# unregistered build\n")
        return result

    def started(*args, **kwargs):
        pytest.fail("Executed a changed capture script")

    monkeypatch.setattr(acquire, "_stage", changed)
    monkeypatch.setattr(acquire.subprocess, "run", started)
    with pytest.raises(ValueError, match="script"):
        study._execute_arm(folder, pins["E01"], phase, {}, acquire.capture)
