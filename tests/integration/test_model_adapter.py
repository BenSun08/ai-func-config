"""Offline llama.cpp wire tests. The actual local comparison is separate."""

import hashlib
import json

import httpx
import pytest

from busconfig.models.client import ModelClient, ModelFailure, probe
from busconfig.models.endpoint import SERVED, SERVER, WEIGHTS
from busconfig.settings import Settings

BASE = "http://127.0.0.1:18193/v1"
TEMPLATE = "synthetic chat template"


def setup(monkeypatch, change=None, **overrides):
    from busconfig.models import endpoint

    monkeypatch.setattr(endpoint, "CHAT_HASH", hashlib.sha256(TEMPLATE.encode()).hexdigest())
    paths = []

    def respond(request):
        assert request.url.host == "127.0.0.1"
        assert request.headers.get("authorization") is None
        path = request.url.path
        paths.append(path)
        data = json.loads(request.content) if request.content else {}
        assert 0 < request.extensions["timeout"]["read"] <= 120
        if path == "/props":
            result = {
                "build_info": SERVER,
                "chat_template": TEMPLATE,
                "default_generation_settings": {"n_ctx": 8192},
            }
        elif path == "/v1/models":
            result = {"data": [{"id": SERVED}]}
        elif path == "/apply-template":
            assert "flag" in data["messages"][0]["content"]
            result = {"prompt": "framed prompt"}
        elif path == "/tokenize":
            assert data == {"content": "framed prompt", "add_special": True, "parse_special": True}
            result = {"tokens": [1, 2, 3]}
        else:
            assert path == "/v1/chat/completions"
            assert data["model"] == SERVED
            assert data["temperature"] == 0 and data["seed"] == 11
            assert data["max_tokens"] == 512 and data["cache_prompt"] is False
            assert data["response_format"]["json_schema"]["strict"] is True
            assert data["response_format"]["json_schema"]["schema"]["required"] == ["flag"]
            assert "tools" not in data
            result = {
                "id": "wire-answer",
                "model": SERVED,
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": '{"flag":true}'},
                    }
                ],
                "usage": {"prompt_tokens": 3, "completion_tokens": 5},
            }
        if change is not None:
            replacement = change(path, result)
            if replacement is not None:
                return replacement
        return httpx.Response(200, json=result)

    settings = Settings(model_mode="http", model_base_url=BASE, model_name=SERVED, **overrides)
    return ModelClient(settings, transport=httpx.MockTransport(respond)), paths


def test_http_connectivity_takes_a_real_schema_round_trip(monkeypatch):
    c, paths = setup(monkeypatch)
    result = probe(c)
    assert result.model_revision == WEIGHTS
    assert result.content["flag"] is True
    assert paths == ["/v1/models", "/props", "/apply-template", "/tokenize", "/v1/chat/completions"]
    report = c.report()
    assert report["calls"] == 1
    assert report["provider_input"] == report["input_tokens"] == 3
    assert report["provider_output"] == 5
    assert report["charged_tokens"] == 515


@pytest.mark.parametrize(
    "base",
    [
        "http://127.0.0.1/v1?key=synthetic",
        "http://a:synthetic@127.0.0.1:23/v1",
        "http://127.0.0.1:1234/v1/redirect",
        "https://example.invalid/v1",
        "http://127.0.0.1.example.invalid:8080/v1",
    ],
)
def test_only_explicit_loopback_root_can_receive_data(base):
    with pytest.raises(ModelFailure, match="ENDPOINT_UNSUPPORTED"):
        ModelClient(Settings(model_mode="http", model_name=SERVED, model_base_url=base))


@pytest.mark.parametrize(
    "path,key,value",
    [
        ("/v1/models", "data", []),
        ("/props", "chat_template", "changed"),
        ("/props", "build_info", "changed"),
        ("/props", "default_generation_settings", {"n_ctx": 2048}),
        ("/tokenize", "tokens", "unavailable"),
        ("/tokenize", "tokens", [True]),
    ],
)
def test_endpoint_drift_prevents_inference(monkeypatch, path, key, value):
    def mutate(route, result):
        if path == route:
            result[key] = value

    c, paths = setup(monkeypatch, mutate)
    with pytest.raises(ModelFailure):
        probe(c)
    assert "/v1/chat/completions" not in paths
    assert c.report()["calls"] == 0


