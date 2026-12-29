"""No external calls. Synthetic provider and redacted protocol fixtures only."""

import json
import socket
from threading import Event

import pytest

from busconfig.desktop import advice, provider, review
from busconfig.desktop.boundary import Fault
from busconfig.domain.serialization import canonical_json
from tests.desktop.expected import COMPLETE

SECRET = "synthetic-only-sentinel-234"
EXTERNAL = "https://provider.example.org/v1/chat/completions"
INTRANET = "http://127.0.0.1:50123/v1"


class Tokens:
    def __init__(self, secret=SECRET):
        self.secret = secret
        self.lookups = []

    def get(self, name):
        self.lookups.append(name)
        return self.secret


def supported(body):
    request = json.loads(body)
    fields = json.loads(request["messages"][1]["content"])
    rows = []
    for r in fields:
        states = {value for _, value in r["checks"]}
        result = "REVIEW"
        if "FAIL" in states:
            result = "REJECT"
        elif r["eligible"] and "PASS" in states and states <= {"PASS", "NOT_APPLICABLE"}:
            result = "SUPPORT"
        rows.append(
            dict(candidate=r["candidate"], evidence=[key for key, _ in r["checks"]], result=result)
        )
    return {"comparisons": rows}


def response(data):
    return 200, canonical_json(
        {
            "choices": [
                {"finish_reason": "stop", "message": {"content": canonical_json(data).decode()}}
            ]
        }
    )


class Fake:
    def __init__(self, behavior="success"):
        self.calls = []
        self.prepared = []
        self.behavior = behavior
        self.entered = Event()
        self.release = Event()

    def prepare(self, config):
        self.prepared.append(config["endpoint"])
        return config["endpoint"]

    def send(self, pin, headers, body, *, authorize):
        authorize()
        self.calls.append((pin, headers, body))
        self.entered.set()
        answer = supported(body)
        rows = answer["comparisons"]
        match self.behavior:
            case "timeout":
                raise TimeoutError(SECRET)
            case "error":
                raise OSError(SECRET)
            case "redirect":
                return 307, b"https://other.example.org"
            case "refusal":
                return 403, SECRET.encode()
            case "invalid":
                return 200, b"[]"
            case "not-json":
                return 200, b"not valid JSON"
            case "huge":
                return 200, b"z" * (provider.LIMIT + 1)
            case "invent":
                rows[0]["evidence"] = ["E9999"]
            case "omit":
                rows.pop()
            case "duplicate":
                rows.append(rows[0])
            case "forbidden":
                rows[0]["path"] = SECRET
            case "flip":
                rows[0]["result"] = "REJECT" if rows[0]["result"] == "SUPPORT" else "SUPPORT"
            case "wait":
                assert self.release.wait(40)
        return response(answer)


def configure(c, mode="external", **kwargs):
    params = {
        "mode": mode,
        "endpoint": EXTERNAL if mode == "external" else INTRANET,
        "allow_redacted": True,
        "model": "fixture-v1",
        "credential_ref": "projectA",
    }
    return c.mutate("connection.set", **(params | kwargs))


def instrument(c, behavior="success", secret=SECRET):
    c.app.transport = Fake(behavior)
    c.app.credentials = Tokens(secret)
    return c.app.transport


def trace(c):
    return c.rows("trace", target="model")[0]


def assert_secret_absent(c):
    for file in c.app.store.folder.rglob("*"):
        if file.is_file() and file.name != "writer.lock":
            assert SECRET.encode() not in file.read_bytes()
    for resource in ("state", "events", "runs", "revisions"):
        assert SECRET not in str(c.rows(resource))


