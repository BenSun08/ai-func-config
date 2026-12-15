"""The application contract across upload, processing, review and approval."""


def test_health_and_required_key(site):
    for url in ("/health/live", "/health/ready"):
        r = site.client.get(url)
        assert r.status_code == 200 and r.json()["status"] == "ok"
    for key in (None, "two,keys", "a" * 161):
        assert (
            site.post(
                "/orders", key, {"order_id": "VALID", "schema_version": "1.0", "context": {}}, 422
            )["code"]
            == "INVALID_REQUEST"
        )
    assert not site.get("/orders")["orders"]


def test_duplicate_keys_actor_and_role_are_never_decisions(site):
    def submit(body):
        return site.client.post(
            "/orders",
            headers={**site.headers("new"), "Content-Type": "application/json"},
            content=body.encode(),
        )

    for body in (
        '{"order_id":"A","order_id":"B","schema_version":"1.0","context":{}}',
        '{"schema_version":"1.0","order_id":"B","context":{},"actor":"admin"}',
        '{"schema_version":"1.0","order_id":"B","context":{},"role":"reviewer"}',
        '{"schema_version":"2.0","order_id":"B","context":{}}',
        '{"schema_version":"1.0","order_id":"A/B","context":{}}',
    ):
        response = submit(body)
        assert response.status_code == 422 and response.json()["code"] == "INVALID_REQUEST"
    assert not site.get("/orders")["orders"]
    good = submit('{"order_id":"B","schema_version":"1.0","context":{}}')
    assert good.status_code == 201 and good.json()["order_id"] == "B"


def test_total_length_is_enforced_before_parsing(site, monkeypatch):
    from busconfig.api import limits

    monkeypatch.setattr(limits, "MAX_BODY", 128)
    for body in (b"x" * 129, iter([b"x" * 64, b"y" * 65])):
        result = site.request("POST", "/orders", 413, key="oversized", content=body)
        assert result["code"] == "REQUEST_TOO_LARGE"
    assert not site.get("/orders")["orders"]
