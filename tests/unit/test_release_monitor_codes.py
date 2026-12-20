"""The operator view may check a served identity but must never request inference."""

import json

import httpx
import pytest

from busconfig.models.endpoint import SERVED, Endpoint
from busconfig.settings import Settings


@pytest.mark.parametrize(
    ("mode", "url", "status_code", "identity", "expected", "count"),
    [
        ("disabled", "http://127.0.0.1:12345/v1", 200, SERVED, "disabled", 0),
        ("fake", "http://127.0.0.1:12345/v1", 200, SERVED, "unverified", 0),
        ("http", "http://other.invalid/v1", 200, SERVED, "unverified", 0),
        ("http", "http://127.0.0.1:12345/v1", 200, "private-detail", "unverified", 1),
        ("http", "http://127.0.0.1:12345/v1", 200, SERVED, "identity_verified", 1),
        ("http", "http://127.0.0.1:12345/v1", 503, "private-detail", "unavailable", 1),
        ("http", "http://127.0.0.1:12345/v1", 302, "private-detail", "unverified", 1),
    ],
)
def test_model_identity_only(monkeypatch, mode, url, status_code, identity, expected, count):
    from busconfig.operations.monitor import model_status

    calls = []

    def serve(request):
        calls.append(request)
        return httpx.Response(
            status_code,
            headers={"Location": "http://other.invalid/v1"},
            json={"data": [{"id": identity}]},
        )

    original = Endpoint.connection

    def local(self):
        self.transport = httpx.MockTransport(serve)
        return original(self)

    monkeypatch.setattr(Endpoint, "connection", local)
    result = model_status(Settings(model_mode=mode, model_base_url=url, model_name=SERVED))
    assert result == {"mode": mode, "status": expected, "inference_calls": 0}
    assert len(calls) == count
    if calls:
        request = calls[0]
        assert request.method == "GET" and request.url.path == "/v1/models"
        assert not request.content and not request.url.query
        assert max(request.extensions["timeout"].values()) <= 2


def test_model_timeout_keeps_private_error_out_of_report(monkeypatch):
    from busconfig.operations.monitor import model_status

    def timeout(_):
        raise httpx.ReadTimeout("private-detail")

    monkeypatch.setattr(Endpoint, "connection", timeout)
    settings = Settings(
        model_mode="http", model_base_url="http://127.0.0.1:12345/v1", model_name=SERVED
    )
    assert model_status(settings) == {"mode": "http", "status": "unavailable", "inference_calls": 0}


@pytest.mark.parametrize("args", [[], ["--run-id", "private-argument"], ["--private-argument"]])
def test_cli_errors_are_json_without_inputs(monkeypatch, capsys, args):
    from busconfig.operations import monitor

    def broken():
        raise ValueError("private-detail")

    monkeypatch.setattr(monitor, "load_settings", broken)
    monkeypatch.setattr(monitor.Database, "from_env", classmethod(lambda cls: broken()))
    assert monitor.main(args) != 0
    out, err = capsys.readouterr()
    assert not err and "private" not in out
    assert json.loads(out)["error"] == ("INVALID_ARGUMENTS" if args else "MONITOR_UNAVAILABLE")


def test_operator_issue_codes_keep_recorded_details_and_mask_untrusted_text():
    from busconfig.operations.monitor import _issue_code

    for code in (
        "FORMULA_CACHE_UNVERIFIED",
        "UNMAPPED_REQUIREMENT",
        "CATALOG_UNKNOWN_REQUIREMENT",
        "SIGNAL_DEFINITION_MISSING",
        "MISSING_RULE_CONTEXT",
        "UNVERIFIED_BEHAVIOR",
        "COMPOSITION_FAILED",
        "UNWANTED_SHARED_OUTPUT",
        "COVERAGE_REPLAY_MISMATCH",
    ):
        assert _issue_code(code) == code
    for untrusted in (
        "PRIVATE_LABEL",
        "RESIDUAL_DEMAND_PRIVATE_LABEL",
        " ALLOCATION_FIELD_CONFLICT",
        "SOURCE_CONFLICT\nprivate-clause",
        "unknown",
        None,
    ):
        assert _issue_code(untrusted) == "OTHER"
