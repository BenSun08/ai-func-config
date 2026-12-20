"""Separate bench approvals must never override a contradiction in current sources."""

import pytest

from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial

BASE = "Use DIAL-A with a momentary contact. While awake step 0/2/5/0, otherwise ignore presses."
SIGNALS = ("POWER", "BUTTON", "LAMP")
DOUBLE = "NOT(NOT(POWER = TRUE))"


def source_pair(tmp_path, other=DOUBLE, *, version="v2", resets=False):
    left, right = (
        ("TRUE RESET WHEN BUTTON = FALSE", "TRUE RESET WHEN BUTTON = 0")
        if resets
        else ("TRUE", "FALSE")
    )
    text = (
        BASE + f"\nWHEN POWER = TRUE THEN SET LAMP = {left}\nWHEN {other} THEN SET LAMP = {right}"
    )
    docs = scoped_trial(tmp_path, description=text)
    if version == "v1":
        docs[1] = workbook(
            tmp_path,
            "logic",
            {"Item": "Shelf light", "Control description": text, "Reset on CLEAR": None},
            version="v1",
        )
    return docs


def manual_pair(site, info):
    for generation in (1, 2):
        revision = info["decision_revision_id"]
        packet = site.get(f"/decisions/{revision}/functions/F-LEVEL")
        remaining = [
            c
            for c in packet["differences"]
            if c["config_revision_id"] == "LEVEL-A.1"
            and c.get("reason") == "UNVERIFIED_BEHAVIOR"
            and c.get("manual_available")
        ]
        assert len(remaining) == 3 - generation
        check = remaining[0]
        command = dict(
            kind="manual",
            expected_generation=generation,
            expected_decision_revision_id=revision,
            config_revision_id="LEVEL-A.1",
            check_id=check["check_id"],
            expected_check_hash=check["check_hash"],
            conclusion="PASS",
            reason="Synthetic isolated check",
            tested_scope=f"One clause only {generation}",
            basis="Separate observations in the synthetic rig",
        )
        step = site.post("/orders/TRIAL/clarifications", f"bench-{generation}", command)
        info = site.get("/decisions/" + step["decision_revision_id"])
    return info


@pytest.mark.parametrize(
    ("version", "other", "resets", "marker"),
    [
        ("v1", DOUBLE, False, "SOURCE_CONFLICT"),
        ("v2", DOUBLE, False, "SOURCE_CONFLICT"),
        ("v2", "ALL(POWER = TRUE, BUTTON = TRUE)", False, "UNVERIFIED_BEHAVIOR"),
        ("v2", "POWER = FALSE", False, None),
        ("v1", DOUBLE, True, "UNVERIFIED_BEHAVIOR"),
        ("v2", DOUBLE, True, "UNVERIFIED_BEHAVIOR"),
    ],
)
def test_order_validation_is_independent_of_two_manual_passes(
    site, release, tmp_path, version, other, resets, marker
):
    docs = source_pair(tmp_path, other, version=version, resets=resets)
    _, _, initial = run_sources(site, release, docs, SIGNALS)
    final = manual_pair(site, initial)
    assert len(final["review"]["manual"]) == 2
    assert final["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    if marker:
        deny_signature(site, final)
        [problem] = [i for i in final["report"]["issues"] if i["code"] == marker]
        assert len([x for x in problem["evidence_ids"] if x.startswith("CLAUSE-")]) == 2
    else:
        assert final["can_approve"]
        signed = approve_request(site, final)
        assert signed["validation_hash"] == final["validation_hash"]
        saved = site.get("/orders/TRIAL")["current_approval"]
        assert saved["decision_revision_id"] == final["decision_revision_id"]
        assert all(signed[key] == value for key, value in saved.items())


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_equivalent_reset_reaches_independent_review(version, site, release, tmp_path):
    text = (
        BASE
        + "\nWHEN POWER = TRUE THEN SET LAMP = TRUE RESET WHEN BUTTON = FALSE"
        + "\n当 POWER = 真 则 设置 LAMP = 真 复位 当 非(BUTTON = 真)"
    )
    docs = scoped_trial(tmp_path, description=text)
    if version == "v1":
        docs[1] = workbook(
            tmp_path,
            "logic",
            {"Item": "Shelf light", "Control description": text, "Reset on CLEAR": None},
            version="v1",
        )
    preview, _, initial = run_sources(site, release, docs, SIGNALS)
    assert not any(i["code"] == "SOURCE_CONFLICT" for i in preview["issues"])
    assert not initial["can_approve"]
    final = manual_pair(site, initial)
    assert final["can_approve"]
    signed = approve_request(site, final)
    assert signed["validation_hash"] == final["validation_hash"]


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_identical_unreachable_actions_keep_individual_review(site, release, tmp_path, version):
    never = "ALL(POWER = TRUE, POWER = FALSE)"
    text = BASE + f"\nWHEN {never} THEN SET LAMP = TRUE\nWHEN {never} THEN SET LAMP = FALSE"
    docs = scoped_trial(tmp_path, description=text)
    if version == "v1":
        docs[1] = workbook(
            tmp_path,
            "logic",
            {"Item": "Shelf light", "Control description": text, "Reset on CLEAR": None},
            version="v1",
        )
    _, _, initial = run_sources(site, release, docs, SIGNALS)
    assert not any(i["code"] == "SOURCE_CONFLICT" for i in initial["report"]["issues"])
    deny_signature(site, initial)
    checked = manual_pair(site, initial)
    assert approve_request(site, checked)["validation_hash"] == checked["validation_hash"]