@pytest.mark.parametrize("mode", ["intranet", "external"])
def test_one_pinned_redacted_advisory_dispatch_with_full_verified_coverage(bound, mode):
    c = bound
    fake = instrument(c)
    disabled = c.run()
    assert not fake.calls and not fake.prepared and not c.app.credentials.lookups
    reply = configure(c, mode)
    req = c.expected()
    run = c.send("run.start", **req)
    root = c.wait(run["run"])["r0"]
    assert c.send("run.start", **req) == run
    assert root["payload"] == disabled["payload"] and c.selections() == COMPLETE
    assert len(fake.calls) == len(fake.prepared) == 1 and c.app.credentials.lookups == [
        reply["credential_name"]
    ]
    url, headers, body = fake.calls[0]
    assert url == reply["connection"]["endpoint"]
    assert headers["Authorization"] == "Bearer " + SECRET
    prompt = json.loads(body)
    assert set(prompt) == {
        "model",
        "messages",
        "temperature",
        "max_tokens",
        "response_format",
        "stream",
    }
    assert prompt["model"] == "fixture-v1" and not prompt["stream"]
    assert all(
        token not in body.decode()
        for token in (
            SECRET,
            "PRISM",
            "F-CALL",
            "GLOW-A",
            "blink",
            "说明",
            "工程师",
            "H_PRIVATE",
            "sha256:",
            ".xlsx",
            str(c.home),
        )
    )
    for item in json.loads(prompt["messages"][1]["content"]):
        assert set(item) == {"candidate", "eligible", "checks"}
        assert type(item["eligible"]) is bool and item["candidate"].startswith("C")
        assert all(
            e.startswith("E") and state in {"PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"}
            for e, state in item["checks"]
        )
    meta = trace(c)
    assert meta["effective"] == meta["intended"] == mode and meta["dispatches"] == 1
    assert meta["elapsed_ms"] >= 0 and len(meta["comparisons"]) == 18
    [pin] = c.rows("trace", target="manifest")
    assert pin["connection"]["limits"]["calls"] == 1 and pin["connection"]["prompt"]
    c.mutate("connection.set", mode="disabled")
    c.reopen()
    c.confirm(root)
    review.current(c.app.store)
    assert len(fake.calls) == 1 and trace(c) == meta
    assert_secret_absent(c)


@pytest.mark.parametrize(
    "failure,reason",
    [
        ("timeout", "TIMEOUT"),
        ("redirect", "REDIRECT"),
        ("refusal", "PROVIDER_REFUSED"),
        ("invalid", "INVALID_RESPONSE"),
        ("not-json", "INVALID_RESPONSE"),
        ("huge", "RESPONSE_LIMIT"),
        ("invent", "INVALID_COVERAGE"),
        ("omit", "INVALID_COVERAGE"),
        ("duplicate", "INVALID_COVERAGE"),
        ("forbidden", "INVALID_RESPONSE"),
        ("flip", "UNSUPPORTED_PROPOSAL"),
        ("error", "UNAVAILABLE"),
    ],
)
def test_fallback_keeps_matched_disabled_decision_and_no_second_attempt(bound, failure, reason):
    c = bound
    baseline = c.run()
    fake = instrument(c, failure)
    configure(c)
    root = c.run()
    meta = trace(c)
    assert meta["intended"] == "external" and meta["effective"] == "disabled"
    assert meta["fallback"] == reason and not meta["comparisons"]
    assert meta["dispatches"] == len(fake.calls) == 1
    assert meta["uncertain"] == (failure in {"timeout", "error"})
    assert root["payload"] == baseline["payload"] and c.selections() == COMPLETE
    assert root["eligible"] == baseline["eligible"]
    c.confirm(root)
    assert len(fake.calls) == 1
    assert_secret_absent(c)


@pytest.mark.parametrize(
    "options,secret,reason",
    [
        ({"allow_redacted": False}, SECRET, "REDACTION_DENIED"),
        ({}, None, "CREDENTIAL_UNAVAILABLE"),
        ({}, "invalid\nvalue", "CREDENTIAL_UNAVAILABLE"),
        ({"credential_ref": None}, SECRET, "CREDENTIAL_UNAVAILABLE"),
    ],
)
def test_missing_policy_or_secret_prohibits_network(bound, options, secret, reason):
    c = bound
    fake = instrument(c, secret=secret)
    configure(c, **options)
    c.run()
    assert trace(c)["fallback"] == reason and trace(c)["dispatches"] == 0
    assert not fake.prepared and not fake.calls
    assert_secret_absent(c)


def test_over_budget_no_send_or_credential_read(bound, monkeypatch):
    c = bound
    fake = instrument(c)
    configure(c)
    monkeypatch.setitem(advice.LIMITS, "checks", 1)
    c.run()
    assert trace(c)["fallback"] == "REDACTION_LIMIT"
    assert not fake.prepared and not fake.calls and not c.app.credentials.lookups


@pytest.mark.parametrize(
    "mode,url",
    [
        ("external", "http://provider.example.org"),
        ("external", "https://127.0.0.1"),
        ("external", "https://169.254.169.254"),
        ("intranet", "https://8.8.8.8"),
        ("external", "https://[::1]"),
        ("external", "https://host:0"),
        ("external", "https://secret@provider.example.org"),
        ("intranet", "https://name.internal/v1?token=bad"),
        ("external", "https://a.invalid/other"),
    ],
)
def test_refuse_unpinned_destinations(mode, url):
    with pytest.raises(Fault):
        provider.endpoint(url, mode)


