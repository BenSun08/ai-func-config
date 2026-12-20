"""The optional real-model restart drill must fail if any recovery proof is missing."""

import json
import os
import re
import stat
from contextlib import contextmanager
from copy import deepcopy
from http.client import RemoteDisconnected
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts import drill_relay, drill_worker
from scripts.release_files import ReleaseError


def attempts():
    return [
        dict(
            stage="INGEST",
            attempt_id="ingested",
            number=1,
            outcome="SUCCEEDED",
            input_hash="native",
            output_hash="source",
        ),
        dict(
            stage="ASSESS",
            attempt_id="early",
            number=1,
            outcome="EXPIRED",
            input_hash="assessment",
            output_hash=None,
        ),
        dict(
            stage="ASSESS",
            attempt_id="later",
            number=2,
            outcome="SUCCEEDED",
            input_hash="assessment",
            output_hash="stored",
        ),
        dict(
            stage="PLAN",
            attempt_id="planned",
            number=1,
            outcome="SUCCEEDED",
            input_hash="plan",
            output_hash="draft",
        ),
        dict(
            stage="VALIDATE",
            attempt_id="validated",
            number=1,
            outcome="SUCCEEDED",
            input_hash="proof",
            output_hash="validation",
        ),
    ]


def order(*ids):
    return dict(
        order_id="M4-case",
        input_generation=1,
        current_revision_id=ids[0],
        working_revision_id=ids[0],
        revisions=[{"decision_revision_id": v} for v in ids],
    )


def test_recovery_requires_distinct_attempt_and_one_published_revision():
    from scripts.drill_worker import verify_retry

    before, after = order("old"), order("new", "old")
    run = dict(
        run_id="run",
        order_id="M4-case",
        result_revision_id="new",
        status="WAITING_REVIEW",
        attempts=attempts(),
        model_pin="model",
    )
    active = deepcopy(run["attempts"][1])
    active["outcome"] = "RUNNING"
    verify_retry(before, after, run, active, orphan="private")
    verify_retry(before, after, run, active)
    for broken in (order("new", "extra", "old"), order("old"), order("other", "old")):
        with pytest.raises(ReleaseError):
            verify_retry(before, broken, run, active)
    for field, value in [
        ("attempt_id", "early"),
        ("input_hash", "changed"),
        ("stage", "INGEST"),
        ("number", 3),
        ("outcome", "FAILED"),
        ("output_hash", "private"),
    ]:
        other = deepcopy(run)
        other["attempts"][2][field] = value
        with pytest.raises(ReleaseError):
            verify_retry(before, after, other, active, orphan="private")
    other = deepcopy(run)
    other["attempts"][1]["output_hash"] = "leaked"
    with pytest.raises(ReleaseError):
        verify_retry(before, after, other, active)


def test_cancel_requires_actual_stale_response_and_unchanged_pointer():
    from scripts.drill_worker import verify_cancel

    current = order("old")
    late = dict(
        status="CANCELLED",
        result_revision_id=None,
        stale_responses=1,
        order_id="M4-case",
        attempts=attempts()[:2],
    )
    late["attempts"][1]["outcome"] = "CANCELLED"
    verify_cancel(current, current, late)
    for changed in ({"stale_responses": 0}, {"result_revision_id": "new"}, {"status": "FAILED"}):
        with pytest.raises(ReleaseError):
            verify_cancel(current, current, {**late, **changed})
    with pytest.raises(ReleaseError):
        verify_cancel(current, order("new", "old"), late)


def test_recorded_worker_drill_matches_real_lease_and_stop_receipts():
    from pathlib import Path

    from busconfig.models.endpoint import SERVED

    record = json.loads(Path("docs/examples/operations/worker-restart.json").read_bytes())
    assert record["schema"] == "busconfig-restart-v1" and record["provider"] == SERVED
    assert record["live"] == record["ready"] == 200 and record["stopped"]["status"] == "unavailable"
    approved = record["approved"]
    assert approved["approval"]["payload_hash"] == approved["payload_hash"]
    assert approved["approval"]["decision_revision_id"] == approved["revision_id"]
    assert approved["evidence_count"] and approved["file_hash"].startswith("sha256:")
    cases = record["cases"]
    assert set(cases) == {"cancel", "during_request", "after_checkpoint"}
    assert len({item["run_id"] for item in cases.values()}) == 3
    assert len({item["order_id"] for item in cases.values()}) == 1
    cancel = cases["cancel"]
    assert cancel["status"] == "CANCELLED" and cancel["revisions_added"] == 0
    assert cancel["previous"] == cancel["current"] and cancel["stale_responses"] == 1
    assert cases["during_request"]["previous"] == cancel["current"]
    assert cases["after_checkpoint"]["previous"] == cases["during_request"]["current"]
    for key, item in cases.items():
        assert min(item["provider"]["prompt_tokens"], item["provider"]["completion_tokens"]) > 0
        if key == "cancel":
            continue
        assert item["revisions_added"] == 1 and item["previous"] != item["current"]
        assert item["status"] == "WAITING_REVIEW" and item["seconds"] >= 180
        early, late = item["attempts"][1:3]
        assert early["stage"] == late["stage"] == "ASSESS"
        assert early["number"] == 1 and late["number"] == 2
        assert early["attempt_id"] != late["attempt_id"]
        assert early["input_hash"] == late["input_hash"]
        assert early["outcome"] == "EXPIRED" and early["output_hash"] is None
        assert late["outcome"] == "SUCCEEDED" and late["output_hash"]
        if key == "after_checkpoint":
            assert item["unattached"]["digest"] not in {r["output_hash"] for r in item["attempts"]}
        else:
            assert item["unattached"] is None


