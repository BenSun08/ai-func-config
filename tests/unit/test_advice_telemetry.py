"""The private ASSESS checkpoint, using native synthetic inputs and no service."""

import json
from contextlib import nullcontext

import pytest
from test_model_contracts import comparison

from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.models import endpoint
from busconfig.models.compare import COMPARE
from busconfig.models.endpoint import Endpoint, ModelFailure, Reply
from busconfig.models.packet import Frame
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.settings import Settings
from busconfig.workflow import advice
from busconfig.workflow.records import Advice


@pytest.fixture(scope="module")
def preparation(load_case, release):
    return prepare_assessments(load_case("E01"), release)


@pytest.fixture
def profile(monkeypatch):
    # Keep real rendering, charging, schema validation and semantic validation.
    monkeypatch.setattr(Endpoint, "connection", lambda self: nullcontext())
    monkeypatch.setattr(Endpoint, "measure", lambda *args: (23, canonical_hash("private prompt")))
    return advice.bounded(
        Settings(
            model_mode="http",
            model_name=endpoint.SERVED,
            model_base_url="http://127.0.0.1:18193/v1",
        )
    )


def run(monkeypatch, profile, preparation, result):
    def infer(*args, dispatched):
        dispatched()
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(Endpoint, "infer", infer)
    return advice.advise(profile, advice.pin(profile), preparation)


def test_private_report_preserves_attempt_identity_coverage_budget_and_unknown_usage(
    monkeypatch, profile, preparation
):
    result = run(monkeypatch, profile, preparation, Reply(json.dumps(comparison()), None, 0))
    assert result.status == "VALID_PROPOSAL" and result.calls == result.attempts == 1
    data = canonical_json(result)
    assert b"private prompt" not in data and profile.model_base_url.encode() not in data
    assert COMPARE.prompt.encode() not in data and b"response_slots" not in data
    report = json.loads(data)["telemetry"]
    assert report["model_pin"] == advice.pin(profile)
    assert report["model_name"] == endpoint.SERVED
    assert report["model_revision"] == report["tokenizer"] == endpoint.WEIGHTS
    assert report["server"] == endpoint.SERVER and report["template_hash"] == endpoint.CHAT_HASH
    assert report["generation"] == endpoint.GENERATION
    assert report["settings"]["model_timeout_seconds"] == 30
    assert report["settings"]["model_order_call_limit"] == 1
    assert report["settings"]["model_transport_retries"] == 0
    assert report["settings"]["model_schema_repairs"] == 0
    assert report["transport_retries"] == report["schema_repairs"] == report["blocked"] == 0
    assert report["cache_hits"] == report["followups"] == report["splits"] == 0
    assert report["input_tokens"] == report["peak_input"] == 23
    assert report["charged_tokens"] == report["peak_request"] == 23 + profile.model_output_reserve
    assert report["provider_input"] is None and report["provider_output"] == 0
    (attempt,) = report["attempts"]
    assert attempt["request_id"] == result.request_id != attempt["attempt_id"]
    assert attempt["contract"] == COMPARE.name
    assert attempt["prompt_hash"] == canonical_hash(COMPARE.prompt)
    assert attempt["schema_hash"] == canonical_hash(COMPARE.output.model_json_schema())
    assert attempt["rendered_hash"] == canonical_hash("private prompt")
    frame = Frame(preparation.packets[result.function_id])
    assert attempt["packet_hash"] == result.packet_hash == frame.packet_hash
    assert attempt["coverage"] == list(frame.obligations(("LEVEL-A.1",)))
    assert attempt["status"] == "VALID_PROPOSAL" and attempt["trigger"] == "INITIAL"
    assert attempt["sent"] and attempt["provider_input"] is None
    assert attempt["provider_output"] == 0 and attempt["local_input"] == 23
    assert report["elapsed_ms"] == attempt["elapsed_ms"] >= 0
    assert report["timing_scope"] == "client_attempts"
    assert canonical_json(Advice.model_validate_json(data)) == data