def test_reject_mixed_dns_results_before_any_post(monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (2, 1, 6, "", ("8.8.8.8", 443)),
            (2, 1, 6, "", ("127.0.0.1", 443)),
        ],
    )
    for mode in ("external", "intranet"):
        with pytest.raises(Fault, match="NETWORK_MISMATCH"):
            provider.resolve({"endpoint": EXTERNAL, "mode": mode})


@pytest.mark.parametrize("action", ["cancel", "change"])
def test_while_provider_is_pending_status_and_cancellation_still_work(bound, action):
    c = bound
    fake = instrument(c, "wait")
    configure(c)
    run = c.mutate("run.start")["run"]
    try:
        assert fake.entered.wait(50)
        assert c.send("run.status", run=run)["stage"] == "advice"
        if action == "cancel":
            c.mutate("run.cancel", run=run)
        else:
            c.mutate("connection.set", mode="disabled")
    finally:
        fake.release.set()
    if action == "cancel":
        assert c.wait(run)["status"] == "cancelled" and not c.rows("revisions")
        assert not c.reopen()["revision"]
    else:
        result = c.wait(run)
        assert trace(c)["fallback"] == "SETTINGS_CHANGED" and not trace(c)["comparisons"]
        assert c.confirm(result["r0"])
    assert len(fake.calls) == 1


def test_uncertain_dispatch_after_restart_is_not_repeated(bound):
    c = bound
    fake = instrument(c)
    configure(c)
    entered, proceed = Event(), Event()

    def interrupt(where):
        if where == "after_dispatch":
            entered.set()
            assert proceed.wait(60)

    c.app.store.inject = interrupt
    run = c.mutate("run.start")["run"]
    try:
        assert entered.wait(60) and len(fake.calls) == 1
        c.reopen()
        assert c.wait(run)["status"] == "interrupted"
    finally:
        proceed.set()
    c.mutate("run.resume", run=run)
    root = c.wait(run)["r0"]
    assert trace(c)["fallback"] == "DISPATCH_UNCERTAIN" and trace(c)["uncertain"]
    assert c.selections() == COMPLETE and len(c.rows("revisions")) == 1
    assert c.confirm(root)
    assert len(fake.prepared) == len(fake.calls) == 1


def test_failed_transport_cannot_change_disabled_blockers(released, prism):
    c = released
    c.bind(prism, "conflict")
    c.run()
    issues = c.rows("issues")
    instrument(c, "timeout")
    configure(c)
    result = c.run()
    assert not result["eligible"] and not c.selections()
    assert c.rows("issues") == issues
    assert trace(c)["effective"] == "disabled"


def test_no_proxy_or_redirect_and_one_pinned_peer(monkeypatch):
    from io import BytesIO
    from urllib.parse import urlsplit

    class Peer:
        def __init__(self):
            self.sent = []

        def sendall(self, data):
            self.sent.append(bytes(data))

        def makefile(self, *args):
            return BytesIO(
                b"HTTP/1.1 307 Redirect\r\nLocation: https://other.example.org/\r\n"
                b"Content-Length: 0\r\n\r\n"
            )

        def close(self):
            pass

    peer = Peer()
    peers = []

    def connect(address, timeout):
        peers.append(address)
        return peer

    monkeypatch.setenv("HTTP_PROXY", "http://nonexistent.example.org")
    monkeypatch.setenv("HTTPS_PROXY", "http://nonexistent.example.org")
    monkeypatch.setattr(socket, "create_connection", connect)
    status, raw = provider.Direct().send(
        (urlsplit(INTRANET + "/chat/completions"), 50123, "127.0.0.1"),
        {},
        b"{}",
        authorize=lambda: None,
    )
    assert peers == [("127.0.0.1", 50123)] and status == 307 and not raw
    assert peer.sent[0].startswith(b"POST /v1/chat/completions HTTP/")


