"""One cancellable whole-order run. Only the workstation lock holder may write SQLite."""

import secrets
from dataclasses import dataclass
from threading import Thread
from typing import Literal

from busconfig.desktop import advice, experience, records
from busconfig.desktop.boundary import Fault
from busconfig.desktop.commands import Cancel, Resume, Status
from busconfig.desktop.intake import needs_rebinding, replay
from busconfig.desktop.library import catalog
from busconfig.desktop.schema import transaction
from busconfig.desktop.store import ignore
from busconfig.domain.contracts import (
    Digest,
    DomainModel,
    LinkedOrder,
    OrderInterpretation,
    SearchBudget,
)
from busconfig.domain.serialization import canonical_hash
from busconfig.ingest.xlsx_parser import PARSER_VERSION
from busconfig.knowledge.tabular import TabularSnapshot
from busconfig.orders.templates import REGISTRY_VERSION
from busconfig.pipeline import run_pipeline
from busconfig.retrieval import inventory
from busconfig.retrieval.candidates import ROW_LIMIT
from busconfig.validation.order import VERSION as VALIDATOR

ACTIVE = ("queued", "running")
LIMIT = 500


class Finish(DomainModel):
    # ':' is outside the caller key alphabet. A window cannot preempt a completion key.
    key: str
    op: Literal["run.finish"] = "run.finish"
    manifest: Digest


@dataclass(frozen=True)
class Inputs:
    manifest: dict
    ledger: OrderInterpretation
    details: dict
    order: LinkedOrder
    knowledge: TabularSnapshot

    def require_current_reading(self):
        if needs_rebinding(self.manifest):
            raise Fault("SCHEDULE_REBIND_REQUIRED")

    @property
    def run(self):
        return self.manifest["run"]

    @property
    def generation(self):
        return self.manifest["generation"]

    @property
    def budget(self):
        return SearchBudget.model_validate(self.manifest["budget"])

    @property
    def settings(self):
        return {
            "policy": self.manifest["policy"],
            "row_limit": self.manifest["row_limit"],
            "preparation_limit": self.manifest["preparation_limit"],
            "budget": self.budget,
            "input_generation": self.generation,
        }


def inputs(store, run, nodes, *, connection=None, legacy=False, generation=None, policy=None):
    state = store.state()
    binding, ledger, details, order = replay(store, generation=generation)
    rule_set = experience.published(store, details, binding=binding)
    snap = catalog(binding["library"], details, experience=binding["experience"], rules=rule_set)
    manifest = {
        "version": 1,
        "run": run,
        "project": state["identity"],
        "generation": state["generation"] if generation is None else generation,
        "binding": canonical_hash(binding),
        "sources": [doc.model_dump(mode="json") for doc in order.source_documents],
        "ledger": binding["ledger"],
        "mapping": binding["mapping"],
        "linked": binding["linked"],
        "order": binding["order"],
        "title": binding["title"],
        "library": binding["library"],
        "experience": binding["experience"],
        "knowledge": snap.snapshot_id,
        "policy": "function",
        "row_limit": ROW_LIMIT,
        "preparation_limit": LIMIT,
        "budget": SearchBudget(max_nodes=nodes).model_dump(mode="json"),
        "parser": PARSER_VERSION,
        "language": REGISTRY_VERSION,
        "validator": VALIDATOR,
        "link_policy": order.context.link_policy,
        "aliases": canonical_hash(order.registry),
        "connection": advice.profile(state["connection"])
        if connection is None
        else advice.verify_pin(connection),
    }
    # v1 already supported a chapter release with standard orders. Its
    # confirmations and pending exports refer to the original manifest.
    if "layouts" in binding or ("profile" in details and not legacy):
        manifest["version"] = 2
    if "layouts" in binding:
        manifest["parser"] = ledger.source_documents[0].parser_version
        manifest["layouts"] = binding["layouts"]
        # Completed runs and interrupted attempts keep their original strategy.
        if policy in (None, inventory.CATALOG):
            manifest["policy"] = inventory.CATALOG
            manifest["index_version"] = inventory.INDEX
    if "profile" in details and manifest["version"] == 2:
        manifest["library_source"] = details["document"]
    return Inputs(manifest, ledger, details, order, snap)


