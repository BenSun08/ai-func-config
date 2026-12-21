"""Durable queue operations. A successful transition always checks database time."""

from uuid import uuid4

from busconfig.domain import behavior_evidence
from busconfig.domain.order_sources import CURRENT_LINK_POLICIES
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest import xlsx_parser
from busconfig.orders import native
from busconfig.persistence import catalog
from busconfig.persistence import transactions as tx
from busconfig.persistence.records import Conflict, Mutation
from busconfig.retrieval import candidates
from busconfig.validation import behavior, candidate, composition, order, source_behavior
from busconfig.workflow.records import (
    MAX_ATTEMPTS,
    STAGES,
    VERSION,
    Attempt,
    AttemptStatus,
    ClaimFailure,
    RunStatus,
    StartRun,
)


def execution_version():
    """Pin executable settings in the run and stage digest, outside the caller's request."""
    trace = candidates.DiscoveryTrace.model_fields
    return "/".join(
        (
            VERSION,
            f"row={candidates.ROW_LIMIT}",
            f"broad={candidates.BROAD_LIMIT}",
            trace["index_version"].default,
            trace["scoring_version"].default,
            candidates.COMPARATOR,
            candidate.VERSION,
            behavior.VERSION,
            composition.VERSION,
            order.VERSION,
            source_behavior.VERSION,
            *CURRENT_LINK_POLICIES,
            behavior_evidence.VERSION,
            canonical_hash(native.reviewed_aliases()),
            xlsx_parser.PACKAGE_VERSION,
            xlsx_parser.PARSER_VERSION,
        )
    )


def mutation(run_id, request):
    return Mutation(
        order_id=request.order_id,
        action="RUN",
        key=run_id,
        actor=request.actor,
        reason="Process native sources",
        expected_revision_id=request.expected_decision_revision_id,
        expected_generation=request.expected_generation,
        inputs={
            "run_id": run_id,
            "request_hash": canonical_hash(request),
            "knowledge": request.knowledge_snapshot_id,
            "version": execution_version(),
        },
    )


def status(connection, run_id):
    # One statement gives a coherent snapshot without hiding work from SKIP LOCKED.
    # Stages have a fixed order. Database clock readings can tie or go backwards.
    cursor = connection.execute(
        """SELECT w.id AS run_id,w.order_id,w.input_generation,w.knowledge_snapshot_id,
           w.version,w.status,w.stage,w.result_revision_id,w.error_code,w.unresolved_count,
           w.search_limits,w.model_failures,w.model_pin,w.model_error_code,w.stale_responses,
           a.attempt_id::text AS log_attempt_id,a.stage AS log_stage,a.number AS log_number,
           a.input_hash AS log_input_hash,a.outcome AS log_outcome,a.output_hash AS log_output_hash,
           a.error_code AS log_error_code,a.started_at AS log_started_at,
           a.lease_until AS log_lease_until,a.finished_at AS log_finished_at
           FROM workflow_run w LEFT JOIN workflow_attempt a ON a.run_id=w.id
           WHERE w.id=%s ORDER BY array_position(%s::text[],a.stage),a.number""",
        (run_id, list(STAGES)),
    )
    first = tx.require(cursor)
    data = {k: v for k, v in first.items() if not k.startswith("log_")}
    attempts = tuple(
        AttemptStatus(**{k.removeprefix("log_"): v for k, v in row.items() if k.startswith("log_")})
        for row in (first, *cursor)
        if row["log_attempt_id"] is not None
    )
    return RunStatus(**data, attempts=attempts)


def _prior_run(connection, request, server_budgets):
    prior = connection.execute(
        """SELECT id,request,request_hash FROM workflow_run
           WHERE order_id=%s AND idempotency_key=%s""",
        (request.order_id, request.key),
    ).fetchone()
    if prior:
        if server_budgets:
            # HTTP callers never supplied these fields. Preserve the first admission.
            original = StartRun.model_validate_json(prior["request"])
            request = request.model_copy(
                update={
                    "preparation_limit": original.preparation_limit,
                    "budget": original.budget,
                }
            )
        if prior["request_hash"] != canonical_hash(request):
            raise Conflict("IDEMPOTENCY_CONFLICT")
        return status(connection, prior["id"])
    return None