@pytest.mark.parametrize(
    "fault,status,sent",
    [
        ("preflight", "MODEL_UNAVAILABLE", False),
        ("oversize", "REQUEST_TOO_LARGE", False),
        ("budget", "ORDER_BUDGET_EXHAUSTED", False),
        ("counts", "TOKEN_COUNT_MISMATCH", True),
        ("timeout", "MODEL_TIMEOUT", True),
        ("schema", "INVALID_SCHEMA", True),
        ("evidence", "INVALID_EVIDENCE_ID", True),
        ("surprise", "MODEL_ERROR", True),
    ],
)
def test_invalid_or_blocked_attempt_retains_only_safe_measurements(
    monkeypatch, profile, preparation, fault, status, sent
):
    def unavailable(*args):
        raise ModelFailure("MODEL_UNAVAILABLE")

    private = "do-not-keep:/private/path?secret=credential"
    if fault == "preflight":
        monkeypatch.setattr(Endpoint, "measure", unavailable)
    if fault == "oversize":
        profile = profile.model_copy(update={"model_input_limit": 22})
    if fault == "budget":
        profile = profile.model_copy(update={"model_order_token_limit": 20})
    reply = {
        "counts": Reply(private, 0, None),
        "timeout": ModelFailure("MODEL_TIMEOUT"),
        "surprise": RuntimeError(private),
        "schema": Reply(private, 23, 2),
        "evidence": Reply(json.dumps(comparison(cites=("O1", private))), 23, 4),
    }.get(fault, AssertionError("Blocked attempts must not dispatch"))
    result = run(monkeypatch, profile, preparation, reply)
    assert result.failure == status and result.comparison is None
    assert result.attempts == 1 and result.calls == int(sent)
    assert private.encode() not in canonical_json(result)
    report = json.loads(canonical_json(result))["telemetry"]
    (attempt,) = report["attempts"]
    assert attempt["sent"] is sent and attempt["status"] == status
    assert report["blocked"] == int(not sent)
    assert attempt["local_input"] == (None if fault == "preflight" else 23)
    assert (attempt["rendered_hash"] is None) == (fault == "preflight")
    assert report["input_tokens"] == (23 if sent else 0)
    assert report["charged_tokens"] == (23 + profile.model_output_reserve if sent else 0)
    if fault in {"timeout", "surprise"}:
        assert report["provider_input"] is report["provider_output"] is None
    elif fault == "counts":
        assert report["provider_input"] == 0 and report["provider_output"] is None
    elif not sent:
        assert report["provider_input"] == report["provider_output"] == 0
        assert attempt["provider_input"] is attempt["provider_output"] is None
    else:
        assert report["provider_input"] == 23
        assert report["provider_output"] == (2 if fault == "schema" else 4)


def test_old_pending_profile_and_changed_generation_never_contact_model(
    monkeypatch, profile, preparation
):
    old = canonical_hash(
        (
            {k: v for k, v in profile.model_dump().items() if k.startswith("model_")},
            endpoint.WEIGHTS,
            endpoint.SERVER,
            endpoint.CHAT_HASH,
            COMPARE.name,
            COMPARE.prompt,
            COMPARE.output.model_json_schema(),
        )
    )
    current = advice.pin(profile)
    monkeypatch.setattr(advice, "ModelClient", lambda *a: pytest.fail("unexpected client"))
    assert current != old
    assert advice.advise(profile, old, preparation).status == "MODEL_PROFILE_MISMATCH"
    monkeypatch.setitem(endpoint.GENERATION, "seed", 123)
    assert current != advice.pin(profile)
    for expected in (old, current):
        result = advice.advise(profile, expected, preparation)
        assert result.status == "MODEL_PROFILE_MISMATCH" and result.attempts == result.calls == 0
        assert "telemetry" not in result.model_dump()


