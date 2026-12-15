"""Role separation, session state and safe client errors over actual HTTP."""

import pytest

from busconfig.api.auth import Accounts


def test_untrusted_role_header_rejected(site):
    r = site.client.get("/orders", headers={"X-Role": "reviewer", "X-Actor": "reviewer"})
    assert r.status_code == 401
    r = site.client.post(
        "/orders",
        headers={**site.headers("new", "viewer"), "X-Role": "reviewer"},
        json={"order_id": "TAG", "context": {}, "schema_version": "1.0"},
    )
    assert r.status_code == 403
    assert not site.get("/orders")["orders"]


def test_unauthorized_approval_denied(site):
    for role in ("editor", "viewer"):
        for path in (
            "/decisions/private/approvals",
            "/knowledge/releases",
            "/orders/private/clarifications",
        ):
            result = site.post(path, "attempt", {}, 403, role=role)
            assert result["code"] == "FORBIDDEN"


def test_cookie_needs_csrf_and_same_origin(site):
    origin = site.url
    result = site.client.post(
        "/session", headers={"Origin": origin}, json={"token": site.tokens["reviewer"]}
    )
    assert result.status_code == 200
    assert "httponly" in result.headers["set-cookie"].lower()
    assert "samesite=strict" in result.headers["set-cookie"].lower()
    assert site.tokens["reviewer"] not in (result.text + result.headers["set-cookie"])
    info = site.client.get("/session").json()
    assert info["role"] == "reviewer"
    assert site.client.get("/orders").status_code == 200
    headers = {"Origin": origin, "Idempotency-Key": "fresh"}
    data = {"order_id": "FIRST", "schema_version": "1.0", "context": {}}
    for mods in (
        {},
        {"X-CSRF-Token": "bad"},
        {"Origin": "https://example.invalid", "X-CSRF-Token": info["csrf"]},
    ):
        assert site.client.post("/orders", headers=headers | mods, json=data).status_code == 403
    headers["X-CSRF-Token"] = info["csrf"]
    assert site.client.post("/orders", headers=headers, json=data).status_code == 201
    assert site.client.delete("/session", headers=headers).status_code == 200
    assert site.client.get("/orders").status_code == 401


def test_bad_login_and_credentials_do_not_echo(site):
    marker = "test-only-" + "A" * 36
    r = site.client.post("/session", json={"token": marker}, headers={"Origin": site.url})
    assert r.status_code == 401 and marker not in r.text
    r = site.client.get("/orders", headers={"Authorization": "Bearer " + marker})
    assert r.status_code == 401 and marker not in r.text
    assert "no-store" in r.headers["cache-control"].lower()
    assert r.headers["x-content-type-options"] == "nosniff"
    with pytest.raises(ValueError):
        Accounts({"editor": marker, "reviewer": marker})
    with pytest.raises(ValueError):
        Accounts({"reviewer": "short"})
    with pytest.raises(ValueError):
        Accounts({})


def test_invalid_hosts_ambiguous_credentials_and_cross_site_login(site):
    actor = site.tokens["reviewer"]
    for origin in (None, "https://other.invalid"):
        headers = {"Origin": origin} if origin else {}
        response = site.client.post("/session", json={"token": actor}, headers=headers)
        assert response.status_code == 403 and actor not in response.text
    assert (
        site.client.get("/orders", headers={**site.headers(), "Host": "other.invalid"}).status_code
        == 400
    )
    headers = [("Authorization", "Bearer " + actor), ("Authorization", "Bearer " + actor)]
    assert site.client.get("/orders", headers=headers).status_code == 401
    assert site.client.get("/orders", params={"token": actor}).status_code == 401
    assert (
        site.client.get(
            "/orders",
            headers={"Authorization": "Bearer " + "x" * 36, "X-Forwarded-User": "reviewer"},
        ).status_code
        == 401
    )


def test_logout_and_session_expiry_revoke_old_cookies(site, monkeypatch):
    from busconfig.api import auth

    def login():
        result = site.client.post(
            "/session", headers={"Origin": site.url}, json={"token": site.tokens["viewer"]}
        )
        assert result.status_code == 200
        return result.headers["set-cookie"].split(";", 1)[0]

    cookie = login()
    info = site.client.get("/session").json()
    response = site.client.delete(
        "/session", headers={"Origin": site.url, "X-CSRF-Token": info["csrf"]}
    )
    assert response.status_code == 200
    assert site.client.get("/orders", headers={"Cookie": cookie}).status_code == 401
    login()
    assert site.client.get("/orders").status_code == 200
    elapsed = auth.clock() + auth.TTL + 1
    monkeypatch.setattr(auth, "clock", lambda: elapsed)
    assert site.client.get("/orders").status_code == 401


def test_application_factory_uses_server_identity_only(db, tmp_path, monkeypatch):
    import secrets

    import httpx

    from busconfig.api.app import app
    from busconfig.persistence.migrate import Database
    from tests.http_cases import local_server

    actor = secrets.token_hex(32)
    monkeypatch.setattr(Database, "from_env", classmethod(lambda _: db))
    monkeypatch.setenv("BUSCONFIG_REVIEWER_TOKEN", actor)
    monkeypatch.setenv("BUSCONFIG_DATA_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("BUSCONFIG_MODEL_MODE", "disabled")
    for role in ("EDITOR", "VIEWER"):
        monkeypatch.delenv(f"BUSCONFIG_{role}_TOKEN", raising=False)
    service = app()
    with local_server(service) as url, httpx.Client(base_url=url, trust_env=False) as client:
        assert client.get("/health/ready").status_code == 200
        assert client.get("/orders").status_code == 401
        result = client.get("/session", headers={"Authorization": "Bearer " + actor})
        assert result.json() == {"role": "reviewer", "csrf": ""}
        assert actor not in result.text


def test_logout_requires_cookie_session_even_with_valid_bearer(site):
    headers = {"Origin": site.url}
    token = site.tokens["reviewer"]
    auth = {"Authorization": "Bearer " + token}
    login = site.client.post("/session", headers=headers, json={"token": token})
    assert login.status_code == 200
    cookie = login.headers["set-cookie"].split(";", 1)[0]
    headers["X-CSRF-Token"] = site.client.get("/session").json()["csrf"]
    mixed = site.client.delete("/session", headers=headers | auth)
    assert mixed.status_code == 403 and mixed.json()["code"] == "COOKIE_SESSION_REQUIRED"
    assert "set-cookie" not in mixed.headers
    assert site.client.get("/session").status_code == 200
    assert site.client.delete("/session", headers=headers).status_code == 200
    assert site.client.get("/session", headers={"Cookie": cookie}).status_code == 401
    assert site.client.delete("/session", headers=auth).status_code == 403
    assert site.client.get("/session", headers=auth).status_code == 200
