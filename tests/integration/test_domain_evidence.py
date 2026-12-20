"""A native input restriction must belong to the device whose behavior is checked."""

from pathlib import Path

import pytest

from busconfig.domain.contracts import InputDomain, Predicate
from busconfig.pipeline import run_pipeline
from busconfig.validation import order as validator
from busconfig.validation.candidate import may_verify
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import LOGIC, read, workbook
from tests.integration.test_native_profiles_http import scoped_trial
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import lamp_release
from tests.review_cases import start_order


@pytest.fixture(scope="module")
def lamps(tmp_path_factory):
    return lamp_release(tmp_path_factory.mktemp("lamp-library"))


def _trial(
    tmp_path, lamps, *, rear=False, latching=False, basis="assertion", two=True, correction=None
):
    description = BASE
    other = "WHEN B = TRUE THEN SET L = TRUE"
    if correction:
        other = "WHEN B = FALSE THEN SET L = FALSE"
        description = BASE.replace("DIAL-A", "DIAL-B")
        if correction != "combined":
            description = (
                "Tide step. While the gallery is awake advance through 0/2/5/0, "
                "once per actuation.\nWhile asleep ignore it.\nSET mechanism = momentary"
            )
            if correction == "separate":
                description += "\nSET binding = DIAL-B"
    text = description + "\nWHEN A = TRUE THEN SET L = TRUE"
    if two:
        text += "\n" + other
    if latching:
        text = text.replace("momentary", "latching")
    rows = [LOGIC | {"Control description": text}]
    if correction == "another":
        rows.append(LOGIC | {"Control description": "SET binding = DIAL-B"})
    if rear:
        rows.append(rows[0] | {"Location": "rear", "Component ID": "REAR"})
    docs = [scoped_trial(tmp_path)[0], workbook(tmp_path, "logic", *rows)]
    raw = read(lamps, *docs, signal_ids=("A", "B", "L"))
    [block] = [
        b for b in raw.source_blocks if b.locator.sheet == "logic" and b.locator.cells == ("E4",)
    ]
    [claim] = [
        a
        for a in raw.assertions
        if a.property == "mechanism" and block.block_id in a.source_block_ids
    ]
    # The candidate only responds to B. It satisfies A -> L exactly when A implies B.
    restriction = Predicate(
        operator="ANY",
        operands=(
            Predicate(operator="EQ", signal="A", value=False),
            Predicate(operator="EQ", signal="B", value=True),
        ),
    )
    refs = {
        "assertion": (claim.assertion_id,),
        "block": (block.block_id,),
        "none": (),
        "over": (claim.assertion_id,) * 129,
    }
    if correction:
        [binding] = [a for a in raw.assertions if a.property == "binding"]
        [native] = [
            a
            for a in raw.assertions
            if a.property == "Control description" and block.block_id in a.source_block_ids
        ]
        refs.update(
            binding=(binding.assertion_id,),
            native=(native.assertion_id,),
            both=(claim.assertion_id, block.block_id),
        )
    domain = InputDomain(
        values={"A": (False, True), "B": (False, True)},
        valid_when=restriction if basis != "none" else None,
        evidence_ids=refs[basis],
    )
    order = read(
        lamps, *docs, prior_context=raw.context.model_copy(update={"behavior_domain": domain})
    )
    return docs, order


def _candidate(draft):
    return next(
        c
        for family in draft.preparation.assessments.values()
        for c in family
        if c.config_revision_id == "LEVEL-A.1"
    )


