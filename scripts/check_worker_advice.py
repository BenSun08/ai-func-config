"""Exercise optional HTTP advice on one synthetic order and resume with a model-free worker."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from busconfig.orders.native import load_native_order
from busconfig.pipeline import run_pipeline
from busconfig.settings import load_settings
from busconfig.workflow.files import BlobStore
from busconfig.workflow.records import Checkpoint
from synthetic.renderers.demo import render_demo
from tests.postgres import isolated_schema
from tests.workflow_cases import invoke_worker, setup_run


def measure(root: Path) -> dict:
    settings = load_settings()
    if settings.model_mode != "http":
        raise ValueError("EXPLICIT_HTTP_REQUIRED")
    bundle = root / "inputs"
    render_demo(bundle)
    directory = bundle / "knowledge"
    knowledge = compile_knowledge(
        KnowledgeInputs.model_validate_json((directory / "knowledge-inputs.json").read_bytes()),
        directory=directory,
    ).validated_snapshot()

    def load(name):
        return load_native_order(bundle / "orders" / name, knowledge)

    with isolated_schema() as db:
        runner, request = setup_run(db, knowledge, bundle, load, root / "files", settings=settings)
        job = runner.enqueue(request)
        assert runner.run_once() and runner.run_once()
        done = runner.status(job.run_id)
        assert [a.stage for a in done.attempts] == ["INGEST", "ASSESS"]
        assert all(a.outcome == "SUCCEEDED" for a in done.attempts)
        # A separate CLI process resumes the same database and objects without inference.
        invoke_worker(db, runner, "--drain")
        done = runner.status(job.run_id)
        assert done.status == "SUCCEEDED" and len(done.attempts) == 4
        files = BlobStore(root / "files")
        checkpoints = []
        for item in done.attempts[1:]:
            raw = files.read(item.output_hash)
            saved = Checkpoint.model_validate_json(raw)
            assert saved.attempt_id == item.attempt_id and canonical_json(saved) == raw
            checkpoints.append(saved)
        first, plan, final = checkpoints
        result = first.advice
        assert result == plan.advice == final.advice and result.attempt_binding
        trace = result.telemetry
        assert trace and trace.model_pin == job.model_pin
        assert trace.calls == 1, "NO_INFERENCE_DISPATCH"
        assert result.status == trace.attempts[0].status
        assert trace.attempts[0].sent and trace.attempts[0].coverage
        assert result.request_id.encode() not in canonical_json(done)
        assert result.failure == done.model_error_code
        baseline = run_pipeline(
            final.order, knowledge, decision_revision_id=done.result_revision_id
        )
        assert canonical_json(baseline.decision) == canonical_json(final.decision)
        assert canonical_json(baseline.validation) == canonical_json(final.validation)
        assert final.validation.approval_eligible
        assert dict(final.decision.payload.selections) == {"F-LEVEL": "LEVEL-A.1"}
        return {
            "case": "complete",
            "outcome": result.status,
            "attempt_digest": canonical_hash(trace),
            "input_tokens": trace.input_tokens,
            "provider_input": trace.provider_input,
            "provider_output": trace.provider_output,
            "elapsed_ms": trace.elapsed_ms,
            "calls": trace.calls,
            "resumed_stages": [plan.stage, final.stage],
            "decision_and_report_identical": True,
        }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run the verification with assertions enabled")
    with TemporaryDirectory() as temp:
        print(json.dumps(measure(Path(temp)), sort_keys=True))
