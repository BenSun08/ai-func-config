"""Review commands use the immutable base even after a later upload."""

import pytest

from tests.http_cases import start, upload


@pytest.mark.parametrize("value", [["WAX.1"], "WAX.1,INK.2", " ", False, 1, {"id": "INK.2"}])
def test_array_selection_rejected(site, value):
    data = {
        "expected_decision_revision_id": "R1",
        "config_revision_id": value,
        "reason": "Required",
    }
    result = site.request(
        "PUT", "/orders/CASE/functions/F-TAG/selection", 422, key="edit", json=data
    )
    assert result["code"] == "INVALID_REQUEST"


def test_stale_edit_returns_409(site, release, review_bundle):
    parent = start(site, release, review_bundle)
    revision = parent["decision_revision_id"]
    assert not parent["selections"] and not parent["approval_eligible"]
    info = site.get(f"/decisions/{revision}/functions/F-TAG")
    assert info["evidence"] and info["candidates"] and info["instances"]
    assert {c["config_revision_id"] for c in info["candidates"] if c["eligible"]} == {
        "INK.2",
        "WAX.1",
    }
    url = "/orders/TRIAL/functions/F-TAG/selection"
    first = dict(
        expected_decision_revision_id=revision, config_revision_id="INK.2", reason="Checked slate"
    )
    preview = site.post(url + "/preview", "first", first)
    assert preview["after"] == {"F-TAG": "INK.2"}
    assert site.get("/orders/TRIAL")["working_revision_id"] == revision
    child = site.request("PUT", url, key="first", json=first)
    assert site.request("PUT", url, key="first", json=first) == child
    assert "F-TAG" in child["affected_function_ids"]
    stale = site.request(
        "PUT", url, 409, key="other", json={**first, "config_revision_id": "WAX.1"}
    )
    assert stale["code"] == "STALE_REVISION"
    assert site.get("/decisions/" + revision)["selections"] == {}
    more = {
        **first,
        "expected_decision_revision_id": child["decision_revision_id"],
        "expected_generation": 1,
    }
    second = site.request("PUT", url, key="other", json={**more, "config_revision_id": "WAX.1"})
    current = site.get("/decisions/" + second["decision_revision_id"])
    assert current["selections"] == {"F-TAG": "WAX.1"} and current["approval_eligible"]
    clear = {
        **more,
        "expected_decision_revision_id": second["decision_revision_id"],
        "config_revision_id": None,
    }
    removed = site.request("PUT", url, key="clear", json=clear)
    after = site.get("/decisions/" + removed["decision_revision_id"])
    assert not after["selections"] and not after["approval_eligible"]


def test_clarify_and_approve_then_upload_keeps_history(site, release, review_bundle):
    first = start(site, release, review_bundle, "review-missing")
    path = "/decisions/" + first["decision_revision_id"] + "/functions/F-TAG"
    packet = site.get(path)
    socket = next(f for f in packet["facts"] if f["property"] == "Socket")
    assert socket["value_state"] == "MISSING"
    assert packet["correctable_facts"][socket["fact_id"]] == "socket"
    change = dict(
        kind="fact",
        fact_id=socket["fact_id"],
        value="slate",
        basis="Current inspection",
        reason="Filled documented slot",
        expected_generation=1,
        expected_decision_revision_id=first["decision_revision_id"],
    )
    corrected = site.post("/orders/TRIAL/clarifications", "answer", change)
    assert corrected == site.post("/orders/TRIAL/clarifications", "answer", change)
    assert "F-TAG" in corrected["affected_function_ids"]
    revision = corrected["decision_revision_id"]
    child = site.get("/decisions/" + revision)
    assert child["input_generation"] == 2 and child["approval_eligible"]
    updated = site.get(f"/decisions/{revision}/functions/F-TAG")
    confirmed = next(f for f in updated["facts"] if f["property"] == "socket")
    assert updated["correctable_facts"][confirmed["fact_id"]] == "socket"
    assert socket["fact_id"] not in updated["correctable_facts"]
    assert site.get(path)["correctable_facts"] == {}
    approval = dict(
        expected_generation=2,
        payload_hash=child["payload_hash"],
        validation_hash=child["validation_hash"],
        reason="Checked against the original",
    )
    url = f"/decisions/{revision}/approvals"
    assert (
        site.post(url, "stale", {**approval, "validation_hash": "sha256:" + "d" * 64}, 409)["code"]
        == "STALE_VALIDATION"
    )
    approved = site.post(url, "review", approval)
    assert approved["decision_revision_id"] == revision
    assert site.get("/decisions/" + revision)["state"] == "APPROVED"
    upload(site, review_bundle, "review-tag", 2, revision)
    assert site.post(url, "late", approval, 409)["code"] == "STALE_INPUT_GENERATION"
    assert site.post(url, "review", approval) == approved
    previous = site.get("/decisions/" + revision)
    assert (
        previous["state"] == "SUPERSEDED"
        and previous["approval"]["validation_hash"] == approval["validation_hash"]
    )
    summary = site.get("/orders/TRIAL")
    assert summary["input_generation"] == 3 and not summary["current_approval"]