def test_untrusted_project_settings_are_revalidated_before_run(bound):
    c = bound
    fake = instrument(c)
    original = configure(c)["connection"]
    for edit in (
        {"allow_redacted": "false"},
        {"untrusted": True},
        {"model": "../../input"},
        {"endpoint": "https://127.0.0.1"},
        {"version": None},
    ):
        data = canonical_json(original | edit).decode()
        c.app.store.db.execute("UPDATE project SET connection=?", (data,))
        with pytest.raises(Fault, match="INVALID_CONNECTION|NETWORK_MISMATCH|INVALID_MODEL"):
            c.mutate("run.start")
    assert not c.rows("runs")
    assert not fake.prepared and not fake.calls and not c.app.credentials.lookups
    c.mutate("connection.set", mode="disabled")


def test_secret_shaped_values_and_paths_are_not_valid_references_or_models(bound):
    c = bound
    fake = instrument(c)
    for edit in (
        {"credential_ref": "sk-synthetic"},
        {"model": "sk-synthetic"},
        {"model": "C:/local"},
    ):
        with pytest.raises(Fault, match="INVALID_CREDENTIAL_REF|INVALID_MODEL"):
            configure(c, **edit)
    assert c.state["connection"] == {"mode": "disabled"}
    assert not fake.prepared and not fake.calls and not c.app.credentials.lookups


def test_restored_project_does_not_authorize_network_and_history_replays(bound, tmp_path):
    c = bound
    fake = instrument(c)
    configure(c)
    c.confirm(c.run())
    meta = trace(c)
    path = c.backup(tmp_path)
    c.send("project.restore", key="copy", handle=c.pick(path, "restore"))
    assert c.state["connection"] == {"mode": "disabled"}
    assert trace(c) == meta
    review.current(c.app.store)
    c.run()
    assert trace(c)["intended"] == "disabled"
    assert len(fake.prepared) == len(fake.calls) == 1
    assert_secret_absent(c)


def test_resume_after_a_complete_dispatch_reuses_the_verified_receipt(bound):
    c = bound
    fake = instrument(c)
    configure(c)
    entered, proceed = Event(), Event()

    def interrupt(where):
        if where == "run_saving":
            entered.set()
            assert proceed.wait(60)

    c.app.store.inject = interrupt
    run = c.mutate("run.start")["run"]
    try:
        assert entered.wait(60) and len(fake.calls) == 1
        c.reopen()
        assert c.wait(run)["status"] == "interrupted"
    finally:
        proceed.set()
    c.mutate("run.resume", run=run)
    assert c.confirm(c.wait(run)["r0"])
    assert len(fake.calls) == len(fake.prepared) == len(c.app.credentials.lookups) == 1
    assert trace(c)["effective"] == "external" and len(c.rows("revisions")) == 1


def test_a_slow_connect_cannot_dispatch_after_a_settings_roundtrip(bound, monkeypatch):
    c = bound
    fake = instrument(c)
    configure(c)
    start = fake.send

    def delayed(*args, **kwargs):
        fake.entered.set()
        assert fake.release.wait(30)
        return start(*args, **kwargs)

    monkeypatch.setattr(fake, "send", delayed)
    run = c.mutate("run.start")["run"]
    try:
        assert fake.entered.wait(50)
        c.mutate("connection.set", mode="disabled")
        configure(c)
    finally:
        fake.release.set()
    assert c.confirm(c.wait(run)["r0"])
    assert not fake.calls and not trace(c)["dispatches"]
    assert trace(c)["fallback"] == "SETTINGS_CHANGED"


def test_slow_name_resolution_cannot_start_a_late_request(bound, monkeypatch):
    c = bound
    fake = instrument(c)
    configure(c)
    monkeypatch.setattr(provider, "TIMEOUT", 0.1)

    def slow(config):
        fake.entered.set()
        assert fake.release.wait(30)
        return config["endpoint"]

    monkeypatch.setattr(fake, "prepare", slow)
    try:
        root = c.run()
        assert fake.entered.is_set()
    finally:
        fake.release.set()
    assert not fake.calls and not trace(c)["dispatches"]
    assert trace(c)["fallback"] == "UNAVAILABLE"
    c.confirm(root)


def test_protocol_pin_rejects_undeclared_model_or_limit_changes():
    key = "sha256:" + "a" * 64
    current = advice.profile(
        {
            "mode": "external",
            "endpoint": EXTERNAL,
            "credential_ref": "projectA",
            "allow_redacted": True,
            "model": "fixture-v1",
            "version": key,
        }
    )
    for edit in (
        {"other": True},
        {"limits": {"calls": 100}},
        {"adapter": "other"},
        {"prompt": key},
    ):
        with pytest.raises(Fault, match="INVALID_CONNECTION"):
            advice.verify_pin(current | edit)
