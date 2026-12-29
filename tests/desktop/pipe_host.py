"""A disposable test parent for the production worker. No HTTP server or native dialog."""

import os
import secrets
import subprocess
import sys

from busconfig.desktop.boundary import Fault, milliseconds
from busconfig.desktop.commands import MAX_BATCH, MAX_FRAME, Response
from busconfig.desktop.protocol import frame, read_frame
from busconfig.domain.serialization import canonical_json
from tests.desktop.helpers import Client

# Only this test parent can install a crash injection point. There is no debug op.
INJECTED = """
import os, sys
from pathlib import Path
from busconfig.desktop.application import Workstation
from busconfig.desktop.boundary import Grants
from busconfig.desktop.protocol import Session

class Crashing(Session):
    def execute(self, request):
        self.op = request.body.op
        return super().execute(request)

def inject(point):
    if session.op == sys.argv[1] and point == sys.argv[2]:
        os._exit(86)

grants=Grants()
app=Workstation(Path(os.environ["BUSCONFIG_WORKSTATION_HOME"]),grants,inject=inject)
session=Crashing(app,grants=grants)
session.serve(sys.stdin.buffer,sys.stdout.buffer)
"""


class Pipe(Client):
    def __init__(self, root):
        self.root = root
        self.home = root / "本机 项目"
        self.child = None
        self.operations = []
        self.pending = None

    def worker_command(self, crash):
        return ["-m", "busconfig.desktop"] if not crash else ["-c", INJECTED, *crash]

    def start(self, crash=None):
        self.stop()
        command = self.worker_command(crash)
        self.child = subprocess.Popen(
            [sys.executable, "-I", "-B", *command],
            env={**os.environ, "BUSCONFIG_WORKSTATION_HOME": str(self.home)},
            cwd=self.root,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return self.send("hello", frame=MAX_FRAME, batch=MAX_BATCH)

    def send(self, op, **params):
        child = self.child
        if not child or child.poll() is not None:
            raise Fault("DISCONNECTED")
        key = secrets.token_hex(8)
        self.operations.append(op)
        if op == "read":
            self.operations.extend(q["resource"] for q in params["queries"])
        request = {
            "id": key,
            "v": 1,
            "expires": milliseconds() + 120000,
            "body": {"op": op, **params},
        }
        try:
            child.stdin.write(frame(canonical_json(request)))
            child.stdin.flush()
            response = Response.model_validate_json(read_frame(child.stdout))
        except (EOFError, BrokenPipeError) as exc:
            assert child.wait(timeout=10) == 86
            self.pending = params.get("key")
            raise Fault("DISCONNECTED") from exc
        assert response.id == key
        if response.error:
            raise Fault(response.error)
        return response.result

    def stop(self):
        child = self.child
        if child:
            try:
                child.stdin.close()
                assert child.wait(timeout=10) in (0, 86) and not child.stderr.read()
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
                child.stdout.close()
                child.stderr.close()
                self.child = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *_):
        self.stop()