def _verify_completion(store, run):
    history = status(store, run)
    if history["status"] != "complete" or history["stage"] != "complete":
        raise Fault("INVALID_RUN")
    root = history["r0"]
    command = Finish(key="finish:" + run, manifest=history["manifest"])
    # The completed command and event bind the original manifest and R0,
    # even when the current project has moved on to another generation.
    expected = {"op": command.op, "stage": "committed", "result": root}
    event = store.db.execute(
        "SELECT 1 FROM commands c JOIN events e ON e.key=c.key AND e.op=c.op "
        "WHERE c.key=? AND c.request=? AND e.result=? AND e.revision=? AND e.generation=?",
        (
            command.key,
            canonical_hash(command),
            canonical_hash(root),
            root["revision"],
            root["generation"],
        ),
    ).fetchone()
    if not event or store.command_status(command.key) != expected:
        raise Fault("INVALID_RUN")


def pinned(store, run, *, historical=False):
    row = store.db.execute("SELECT manifest,generation FROM runs WHERE id=?", (run,)).fetchone()
    if not row:
        raise Fault("UNKNOWN_RUN")
    # More than one strategy can legitimately replay on the same sources.
    # The committed start receipt fixes the strategy even before R0 exists.
    receipt = {"run": run, "manifest": row[0]}
    started = store.db.execute(
        "SELECT e.key FROM events e JOIN commands c ON c.key=e.key AND c.op=e.op "
        "WHERE e.op='run.start' AND e.generation=? AND e.result=?",
        (row[1], canonical_hash(receipt)),
    ).fetchone()
    if not started or store.command_status(started[0]) != {
        "op": "run.start",
        "stage": "committed",
        "result": receipt,
    }:
        raise Fault("RUN_INPUTS_CHANGED")
    manifest = store.load(row[0])
    context = inputs(
        store,
        run,
        manifest["budget"]["max_nodes"],
        connection=manifest["connection"],
        legacy=manifest.get("version") == 1,
        generation=row[1] if historical else None,
        policy=manifest["policy"],
    )
    if canonical_hash(context.manifest) != row[0]:
        raise Fault("RUN_INPUTS_CHANGED")
    if historical:
        _verify_completion(store, run)
    return context


def status(store, run):
    row = store.db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
    if not row:
        raise Fault("UNKNOWN_RUN")
    result = dict(row)
    if row["status"] == "complete":
        root = store.db.execute(
            "SELECT id FROM revisions WHERE run=? AND parent IS NULL", (run,)
        ).fetchone()
        if not root:
            raise Fault("INVALID_RUN")
        result["r0"] = records.summary(store, root[0])
    return result


def compute(context, checkpoint):
    draft = run_pipeline(
        context.order,
        context.knowledge,
        **context.settings,
        decision_revision_id="r0_" + context.run,
        checkpoint=checkpoint,
    )
    return draft, {
        "intended": "disabled",
        "effective": "disabled",
        "dispatches": 0,
        "fallback": None,
    }


