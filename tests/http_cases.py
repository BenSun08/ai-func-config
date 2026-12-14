"""Synthetic API fixtures. Bind a temporary socket before starting the server."""

import json
import secrets
import socket
import threading
import time
from contextlib import contextmanager

import httpx
import uvicorn

from busconfig.api.app import create_app
from busconfig.api.auth import Accounts
from busconfig.persistence.repository import PostgresRepository
from busconfig.workflow.files import BlobStore
from busconfig.workflow.runner import Runner

ROLES = ("viewer", "editor", "reviewer")


@contextmanager
def local_server(app):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            access_log=False,
            log_level="error",
            loop="asyncio",
            proxy_headers=False,
            ws="none",
            timeout_graceful_shutdown=5,
        )
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            end = time.monotonic() + 20
            while not server.started:
                assert thread.is_alive() and time.monotonic() < end
                time.sleep(0.01)
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=12)
            assert not thread.is_alive()


class Session:
    def __init__(self, db, root):
        self.tokens = {role: secrets.token_hex(24) for role in ROLES}
        self.runner = Runner(PostgresRepository(db), BlobStore(root))
        self.app = create_app(self.runner, Accounts(self.tokens))
        self.client = None

    def headers(self, key=None, role="reviewer"):
        headers = {"Authorization": "Bearer " + self.tokens[role]}
        if key is not None:
            headers["Idempotency-Key"] = key
        return headers

    def request(self, method, path, status=200, *, key=None, role="reviewer", **kw):
        response = self.client.request(method, path, headers=self.headers(key, role), **kw)
        assert response.status_code == status, (response.status_code, response.text[:300])
        return response.json()

    def post(self, path, key, data=None, status=200, **kw):
        return self.request("POST", path, status, key=key, json=data, **kw)

    def get(self, path, status=200, **kw):
        return self.request("GET", path, status, **kw)

    def drain(self, run_id):
        for _ in range(12):
            if not self.runner.run_once():
                return self.get("/runs/" + run_id)
        raise AssertionError("Worker did not drain")


@contextmanager
def with_server(session):
    with (
        local_server(session.app) as url,
        httpx.Client(base_url=url, timeout=45, trust_env=False) as client,
    ):
        session.client = client
        session.url = url
        yield session


def knowledge_files(bundle):
    folder = bundle / "knowledge"
    inputs = json.loads((folder / "knowledge-inputs.json").read_bytes())
    names = ["knowledge-inputs.json", "library-layout.json"]
    names.extend(
        inputs[key]["original_path"]
        for key in ("library", "attributes", "experience", "compositions")
    )
    return [("files", (name, (folder / name).read_bytes())) for name in names]


def upload_items(bundle, name, *, generation=0, revision=None):
    parts = []
    for record in json.loads((bundle / "manifest.json").read_bytes())["files"]:
        if not record["path"].startswith("orders/" + name + "/"):
            continue
        path = bundle / record["path"]
        parts.append((record["role"], ("合成记录 · " + path.name, path.read_bytes())))
    meta = dict(
        expected_generation=generation,
        expected_decision_revision_id=revision,
        revisions={
            rec["role"]: rec["business_revision"]
            for rec in json.loads((bundle / "manifest.json").read_bytes())["files"]
            if rec["path"].startswith("orders/" + name + "/")
        },
    )
    return dict(files=parts, data={"metadata": json.dumps(meta, ensure_ascii=False)})
