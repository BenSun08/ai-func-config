"""Read-only operator snapshot. Never open source files or model checkpoints."""

import json
import re
import sys
import time
from collections import Counter

import httpx
from psycopg import IsolationLevel

from busconfig.domain.serialization import canonical_hash
from busconfig.export.worker import _SAFE as EXPORT_ERRORS
from busconfig.models.endpoint import SERVED, Endpoint, ModelFailure
from busconfig.persistence.migrate import Database, check_current
from busconfig.persistence.records import Missing
from busconfig.settings import Settings, load_settings
from busconfig.workflow import jobs
from busconfig.workflow.runner import _ERRORS as RUN_ERRORS
from busconfig.workflow.telemetry import failure_code

_RECENT = 20
_DETAILS = 100
_RUN_ID = re.compile(r"RUN-[0-9a-f]{32}")
_SYSTEM_ID = re.compile(r"(?:RUN-|EX-)[0-9a-f]{32}|(?:ORDER-|REV-|CHECK-|sha256:)[0-9a-f]{64}")
_ERRORS = (
    RUN_ERRORS
    | EXPORT_ERRORS
    | {
        "ATTEMPT_LIMIT",
        "EXPORT_ERROR",
        "EXPORT_REJECTED",
    }
)
# Issue.code permits free text. Publish only recognised operational diagnostics.
_ISSUES = {
    "PARSE_INCOMPLETE",
    "FORMULA_CACHE_MISSING",
    "FORMULA_CACHE_UNVERIFIED",
    "IDENTITY_INCOMPLETE",
    "MISSING_ORDER_FIELD",
    "CURRENT_DESCRIPTION_MISSING",
    "CONNECTION_MODE_UNKNOWN",
    "SIGNAL_DEFINITION_MISSING",
    "SUBMISSION_REVIEW_REQUIRED",
    "UNVERIFIED_ORDER_SCOPE",
    "SOURCE_REPLAY_MISMATCH",
    "LINK_SCOPE_LIMIT",
    "UNPARSED_REQUIREMENT",
    "UNMAPPED_REQUIREMENT",
    "CATALOG_UNKNOWN_REQUIREMENT",
    "RESIDUAL_DEMAND",
    "BASELINE_MISSING",
    "AMBIGUOUS_JOIN",
    "SOURCE_CONFLICT",
    "ATTRIBUTE_BODY_CONFLICT",
    "UNKNOWN_REQUIRED_FIELD",
    "UNSUPPORTED_BEHAVIOR_CHECK",
    "UNVERIFIED_BEHAVIOR",
    "ALLOCATION_FIELD_CONFLICT",
    "COMPOSITION_FAILED",
    "UNSUPPORTED_COMPOSITION",
    "MULTIPLE_CONFIGS_FOR_FUNCTION",
    "CONFIG_FUNCTION_MISMATCH",
    "CONFIG_NOT_IN_SNAPSHOT",
    "UNKNOWN_CONFIG_REVISION",
    "SNAPSHOT_MISMATCH",
    "ASSESSMENT_MISMATCH",
    "PREFERENCE_MISMATCH",
    "DEPENDENCY_REPLAY_MISMATCH",
    "COVERAGE_REPLAY_MISMATCH",
    "REVIEW_CHOICE_MISMATCH",
    "UNVERIFIED_REVIEW",
    "RULE_CARDINALITY_CONFLICT",
    "SAME_FUNCTION_COMPOSITION_FORBIDDEN",
    "DEPENDENCY_CONFLICT",
    "UNSTABLE_DEPENDENCY",
    "UNVERIFIED_RESOURCE",
    "UNWANTED_SHARED_OUTPUT",
    "RESOURCE_CONFLICT",
    "UNCOVERED_REQUIREMENT",
    "UNJUSTIFIED_SELECTION",
    "INELIGIBLE_SELECTION",
    "EXCLUDED_FUNCTION_SELECTED",
    "SELECTION_CLEARED",
    "MISSING_RULE_CONTEXT",
    "MISSING_ASSESSMENT_CONTEXT",
    "INCOMPLETE_PREPARATION",
    "PREPARATION_LIMIT_REACHED",
    "SEARCH_LIMIT_REACHED",
    "INCOMPLETE_SELECTION",
    "MISSING_REQUIRED_SELECTION",
    "DEMAND_UNDETERMINED",
    "UNRESOLVED_DEMAND",
    "AMBIGUOUS_CHOICE",
    "NO_MATCH_FOUND",
}
_INVALID = {
    "INVALID_ENVELOPE",
    "INVALID_SCHEMA",
    "INCOMPLETE_RESPONSE",
    "UNBOUND_RESPONSE",
    "INCOMPLETE_COMPARISON",
    "UNVERIFIED_COMPARISON",
    "INVALID_FUNCTION_ID",
    "INVALID_CANDIDATE_ID",
    "INVALID_REQUIREMENT_ID",
    "INVALID_EVIDENCE_ID",
    "INCOMPLETE_PROPOSAL",
    "DUPLICATE_PROPOSAL",
    "UNSUPPORTED_CLAIM",
    "HARD_FAILURE",
    "TOKEN_COUNT_MISMATCH",
}
_UNAVAILABLE = {"MODEL_UNAVAILABLE", "MODEL_TIMEOUT", "TOKENIZER_UNAVAILABLE"}