@pytest.mark.parametrize(
    "case,code",
    [
        ("redirect", "ENDPOINT_REJECTED"),
        ("expired", "MODEL_TIMEOUT"),
        ("truncated", "INCOMPLETE_RESPONSE"),
        ("wrong-model", "INVALID_ENVELOPE"),
        ("bad-usage", "INVALID_ENVELOPE"),
        ("mismatch", "TOKEN_COUNT_MISMATCH"),
        ("over-budget", "INVALID_ENVELOPE"),
        ("tool", "INVALID_ENVELOPE"),
        ("duplicate", "INVALID_ENVELOPE"),
        ("overflow", "INVALID_ENVELOPE"),
        ("bad-json", "INVALID_ENVELOPE"),
        ("retryable", "MODEL_UNAVAILABLE"),
    ],
)
def test_http_fails_closed(monkeypatch, case, code):
    def mutate(path, result):
        if path != "/v1/chat/completions":
            return
        match case:
            case "redirect":
                return httpx.Response(307, headers={"Location": "https://example.invalid"})
            case "expired":
                raise httpx.ReadTimeout("synthetic-private")
            case "truncated":
                result["choices"][0]["finish_reason"] = "length"
            case "wrong-model":
                result["model"] = "foreign"
            case "bad-usage":
                result["usage"]["completion_tokens"] = True
            case "mismatch":
                result["usage"]["prompt_tokens"] = 4
            case "over-budget":
                result["usage"]["completion_tokens"] = 513
            case "tool":
                result["choices"][0]["message"]["tool_calls"] = [{"name": "approve"}]
            case "duplicate":
                return httpx.Response(200, content='{"id":"a","id":"b"}')
            case "overflow":
                return httpx.Response(200, content=b" " * 3_000_000)
            case "bad-json":
                return httpx.Response(200, content=b"synthetic-private")
            case "retryable":
                return httpx.Response(503)

    c, _ = setup(monkeypatch, mutate, model_transport_retries=0)
    with pytest.raises(ModelFailure, match=code):
        probe(c)
    assert c.report()["calls"] == 1
    assert "synthetic-private" not in str(c.report())


def test_unreported_usage_is_unknown(monkeypatch):
    def remove(path, result):
        result.pop("usage", None)

    c, _ = setup(monkeypatch, remove)
    assert probe(c).content["flag"] is True
    assert c.report()["provider_input"] is c.report()["provider_output"] is None


def test_launcher_refuses_unpinned_weights_before_starting_server(tmp_path):
    import subprocess
    import sys

    weights = tmp_path / "other.gguf"
    weights.write_bytes(b"synthetic")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.serve_model",
            "--weights",
            str(weights),
            "--server",
            str(tmp_path / "nonexistent"),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "WEIGHT_MISMATCH" in result.stderr


def test_probe_reports_connection_failure_without_secret_or_traceback(monkeypatch, capsys):
    from busconfig.models.probe import main

    monkeypatch.setenv("BUSCONFIG_MODEL_MODE", "http")
    monkeypatch.setenv("BUSCONFIG_MODEL_BASE_URL", "http://user:private-marker@127.0.0.1:1/v1")
    monkeypatch.setenv("BUSCONFIG_MODEL_NAME", SERVED)
    assert main([]) == 3
    text = capsys.readouterr().err
    assert "ENDPOINT_UNSUPPORTED" in text and "private-marker" not in text


def test_negative_probe_checks_both_repair_responses(monkeypatch):
    from busconfig.models.probe import exercise_schema_failure

    client, paths = setup(monkeypatch)
    exercise_schema_failure(client)
    assert paths.count("/v1/chat/completions") == 2
    assert [a.status for a in client.attempts] == ["INVALID_SCHEMA"] * 2


def test_local_launcher_pins_network_and_alias(tmp_path, monkeypatch):
    import hashlib
    import sys

    from scripts import serve_model

    weights = tmp_path / "model.gguf"
    weights.write_bytes(b"synthetic")
    server = tmp_path / "server"
    monkeypatch.setattr(
        serve_model, "WEIGHTS", "sha256:" + hashlib.sha256(b"synthetic").hexdigest()
    )
    monkeypatch.setattr(
        sys, "argv", ["serve_model", "--server", str(server), "--weights", str(weights)]
    )
    captured = []
    monkeypatch.setattr(serve_model.os, "execv", lambda program, argv: captured.extend(argv))
    serve_model.main()
    for key, value in {
        "--alias": SERVED,
        "--host": "127.0.0.1",
        "--cors-origins": "localhost",
        "-np": "1",
    }.items():
        assert captured[captured.index(key) + 1] == value
    assert "--offline" in captured and "--no-ui" in captured
