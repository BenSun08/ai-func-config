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


def _trial(tmp_path, lamps, *, rear=False, latching=False, basis="assertion", two=True):
    text = BASE + "\nWHEN A = TRUE THEN SET L = TRUE"
    if two:
        text += "\nWHEN B = TRUE THEN SET L = TRUE"
    if latching:
        text = text.replace("momentary", "latching")
    rows = [LOGIC | {"Control description": text}]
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