def _identity(value):
    if value is None or _SYSTEM_ID.fullmatch(value):
        return value
    return canonical_hash(value)


def _error(code):
    return code if code is None or code in _ERRORS else "OTHER"


def _issue_code(code):
    return code if code in _ISSUES else "OTHER"


def _model_error(code):
    return code if code in {None, "MODEL_PROFILE_MISMATCH"} else failure_code(code)


def model_status(settings: Settings) -> dict:
    """Identity alone does not establish server properties, tokenization or inference."""
    mode = settings.model_mode
    status = "disabled" if mode == "disabled" else "unverified"
    if mode == "http":
        try:
            # Reuse the adapter's exact loopback policy, bounded reader and no redirects.
            end = time.monotonic() + min(settings.model_timeout_seconds, 2.0)
            endpoint = Endpoint(settings, None)
            with endpoint.connection() as client:
                models = endpoint._json(client, end, "/v1/models").get("data")
            if isinstance(models, list) and any(
                isinstance(m, dict) and m.get("id") == SERVED for m in models
            ):
                # The HTTP timeout cannot account for decoding or closing the client.
                status = "identity_verified" if time.monotonic() < end else "unavailable"
        except ModelFailure as exc:
            if exc.code in _UNAVAILABLE:
                status = "unavailable"
        except (OSError, httpx.HTTPError):
            status = "unavailable"
    return {"mode": mode, "status": status, "inference_calls": 0}


def _queues(c):
    workflow = c.execute("""
        SELECT count(*) AS total, count(*) FILTER (WHERE status='QUEUED') AS queued,
               count(*) FILTER (WHERE status='RUNNING') AS running,
               count(*) FILTER (WHERE status='RUNNING' AND lease_until<=now()) AS expired_leases,
               count(*) FILTER (WHERE status='FAILED') AS failed,
               count(*) FILTER (WHERE status='WAITING_REVIEW') AS waiting_review,
               coalesce(sum(stale_responses),0) AS stale_responses,
               coalesce(sum(search_limits),0) AS search_limits,
               coalesce(sum(unresolved_count),0) AS unresolved_count,
               coalesce(sum(model_failures),0) AS model_failures
        FROM workflow_run
    """).fetchone()
    workflow.update(
        c.execute("""
        SELECT count(*) FILTER (WHERE number>1) AS retries,
               count(*) FILTER (WHERE outcome='EXPIRED') AS expired_attempts
        FROM workflow_attempt
    """).fetchone()
    )
    workflow.update(
        c.execute("""
        SELECT count(*) AS unresolved_functions
        FROM workflow_run w JOIN decision_revision d ON d.id=w.result_revision_id
        CROSS JOIN LATERAL jsonb_array_elements(document(d.payload)->'assessments') a
        WHERE a->>'resolution' NOT IN ('PROPOSED','EXCLUDED')
    """).fetchone()
    )
    errors = Counter()
    for row in c.execute("""
        SELECT model_error_code, sum(model_failures) AS n
        FROM workflow_run WHERE model_failures>0 GROUP BY model_error_code
    """):
        errors[_model_error(row["model_error_code"])] += row["n"]
    workflow.update(
        model_errors=dict(errors),
        model_unavailable=sum(errors[code] for code in _UNAVAILABLE),
        model_invalid=sum(errors[code] for code in _INVALID),
    )
    exports = c.execute("""
        SELECT count(*) AS total, count(*) FILTER (WHERE status='QUEUED') AS queued,
               count(*) FILTER (WHERE status='RUNNING') AS running,
               count(*) FILTER (WHERE status='RUNNING' AND lease_until<=now()) AS expired_leases,
               count(*) FILTER (WHERE status='FAILED') AS failed,
               coalesce(sum(greatest(attempt-1,0)),0) AS retries
        FROM export_job
    """).fetchone()
    for queue in workflow, exports:
        # Same eligibility as claim(), including work awaiting lease recovery.
        queue["queue_depth"] = queue["queued"] + queue["expired_leases"]
    return workflow, exports


