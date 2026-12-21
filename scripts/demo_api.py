"""Bounded loopback client and native file intake for the synthetic Mica demonstration."""

import hashlib
import json
import re
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx

from busconfig.domain.serialization import canonical_hash, canonical_json, validate_domain_json

KNOWLEDGE = (
    "knowledge-inputs.json",
    "library-layout.json",
    "reviewed-attributes.xlsx",
    "reviewed-experience.xlsx",
    "function-library.docx",
    "composition_templates.yaml",
)
ORDERS = {
    "E01": ("M31-r1", ("logic",)),
    "M35-r1": ("M35-r1", ("logic",)),
    "E19": ("Mica-dispute-r1", ("logic", "pins")),
    "review-tag": ("Mica-review-tag-R1", ("logic", "trim")),
}
MAX_BYTES = 8 * 1024 * 1024


class SmokeFailure(Exception):
    """Safe operator diagnostic. Never include source, credential or server content."""


def require(condition, message):
    if not condition:
        raise SmokeFailure(message)


def require_fields(record, **expected):
    for field, value in expected.items():
        # bool, int and float compare equal in Python, but are distinct in the API.
        require(
            field in record and canonical_json(record[field]) == canonical_json(value),
            f"unexpected or missing field {field}",
        )


def identity(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][\w.-]{0,159}", value, re.ASCII),
        "invalid API identifier",
    )
    return value


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def json_object(data):
    validate_domain_json(data)
    result = json.loads(data)
    require(isinstance(result, dict), "expected a JSON object")
    return result


def read_file(path: Path, limit=MAX_BYTES):
    require(not path.is_symlink() and path.is_file(), "missing or invalid input file")
    with path.open("rb") as source:
        data = source.read(limit + 1)
    require(0 < len(data) <= limit, "empty or oversized input file")
    return data


class Api:
    def __init__(self, client):
        self.client = client

    def request(self, method, path, status=200, *, key=None, download=False, **kwargs):
        headers = {} if method == "GET" else {"Idempotency-Key": key or uuid4().hex}
        channel = path.split("/")[1]
        with self.client.stream(method, path, headers=headers, **kwargs) as response:
            require(
                response.status_code == status,
                f"{method} {channel} returned HTTP {response.status_code}, expected {status}",
            )
            body = bytearray()
            for chunk in response.iter_bytes():
                require(len(body) + len(chunk) <= MAX_BYTES, "oversized API response")
                body.extend(chunk)
            if download:
                require(
                    response.headers.get("X-Export-Current") == "true",
                    "expected the current signed workbook",
                )
                require(
                    response.headers.get("etag") == f'"{digest(body)}"', "invalid workbook ETag"
                )
                return bytes(body)
            return json_object(body)

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, body, status=200, **kwargs):
        return self.request("POST", path, status, json=body, **kwargs)

    def wait(self, path, terminal, *, seconds=180):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            item = self.get(path)
            if time.monotonic() > deadline:
                break
            if item["status"] == terminal:
                return item
            require(item["status"] in ("QUEUED", "RUNNING"), "unexpected terminal state")
            time.sleep(0.4)
        raise SmokeFailure("worker timeout")


@contextmanager
def reviewer(url: str, token_file: Path):
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/?", url)
    require(match and int(match[1]) <= 65535, "use a loopback URL with an explicit port")
    token = read_file(token_file, 258).removesuffix(b"\n").removesuffix(b"\r")
    require(re.fullmatch(rb"[A-Za-z0-9._~-]{32,256}", token), "invalid reviewer token file")
    with httpx.Client(
        base_url=url,
        follow_redirects=False,
        trust_env=False,
        timeout=httpx.Timeout(60, connect=5),
        limits=httpx.Limits(keepalive_expiry=2),
    ) as client:
        api = Api(client)
        for path in ("/health/live", "/health/ready"):
            require_fields(api.get(path), status="ok")
        require_fields(api.request("GET", "/session", 401), code="UNAUTHORIZED")
        client.headers["Authorization"] = "Bearer " + token.decode("ascii")
        require_fields(api.get("/session"), role="reviewer")
        yield api


