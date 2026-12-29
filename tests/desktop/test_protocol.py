import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from busconfig.desktop import SYSTEMS
from busconfig.desktop.boundary import Fault, Grants, milliseconds
from busconfig.desktop.commands import MAX_BATCH, MAX_FRAME, Request, Response
from busconfig.desktop.protocol import PREFIX, Session, frame, read_frame
from busconfig.domain.serialization import canonical_json

HELLO = {"op": "hello", "frame": MAX_FRAME, "batch": MAX_BATCH}


def message(body, **changes):
    return canonical_json(
        {"v": 1, "id": "req-1", "expires": milliseconds() + 30000, "body": body} | changes
    )


def worker():
    return [sys.executable, "-I", "-m", "busconfig.desktop"]


def test_child_uses_one_process_and_batches_requests(tmp_path):
    with subprocess.Popen(
        worker(),
        cwd=tmp_path,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as child:
        try:

            def send(body, **kw):
                data = frame(message(body, **kw))
                for i in range(0, len(data), 3):
                    child.stdin.write(data[i : i + 3])
                    child.stdin.flush()
                reply = Response.model_validate_json(read_frame(child.stdout))
                assert reply.id == kw.get("id", "req-1")
                return reply

            health = {"op": "health"}
            assert send(health).error == "HELLO_REQUIRED"
            assert send(HELLO, v=2).error == "VERSION_MISMATCH"
            assert send(HELLO, id="a").result["version"] == 1
            assert send(HELLO).error == "ALREADY_CONNECTED"
            assert send(health, expires=1).error == "DEADLINE"
            assert send({"op": "unknown", "text": "sensitive"}).error == "INVALID_REQUEST"
            response = send(
                {
                    "op": "read",
                    "queries": [
                        {"resource": "systems", "limit": 4},
                        {"resource": "systems", "cursor": 4},
                    ],
                },
                id="b",
            )
            first, last = response.result["pages"]
            assert first["total"] == 9 and first["next_cursor"] == 4
            assert last["next_cursor"] is None
            assert tuple(row["name"] for row in first["rows"] + last["rows"]) == SYSTEMS
            assert send(health, id="c").result["ready"]
            assert child.poll() is None
            child.stdin.close()
            assert child.wait(timeout=5) == 0
            assert not child.stderr.read()
        finally:
            if child.poll() is None:
                child.kill()


@pytest.mark.parametrize(
    "end",
    [
        PREFIX.pack(0),
        PREFIX.pack(MAX_FRAME + 1),
        b"\x00\x00",
        PREFIX.pack(99) + b"truncated",
        frame(b"{" * 1025),
    ],
)
def test_fatal_frame_terminates_without_response(tmp_path, end):
    child = subprocess.run(
        worker(),
        cwd=tmp_path,
        input=frame(message(HELLO | {"frame": 1024})) + end,
        capture_output=True,
        timeout=10,
    )
    stream = io.BytesIO(child.stdout)
    assert json.loads(read_frame(stream))["result"]["frame"] == 1024
    assert stream.read() == child.stderr == b"" and child.returncode == 0


@pytest.mark.parametrize(
    "raw",
    [
        b'{"v":1,"id":"ok","v":1}',
        b'{"v":1,"body":{"op":"hello","op":"read"}}',
        b'{"v":1,"body":NaN}',
        b"\xff",
        b'"data"',
        b'["private"]',
        b"[" * 1200 + b"]" * 1200,
        b'{"v":1,"id":"bad/name"}',
        message(HELLO | {"batch": MAX_BATCH + 1}),
        message(HELLO | {"frame": MAX_FRAME + 1}),
        message(HELLO | {"extra": "private"}),
        message(HELLO | {"batch": True}),
    ],
)
def test_ambiguous_or_malformed_request_cannot_connect(raw):
    session = Session()
    reply = session.reply(raw)
    assert json.loads(reply)["error"] == "INVALID_REQUEST"
    assert b"private" not in reply
    assert not session.ready


class FakeApp:
    def __init__(self):
        self.calls = 0
        self.time = 500

    def execute(self, command, check):
        self.time += 2
        check()
        self.calls += 1
        self.time += 5
        return {"ok": True}

    def read(self, query):
        return [{"data": "private" * 1024}]

    def close(self):
        pass


def test_time_check_before_commit_and_late_response():
    app = FakeApp()
    session = Session(app, clock=lambda: app.time)

    def ask(body, expires):
        return json.loads(session.reply(message(body, expires=expires)))

    create = {"op": "project.create", "name": "Demo", "actor": "Example", "key": "once"}
    assert ask(HELLO | {"frame": 1024, "batch": 1}, 600)["result"]["batch"] == 1
    assert ask(create, 300501)["error"] == "INVALID_DEADLINE"
    assert ask(create, 502)["error"] == "DEADLINE" and app.calls == 0
    assert ask(create, 506)["error"] == "DEADLINE" and app.calls == 1
    assert ask(create, 600)["result"]["ok"]
    read = {"op": "read", "queries": [{"resource": "projects"}]}
    assert ask(read, 600)["error"] == "RESPONSE_LIMIT"
    assert ask(read | {"queries": read["queries"] * 2}, 600)["error"] == "BATCH_LIMIT"
    assert ask({"op": "order.bind"}, 600)["error"] == "INVALID_REQUEST"
    assert app.calls == 2


def test_permission_expiry_scope_and_close(tmp_path):
    grants = Grants(clock=lambda: grants.now)
    grants.now = 1
    session = Session(grants=grants)
    session.execute(Request.model_validate_json(message(HELLO)))
    path = tmp_path / "示例 1.xlsx"
    request = message({"op": "host.grant", "path": str(path), "purpose": "logic"})
    handle = json.loads(session.reply(request))["result"]["handle"]
    assert grants.resolve(handle, "logic") == path
    with pytest.raises(Fault, match="INVALID_GRANT"):
        grants.resolve(handle, "reference")
    with pytest.raises(Fault, match="INVALID_PATH"):
        grants.issue(Path("../private"), "logic")
    grants.now += 900_000
    with pytest.raises(Fault, match="INVALID_GRANT"):
        grants.resolve(handle, "logic")
    handle = grants.issue(path, "logic")
    session.reply(message({"op": "project.close"}))
    with pytest.raises(Fault, match="INVALID_GRANT"):
        grants.resolve(handle, "logic")


def test_runtime_imports_no_service_or_evaluation_code():
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
import sys
from busconfig.desktop.__main__ import main
assert not set(sys.modules).intersection({'evals', 'psycopg', 'uvicorn', 'fastapi'})
""",
        ],
        timeout=10,
    )
    assert result.returncode == 0


def test_shared_window_frames_and_window_permissions():
    root = Path(__file__).resolve().parents[2] / "desktop"
    cases = json.loads((root / "tests/wire.json").read_bytes())
    session = Session()
    assert session.reply(message(HELLO))
    for case in cases:
        reply = Response.model_validate_json(session.reply(message(case["body"])))
        assert reply.error == case.get("error")
        assert reply.result == case.get("result")
    config = json.loads((root / "src-tauri/tauri.conf.json").read_bytes())
    security = config["app"]["security"]
    assert config["build"] == {"frontendDist": "../ui"}
    assert security["capabilities"] == ["workstation"]
    acl = json.loads((root / "src-tauri/capabilities/workstation.json").read_bytes())
    assert acl["local"] and "remote" not in acl and acl["windows"] == ["main"]
    assert set(acl["permissions"]) == {"allow-exchange", "allow-pick", "allow-reconnect"}
    assert "default-src 'none'" in security["csp"]
    assert "connect-src ipc: http://ipc.localhost" in security["csp"].split("; ")
    assert "unsafe-" not in security["csp"] and "*" not in security["csp"]
