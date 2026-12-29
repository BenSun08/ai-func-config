"""Public, synthetic workstation driver using the production pipe schemas."""

import secrets
import time
from pathlib import Path

from busconfig.desktop.application import Workstation
from busconfig.desktop.boundary import Fault, Grants, milliseconds
from busconfig.desktop.commands import MAX_BATCH, MAX_FRAME, Response
from busconfig.desktop.protocol import Session
from busconfig.desktop.workbooks import ROLES
from busconfig.domain.serialization import canonical_json


class Client:
    def __init__(self, path: Path):
        self.home = path / "我的 项目"
        self.grants = Grants()
        self.app = Workstation(self.home, self.grants)
        self.pipe = Session(self.app, grants=self.grants)
        self.send("hello", frame=MAX_FRAME, batch=MAX_BATCH)

    def send(self, op, **params):
        envelope = {
            "v": 1,
            "id": "request",
            "expires": milliseconds() + 120_000,
            "body": {"op": op, **params},
        }
        reply = Response.model_validate_json(self.pipe.reply(canonical_json(envelope)))
        assert reply.id == envelope["id"]
        if reply.error:
            raise Fault(reply.error)
        return reply.result

    def rows(self, resource, **options):
        query = {"resource": resource, **options}
        rows = []
        while True:
            page = self.send("read", queries=[query])["pages"][0]
            rows += page["rows"]
            if page["next_cursor"] is None:
                return rows
            query["cursor"] = page["next_cursor"]

    @property
    def state(self):
        return self.rows("state")[0]

    def create(self, key="create", name="Prism", actor="工程师"):
        return self.send("project.create", name=name, actor=actor, key=key)

    def pick(self, path, purpose):
        return self.send("host.grant", purpose=purpose, path=str(path))["handle"]

    def expected(self, **extra):
        current = self.state
        return {
            "generation": current["generation"],
            "revision": current["revision"],
            "project": current["project"],
            "key": secrets.token_hex(12),
            **extra,
        }

    def mutate(self, op, **params):
        return self.send(op, **self.expected(**params))

    def close(self):
        self.send("project.close")

    def reopen(self):
        project = self.state["project"]
        self.close()
        return self.send("project.open", project=project)

    def backup(self, destination):
        handle = self.pick(destination, "backup")
        return destination / self.mutate("project.backup", handle=handle)["folder"]

    def publish_library(self, path):
        draft = self.mutate("library.import", handle=self.pick(path, "library"))["draft"]
        self.mutate("library.publish", draft=draft)
        return draft

    def bind(self, root, case="complete", **paths):
        return self.mutate(
            "order.bind",
            **{
                role: self.pick(paths.get(role, root / "orders" / case / (role + ".xlsx")), role)
                for role in ROLES
            },
        )

    def import_experience(self, root):
        return self.mutate(
            "experience.import", handle=self.pick(root / "experience.xlsx", "experience")
        )

    def edit_experience(self, rows):
        return self.mutate("experience.edit", draft=self.state["experience_draft"], rows=rows)

    def publish_experience(self, key):
        receipt = self.mutate("experience.test", draft=key)
        assert receipt["passed"], receipt
        return self.mutate("experience.publish", draft=key)["experience"]

    def wait(self, run, timeout=45):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.send("run.status", run=run)
            if status["status"] not in ("running", "queued"):
                return status
            time.sleep(0.025)
        raise AssertionError("Run did not finish in time")

    def run(self, **params):
        receipt = self.mutate("run.start", **params)
        status = self.wait(receipt["run"])
        assert status["status"] == "complete", status
        return status["r0"]

    def selections(self, revision=None):
        return {
            r["function"]: r["choice"]
            for r in self.rows("choices", revision=revision)
            if r["selected"]
        }

    def edit(self, change):
        request = self.expected(change=change)
        preview = {key: value for key, value in request.items() if key != "key"}
        proposal = self.send("review.preview", **preview)
        return self.send("review.commit", **request, preview=proposal["preview"])

    def confirm(self, head):
        return self.mutate(
            "review.confirm",
            revision=head["revision"],
            payload=head["payload"],
            report=head["report"],
        )