@pytest.mark.parametrize("basis", ["assertion", "block"])
@pytest.mark.parametrize("two", [False, True])
def test_citation_on_one_instance_cannot_restrict_the_other(tmp_path, lamps, basis, two):
    _, order = _trial(tmp_path, lamps, rear=True, basis=basis, two=two)
    draft = run_pipeline(order, lamps)
    assert not draft.validation.approval_eligible
    assert not draft.plan.selections
    assessment = _candidate(draft)
    [allowed] = [c for c in assessment.checks if c.method == "TRUTH_TABLE"]
    assert allowed.outcome == "PASS" and "3 valid" in allowed.verification_scope
    ctx = draft.preparation.packets["F-LEVEL"].context
    unsupported = [c for c in assessment.checks if c.reason == "UNVERIFIED_DOMAIN_EVIDENCE"]
    assert len(unsupported) == (2 if two else 1)
    for check in unsupported:
        assert check.instance_id != allowed.instance_id and check.outcome == "UNKNOWN"
        assert not may_verify(check, ctx)
    # Replaying a selection cannot rely on the front lamp's comparison alone.
    plan = draft.plan.model_copy(update={"selections": {"F-LEVEL": "LEVEL-A.1"}})
    report = validator.validate_order(order, plan, lamps)
    assert not report.approval_eligible
    assert any(c.reason == "UNVERIFIED_DOMAIN_EVIDENCE" for c in report.checks)


@pytest.mark.parametrize("basis", ["assertion", "block", "none", "over"])
def test_same_device_and_unrestricted_counterexample(tmp_path, lamps, basis):
    _, order = _trial(tmp_path, lamps, basis=basis)
    draft = run_pipeline(order, lamps)
    assert draft.validation.approval_eligible is (basis in {"assertion", "block"})
    checks = _candidate(draft).checks
    if basis == "none":
        [witness] = [c for c in checks if c.method == "TRUTH_TABLE"]
        assert witness.outcome == "FAIL"
        assert dict(witness.counterexample["inputs"]) == {"A": True, "B": False}
    elif basis == "over":
        assert any(c.reason == "UNVERIFIED_DOMAIN_EVIDENCE" for c in checks)
    else:
        assert draft.plan.selections == {"F-LEVEL": "LEVEL-A.1"}


@pytest.mark.parametrize(
    ("review", "basis"),
    [
        ("distinct", "assertion"),
        ("changed", "assertion"),
        ("changed", "block"),
        ("same", "assertion"),
        ("same", "block"),
    ],
)
def test_effective_domain_binding_at_signature(site, db, tmp_path, lamps, review, basis):
    docs, order = _trial(
        tmp_path, lamps, rear=review == "distinct", latching=review == "changed", basis=basis
    )
    _, initial = start_order(db, lamps, order)
    for doc in docs:
        assert site.runner.store.put(Path(doc.original_path).read_bytes()) == doc.byte_hash
    revision = initial.decision_revision_id
    if review != "distinct":
        old = site.get("/decisions/" + revision)
        assert old["can_approve"]
        assert old["selections"] == {"F-LEVEL": "LEVEL-B.1" if review == "changed" else "LEVEL-A.1"}
        [fact] = [f for f in old["facts"] if f["property"] == "mechanism"]
        change = site.post(
            "/orders/DRAFT/clarifications",
            "verify",
            dict(
                kind="fact",
                fact_id=fact["fact_id"],
                value="momentary",
                expected_decision_revision_id=revision,
                expected_generation=0,
                basis="Synthetic bench",
                reason="Check contact",
            ),
        )
        assert site.get("/decisions/" + revision)["validation_hash"] == old["validation_hash"]
        revision = change["decision_revision_id"]
    info = site.get("/decisions/" + revision)
    if review == "same":
        assert info["can_approve"] and info["selections"] == {"F-LEVEL": "LEVEL-A.1"}
        assert approve_request(site, info)["validation_hash"] == info["validation_hash"]
        return
    sign = dict(
        expected_generation=info["input_generation"],
        payload_hash=info["payload_hash"],
        validation_hash=info["validation_hash"],
        reason="Inspect both devices",
    )
    assert (
        site.post("/decisions/" + revision + "/approvals", "deny", sign, 409)["code"]
        == "APPROVAL_BLOCKED"
    )
    assert not info["can_approve"] and not info["selections"]
    assert site.get("/orders/DRAFT")["current_approval"] is None