def enqueue(db, request, capacity, model_pin, *, server_budgets=False):
    request = StartRun.model_validate(request)
    run_id = "RUN-" + uuid4().hex
    command = mutation(run_id, request)
    with tx.transaction(db) as connection:
        # Inspect the immutable release before locking the order. A retry
        # returns its durable job even after the release has retired.
        if prior := _prior_run(connection, request, server_budgets):
            return prior
        catalog.read_snapshot(connection, request.knowledge_snapshot_id)
        order = tx.state(connection, request.order_id, lock=True)
        if prior := _prior_run(connection, request, server_budgets):
            return prior
        tx.check_expected(command, order)
        snapshot = tx.snapshot(connection, request.order_id, request.expected_generation)
        if not snapshot.documents or "linked_order_v1" not in snapshot.context:
            raise Conflict("DOCUMENTS_REQUIRED")
        if order.working_revision_id:
            parent = tx.revision(connection, order.working_revision_id)
            if (
                parent.payload.input_generation == order.input_generation
                and request.knowledge_snapshot_id != parent.payload.knowledge_snapshot_id
            ):
                raise Conflict("CONTEXT_CHANGE_REQUIRED")
        event = tx.require(
            connection.execute(
                """SELECT * FROM change_event WHERE order_id=%s
            AND action IN ('CREATE','UPLOAD','CLARIFY','CONTEXT') ORDER BY sequence DESC LIMIT 1""",
                (request.order_id,),
            )
        )
        change = tx.event(event).request
        if change.action == "CLARIFY" and (
            not order.working_revision_id
            or parent.payload.input_generation != order.input_generation
        ):
            raise Conflict("CLARIFICATION_PENDING")
        if (
            "knowledge_snapshot_id" in change.inputs
            and change.inputs["knowledge_snapshot_id"] != request.knowledge_snapshot_id
        ):
            raise Conflict("CONTEXT_CHANGE_REQUIRED")
        # Serialize admission only. Never keep this lock while running a job.
        connection.execute("SELECT pg_advisory_xact_lock(7362502,hashtext(current_schema()))")
        count = connection.execute(
            "SELECT count(*) AS n FROM workflow_run WHERE status IN ('QUEUED','RUNNING')"
        ).fetchone()["n"]
        if count >= capacity:
            raise Conflict("QUEUE_FULL")
        connection.execute(
            """INSERT INTO workflow_run(id,order_id,input_generation,knowledge_snapshot_id,
               idempotency_key,request,request_hash,version,snapshot_hash,model_pin)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                run_id,
                request.order_id,
                request.expected_generation,
                request.knowledge_snapshot_id,
                request.key,
                canonical_json(request),
                canonical_hash(request),
                command.inputs["version"],
                canonical_hash(snapshot),
                model_pin,
            ),
        )
        return status(connection, run_id)


def _input(row):
    return canonical_hash(
        (
            row["id"],
            row["version"],
            row["stage"],
            row["request_hash"],
            row["model_pin"],
            row["snapshot_hash"],
            row["last_output"],
        )
    )


def _end_run(c, run_id, outcome, code=None):
    c.execute(
        """UPDATE workflow_run SET lease_token=NULL,lease_until=NULL,status=%s,
                     error_code=%s,changed_at=clock_timestamp() WHERE id=%s""",
        (outcome, code, run_id),
    )


def _end_attempt(c, token, outcome, *, output=None, code=None):
    changed = c.execute(
        """UPDATE workflow_attempt SET outcome=%s,output_hash=%s,error_code=%s,
           finished_at=clock_timestamp() WHERE token=%s AND outcome='RUNNING'""",
        (outcome, output, code, token),
    ).rowcount
    if changed != 1:
        raise Conflict("STALE_ATTEMPT")


def claim(db, seconds, *, include_failure=False):
    while True:
        with tx.transaction(db) as c:
            row = c.execute("""SELECT * FROM workflow_run
                WHERE status='QUEUED' OR (status='RUNNING' AND lease_until<=clock_timestamp())
                ORDER BY changed_at,id LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
            if not row:
                return None
            if row["status"] == "RUNNING":
                _end_attempt(c, row["lease_token"], "EXPIRED")
            number = row["attempt"] + 1
            incompatible = row["version"] != execution_version()
            if incompatible or number > MAX_ATTEMPTS:
                _end_run(
                    c,
                    row["id"],
                    "FAILED",
                    "VERSION_MISMATCH" if incompatible else "ATTEMPT_LIMIT",
                )
                if include_failure:
                    return ClaimFailure(row["id"], row["stage"])
                continue
            token = uuid4()
            deadline = c.execute(
                """UPDATE workflow_run SET status='RUNNING',attempt=%s,lease_token=%s,
                 lease_until=clock_timestamp()+make_interval(secs=>%s),changed_at=clock_timestamp()
                 WHERE id=%s RETURNING lease_until""",
                (number, token, seconds, row["id"]),
            ).fetchone()["lease_until"]
            fingerprint = _input(row)
            public_id = c.execute(
                """INSERT INTO workflow_attempt(token,run_id,stage,number,input_hash,lease_until)
                          VALUES(%s,%s,%s,%s,%s,%s) RETURNING attempt_id::text""",
                (token, row["id"], row["stage"], number, fingerprint, deadline),
            ).fetchone()["attempt_id"]
            return Attempt(
                row["id"],
                row["stage"],
                token,
                public_id,
                number,
                fingerprint,
                row["snapshot_hash"],
                row["last_output"],
                deadline,
                StartRun.model_validate_json(row["request"]),
                row["model_pin"],
            )


def verify(c, attempt, *, lock=False, version_failure=False):
    row = c.execute(
        """SELECT * FROM workflow_run WHERE id=%s AND lease_token=%s
                     AND status='RUNNING' AND lease_until>clock_timestamp()
                     AND EXISTS (SELECT 1 FROM workflow_attempt
                      WHERE token=lease_token AND attempt_id=%s AND input_hash=%s
                        AND outcome='RUNNING'
                        AND workflow_attempt.lease_until=workflow_run.lease_until)"""
        + (" FOR UPDATE" if lock else ""),
        (attempt.run_id, attempt.token, attempt.attempt_id, attempt.input_hash),
    ).fetchone()
    if (
        not row
        or row["attempt"] != attempt.number
        or row["lease_until"] != attempt.deadline
        or row["stage"] != attempt.stage
        or row["model_pin"] != attempt.model_pin
        or row["last_output"] != attempt.previous
        or row["snapshot_hash"] != attempt.snapshot_hash
        or _input(row) != attempt.input_hash
        or row["request_hash"] != canonical_hash(attempt.request)
    ):
        raise Conflict("STALE_ATTEMPT")
    # Even an incompatible worker must own the live lease to record that failure.
    if row["version"] != execution_version() and not version_failure:
        raise Conflict("VERSION_MISMATCH")


def verify_checkpoint(db, checkpoint, digest):
    with db.connect() as c:
        row = c.execute(
            """SELECT 1 FROM workflow_attempt WHERE run_id=%s AND stage=%s
           AND attempt_id::text=%s AND input_hash=%s AND output_hash=%s AND outcome='SUCCEEDED'""",
            (
                checkpoint.run_id,
                checkpoint.stage,
                checkpoint.attempt_id,
                checkpoint.input_hash,
                digest,
            ),
        ).fetchone()
        if not row:
            raise Conflict("CHECKPOINT_MISMATCH")


def finish(c, attempt, digest, *, result=None, code=None, model_error=None):
    if code:
        _end_attempt(c, attempt.token, "FAILED", code=code)
        state = "FAILED"
    else:
        _end_attempt(c, attempt.token, "SUCCEEDED", output=digest)
        state = "QUEUED" if result is None else result["status"]
    stage = attempt.stage
    if state == "QUEUED":
        stage = STAGES[STAGES.index(stage) + 1]
    result = result or {}
    changed = c.execute(
        """UPDATE workflow_run SET status=%s,stage=%s,
        attempt=CASE WHEN %s='QUEUED' THEN 0 ELSE attempt END,
        error_code=%s,last_output=COALESCE(%s,last_output),result_revision_id=%s,
        unresolved_count=%s,search_limits=%s,model_failures=model_failures+%s,
        model_error_code=COALESCE(%s,model_error_code), lease_token=NULL,
        lease_until=NULL,changed_at=clock_timestamp() WHERE id=%s AND status='RUNNING'
        AND lease_token=%s AND lease_until>clock_timestamp()""",
        (
            state,
            stage,
            state,
            code,
            digest,
            result.get("decision_revision_id"),
            result.get("unresolved_count", 0),
            result.get("search_limits", 0),
            int(model_error is not None),
            model_error,
            attempt.run_id,
            attempt.token,
        ),
    ).rowcount
    if changed != 1:
        raise Conflict("STALE_ATTEMPT")


def cancel(db, run_id, actor, key):
    with tx.transaction(db) as c:
        # The owner is immutable. Lock the order before the run, as in publication.
        order = tx.require(c.execute("SELECT order_id FROM workflow_run WHERE id=%s", (run_id,)))[
            "order_id"
        ]
        tx.state(c, order, lock=True)
        if c.execute(
            """SELECT 1 FROM workflow_cancel x JOIN workflow_run r ON r.id=x.run_id
               WHERE r.order_id=%s AND x.idempotency_key=%s AND (x.run_id<>%s OR x.actor<>%s)""",
            (order, key, run_id, actor),
        ).fetchone():
            raise Conflict("IDEMPOTENCY_CONFLICT")
        row = tx.require(
            c.execute(
                "SELECT status,lease_token FROM workflow_run WHERE id=%s FOR UPDATE", (run_id,)
            )
        )
        if row["status"] == "CANCELLED":
            if not c.execute(
                """SELECT 1 FROM workflow_cancel
                 WHERE run_id=%s AND actor=%s AND idempotency_key=%s""",
                (run_id, actor, key),
            ).fetchone():
                raise Conflict("IDEMPOTENCY_CONFLICT")
        elif row["status"] not in {"RUNNING", "QUEUED"}:
            raise Conflict("RUN_FINISHED")
        else:
            if row["lease_token"]:
                _end_attempt(c, row["lease_token"], "CANCELLED")
            _end_run(c, run_id, "CANCELLED")
            c.execute(
                """INSERT INTO workflow_cancel(run_id,actor,idempotency_key)
                          VALUES(%s,%s,%s)""",
                (run_id, actor, key),
            )
        return status(c, run_id)
