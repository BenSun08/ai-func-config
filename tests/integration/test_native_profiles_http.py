"""Real source uploads must keep the selected interpretation and prior receipts."""

import pytest

from tests.http_cases import create


def test_partial_replacement_preserves_pinned_layout_and_idempotency(site, release, tmp_path):
    import json
    from pathlib import Path

    from tests.integration.test_native_profiles import LOGIC, PINS, REVISION, workbook

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    url = "/orders/TRIAL/documents"

    def request(key, generation, parts, layouts, status=201):
        meta = dict(
            expected_generation=generation,
            expected_decision_revision_id=None,
            order_revision=REVISION,
            revisions={d.role: REVISION for d in parts},
            layout_profiles=layouts,
        )
        files = [(d.role, (d.role + ".xlsx", Path(d.original_path).read_bytes())) for d in parts]
        return site.request(
            "POST", url, status, key=key, files=files, data={"metadata": json.dumps(meta)}
        )

    docs = [workbook(tmp_path, "pins", PINS), workbook(tmp_path, "logic", LOGIC)]
    both = {d.role: d.layout_profile for d in docs}
    wrong = {"pins": "mica-logic-v2"}
    assert request("mix", 0, docs, wrong, 422)["code"] == "INVALID_DOCUMENT"
    assert site.get("/orders/TRIAL")["input_generation"] == 0
    first = request("mix", 0, docs, both)
    assert request("mix", 0, docs, {}, 409)["code"] == "IDEMPOTENCY_CONFLICT"
    assert request("mix", 0, docs, both) == first
    old = site.get("/orders/TRIAL/imports/IN-1")
    assert old["complete"]
    original = {d["role"]: d for d in old["documents"]}
    changed = workbook(tmp_path, "logic", LOGIC | {"Change indicator": "Changed"})
    assert request("update", 1, [changed], both, 422)["code"] == "INVALID_DOCUMENT"
    update = request("update", 1, [changed], {"logic": changed.layout_profile})
    assert update["input_generation"] == 2
    current = site.get("/orders/TRIAL/imports/IN-2")
    assert current["complete"]
    actual = {d["role"]: d for d in current["documents"]}
    assert actual["pins"] == original["pins"]
    assert actual["logic"]["document_id"] == changed.document_id != original["logic"]["document_id"]
    assert {k: v["layout_profile"] for k, v in actual.items()} == both
    assert site.get("/orders/TRIAL/imports/IN-1") == old


def scoped_trial(tmp_path, *, role="logic", extra=None, description=None, location="roof"):
    from tests.integration.test_native_profiles import LOGIC, workbook

    base = (
        "Use DIAL-A with a momentary contact. While awake step 0/2/5/0, otherwise ignore presses."
    )
    trim = [
        {"Component": label, "Fitted": False, "Socket": "/", "Signed by": "trim desk"}
        for label in ("Aisle and desk beacons", "Route tag", "Stop request", "Call lamp")
    ]
    docs = [workbook(tmp_path, "trim", *trim, version="v1")]
    if role == "logic":
        rows = [LOGIC | {"Control description": description or base, "Location": location}]
        if extra:
            rows.append(extra)
        docs.append(workbook(tmp_path, role, *rows))
    else:
        docs.append(
            workbook(
                tmp_path,
                "logic",
                {"Item": "Shelf light", "Control description": base, "Reset on CLEAR": None},
                version="v1",
            )
        )
        docs.append(workbook(tmp_path, role, extra))
    return docs


def run_sources(site, release, docs, signals=()):
    import json
    from pathlib import Path

    from tests.integration.test_native_profiles import REVISION

    site.runner.repo.install(release)
    site.post(
        "/orders",
        "new",
        dict(
            order_id="TRIAL",
            schema_version="1.0",
            knowledge_snapshot_id=release.snapshot_id,
            context=dict(signal_ids=list(signals)),
        ),
        201,
    )
    meta = dict(
        expected_generation=0,
        expected_decision_revision_id=None,
        revisions={d.role: REVISION for d in docs},
        layout_profiles={d.role: d.layout_profile for d in docs},
    )
    files = [(d.role, (d.role + ".xlsx", Path(d.original_path).read_bytes())) for d in docs]
    site.request(
        "POST",
        "/orders/TRIAL/documents",
        201,
        key="load",
        files=files,
        data={"metadata": json.dumps(meta)},
    )
    preview = site.get("/orders/TRIAL/imports/IN-1")
    assert preview["complete"]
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
    result = site.drain(run["run_id"])
    assert result["status"] in ("SUCCEEDED", "WAITING_REVIEW")
    return preview, result, site.get("/decisions/" + result["result_revision_id"])


def deny_signature(site, decision):
    assert not decision["can_approve"] and not decision["approval_eligible"]
    request = dict(
        expected_generation=decision["input_generation"],
        payload_hash=decision["payload_hash"],
        validation_hash=decision["validation_hash"],
        reason="Synthetic source check",
    )
    outcome = site.post(
        "/decisions/" + decision["decision_revision_id"] + "/approvals", "deny", request, 409
    )
    assert outcome["code"] == "APPROVAL_BLOCKED"
    assert site.get("/orders/TRIAL")["current_approval"] is None


@pytest.mark.parametrize("mode", ["logic", "pins", "switches", "bad-location", "clean"])
def test_unknown_current_function_cannot_disappear_at_web_signature(site, release, tmp_path, mode):
    from tests.integration.test_native_intent import CONTROLS

    role = mode if mode in CONTROLS else "logic"
    docs = scoped_trial(
        tmp_path,
        role=role,
        extra=CONTROLS.get(mode),
        location=False if mode == "bad-location" else "roof",
    )
    preview, run, info = run_sources(site, release, docs)
    if mode == "clean":
        assert info["can_approve"] and run["status"] == "SUCCEEDED"
        return
    code = "IDENTITY_INCOMPLETE" if mode == "bad-location" else "CATALOG_UNKNOWN_REQUIREMENT"
    assert code in {i["code"] for i in preview["issues"]}
    assert run["status"] == "WAITING_REVIEW"
    if mode in CONTROLS:
        assert any(
            d["code"] == code and d["function_id"] == "F-WATER" for d in info["residual_demands"]
        )
    deny_signature(site, info)
