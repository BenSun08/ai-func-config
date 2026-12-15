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


def clock_for_attempt(monkeypatch):
    from types import SimpleNamespace

    from busconfig.models import client, endpoint

    clock = SimpleNamespace(seconds=0.0)
    clock.monotonic = lambda: clock.seconds
    monkeypatch.setattr(client, "time", clock)
    monkeypatch.setattr(endpoint, "time", clock)
    return clock


def test_preflight_timeout_retains_size_and_spares_last_call(monkeypatch):
    from busconfig.domain.serialization import canonical_hash
    from busconfig.models import endpoint

    clock = clock_for_attempt(monkeypatch)
    client, paths = setup(
        monkeypatch, model_timeout_seconds=30, model_transport_retries=0, model_order_call_limit=1
    )

    def slow_hash(value):
        clock.seconds = 31.0
        return canonical_hash(value)

    monkeypatch.setattr(endpoint, "canonical_hash", slow_hash)
    with pytest.raises(ModelFailure, match="MODEL_TIMEOUT"):
        probe(client)
    assert paths == ["/v1/models", "/props", "/apply-template", "/tokenize"]
    (event,) = client.attempts
    assert not event.sent and event.local_input == 3
    assert event.rendered_hash == canonical_hash("framed prompt")
    assert event.provider_input is event.provider_output is None
    report = client.report()
    assert report["calls"] == report["charged_tokens"] == report["input_tokens"] == 0
    assert report["provider_input"] == report["provider_output"] == 0
    assert report["blocked"] == 1 and report["elapsed_ms"] == 31000
    assert probe(client).content["flag"] is True
    assert paths.count("/v1/chat/completions") == client.report()["calls"] == 1
    assert client.report()["charged_tokens"] == 515


@pytest.mark.parametrize("seconds", [29.99, 30.0, 31.0])
def test_response_decode_must_finish_within_attempt_deadline(monkeypatch, seconds):
    from busconfig.models import client

    clock = clock_for_attempt(monkeypatch)
    adapter, paths = setup(monkeypatch, model_timeout_seconds=30, model_transport_retries=0)
    original = client._Flag.model_validate_json

    def slow_decode(text):
        value = original(text)
        clock.seconds = seconds
        return value

    monkeypatch.setattr(client._Flag, "model_validate_json", slow_decode)
    if seconds < 30:
        assert probe(adapter).content["flag"] is True
    else:
        with pytest.raises(ModelFailure, match="MODEL_TIMEOUT"):
            probe(adapter)
    (event,) = adapter.attempts
    assert event.status == ("VALID_PROPOSAL" if seconds < 30 else "MODEL_TIMEOUT")
    assert event.sent and event.elapsed_ms == seconds * 1000
    assert (event.provider_input, event.provider_output) == (3, 5)
    assert paths.count("/v1/chat/completions") == adapter.report()["calls"] == 1
    assert adapter.report()["charged_tokens"] == 515


@pytest.mark.parametrize("recover", [True, False])
def test_connection_close_failure_cannot_publish_usage(monkeypatch, recover):
    from evals.runners.model_results import _usage

    client, paths = setup(monkeypatch, model_transport_retries=1)
    closed = 0

    def close(self):
        nonlocal closed
        closed += 1
        if not recover or closed == 1:
            raise httpx.CloseError("synthetic private error")

    monkeypatch.setattr(httpx.MockTransport, "close", close)
    if recover:
        assert probe(client).content["flag"] is True
    else:
        with pytest.raises(ModelFailure, match="MODEL_UNAVAILABLE"):
            probe(client)
    report = client.report()
    assert report["calls"] == paths.count("/v1/chat/completions") == closed == 2
    assert report["transport_retries"] == 1 and report["charged_tokens"] == 1030
    assert report["provider_input"] is report["provider_output"] is None
    first, second = report["attempts"]
    for event in (first, second):
        _usage(event, client.settings, True)
        if event is second and recover:
            assert event["status"] == "VALID_PROPOSAL"
            assert event["provider_input"] == 3 and event["provider_output"] == 5
        else:
            assert event["status"] == "MODEL_UNAVAILABLE"
            assert event["provider_input"] is event["provider_output"] is None


@pytest.mark.parametrize("response", ["INCOMPLETE_RESPONSE", "TOKEN_COUNT_MISMATCH"])
@pytest.mark.parametrize("received", [29.999, 30.0, 30.001])
def test_response_error_uses_the_terminal_clock_reading(monkeypatch, response, received):
    from evals.runners.model_results import _usage

    clock = clock_for_attempt(monkeypatch)

    def mutate(path, message):
        if path == "/v1/chat/completions":
            if response == "INCOMPLETE_RESPONSE":
                message["choices"][0]["finish_reason"] = "length"
            else:
                message["usage"]["prompt_tokens"] = 4

    def closed(self):
        readings = iter([received])
        clock.monotonic = lambda: next(readings, 30.002)

    monkeypatch.setattr(httpx.MockTransport, "close", closed)
    client, _ = setup(monkeypatch, mutate, model_timeout_seconds=30, model_transport_retries=0)
    expected = response if received < 30 else "MODEL_TIMEOUT"
    with pytest.raises(ModelFailure, match=expected):
        probe(client)
    (event,) = client.report()["attempts"]
    assert event["elapsed_ms"] == round(received * 1000, 3)
    assert event["provider_output"] == 5 and event["sent"]
    _usage(event, client.settings, True)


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
        ("refused", "INVALID_ENVELOPE"),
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
            case "refused":
                result["choices"][0]["message"]["refusal"] = "synthetic-private"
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
    if case in {"refused", "bad-usage", "expired"}:
        assert c.report()["provider_input"] is c.report()["provider_output"] is None
    elif case == "truncated":
        assert (c.report()["provider_input"], c.report()["provider_output"]) == (3, 5)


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
