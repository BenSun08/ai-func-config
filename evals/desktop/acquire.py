"""Label-free first attempts. Only the private worker receives native file grants."""

import os
import secrets
import struct
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Timer

from evals.desktop.protocol import (
    CRITERIA,
    INPUTS,
    ROLES,
    Attempt,
    Observation,
    Root,
    digest,
    encode,
    identity,
    read,
    strict_json,
    validated_attempts,
)

LIMIT = 1_048_576
OPS = {
    "hello",
    "project.create",
    "host.grant",
    "library.import",
    "library.publish",
    "experience.import",
    "experience.test",
    "experience.publish",
    "order.bind",
    "connection.set",
    "run.start",
    "run.status",
    "read",
}


def material(folder, case):
    """No path supplied in the registration or in a worker response is opened."""
    if (
        folder.is_symlink()
        or not folder.is_dir()
        or {p.name for p in folder.iterdir()} != {role + ".xlsx" for role in INPUTS}
    ):
        raise ValueError("Unexpected input set")
    for role in INPUTS:
        path = folder / (role + ".xlsx")
        if path.resolve() != path or not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
            raise ValueError("Invalid input")
        data = path.read_bytes()
        if digest(data) != case.files[role]:
            raise ValueError("Unmatched input")
        yield role, data


class Stop(Exception):
    """An attempt failed. Do not include server messages, paths or source text."""


class Worker:
    def __init__(self, python, folder):
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {"WINDIR", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "SYSTEMDRIVE"}
        }
        self.process = subprocess.Popen(
            [python, "-I", "-B", "-m", "busconfig.desktop"],
            cwd=folder,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env | {"BUSCONFIG_WORKSTATION_HOME": str(folder / "projects")},
        )
        self.expiry = Timer(300, self.process.kill)
        self.expiry.start()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        try:
            self.process.stdin.close()
            self.process.wait(timeout=10)
        finally:
            self.expiry.cancel()
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait(timeout=10)
            self.process.stdout.close()

    def send(self, op, **params):
        if op not in OPS:
            raise ValueError("Unavailable evaluation operation")
        key = secrets.token_hex(12)
        data = encode(
            {
                "v": 1,
                "id": key,
                "expires": int(time.time() * 1000) + 120000,
                "body": {"op": op, **params},
            }
        )
        if len(data) > LIMIT:
            raise Stop("REQUEST_LIMIT")
        self.process.stdin.write(struct.pack(">I", len(data)) + data)
        self.process.stdin.flush()
        size = self.process.stdout.read(4)
        if len(size) != 4:
            raise Stop("WORKER_LOST")
        count = struct.unpack(">I", size)[0]
        if not 0 < count <= LIMIT:
            raise Stop("INVALID_FRAME")
        result = strict_json(self.process.stdout.read(count))
        if result["v"] != 1 or result["id"] != key:
            raise Stop("INVALID_FRAME")
        if result["error"] == "RESPONSE_LIMIT" and op == "read":
            raise Stop("RESPONSE_LIMIT")
        if result["error"]:
            raise Stop("COMMAND_FAILED")
        return result["result"]

    def rows(self, resource, **filters):
        rows = []
        cursor, limit, total = 0, 12, None
        while cursor is not None:
            query = {"resource": resource, "limit": limit, "cursor": cursor, **filters}
            try:
                page = self.send("read", queries=[query])["pages"][0]
            except Stop as exc:
                if exc.args != ("RESPONSE_LIMIT",) or limit == 1:
                    raise
                # Only retry a read. Selection and provider dispatch never repeat.
                limit //= 2
                continue
            if total is None:
                total = page["total"]
            rows.extend(page["rows"])
            cursor = page["next_cursor"]
            if (
                total != page["total"]
                or total > 100000
                or len(rows) > total
                or (cursor is None and len(rows) != total)
                or (cursor is not None and (not page["rows"] or cursor != len(rows)))
            ):
                raise Stop("INVALID_PAGING")
        return rows

    def mutate(self, op, **kwargs):
        (state,) = self.rows("state")
        if state["revision"] or state["confirmed"]:
            raise Stop("NOT_PRE_REVIEW")
        return self.send(
            op,
            project=state["project"],
            generation=state["generation"],
            revision=None,
            key=secrets.token_hex(12),
            **kwargs,
        )