def read_demo(root: Path):
    """Select only the six staged knowledge inputs and the four documented orders."""
    require(not root.is_symlink(), "invalid demo directory")
    inventory = json_object(read_file(root / "manifest.json"))["files"]
    files = {entry["path"]: entry for entry in inventory}
    require(len(files) == len(inventory), "duplicate demo file")
    for folder in ("orders", "upload-knowledge"):
        require(not (root / folder).is_symlink(), "invalid demo directory")

    def checked(name, actual):
        data = read_file(actual)
        require_fields(files[name], sha256=hashlib.sha256(data).hexdigest())
        return data

    knowledge = {
        name: checked("knowledge/" + name, root / "upload-knowledge" / name) for name in KNOWLEDGE
    }
    orders = {}
    for name, (revision, roles) in ORDERS.items():
        prefix = f"orders/{name}/"
        require(not (root / prefix).is_symlink(), "invalid order directory")
        require(
            {p for p in files if p.startswith(prefix)} == {prefix + r + ".xlsx" for r in roles},
            "unexpected order source inventory",
        )
        orders[name] = {}
        for role in roles:
            path = prefix + role + ".xlsx"
            require_fields(files[path], role=role, business_revision=revision)
            orders[name][role] = checked(path, root / path)
    return knowledge, orders


def release(api: Api, files):
    hashes = {name: digest(content) for name, content in files.items()}
    # Replaying the demonstration may reuse the immutable release, never the orders.
    key = canonical_hash(hashes)
    draft = api.request(
        "POST",
        "/knowledge/imports",
        201,
        key="import-" + key,
        files=[("files", (name, data)) for name, data in files.items()],
    )
    require_fields(draft, inventory=hashes, issues=[], releasable=True, actor="reviewer")
    require(
        len(set(draft["functions"])) == 5 and len(draft["configurations"]) == 13,
        "unexpected synthetic catalog",
    )
    release = api.post(
        "/knowledge/releases",
        dict(
            import_id=draft["import_id"],
            knowledge_snapshot_id=draft["snapshot_id"],
            reason="Reviewed synthetic Mica demonstration catalog",
        ),
        201,
        key="release-" + key,
    )
    require_fields(
        release, reviewer="reviewer", import_id=draft["import_id"], snapshot_id=draft["snapshot_id"]
    )
    return draft


def start(api: Api, order_id, pin, name, inputs):
    created = api.post(
        "/orders",
        dict(
            schema_version="1.0",
            order_id=order_id,
            knowledge_snapshot_id=pin,
            context={"signal_ids": []},
        ),
        201,
    )
    require_fields(created, order_id=order_id, input_generation=0)
    path = "/orders/" + order_id
    revision, roles = ORDERS[name]
    metadata = dict(
        expected_generation=0,
        expected_decision_revision_id=None,
        revisions=dict.fromkeys(roles, revision),
    )
    receipt = api.request(
        "POST",
        path + "/documents",
        201,
        files=[(r, (r + ".xlsx", data)) for r, data in inputs.items()],
        data={"metadata": json.dumps(metadata)},
    )
    require_fields(receipt, order_id=order_id, input_generation=1, decision_revision_id=None)
    preview = api.get(path + "/imports/" + identity(receipt["import_id"]))
    require_fields(
        preview,
        order_id=order_id,
        input_generation=1,
        import_id=receipt["import_id"],
        snapshot_id=receipt["snapshot_id"],
        complete=True,
        knowledge_snapshot_id=pin,
    )
    docs = preview["documents"]
    require(
        len(docs) == len(roles) and {d["role"] for d in docs} == set(roles),
        "wrong uploaded document roles",
    )
    for doc in docs:
        require_fields(doc, business_revision=revision, byte_hash=digest(inputs[doc["role"]]))

    run = api.post(
        path + "/runs",
        dict(
            expected_generation=1,
            expected_decision_revision_id=None,
            knowledge_snapshot_id=pin,
            policy="function",
        ),
        202,
    )
    require_fields(run, model_pin=None, order_id=order_id, knowledge_snapshot_id=pin)
    result = api.wait("/runs/" + identity(run["run_id"]), "WAITING_REVIEW")
    require_fields(
        result,
        run_id=run["run_id"],
        order_id=order_id,
        knowledge_snapshot_id=pin,
        input_generation=1,
        model_pin=None,
        model_failures=0,
        model_error_code=None,
        search_limits=0,
        error_code=None,
    )
    attempts = result["attempts"]
    require(
        [a["stage"] for a in attempts] == ["INGEST", "ASSESS", "PLAN", "VALIDATE"],
        "unexpected processing stages",
    )
    for attempt in attempts:
        require_fields(attempt, outcome="SUCCEEDED", error_code=None)
    decision = api.get("/decisions/" + identity(result["result_revision_id"]))
    require_fields(
        decision,
        decision_revision_id=result["result_revision_id"],
        current=True,
        state="DRAFT",
        approval=None,
        can_approve=False,
        approval_eligible=False,
        order_id=order_id,
        input_generation=1,
        knowledge_snapshot_id=pin,
        documents=docs,
        parent_revision_id=None,
    )
    return result, decision
