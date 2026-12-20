"""Read complete workflow and export histories, including superseded files."""

from busconfig.domain.contracts import ExportManifest
from busconfig.domain.serialization import canonical_hash
from busconfig.export.workbook import verify_stored_export
from busconfig.operations.inventory_sources import require
from busconfig.persistence import exports
from busconfig.persistence import transactions as tx
from busconfig.persistence.evidence import RevisionEvidence, input_snapshot
from busconfig.workflow import jobs, stages, telemetry
from busconfig.workflow.records import STAGES, Attempt, Checkpoint, StartRun


def _check_advice(c, row, attempt, prior_digest, request, output):
    result = output.advice
    if result.attempt_binding is None:
        # Binding and telemetry arrived together during v2. Only earlier
        # checkpoints without either field can use the original format.
        require(
            row["version"].split("/", 1)[0] in {"workflow-v1", "workflow-v2"}
            and result.telemetry is None
        )
        return
    completed = tx.require(
        c.execute(
            """SELECT token FROM workflow_attempt WHERE run_id=%s AND attempt_id=%s
               AND stage='ASSESS' AND outcome='SUCCEEDED' AND output_hash=%s""",
            (row["id"], attempt.attempt_id, attempt.output_hash),
        )
    )
    # Use the finished attempt only for this check. Its lease never enters
    # the returned inventory or the serialized checkpoint.
    recorded = Attempt(
        run_id=row["id"],
        stage=attempt.stage,
        token=completed["token"],
        attempt_id=attempt.attempt_id,
        number=attempt.number,
        input_hash=attempt.input_hash,
        snapshot_hash=row["snapshot_hash"],
        previous=prior_digest,
        deadline=attempt.lease_until,
        request=request,
        model_pin=row["model_pin"],
    )
    require(telemetry.matches(recorded, output.preparation, result))


def _checkpoint(repo, objects, row, attempt, previous, revisions, request):
    digest = attempt.output_hash
    checkpoint = Checkpoint.model_validate_json(objects.read(digest))
    require(
        checkpoint.run_id == row["id"]
        and checkpoint.stage == attempt.stage
        and checkpoint.attempt_id == attempt.attempt_id
        and checkpoint.input_hash == attempt.input_hash
        and canonical_hash(checkpoint) == digest
    )
    jobs.verify_checkpoint(repo.db, checkpoint, digest)
    if previous is None:
        source = input_snapshot(row["order_id"], row["input_generation"], checkpoint.order)
        require(canonical_hash(source) == row["snapshot_hash"] and checkpoint.advice is None)
    else:
        require((checkpoint.advice is not None) == (row["model_pin"] is not None))
        if checkpoint.advice and checkpoint.advice.telemetry:
            require(checkpoint.advice.telemetry.model_pin == row["model_pin"])
        # Compare retained values without applying today's policy to prior runs.
        for field in ("order", "discovery", "preparation", "advice", "plan"):
            prior = getattr(previous, field)
            if prior is not None:
                require(canonical_hash(prior) == canonical_hash(getattr(checkpoint, field)))
    if checkpoint.stage == "ASSESS":
        trace, prep = checkpoint.discovery, checkpoint.preparation
        # The first worker did not store explicit search settings. Later
        # versions pin both pass limits and both trace versions at admission.
        if row["version"] != "workflow-v1":
            _, narrow, broad, index, scoring, *_ = row["version"].split("/")
            require(
                narrow == f"row={trace.row_limit}"
                and trace.index_version == index
                and trace.scoring_version == scoring
            )
            limits = {"LEXICAL": trace.row_limit, "BROAD": int(broad.removeprefix("broad="))}
            require(broad == f"broad={limits['BROAD']}" and limits["BROAD"] > 0)
            searches = [query.search for query in trace.queries]
            searches.extend(trace.explorations.values())
            for search in searches:
                require(search.passes and all(p.limit == limits[p.method] for p in search.passes))
        require(
            trace.policy == prep.policy == request.policy
            and prep.row_limit == trace.row_limit
            and prep.candidate_pool is None
            and trace.order_snapshot_id == checkpoint.order.order_snapshot_id
            and trace.knowledge_snapshot_id == row["knowledge_snapshot_id"]
            and prep.knowledge_hash == row["knowledge_hash"]
            and prep.order_content_hash
            == trace.order_content_hash
            == canonical_hash(checkpoint.order)
            and prep.discovery_hash == canonical_hash(trace)
            and prep.limit == request.preparation_limit
        )
    if checkpoint.stage == "PLAN":
        plan, prep = checkpoint.plan, checkpoint.preparation
        require(
            plan.preparation_hash == prep.preparation_hash
            and plan.budget == request.budget
            and plan.discovery_policy == request.policy
            and plan.preparation_limit == request.preparation_limit
            and plan.row_limit == prep.row_limit
            and plan.candidate_pool is None
            and plan.order_content_hash == prep.order_content_hash
            and plan.knowledge_hash == prep.knowledge_hash
        )
    if checkpoint.stage == "VALIDATE":
        draft = stages.to_draft(checkpoint)
        summary = stages.summary(draft)
        rid = row["result_revision_id"]
        require(
            summary["decision_revision_id"] == rid
            and summary["status"] == row["status"]
            and canonical_hash(RevisionEvidence.from_draft(draft))
            == revisions[rid]["evidence_hash"]
            and draft.decision.payload_hash == revisions[rid]["payload_hash"]
            and draft.validation.report_hash == revisions[rid]["reports"][0]["report_hash"]
        )
    return checkpoint


