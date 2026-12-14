"""Version-pinned export requests. Rendering and spreadsheet checks belong to T14."""

from concurrent.futures import ThreadPoolExecutor

from tests.http_cases import start


def export_request(info, kind="DRAFT", scope="CURRENT"):
    return dict(
        kind=kind,
        scope=scope,
        expected_generation=info["input_generation"],
        payload_hash=info["payload_hash"],
        validation_hash=info["validation_hash"],
    )


def approve_request(site, info):
    data = export_request(info)
    data.pop("kind")
    data.pop("scope")
    return site.post(
        "/decisions/" + info["decision_revision_id"] + "/approvals",
        "approve",
        {**data, "reason": "Reviewed immutable content"},
    )


def test_draft_job_requires_exact_label_and_report(site, release, review_bundle):
    source = start(site, release, review_bundle)
    revision = source["decision_revision_id"]
    url = f"/decisions/{revision}/exports"
    data = export_request(source)
    assert site.post(url, "wrong", {}, 422)["code"] == "INVALID_REQUEST"
    assert (
        site.post(url, "approve", {**data, "kind": "APPROVED"}, 409)["code"] == "APPROVAL_REQUIRED"
    )
    assert site.post(url, "approve", data, 403, role="editor")["code"] == "FORBIDDEN"
    assert (
        site.post(url, "stale", {**data, "payload_hash": "sha256:" + "0" * 64}, 409)["code"]
        == "STALE_PAYLOAD"
    )
    assert (
        site.post(url, "stale", {**data, "validation_hash": "sha256:" + "d" * 64}, 409)["code"]
        == "STALE_VALIDATION"
    )

    def export(_):
        return site.post(url, "export", data, 202)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(export, range(2)))
    first, second = results
    assert first == second and first["status"] == "QUEUED"
    assert first["decision_revision_id"] == revision and first["kind"] == "DRAFT"
    assert (
        site.post(url, "export", {**data, "kind": "APPROVED"}, 409)["code"]
        == "IDEMPOTENCY_CONFLICT"
    )
    endpoint = "/exports/" + first["export_id"]
    assert site.client.get(endpoint).status_code == 401
    assert site.get(endpoint, role="viewer") == first
    assert site.get(endpoint + "?download=true", 409)["code"] == "EXPORT_NOT_READY"
    assert len(site.get("/orders/TRIAL")["exports"]) == 1
    assert not site.get("/orders/TRIAL")["current_approval"]


def test_historical_request_cannot_claim_current_approval(site, release, review_bundle):
    initial = start(site, release, review_bundle, "complete")
    revision = initial["decision_revision_id"]
    url = f"/decisions/{revision}/exports"
    body = export_request(initial, "APPROVED")
    assert site.post(url, "current", body, 409)["code"] == "APPROVAL_REQUIRED"
    approval = approve_request(site, initial)
    first = site.post(url, "current", body, 202)
    assert first["validation_hash"] == approval["validation_hash"]
    site.request(
        "PUT",
        "/orders/TRIAL/functions/F-LEVEL/selection",
        key="clear",
        json=dict(config_revision_id=None, expected_decision_revision_id=revision, reason="Retest"),
    )
    assert site.post(url, "current", body, 202)["export_id"] == first["export_id"]
    assert site.post(url, "fresh", body, 409)["code"] == "STALE_REVISION"
    historical = site.post(url, "archive", {**body, "scope": "HISTORICAL"}, 202)
    assert historical["decision_revision_id"] == revision and historical["scope"] == "HISTORICAL"
    assert not site.get("/orders/TRIAL")["current_approval"]