def observe(worker, case, plan, arm, head, configured):
    (manifest,) = worker.rows("trace", target="manifest")
    (model,) = worker.rows("trace", target="model")
    (actual,) = worker.rows("revisions")
    sources = {d["role"]: d["byte_hash"] for d in manifest["sources"]}
    if (
        actual != head
        or head["revision"] != "r0_" + manifest["run"]
        or manifest["budget"] != {"max_nodes": plan.max_nodes, "timeout_seconds": 30.0}
        or len(manifest["sources"]) != 4
        or sources != {k: case.files[k] for k in ROLES}
        or manifest["library"] != case.library
        or manifest["experience"] != case.experience
        or head["manifest"] != identity(manifest)
        or model["intended"] != arm.mode
        or manifest["connection"]["mode"] != arm.mode
        or any(manifest["connection"].get(k) != v for k, v in configured.items())
        or (arm.mode != "disabled" and model["profile"] != identity(manifest["connection"]))
    ):
        raise Stop("UNMATCHED_RECEIPT")
    choices = worker.rows("choices")
    coverage = worker.rows("coverage")
    issues = worker.rows("issues")
    alternatives = {g.function: [] for g in case.groups}
    for block in worker.rows("trace", target="alternatives"):
        keys = alternatives[block["function"]]
        if len(keys) != block["offset"]:
            raise Stop("UNMATCHED_ALTERNATIVES")
        keys.extend(block["candidates"])
    expected = {(g.system, g.function, c) for g in case.groups for c in g.choices}
    if (
        len(expected) != len(choices)
        or {(r["system"], r["function"], r["choice"]) for r in choices} != expected
        or len(coverage) != len(case.groups)
        or len(issues) != head["issues"]
        or sum(r["selected"] for r in choices) != head["selected"]
    ):
        raise Stop("UNMATCHED_CATALOG")
    observed = []
    for group in case.groups:
        rows = [r for r in choices if r["function"] == group.function]
        (entry,) = (r for r in coverage if r["function"] == group.function)
        selected = tuple(r["choice"] for r in rows if r["selected"])
        keys = alternatives[group.function]
        if (
            entry["choice"] != next(iter(selected), None)
            or entry["system"] != group.system
            or len(keys) != entry["candidate_count"]
            or len(keys) != len(set(keys))
            or set(keys) - set(group.choices)
            or (entry["candidates"] is not None and keys != entry["candidates"])
        ):
            raise Stop("UNMATCHED_COVERAGE")
        ids = {k for r in rows for check in r["checks"] for k in check["evidence_ids"]}
        observed.append(
            Observation(
                function=group.function,
                choices=selected,
                candidates=tuple(keys),
                verified=tuple(r["choice"] for r in rows if r["eligible"]),
                evidence=tuple(sorted(ids)),
                trace=identity({"coverage": entry, "rows": rows, "alternatives": keys}),
            )
        )
    root = Root(
        **{
            k: head[k]
            for k in (
                "revision",
                "parent",
                "change",
                "payload",
                "report",
                "snapshot",
                "manifest",
                "eligible",
                "exhausted",
            )
        },
        groups=tuple(observed),
        blocking=any(i["severity"] == "BLOCKING" for i in issues),
        matched=identity(
            {k: v for k, v in manifest.items() if k not in {"run", "project", "connection"}}
        ),
    )
    return root, model


def first_attempt(plan, case, arm, folder, python, settings):
    if identity(settings) != arm.configuration or settings.get("mode") != arm.mode:
        raise ValueError("Wrong provider configuration")
    fields = dict(
        registration=identity(plan),
        build=plan.build_for(arm),
        order=case.order,
        arm=arm.name,
        configuration=arm.configuration,
        scope=plan.scope(case),
        attempt=1,
    )
    stage = "startup"
    try:
        with TemporaryDirectory() as tmp:
            work = Path(tmp).resolve()
            for role, data in material(folder, case):
                (work / (role + ".xlsx")).write_bytes(data)
            with Worker(python, work) as worker:

                def grant(role):
                    return worker.send(
                        "host.grant", path=str(work / (role + ".xlsx")), purpose=role
                    )["handle"]

                if worker.send("hello", frame=LIMIT, batch=8) != {
                    "version": 1,
                    "frame": LIMIT,
                    "batch": 8,
                }:
                    raise Stop("WRONG_PROTOCOL")
                worker.send("project.create", key="create", name="Study", actor=CRITERIA["actor"])
                stage = "library"
                library = worker.mutate("library.import", handle=grant("library"))["draft"]
                if library != case.library:
                    raise Stop("LIBRARY_MISMATCH")
                worker.mutate("library.publish", draft=library)
                stage = "experience"
                draft = worker.mutate("experience.import", handle=grant("experience"))["draft"]
                if not worker.mutate("experience.test", draft=draft)["passed"]:
                    raise Stop("EXPERIENCE_TEST")
                if (
                    worker.mutate("experience.publish", draft=draft)["experience"]
                    != case.experience
                ):
                    raise Stop("EXPERIENCE_MISMATCH")
                stage = "inputs"
                worker.mutate("order.bind", **{role: grant(role) for role in ROLES})
                configured = worker.mutate("connection.set", **settings)["connection"]
                if any(configured.get(k) != v for k, v in settings.items()):
                    raise Stop("SETTINGS_CHANGED")
                stage = "selection"
                run = worker.mutate("run.start", max_nodes=plan.max_nodes)["run"]
                while True:
                    status = worker.send("run.status", run=run)
                    if status["status"] not in {"queued", "running"}:
                        break
                    time.sleep(0.05)
                if status["status"] != "complete":
                    raise Stop("RUN_INCOMPLETE")
                stage = "capture"
                root, model = observe(worker, case, plan, arm, status["r0"], configured)
        return Attempt(
            **fields,
            effective=model["effective"],
            fallback=model["fallback"],
            uncertain=model.get("uncertain", False),
            dispatches=model["dispatches"],
            stage="complete",
            failure=None,
            r0=root,
        )
    except (Stop, OSError, ValueError, LookupError, TypeError, subprocess.SubprocessError) as exc:
        uncertain = arm.mode != "disabled" and stage in ("selection", "capture")
        return Attempt(
            **fields,
            effective=None,
            fallback=None,
            uncertain=uncertain,
            dispatches=None if uncertain else 0,
            stage=stage,
            failure=exc.args[0] if isinstance(exc, Stop) else "CAPTURE_FAILED",
            r0=None,
        )