def relay_probe(monkeypatch, events, case):
    """A stopped upstream closes the accepted SSH stream before HTTP headers."""
    connection = Mock()
    unix = Mock()
    unix.recv.return_value = b""
    if case == "tunnel":
        unix.connect.side_effect = ConnectionRefusedError
    elif case == "timeout":
        unix.recv.side_effect = TimeoutError
        connection.getresponse.side_effect = TimeoutError
    elif case in ("interim", "partial"):
        unix.recv.return_value = b"H"
        connection.getresponse.side_effect = (
            RemoteDisconnected if case == "interim" else ConnectionResetError
        )
    elif case in ("up", "busy"):
        unix.recv.return_value = b"H"
        connection.getresponse.return_value.status = 200 if case == "up" else 503
        connection.getresponse.return_value.read.return_value = b'{"data":[{"id":"qwen-m2-abc"}]}'
    else:
        connection.getresponse.side_effect = RemoteDisconnected
    monkeypatch.setattr(drill_relay, "EVENTS", events)
    monkeypatch.setattr(drill_relay, "HTTPConnection", Mock(return_value=connection))
    monkeypatch.setattr(drill_relay, "socket", Mock(socket=Mock(return_value=unix)))
    handler = Mock(command="GET", path="/v1/models", headers={})
    drill_relay.Handler.forward(handler)
    unix.connect.assert_called_once_with("/provider.sock")
    if case == "up":
        handler.send_response.assert_called_once_with(200)
    elif case == "busy":
        handler.send_error.assert_called_once_with(502)


@pytest.mark.parametrize(
    "reply, expected",
    [
        (b"", b"closed\n"),
        (b"HTTP/1.1 100 Continue\r\nServer: Example\r\n\r\n", b"response\n"),
        (b"HTTP/1.1 503 Bu", b"response\n"),
    ],
)
def test_disconnect_after_any_upstream_bytes_is_not_a_stopped_provider(
    monkeypatch, tmp_path, reply, expected
):
    import socket

    client, server = socket.socketpair()
    with client, server:
        server.sendall(reply)
        server.shutdown(socket.SHUT_WR)
        models = tmp_path / "models"
        models.touch()
        monkeypatch.setattr(drill_relay, "EVENTS", tmp_path)
        # Use a connected pair for the forwarded stream and the real HTTP parser.
        peer = Mock(wraps=client)
        peer.connect = Mock()
        monkeypatch.setattr(
            drill_relay, "socket", Mock(socket=Mock(return_value=peer), MSG_PEEK=socket.MSG_PEEK)
        )
        handler = Mock(command="GET", path="/v1/models", headers={})
        drill_relay.Handler.forward(handler)
        assert models.read_bytes() == expected
        assert server.recv(4096).startswith(b"GET /v1/models HTTP/1.1")