# Count each prepared comparison once, including rejected alternatives. A packet
# and the final validation can both contain copies of the same comparison.
_CHECKS = """
    SELECT item->>'check_id' AS check_id, item->>'config_revision_id' AS config_id,
           item->>'outcome' AS outcome, coalesce(
               item#>>'{operands,order_state}'='CONFLICT' OR
               item#>>'{operands,candidate_state}'='CONFLICT', false) AS conflicting
    FROM workflow_run w JOIN decision_evidence e ON e.decision_revision_id=w.result_revision_id
    CROSS JOIN LATERAL jsonb_path_query(
        document(e.body),'$.preparation.assessments.*[*].checks[*]'
    ) item
    WHERE (%s::text IS NULL OR w.id=%s)
"""


def _checks(c, run_id=None):
    return c.execute(
        """
        SELECT count(*) AS total, count(*) FILTER (WHERE outcome='UNKNOWN') AS unknown,
               count(*) FILTER (WHERE outcome='FAIL') AS failed,
               count(*) FILTER (WHERE conflicting) AS conflicting
        FROM ("""
        + _CHECKS
        + ") checks",
        (run_id, run_id),
    ).fetchone()


def _recent(c):
    runs = [
        dict(
            run_id=_identity(r["id"]),
            order_ref=canonical_hash(r["order_id"]),
            stage=r["stage"],
            status=r["status"],
            input_generation=r["input_generation"],
            result_revision_id=_identity(r["result_revision_id"]),
            error_code=_error(r["error_code"]),
            model_error_code=_model_error(r["model_error_code"]),
            changed_at=r["changed_at"].isoformat(),
        )
        for r in c.execute(
            """
            SELECT id, order_id, stage, status, input_generation, result_revision_id,
                   error_code, model_error_code, changed_at
            FROM workflow_run ORDER BY changed_at DESC,id LIMIT %s
        """,
            (_RECENT,),
        )
    ]
    exports = [
        dict(
            export_id=_identity(r["id"]),
            result_revision_id=_identity(r["decision_revision_id"]),
            status=r["status"],
            attempt=r["attempt"],
            error_code=_error(r["error_code"]),
            changed_at=r["changed_at"].isoformat(),
        )
        for r in c.execute(
            """
            SELECT id, decision_revision_id, status, attempt, error_code, changed_at
            FROM export_job JOIN export_request USING(id)
            ORDER BY changed_at DESC,id LIMIT %s
        """,
            (_RECENT,),
        )
    ]
    return runs, exports