def save(path, value):
    data = encode(value)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return digest(data)


def reserve(plan, ledger):
    """A durable first-use marker in the independent custodian's retained ledger."""
    if ledger is None or not ledger.is_dir() or ledger.is_symlink():
        raise ValueError("A retained first-attempt ledger is required")
    keys = {
        identity(["family", f.family_id.casefold()]) for f in plan.families if f.split == "reserved"
    }
    keys.update(c.native() for c in plan.cases)
    keys.update(identity(["order", c.order.casefold()]) for c in plan.cases)
    paths = [ledger / (k[7:] + ".intent") for k in sorted(keys)]
    if any(path.exists() for path in paths):
        raise ValueError("This family or input already has a first attempt")
    for path in paths:
        save(path, {"registration": identity(plan)})


def collect(plan, inputs, settings, target, worker, *, authorize=None, ledger=None, previous=None):
    """Record intent before each first attempt. Never retry an incomplete directory."""
    if bool(plan.previous_build) != bool(previous):
        raise ValueError("Missing or unexpected previous worker")
    inputs = inputs.resolve()
    if {p.name for p in inputs.iterdir()} != {c.order for c in plan.cases}:
        raise ValueError("Unregistered input directory")
    for case in plan.cases:
        for _ in material(inputs / case.order, case):
            pass
    if not isinstance(settings, dict) or {a.name for a in plan.arms} != set(settings):
        raise ValueError("Missing or unregistered settings")
    for arm in plan.arms:
        cfg = settings[arm.name]
        if (
            not isinstance(cfg, dict)
            or identity(cfg) != arm.configuration
            or cfg.get("mode") != arm.mode
        ):
            raise ValueError("Configuration changed")
        if set(cfg) - {
            "mode",
            "endpoint",
            "model",
            "credential_ref",
            "allow_redacted",
        }:
            raise ValueError("Unexpected provider settings")
        if arm.mode != "disabled" and (
            not cfg.get("model") or not cfg.get("endpoint") or cfg.get("allow_redacted") is not True
        ):
            raise ValueError("Expected pinned, permitted redacted provider")
        if arm.mode != "disabled" and (
            arm.transport != "live" or authorize != identity(plan) or plan.purpose != "blind"
        ):
            raise ValueError("No authorized measurement for this registration")
    target.mkdir(parents=True)
    pin = save(target / "registration.json", plan)
    if plan.purpose == "blind":
        reserve(plan, ledger)
    attempts = []
    files = {}
    for case in plan.cases:
        for arm in plan.arms:
            number = len(attempts) + 1
            prefix = f"{number:06d}"
            intent = {"registration": pin, "order": case.order, "arm": arm.name}
            files[prefix + ".intent"] = save(target / (prefix + ".intent"), intent)
            binary = previous if previous and arm.previous else worker
            result = first_attempt(plan, case, arm, inputs / case.order, binary, settings[arm.name])
            files[prefix + ".json"] = save(target / (prefix + ".json"), result)
            attempts.append(result)
    validated_attempts(plan, attempts)
    return save(target / "sealed.json", {"registration": pin, "files": files})


def sealed(folder, plan, seal):
    index = read(folder / "sealed.json")
    if identity(index) != seal or index["registration"] != identity(plan):
        raise ValueError("Changed capture seal")
    if identity(read(folder / "registration.json")) != identity(plan):
        raise ValueError("Changed registration")
    files = index["files"]
    if {p.name for p in folder.iterdir()} != {"registration.json", "sealed.json", *files}:
        raise ValueError("Missing or extra receipt")
    attempts = []
    for case in plan.cases:
        for arm in plan.arms:
            prefix = f"{len(attempts) + 1:06d}"
            intent = read(folder / (prefix + ".intent"))
            attempt = read(folder / (prefix + ".json"))
            if (
                intent != {"order": case.order, "arm": arm.name, "registration": identity(plan)}
                or identity(intent) != files.get(prefix + ".intent")
                or identity(attempt) != files.get(prefix + ".json")
                or attempt["order"] != case.order
                or attempt["arm"] != arm.name
            ):
                raise ValueError("Attempt identity mismatch")
            attempts.append(Attempt.parse(attempt))
    if len(files) != 2 * len(attempts):
        raise ValueError("Missing or duplicated attempts")
    validated_attempts(plan, attempts)
    return attempts