def test_auth_on_real_review_and_approval_cannot_be_bypassed(site, release, review_bundle):
    active = start(site, release, review_bundle, "complete")
    identity = active["decision_revision_id"]
    assert active["state"] == "REVIEW_READY"
    body = dict(
        expected_generation=1,
        payload_hash=active["payload_hash"],
        validation_hash=active["validation_hash"],
        reason="Confirmed order",
    )
    for role in ("viewer", "editor"):
        assert (
            site.post("/decisions/" + identity + "/approvals", "a", body, 403, role=role)["code"]
            == "FORBIDDEN"
        )
        assert (
            site.request(
                "PUT",
                "/orders/TRIAL/functions/F-LEVEL/selection",
                403,
                role=role,
                key="b",
                json={
                    "config_revision_id": None,
                    "expected_decision_revision_id": identity,
                    "reason": "Clear",
                },
            )["code"]
            == "FORBIDDEN"
        )
    url = "/orders/TRIAL/functions/F-LEVEL/selection"
    invalid = dict(
        config_revision_id="INK.2", expected_decision_revision_id=identity, reason="Cross-owner"
    )
    assert (
        site.request("PUT", url, 409, key="bad", json=invalid)["code"] == "CONFIG_FUNCTION_MISMATCH"
    )
    assert (
        site.request("PUT", url, 422, key="bad", json={**invalid, "actor": "admin"})["code"]
        == "INVALID_REQUEST"
    )
    assert (
        site.request("PUT", url, 422, key="bad", json={**invalid, "expected_generation": None})[
            "code"
        ]
        == "INVALID_REQUEST"
    )
    assert len(site.runner.repo.events("TRIAL")) == 3
    approved = site.post("/decisions/" + identity + "/approvals", "a", body)
    assert approved["reviewer"] == "reviewer"
    assert site.get("/orders/TRIAL")["current_approval"]["decision_revision_id"] == identity
    assert not site.get("/decisions/" + identity)["can_approve"]


def test_missing_answer_gap_confirmation_and_full_search_receipt(site, release, review_bundle):
    first = start(site, release, review_bundle, "review-gap")
    identity = first["decision_revision_id"]
    functions = site.get(f"/decisions/{identity}/functions/F-TAG")
    assert functions["search"]["complete"] and functions["search_hash"]
    assert functions["exclusions"] and not functions["candidates"]
    command = dict(
        kind="gap",
        expected_generation=1,
        expected_decision_revision_id=identity,
        function_id="F-TAG",
        expected_search_hash=functions["search_hash"],
        reason="Reviewed full search",
    )
    result = site.post("/orders/TRIAL/clarifications", "gap", command)
    child = site.get("/decisions/" + result["decision_revision_id"])
    assert not child["approval_eligible"] and not child["selections"]
    assert any(a["resolution"] == "LIBRARY_GAP_CONFIRMED" for a in child["assessments"])
    for extra in (
        dict(kind="other"),
        dict(expected_generation=False),
        dict(required="no", kind="demand"),
    ):
        assert (
            site.post("/orders/TRIAL/clarifications", "bad", {**command, **extra}, 422)["code"]
            == "INVALID_REQUEST"
        )