def _trace(c, run_id, observed):
    run = jobs.status(c, run_id)
    snapshot = c.execute(
        """
        SELECT s.id, r.working_decision_revision_id, r.input_generation
        FROM order_snapshot s JOIN order_root r ON r.id=s.order_id
        WHERE s.order_id=%s AND s.input_generation=%s
    """,
        (run.order_id, run.input_generation),
    ).fetchone()
    attempts = []
    for a in run.attempts:
        seconds = ((a.finished_at or observed) - a.started_at).total_seconds()
        attempts.append(
            dict(
                attempt_id=a.attempt_id,
                stage=a.stage,
                number=a.number,
                outcome=a.outcome,
                input_hash=a.input_hash,
                output_hash=a.output_hash,
                error_code=_error(a.error_code),
                started_at=a.started_at.isoformat(),
                finished_at=a.finished_at.isoformat() if a.finished_at else None,
                # Database clocks may go backwards. Retain the original timestamps.
                elapsed_ms=round(seconds * 1000, 3) if seconds >= 0 else None,
            )
        )
    trace = dict(
        run_id=_identity(run.run_id),
        order_ref=canonical_hash(run.order_id),
        input_generation=run.input_generation,
        order_snapshot_id=_identity(snapshot["id"]),
        knowledge_snapshot_id=run.knowledge_snapshot_id,
        result_revision_id=_identity(run.result_revision_id),
        version=run.version
        if run.version == jobs.execution_version()
        else canonical_hash(run.version),
        status=run.status,
        stage=run.stage,
        attempts=attempts,
        error_code=_error(run.error_code),
        model_pin=run.model_pin,
        model_error_code=_model_error(run.model_error_code),
        unresolved_count=run.unresolved_count,
        search_limits=run.search_limits,
        model_failures=run.model_failures,
        stale_responses=run.stale_responses,
    )
    if not run.result_revision_id:
        return trace

    current = (
        run.result_revision_id == snapshot["working_decision_revision_id"]
        and run.input_generation == snapshot["input_generation"]
    )
    trace["working_scope"] = "CURRENT" if current else "HISTORICAL"
    trace["selections"] = {
        canonical_hash(s["function_id"]): canonical_hash(s["config_revision_id"])
        for s in c.execute(
            """
            SELECT function_id, config_revision_id FROM selection WHERE decision_revision_id=%s
        """,
            (run.result_revision_id,),
        )
    }
    trace["checks"] = _checks(c, run_id)
    trace["check_details"] = [
        dict(
            check_id=_identity(r["check_id"]),
            function_ref=canonical_hash(r["function_id"]),
            config_ref=canonical_hash(r["config_id"]),
            conflicting=r["conflicting"],
            outcome=r["outcome"]
            if r["outcome"] in {"PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"}
            else "OTHER",
        )
        for r in c.execute(
            """
            SELECT a.*, k.function_id FROM ("""
            + _CHECKS
            + """) a
            JOIN config_revision k ON k.id=a.config_id
            ORDER BY conflicting DESC, (outcome='UNKNOWN') DESC,
                     (outcome='FAIL') DESC, check_id LIMIT %s
        """,
            (run_id, run_id, _DETAILS),
        )
    ]
    trace["check_details_truncated"] = trace["checks"]["total"] > len(trace["check_details"])
    # The worker publishes the first report atomically. Later reports belong to review.
    trace["issue_codes"] = sorted(
        {
            _issue_code(row["code"])
            for row in c.execute(
                """
            SELECT item->>'code' AS code FROM (
                SELECT body FROM validation_report
                WHERE decision_revision_id=%s ORDER BY sequence LIMIT 1
            ) initial CROSS JOIN LATERAL jsonb_array_elements(document(body)->'issues') item
        """,
                (run.result_revision_id,),
            )
        }
    )
    return trace


def summary(db: Database, settings: Settings, *, run_id: str | None = None) -> dict:
    """Queue gauges and historical totals, with a bounded sample of recent jobs."""
    with db.connect() as c:
        c.read_only = True
        c.isolation_level = IsolationLevel.REPEATABLE_READ
        observed = c.execute("SELECT now() AS observed").fetchone()["observed"]
        workflow, exports = _queues(c)
        recent_runs, recent_exports = _recent(c)
        result = dict(
            observed_at=observed.isoformat(),
            workflow=workflow,
            exports=exports,
            checks=_checks(c),
            recent_runs=recent_runs,
            recent_exports=recent_exports,
        )
        if run_id is not None:
            result["run"] = _trace(c, run_id, observed)
    # No network request while holding a database snapshot.
    result["model"] = model_status(settings)
    return result


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args and (len(args) != 2 or args[0] != "--run-id" or not _RUN_ID.fullmatch(args[1])):
        print(json.dumps({"error": "INVALID_ARGUMENTS"}))
        return 2
    try:
        settings = load_settings()
        db = Database.from_env()
        check_current(db)
        result = summary(db, settings, run_id=args[1] if args else None)
        print(json.dumps(result, sort_keys=True))
        return 0
    except Missing:
        print(json.dumps({"error": "RUN_NOT_FOUND"}))
        return 4
    except Exception:
        # Transport, database and configuration errors can include private inputs.
        print(json.dumps({"error": "MONITOR_UNAVAILABLE"}))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