def test_unknown_failure_never_becomes_a_public_code(monkeypatch, profile, preparation):
    private = "private-credential:/example"
    result = run(monkeypatch, profile, preparation, ModelFailure(private))
    assert result.failure == "MODEL_ERROR" and private.encode() not in canonical_json(result)
    assert result.telemetry.attempts[0].status == "MODEL_ERROR"


@pytest.fixture
def assessment(tmp_path, monkeypatch, load_case, release, profile):
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from uuid import uuid4

    from busconfig.workflow import jobs
    from busconfig.workflow.files import BlobStore
    from busconfig.workflow.records import Attempt, Checkpoint, StartRun
    from busconfig.workflow.runner import Runner

    store = BlobStore(tmp_path)
    first = Checkpoint(
        attempt_id="ingest",
        run_id="trial",
        stage="INGEST",
        input_hash=canonical_hash("input"),
        order=load_case("E01"),
    )
    request = StartRun(
        order_id="test",
        actor="synthetic",
        key="test",
        knowledge_snapshot_id=release.snapshot_id,
        expected_generation=0,
        expected_decision_revision_id=None,
    )
    attempt = Attempt(
        "trial",
        "ASSESS",
        uuid4(),
        "assess",
        1,
        canonical_hash("assessment"),
        canonical_hash("snapshot"),
        store.put(canonical_json(first)),
        datetime.now(UTC),
        request,
        advice.pin(profile),
    )
    # Use synthetic state for DB checks. Read and validate actual private bytes.
    repo = SimpleNamespace(
        db=None,
        knowledge=lambda _: release,
        state=lambda _: SimpleNamespace(input_generation=0, working_revision_id=None),
    )
    monkeypatch.setattr(jobs, "verify_checkpoint", lambda *args: None)
    monkeypatch.setattr(Runner, "_check", lambda *args: None)

    def infer(*args, dispatched):
        dispatched()
        return Reply(json.dumps(comparison(advice="REVIEW")), 23, 3)

    monkeypatch.setattr(Endpoint, "infer", infer)
    runner = Runner(repo, store, settings=profile)
    output = runner.process(attempt)
    assert output.advice.comparison.recommendation == "REVIEW"
    return runner, attempt, output


def test_assess_cannot_attach_substituted_or_unbound_advice(assessment):
    from dataclasses import replace
    from uuid import uuid4

    from busconfig.persistence.records import Conflict
    from busconfig.workflow import stages

    runner, attempt, output = assessment
    stages.check_output(runner.repo, runner.store, attempt, output)
    foreign = runner.process(replace(attempt, token=uuid4(), attempt_id="other"))
    for wrong in (foreign.advice, Advice(status="NO_COMPARISON")):
        with pytest.raises(Conflict, match="CHECKPOINT_MISMATCH"):
            stages.check_output(
                runner.repo, runner.store, attempt, output.model_copy(update={"advice": wrong})
            )
    # A schema-valid but invented attempt ID must also fail before attachment.
    data = json.loads(canonical_json(output.advice))
    data["telemetry"]["attempts"][0]["attempt_id"] = uuid4().hex
    forged = Advice.model_validate_json(canonical_json(data))
    with pytest.raises(Conflict, match="CHECKPOINT_MISMATCH"):
        stages.check_output(
            runner.repo, runner.store, attempt, output.model_copy(update={"advice": forged})
        )
    assert str(attempt.token).encode() not in canonical_json(output)
    assert attempt.token.hex.encode() not in canonical_json(output)