@pytest.fixture
def simulated_drill(tmp_path, monkeypatch):
    """No containers, subprocesses, network, model or real delays."""
    folder = tmp_path / "drill"
    stop = folder / "stop-provider"
    exited = folder / "provider-exited"
    provider = Mock()
    provider.parent.stat.return_value = tmp_path.stat()
    info = SimpleNamespace(
        st_mode=stat.S_IFSOCK | 0o600, st_uid=os.getuid(), st_dev=1, st_ino=2, st_ctime_ns=3
    )
    provider.stat.return_value = provider.lstat.return_value = info
    target = SimpleNamespace(image="synthetic")
    trial = Mock(targets=[target])
    trial.create.return_value = target, {}
    build = dict(
        software={"model": {"weights": "sha256:abc"}},
        commit="synthetic",
        candidate=True,
        builds=2,
        image=target.image,
    )
    clock = 0
    events = None
    probes = []
    trace = []

    @contextmanager
    def relay(engine, worker, image, directory, path):
        nonlocal events
        assert path is provider and worker == "worker"
        directory.mkdir()
        events = directory
        try:
            yield
        finally:
            events = None
            trace.append("relay closed")

    def run(case):
        def sleep(seconds):
            nonlocal clock
            clock += seconds
            if not stop.exists() or os.path.lexists(exited) or case == "missing":
                return
            token = stop.read_bytes()
            assert re.fullmatch(rb"[0-9a-f]{32}\n", token)
            data = b"exited " + token
            if case == "wrong":
                data = b"exited wrong\n"
            if case == "extra":
                data += b"x"
            if case == "replaced":
                info.st_ino += 1
            if case in ("symlink", "hardlink"):
                other = folder / "other"
                other.write_bytes(data)
                other.chmod(0o600)
                if case == "symlink":
                    exited.symlink_to(other)
                else:
                    exited.hardlink_to(other)
            else:
                with exited.open("xb") as stream:
                    os.fchmod(stream.fileno(), 0o644 if case == "public" else 0o600)
                    stream.write(data)

        def serving(path):
            assert path is provider
            if stop.exists() and not probes:
                # The old drill accepted a single timeout while its relay was absent.
                probes.append("timeout")
                raise TimeoutError
            return [{"id": "qwen-m2-abc"}]

        def command(instance, action, *args):
            assert instance is target
            if action == "smoke":
                path = folder / "demo"
                path.mkdir()
                (path / "report.json").write_text('{"scenarios":{"E01":{}}}')
            if action == "health":
                trace.append(("health", bool(events)))
                return dict(live=200, ready=200)
            if action != "monitor":
                return
            before = not stop.exists()
            up = before or (case in ("timeout", "recovered") and len(probes) == 2)
            status = "identity_verified" if up else "unavailable"
            if before and case == "unverified":
                status = "unverified"
            if before and case == "preset":
                exited.touch()
            probes.append(status)
            trace.append((status, bool(events)))
            if events:
                event = "up" if up else case
                if case == "late_tunnel_loss" and len(probes) == 4:
                    event = "tunnel"
                relay_probe(monkeypatch, events, event)
            return dict(model=dict(mode="http", status=status, inference_calls=0))

        def readback(*_):
            trace.append(("readback", bool(events)))
            if case == "changed_download":
                raise ReleaseError("Signed download changed")
            return dict(revision_id="signed")

        trial.run.side_effect = command
        monkeypatch.setattr(drill_worker, "sleep", sleep)
        monkeypatch.setattr(drill_worker, "serving", serving)
        monkeypatch.setattr(drill_worker, "readback", readback)
        return drill_worker.drill(folder, tmp_path, provider, False)

    monkeypatch.setattr(drill_worker, "monotonic", lambda: clock)
    monkeypatch.setattr(drill_worker, "verify_bundle", Mock())
    monkeypatch.setattr(drill_worker, "_location", Mock())
    monkeypatch.setattr(drill_worker, "Exercise", Mock(return_value=trial))
    monkeypatch.setattr(drill_worker, "invoke", Mock(return_value=build))
    monkeypatch.setattr(drill_worker, "service_id", Mock(return_value="worker"))
    monkeypatch.setattr(drill_worker, "relay", relay)
    monkeypatch.setattr(drill_worker, "interrupt", lambda *args: dict(status=args[-1], seconds=1))
    monkeypatch.setattr(drill_worker, "discard", Mock())
    return run, folder, trace


@pytest.mark.parametrize(
    "case",
    [
        "timeout",
        "tunnel",
        "busy",
        "interim",
        "partial",
        "recovered",
        "missing",
        "preset",
        "wrong",
        "extra",
        "public",
        "symlink",
        "hardlink",
        "replaced",
        "unverified",
        "late_tunnel_loss",
        "changed_download",
    ],
)
def test_stop_requires_operator_and_repeated_outage_on_the_same_forward(simulated_drill, case):
    run, folder, trace = simulated_drill
    with pytest.raises(ReleaseError):
        run(case)
    assert not (folder / "restart.json").exists()
    assert trace[-1] == "relay closed"
    drill_worker.discard.assert_called_once()
    for key in ("cancel", "during_request", "after_checkpoint"):
        assert json.loads((folder / f"{key}.json").read_bytes())["status"] == key
    if case == "missing":
        assert 240 <= drill_worker.monotonic() < 241
    if case in ("preset", "unverified"):
        assert not (folder / "stop-provider").exists()
    if case == "recovered":
        assert trace[-2] == ("identity_verified", True)
    if case in ("late_tunnel_loss", "changed_download"):
        assert ("readback", True) in trace
    else:
        assert ("readback", True) not in trace


def test_confirmed_exit_checks_worker_before_and_after_readback(simulated_drill, capsys):
    run, folder, trace = simulated_drill
    result = run("confirmed")
    assert "--repeat" in drill_worker.invoke.call_args.args
    assert result["builds"] == 2
    assert json.loads((folder / "restart.json").read_bytes()) == result
    assert "Stop the dedicated local model now" in capsys.readouterr().err
    assert result["operator_confirmed_exit"] is True
    assert result["before_stop"]["status"] == "identity_verified"
    assert result["stopped"]["status"] == "unavailable"
    assert result["same_forward_socket"] is True and result["unavailable_probes"] == 3
    assert result["live"] == result["ready"] == 200
    assert result["approved"] == {"revision_id": "signed"}
    assert trace == [
        ("identity_verified", True),
        ("unavailable", True),
        ("unavailable", True),
        ("health", True),
        ("readback", True),
        ("unavailable", True),
        "relay closed",
    ]