def test_one_key_cannot_mean_both_replace_and_clear(site, release, review_bundle):
    original = start(site, release, review_bundle)
    address = "/orders/TRIAL/functions/F-TAG/selection"
    data = dict(
        config_revision_id="WAX.1",
        expected_decision_revision_id=original["decision_revision_id"],
        reason="Current",
    )
    after = site.request("PUT", address, key="change", json=data)
    clear = {
        **data,
        "expected_decision_revision_id": after["decision_revision_id"],
        "config_revision_id": None,
    }
    assert (
        site.request("PUT", address, 409, key="change", json=clear)["code"]
        == "IDEMPOTENCY_CONFLICT"
    )
    assert site.get("/decisions/" + after["decision_revision_id"])["selections"] == {
        "F-TAG": "WAX.1"
    }


def _submit_or_resume(site, key, data, monkeypatch, resume):
    from tests.integration.test_resume_clarification import RESUME, URL, offline

    if not resume:
        return site.post(URL, key, data)
    with monkeypatch.context() as mp:
        mp.setattr("busconfig.review.service.run_pipeline", offline)
        assert site.post(URL, key, data, 503)["code"] == "STORAGE_UNAVAILABLE"
    order = site.get("/orders/TRIAL")
    pending = order["pending_clarification"]
    for name, value in pending["inputs"].items():
        assert data[name] == value and type(data[name]) is type(value)
    base = dict(
        expected_generation=order["input_generation"],
        expected_decision_revision_id=order["working_revision_id"],
    )
    result = site.post(RESUME, pending["resume_key"], base)
    assert result == site.post(URL, key, data)
    return result


@pytest.mark.parametrize("resume", [False, True])
def test_reviewed_manual_check_is_scoped_to_the_recorded_candidate(
    site, release, review_bundle, monkeypatch, resume
):
    site.runner.repo.install(release)
    site.post(
        "/orders",
        "new",
        dict(
            order_id="TRIAL",
            schema_version="1.0",
            knowledge_snapshot_id=release.snapshot_id,
            context={"signal_ids": ["BUTTON", "LAMP"]},
        ),
        201,
    )
    upload(site, review_bundle, "review-manual")
    run = site.post(
        "/orders/TRIAL/runs",
        "run",
        dict(
            expected_generation=1,
            expected_decision_revision_id=None,
            knowledge_snapshot_id=release.snapshot_id,
        ),
        202,
    )
    identity = site.drain(run["run_id"])["result_revision_id"]
    packet = site.get(f"/decisions/{identity}/functions/F-TAG")
    check = next(
        c
        for c in packet["differences"]
        if c["config_revision_id"] == "INK.1" and c.get("reason") == "UNVERIFIED_BEHAVIOR"
    )
    cmd = dict(
        kind="manual",
        expected_generation=1,
        expected_decision_revision_id=identity,
        config_revision_id="INK.1",
        check_id=check["check_id"],
        expected_check_hash=check["check_hash"],
        conclusion="PASS",
        reason="Verified",
        tested_scope="Button transitions on one tag",
        basis="Synthetic bench check A2",
    )
    altered = {**cmd, "expected_check_hash": "sha256:" + "d" * 64}
    assert (
        site.post("/orders/TRIAL/clarifications", "manual", altered, 409)["code"]
        == "INVALID_VERIFICATION"
    )
    revised = _submit_or_resume(site, "manual", cmd, monkeypatch, resume)
    assert revised["input_generation"] == 2
    answer = site.get("/decisions/" + revised["decision_revision_id"])
    assert answer["selections"] == {"F-TAG": "INK.1"} and answer["approval_eligible"]