@pytest.mark.parametrize(
    ("form", "basis", "valid"),
    [
        ("separate", "assertion", True),
        ("separate", "block", False),
        ("separate", "native", False),
        ("separate", "binding", False),
        ("separate", "both", False),
        ("combined", "assertion", False),
        ("another", "assertion", True),
        ("another", "block", True),
    ],
)
def test_domain_after_an_independent_line_is_corrected(tmp_path, lamps, form, basis, valid):
    from busconfig.validation import source_behavior
    from tests.integration.test_connection_reviews import _fact_edit

    docs, order = _trial(tmp_path, lamps, correction=form, basis=basis)
    child = read(
        lamps, *docs, prior_context=order.context, review=_fact_edit(order, "binding", "DIAL-A")
    )
    # A -> B under the restriction. A and NOT B cannot assign contrary outputs.
    assert len([r for r in child.requirements if r.behavior]) == 2
    findings = [i.code for i in source_behavior.findings(child)]
    assert findings == ([] if valid else ["UNVERIFIED_BEHAVIOR"])
    draft = run_pipeline(child, lamps)
    assert bool(draft.plan.selections) is valid
    checks = _candidate(draft).checks
    if valid:
        [joint] = [c for c in checks if c.method == "TRUTH_TABLE" and c.outcome == "PASS"]
        assert set(joint.requirement_ids) == {
            r.requirement_id for r in child.requirements if r.behavior
        }
    else:
        assert any(c.reason == "UNVERIFIED_DOMAIN_EVIDENCE" for c in checks)


@pytest.mark.parametrize("basis", ["assertion", "block"])
def test_confirming_one_line_and_correcting_another_at_signature(site, db, tmp_path, lamps, basis):
    docs, order = _trial(tmp_path, lamps, correction="separate", basis=basis, two=False)
    _, initial = start_order(db, lamps, order)
    for doc in docs:
        assert site.runner.store.put(Path(doc.original_path).read_bytes()) == doc.byte_hash
    current = site.get("/decisions/" + initial.decision_revision_id)
    for key, value in (("mechanism", "momentary"), ("binding", "DIAL-A")):
        [target] = [f for f in current["facts"] if f["property"] == key]
        response = site.post(
            "/orders/DRAFT/clarifications",
            key,
            dict(
                kind="fact",
                fact_id=target["fact_id"],
                value=value,
                expected_generation=current["input_generation"],
                expected_decision_revision_id=current["decision_revision_id"],
                basis="Individual bench observations",
                reason="Verify the contact separately from the product binding",
            ),
        )
        current = site.get("/decisions/" + response["decision_revision_id"])
    assert current["input_generation"] == 2
    assert {
        f["property"]: f["value"] for f in current["facts"] if f["review_state"] == "CONFIRMED"
    } == {"mechanism": "momentary", "binding": "DIAL-A"}
    if basis == "assertion":
        assert current["selections"] == {"F-LEVEL": "LEVEL-A.1"}
        assert approve_request(site, current)["validation_hash"] == current["validation_hash"]
        assert site.get("/orders/DRAFT")["current_approval"]
    else:
        assert not current["can_approve"] and not current["selections"]
        assert site.get("/orders/DRAFT")["current_approval"] is None


def test_only_cited_domains_add_a_worker_and_report_version(lamps, tmp_path, monkeypatch):
    from busconfig.domain import behavior_evidence
    from busconfig.workflow import jobs

    _, cited = _trial(tmp_path, lamps, two=False)
    _, uncited = _trial(tmp_path, lamps, two=False, basis="none")
    before = validator.report_version(cited)
    ordinary = validator.report_version(uncited)
    assert before != ordinary
    worker = jobs.execution_version()
    assert behavior_evidence.VERSION in worker.split("/")
    monkeypatch.setattr(behavior_evidence, "VERSION", "domain-evidence-next")
    assert validator.report_version(cited) != before
    assert validator.report_version(uncited) == ordinary
    assert jobs.execution_version() != worker