def runs(repo, history, objects, orders, revisions):
    c = history.connection
    result = {}
    for row in c.execute(
        """SELECT r.id, r.request, r.request_hash, r.order_id, r.input_generation,
                  r.idempotency_key, r.knowledge_snapshot_id, r.version, r.snapshot_hash,
                  r.model_pin, r.last_output, r.stage, r.status, r.attempt, r.result_revision_id,
                  x.run_id IS NOT NULL AS cancelled, content_hash(k.body) AS knowledge_hash
           FROM workflow_run r LEFT JOIN workflow_cancel x ON r.id=x.run_id
           LEFT JOIN knowledge_snapshot k ON k.id=r.knowledge_snapshot_id ORDER BY r.id"""
    ):
        request = StartRun.model_validate_json(row["request"])
        run = jobs.status(c, row["id"])
        source = orders[run.order_id]["snapshots"][run.input_generation]
        require(
            request.order_id == run.order_id
            and request.key == row["idempotency_key"]
            and request.expected_generation == run.input_generation
            and request.knowledge_snapshot_id == run.knowledge_snapshot_id
            and canonical_hash(request) == row["request_hash"]
            and source["snapshot_hash"] == row["snapshot_hash"]
            and row["cancelled"] == (run.status == "CANCELLED")
        )
        stage, number = 0, 0
        previous = digest = None
        attempts = []
        for attempt in run.attempts:
            number += 1
            inputs = dict(row, last_output=digest, stage=attempt.stage)
            require(
                attempt.stage == STAGES[stage]
                and attempt.number == number
                and attempt.input_hash == jobs._input(inputs)
            )
            attempts.append(
                attempt.model_dump(
                    mode="json",
                    include={
                        "attempt_id",
                        "stage",
                        "number",
                        "outcome",
                        "input_hash",
                        "output_hash",
                    },
                )
            )
            if attempt.outcome == "SUCCEEDED":
                previous = _checkpoint(repo, objects, row, attempt, previous, revisions, request)
                if attempt.stage == "ASSESS" and previous.advice is not None:
                    _check_advice(c, row, attempt, digest, request, previous)
                if attempt.stage == "INGEST":
                    # The input snapshot omits decision-only choices and gaps.
                    # A rerun inherits them only from its own generation.
                    review = canonical_hash(None)
                    if rid := request.expected_decision_revision_id:
                        parent = revisions[rid]
                        require(
                            parent["order_id"] == run.order_id
                            and parent["input_generation"] <= run.input_generation
                        )
                        if parent["input_generation"] == run.input_generation:
                            require(parent["knowledge_snapshot_id"] == run.knowledge_snapshot_id)
                            review = history.parent_review_hashes({rid})[rid]
                    require(canonical_hash(previous.order.context.review) == review)
                digest = attempt.output_hash
                if attempt.stage != "VALIDATE":
                    stage, number = stage + 1, 0
        require(
            row["last_output"] == digest
            and row["stage"] == STAGES[stage]
            and row["attempt"] == number
            and bool(run.result_revision_id) == bool(previous and previous.decision)
        )
        if rid := run.result_revision_id:
            event = tx.event(
                tx.require(
                    c.execute(
                        "SELECT * FROM change_event WHERE action='RUN' AND decision_revision_id=%s",
                        (rid,),
                    )
                )
            ).request
            require(
                event.actor == request.actor
                and event.key == run.run_id
                and event.expected_revision_id == request.expected_decision_revision_id
                and event.inputs["run_id"] == run.run_id
                and event.inputs["request_hash"] == row["request_hash"]
                and event.inputs["knowledge"] == run.knowledge_snapshot_id
                and event.inputs["version"] == run.version
            )
        result[run.run_id] = {
            **{
                k: row[k]
                for k in (
                    "order_id",
                    "input_generation",
                    "knowledge_snapshot_id",
                    "snapshot_hash",
                    "request_hash",
                    "version",
                    "model_pin",
                    "status",
                    "stage",
                    "result_revision_id",
                    "last_output",
                )
            },
            "attempts": attempts,
        }
    return result


def workbooks(repo, c, objects):
    result = {}
    # History pages are capped. Walk requests and jobs together so an incomplete
    # pair cannot silently disappear from the set of files that must be opened.
    for row in c.execute(
        """SELECT q.id, q.request_hash, j.id AS job_id
           FROM export_request q FULL JOIN export_job j USING(id) ORDER BY q.id"""
    ):
        require(row["id"] == row["job_id"])
        item = exports.status(c, row["id"])
        rid = item["decision_revision_id"]
        request = exports.ExportRequest(
            expected_generation=item["input_generation"],
            payload_hash=item["payload_hash"],
            validation_hash=item["validation_hash"],
            kind=item["kind"],
            scope=item["scope"],
        )
        require(canonical_hash((rid, request, item["actor"])) == row["request_hash"])
        if item["status"] == "READY":
            manifest = ExportManifest.model_validate(item["manifest"])
            require(item["version"] in exports.READ_VERSIONS)
            verify_stored_export(
                objects.path(manifest.file_hash),
                tx.revision(c, rid),
                tx.report(c, rid, manifest.validation_hash),
                manifest,
                repo=repo,
                scope=item["scope"],
                version=item["version"],
            )
            objects.references.add(manifest.file_hash)
        result[row["id"]] = {
            k: item[k]
            for k in (
                "order_id",
                "decision_revision_id",
                "knowledge_snapshot_id",
                "input_generation",
                "payload_hash",
                "validation_hash",
                "kind",
                "scope",
                "version",
                "status",
                "current",
                "file_hash",
                "manifest_hash",
            )
        }
    return result