class Runner:
    def __init__(self, app):
        self.app = app
        self.job = None

    def execute(self, command, check):
        store = self.app.store
        if isinstance(command, Status):
            return status(store, command.run)
        if isinstance(command, Cancel):
            result = store.apply(command, check, lambda: self.cancel(store, command.run))
            if self.job and self.job.run == command.run:
                self.job = None
            return result
        pending = []

        def enqueue():
            if self.job:
                raise Fault("RUN_IN_PROGRESS")
            if isinstance(command, Resume):
                run = command.run
                if store.state()["run"] != run or status(store, run)["status"] != "interrupted":
                    raise Fault("NOT_RESUMABLE")
                context = pinned(store, run)
                context.require_current_reading()
                store.db.execute(
                    "UPDATE runs SET status='queued',stage='queued' WHERE id=?", (run,)
                )
            else:
                run = secrets.token_hex(16)
                context = inputs(store, run, command.max_nodes)
                context.require_current_reading()
                experience.require_reviewed(store, context.knowledge.experience)
                store.db.execute(
                    "INSERT INTO runs VALUES(?,?,?,?,'queued','queued')",
                    (
                        run,
                        context.generation,
                        context.knowledge.library,
                        store.save(context.manifest),
                    ),
                )
                store.db.execute("UPDATE project SET run=?,revision=NULL,confirmed=NULL", (run,))
            pending.append(context)
            return {"run": run, "manifest": canonical_hash(context.manifest)}

        result = store.apply(command, check, enqueue)
        if pending:  # Idempotent retries never enqueue another attempt.
            self.job = pending[0]
            try:
                Thread(
                    target=self.work, args=(store, self.job), daemon=True, name="whole-order"
                ).start()
            except RuntimeError:
                self.fail(store, self.job, "interrupted", "thread")
        return result

    def cancel(self, store, run):
        row = status(store, run)
        if store.state()["run"] != run or row["status"] not in (*ACTIVE, "interrupted"):
            raise Fault("NOT_CANCELLABLE")
        store.db.execute("UPDATE runs SET status='cancelled',stage='cancelled' WHERE id=?", (run,))
        store.db.execute(
            "UPDATE dispatches SET status='uncertain' WHERE id=? AND status='sending'",
            ("advice:" + run,),
        )
        return {"run": run, "status": "cancelled"}

    def active(self, store, context):
        if self.job is not context or self.app.active is not store:
            raise Fault("CANCELLED")
        state = store.state()
        if (
            state["run"] != context.run
            or state["generation"] != context.generation
            or state["revision"] is not None
            or status(store, context.run)["status"] not in ACTIVE
        ):
            raise Fault("STALE_STATE")

    def fail(self, store, context, state, reason):
        if self.job is not context or self.app.active is not store:
            return
        self.job = None
        with transaction(store.db):
            store.db.execute(
                "UPDATE runs SET status=?,stage=? WHERE id=? AND status IN ('queued','running')",
                (state, reason, context.run),
            )

    def work(self, store, context):
        def checkpoint(stage):
            with self.app.lock:
                self.active(store, context)
                with transaction(store.db):
                    store.db.execute(
                        "UPDATE runs SET status='running',stage=? WHERE id=?", (stage, context.run)
                    )
            store.inject("run_" + stage)

        try:
            draft, model = compute(context, checkpoint)
            if context.manifest["connection"]["mode"] != "disabled":
                checkpoint("advice")
                model = advice.advise(self, store, context, draft)
            checkpoint("saving")
            with self.app.lock:
                self.active(store, context)
                command = Finish(
                    key="finish:" + context.run, manifest=canonical_hash(context.manifest)
                )

                def commit():
                    # Detect changed originals and release pins even after background computation.
                    fresh = pinned(store, context.run)
                    if canonical_hash(draft.order) != fresh.manifest["linked"]:
                        raise Fault("ORDER_CHANGED")
                    if (
                        draft.plan.discovery_policy != fresh.manifest["policy"]
                        or draft.plan.row_limit != fresh.manifest["row_limit"]
                        or draft.plan.preparation_limit != fresh.manifest["preparation_limit"]
                        or draft.plan.budget != fresh.budget
                    ):
                        raise Fault("RUN_INPUTS_CHANGED")
                    result = records.preserve(
                        store,
                        context.run,
                        draft,
                        fresh.knowledge,
                        model=advice.finalize(store, context, model),
                    )
                    store.db.execute(
                        "UPDATE runs SET status='complete',stage='complete' WHERE id=?",
                        (context.run,),
                    )
                    return result

                store.apply(command, ignore, commit)
                self.job = None
        except Exception as exc:
            with self.app.lock:
                # Never forward exception strings, untrusted source values or local paths.
                self.fail(
                    store, context, "failed", exc.code if isinstance(exc, Fault) else "RUN_FAILED"
                )