@pytest.mark.parametrize("resume", [False, True])
def test_explicit_demand_preserves_decided_requirements(
    site, release, review_bundle, monkeypatch, resume
):
    root = start(site, release, review_bundle, "E01")
    path = "/orders/TRIAL/clarifications"
    data = dict(
        kind="demand",
        expected_generation=1,
        expected_decision_revision_id=root["decision_revision_id"],
        required=False,
        basis="Inventory 2",
        reason="Signed inventory",
        function_id="F-LEVEL",
    )
    assert site.post(path, "demand", data, 409)["code"] == "DEMAND_CONFLICT"
    result = _submit_or_resume(
        site, "demand", {**data, "function_id": "F-TAG"}, monkeypatch, resume
    )
    child = site.get("/decisions/" + result["decision_revision_id"])
    assert child["input_generation"] == 2
    assert (
        next(a for a in child["assessments"] if a["function_id"] == "F-TAG")["resolution"]
        == "EXCLUDED"
    )
    assert child["selections"] == root["selections"]


def test_fact_false_is_distinct_from_zero_and_missing(site, release, review_bundle):
    active = start(site, release, review_bundle, "complete")
    fact = next(f for f in active["facts"] if f["property"] == "ignore_asleep")
    path = "/orders/TRIAL/clarifications"
    data = dict(
        kind="fact",
        fact_id=fact["fact_id"],
        expected_generation=1,
        expected_decision_revision_id=active["decision_revision_id"],
        reason="Correction",
        basis="Bench state",
    )
    for value in (0, "false", None):
        assert site.post(path, "edit", {**data, "value": value}, 409)["code"] == "INVALID_FACT"
    assert site.post(path, "edit", data, 422)["code"] == "INVALID_REQUEST"
    child = site.post(path, "edit", {**data, "value": False})
    answer = site.get("/decisions/" + child["decision_revision_id"])
    assert next(f for f in answer["facts"] if f["property"] == "ignore_asleep")["value"] is False
    assert not answer["approval_eligible"]


def test_clarification_never_rounds_original_numbers(site, release, review_bundle):
    import json

    base = start(site, release, review_bundle, "complete")
    field = next(f for f in base["facts"] if f["property"] == "sequence")
    body = json.dumps(
        dict(
            kind="fact",
            fact_id=field["fact_id"],
            expected_generation=1,
            expected_decision_revision_id=base["decision_revision_id"],
            reason="Read the whole sequence",
            basis="Label",
            value="SENTINEL",
        )
    )

    def send(raw):
        return site.client.post(
            "/orders/TRIAL/clarifications",
            headers={**site.headers("typed"), "Content-Type": "application/json"},
            content=body.replace('"SENTINEL"', raw).encode(),
        )

    before = site.runner.repo.events("TRIAL")
    for bad in (
        "[0,2.0000000000000001,5,0]",
        "[0,2.0,5,1e-500]",
        "[0,2,5,1e500]",
        '[{"nested":1e-500}]',
        '[{"i":2,"i":3}]',
        "[0,2,5,NaN]",
    ):
        reply = send(bad)
        assert reply.status_code == 422 and reply.json()["code"] == "INVALID_REQUEST", bad
    assert site.runner.repo.events("TRIAL") == before
    assert site.get("/orders/TRIAL")["input_generation"] == 1
    exact = "[0,2.0,5,9007199254740993]"
    reply = send(exact)
    assert reply.status_code == 200
    rid = reply.json()["decision_revision_id"]
    review = site.get("/decisions/" + rid)["review"]["facts"][0]
    assert json.dumps(review["value"]) == json.dumps(json.loads(exact))
    assert send(exact).json() == reply.json()
    assert send("[0,2.0,5,9007199254740993.0]").status_code == 422
    assert send("[0,2,5,9007199254740993]").status_code == 409