@pytest.mark.parametrize("legacy", [False, True])
def test_checkpoint_reopens_without_model_and_decision_is_identical(
    assessment, release, legacy, monkeypatch
):
    from dataclasses import replace

    from busconfig.pipeline import run_pipeline
    from busconfig.workflow.files import BlobStore
    from busconfig.workflow.records import Checkpoint
    from busconfig.workflow.runner import Runner

    runner, attempt, output = assessment
    data = json.loads(canonical_json(output))
    if legacy:
        data["advice"] = {
            k: data["advice"][k]
            for k in (
                "schema_version",
                "status",
                "function_id",
                "packet_hash",
                "attempts",
                "calls",
                "request_id",
                "comparison",
            )
        }
    raw = canonical_json(data)
    digest = runner.store.put(raw)
    monkeypatch.setattr(advice, "ModelClient", lambda *a: pytest.fail("unexpected inference"))
    restarted = Runner(runner.repo, BlobStore(runner.store.root))
    reopened = Checkpoint.model_validate_json(restarted.store.read(digest))
    assert canonical_json(reopened) == raw
    assert ("telemetry" in reopened.advice.model_dump()) is not legacy
    for stage in ("PLAN", "VALIDATE"):
        attempt = replace(attempt, stage=stage, attempt_id=stage, previous=digest)
        output = restarted.process(attempt)
        assert canonical_json(output.advice) == canonical_json(reopened.advice)
        digest = restarted.store.put(canonical_json(output))
    baseline = run_pipeline(
        output.order, release, decision_revision_id=output.decision.decision_revision_id
    )
    assert canonical_json(output.decision) == canonical_json(baseline.decision)
    assert canonical_json(output.validation) == canonical_json(baseline.validation)
    assert dict(output.decision.payload.selections) == {"F-LEVEL": "LEVEL-A.1"}


def test_unexpected_client_report_never_blocks_a_deterministic_result(
    monkeypatch, profile, preparation
):
    original = advice.ModelClient.report
    monkeypatch.setattr(
        advice.ModelClient, "report", lambda c: dict(original(c), raw_reply="private-marker")
    )
    result = run(monkeypatch, profile, preparation, Reply(json.dumps(comparison())))
    assert b"private-marker" not in canonical_json(result)
    assert result.status == "MODEL_ERROR" and result.comparison is None


@pytest.mark.parametrize("field", ["generation", "settings", "coverage"])
def test_schema_valid_foreign_telemetry_cannot_be_accepted(
    monkeypatch, profile, preparation, field
):
    original = advice.ModelClient.report

    def changed(client):
        report = original(client)
        if field == "generation":
            report["generation"]["seed"] += 1
        elif field == "settings":
            report["settings"]["model_order_token_limit"] += 1
        else:
            report["attempts"][0]["coverage"] = (canonical_hash("foreign"),)
        return report

    monkeypatch.setattr(advice.ModelClient, "report", changed)
    result = run(monkeypatch, profile, preparation, Reply(json.dumps(comparison())))
    assert result.status == "MODEL_ERROR" and result.comparison is result.telemetry is None
    assert result.calls == result.attempts == 1


def test_private_record_rejects_extra_fields_coercion_or_divergent_totals(
    monkeypatch, profile, preparation
):
    from pydantic import ValidationError

    result = run(monkeypatch, profile, preparation, Reply(json.dumps(comparison()), 23, 0))
    trace = result.telemetry
    for patch in (
        {"provider_output": None},
        {"calls": True},
        {"calls": "1"},
        {"charged_tokens": 23},
        {"elapsed_ms": -1},
        {"model_base_url": profile.model_base_url},
        {"transport_retries": 1},
    ):
        with pytest.raises(ValidationError):
            trace.model_copy(update=patch)
    for patch in (
        {"status": "/private/path"},
        {"coverage": ("source body",)},
        {"attempt_id": "bad-id"},
        {"sent": 1},
        {"provider_output": False},
    ):
        with pytest.raises(ValidationError):
            trace.attempts[0].model_copy(update=patch)
    with pytest.raises(ValidationError):
        result.model_copy(update={"request_id": "0" * 32})


def test_public_run_status_keeps_only_the_existing_model_summary():
    from busconfig.workflow.records import RunStatus

    assert {name for name in RunStatus.model_fields if name.startswith("model_")} == {
        "model_pin",
        "model_error_code",
        "model_failures",
    }
    schema = canonical_json(RunStatus.model_json_schema())
    for private in (b"advice", b"telemetry", b"attempt_binding", b"provider_input"):
        assert private not in schema
