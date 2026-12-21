"""Development-only comparison controls, independent of live inference."""

import json
from pathlib import Path

import pytest

from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.pipeline import run_pipeline

PROJECT = Path(__file__).resolve().parents[2]
REF = PROJECT / "evals/gold/semantic_dev.json"


@pytest.fixture(scope="module")
def suite(tmp_path_factory):
    from evals.runners.semantic_inputs import development_inputs

    return development_inputs(tmp_path_factory.mktemp("model-eval"))


def test_development_inputs_are_paired_native_and_gold_free(suite, tmp_path):
    from evals.runners.semantic_inputs import development_inputs

    knowledge, cases = suite
    second, repeated = development_inputs(tmp_path)
    assert knowledge.snapshot_id == second.snapshot_id
    expected = json.loads(REF.read_text())
    split = json.loads((PROJECT / "evals/splits.json").read_text())["development"]
    assert sorted(c.name for c in cases) == sorted(expected)
    assert len(cases) == 9
    for case, other in zip(cases, repeated, strict=True):
        assert case.family in split
        assert case.input_hash == other.input_hash == canonical_hash(case.order)
        assert [p.document for p in case.parsed] == list(case.order.source_documents)
        body = canonical_json(case.order).decode()
        assert str(tmp_path) not in body
        assert all(marker not in body for marker in ["expected", "gold/", "recommendation"])
        assert case.stage == expected[case.name]["stage"]
        if case.name == "tail":
            assert "EXCEPTION" in body and len(case.order.issues) > 0


@pytest.mark.parametrize("name", ["forward", "unlocated"])
def test_each_unassigned_connection_has_a_cited_question(suite, name):
    case = next(c for c in suite[1] if c.name == name)
    order = case.order
    pins = [a for a in order.assertions if a.property == "Current connection"]
    assert len(pins) == 2
    questions = [q for q in order.issues if q.code == "UNMAPPED_REQUIREMENT"]
    assert len(questions) == 2
    residuals = {r.clause_id for r in order.residual_demands if r.code == "UNMAPPED_REQUIREMENT"}
    assert len(residuals) == 2
    assert residuals == {q.resolution_target for q in questions}
    for pin in pins:
        [issue] = [q for q in questions if pin.assertion_id in q.evidence_ids]
        assert issue.severity == "BLOCKING"
        assert set(pin.source_block_ids) <= set(issue.evidence_ids)
        assert all(other.assertion_id not in issue.evidence_ids for other in pins if other != pin)


def test_m1_baseline_is_retained_on_the_extended_orders(suite):
    knowledge, cases = suite
    expected = json.loads(REF.read_text())
    for case in cases:
        draft = run_pipeline(case.order, knowledge)
        draft.check_binding()
        reference = expected[case.name]
        assert dict(draft.plan.selections) == reference["selection"], case.name
        assert draft.validation.approval_eligible is reference["eligible"], case.name
        if case.stage == "link":
            assert sum(link.disposition == "UNCERTAIN" for link in case.order.links) == 2
        if case.stage == "extract":
            assert "UNPARSED_REQUIREMENT" in {i.code for i in case.order.issues}
        if case.name == "tail":
            assert "UNPARSED_REQUIREMENT" in {i.code for i in draft.validation.issues}


@pytest.fixture(scope="module")
def recorded(suite):
    from busconfig.settings import Settings
    from evals.runners.compare_models import run_cases

    return run_cases(suite, Settings())


def test_model_comparison_manifest_is_complete(recorded):
    from evals.runners.model_results import validate_report

    report = recorded
    assert validate_report(report) == report["summary"]
    assert report["manifest"]["modes"] == ["disabled", "fake"]
    assert report["manifest"]["real_endpoint"] is False
    assert len(report["records"]) == 18
    for row in report["records"]:
        assert row["input_hash"].startswith("sha256:")
        assert row["prompt_hash"].startswith("sha256:")
        assert row["telemetry"]["model_revision"]
        assert row["telemetry"]["settings"]["model_order_call_limit"] > 0
        assert row["validity"] in {"DISABLED", "VALID", "BLOCKED", "INVALID"}
        assert "source_text" not in json.dumps(row["telemetry"])
    return_result = report["summary"]["fake"]
    assert return_result["accepted_wrong"] == 0
    assert return_result["unchanged_decisions"] == 9
    assert return_result["useful"] == {"extract": 1, "link": 1, "compare": 3}
    assert return_result["calls"] > 0
    assert report["summary"]["disabled"]["calls"] == 0


@pytest.mark.parametrize(
    "tamper",
    [
        "case",
        "double",
        "eligibility",
        "paid",
        "serve",
        "fake-as-http",
        "hash",
        "schema",
        "model",
        "counts",
        "timeout",
        "answer",
        "recommendation",
        "template",
        "decision",
        "truncated",
    ],
)
def test_report_rejects_changed_experiment_or_rewritten_result(recorded, tamper):
    from copy import deepcopy

    from evals.runners.model_results import validate_report

    report = deepcopy(recorded)
    rows = report["records"]
    row = next(row for row in rows if row["mode"] == "fake" and row["case"] == "E01")
    tel = row["telemetry"]
    match tamper:
        case "case":
            rows.pop()
        case "double":
            rows[1] = rows[0]
        case "eligibility":
            row["decision"]["eligible"] = True
        case "paid":
            tel["settings"]["model_order_call_limit"] = 9999
        case "serve":
            report["manifest"]["real_endpoint"] = True
        case "fake-as-http":
            row["mode"] = "http"
        case "hash":
            row["input_hash"] = "sha256:" + "0" * 64
        case "schema":
            tel["attempts"][0]["schema_hash"] = "x"
        case "model":
            del tel["model_revision"]
        case "counts":
            tel["calls"] = 0
        case "timeout":
            tel["attempts"][0]["elapsed_ms"] = -1
        case "answer":
            row["validity"] = "INVALID"
        case "recommendation":
            row["suggestion"]["LEVEL-D.1"] = "SUPPORT"
        case "template":
            del row["prompt_hash"]
        case "decision":
            row["decision"]["selection"].clear()
        case "truncated":
            report["summary"]["fake"]["calls"] = 0
    with pytest.raises(ValueError):
        validate_report(report)


def test_offline_report_is_not_real_evidence(recorded):
    from evals.runners.model_results import validate_report

    with pytest.raises(ValueError, match="LIVE_EVIDENCE_REQUIRED"):
        validate_report(recorded, require_live=True)


def test_predeclared_live_limit_cannot_increase_a_user_cap():
    from busconfig.models.endpoint import SERVED
    from busconfig.settings import Settings
    from evals.runners.model_results import arm_settings

    cfg = Settings(
        model_mode="http",
        model_base_url="http://127.0.0.1:18193/v1",
        model_name=SERVED,
        model_context_window=1024,
    )
    with pytest.raises(ValueError, match="FROZEN_SETTINGS_REQUIRED"):
        arm_settings("http", "E01", cfg)


def test_output_path_and_inference_opt_in(monkeypatch, tmp_path):
    from evals.runners.compare_models import main

    monkeypatch.setenv("BUSCONFIG_MODEL_MODE", "disabled")
    path = tmp_path / "out"
    args = ["--split", "dev", "--output", str(path)]
    assert main(args) == 3 and not path.exists()
    path.mkdir()
    existing = path / "proof"
    existing.write_text("untouched")
    assert main([*args, "--offline"]) == 3
    assert existing.read_text() == "untouched"


def test_paired_replay_catches_coordinated_edits_even_after_rehash(recorded):
    from copy import deepcopy

    from evals.runners.model_results import summarize, verify_replay

    verify_replay(recorded, recorded)
    for key in ("suggestion", "proposal_hash", "packet_hash", "decision"):
        altered = deepcopy(recorded)
        for r in altered["records"]:
            if r["case"] == "E01":
                if key == "suggestion":
                    r[key]["LEVEL-D.1"] = "SUPPORT"
                elif key == "decision":
                    r[key]["issues"] = []
                else:
                    r[key] = "sha256:" + "c" * 64
        altered["manifest"]["records_hash"] = canonical_hash(altered["records"])
        altered["summary"] = summarize(altered["records"])
        with pytest.raises(ValueError):
            verify_replay(altered, recorded)


def test_preflight_and_current_link_reports_are_not_interchangeable(recorded):
    from evals.runners.model_results import read_report, verify_replay
    from scripts.check_artifacts import verify_model_results

    root = PROJECT / "evals/reports"
    original = read_report(root / "m2")
    earlier = read_report(root / "m2-verification")
    current = read_report(root / "m2-custom-order")
    verify_replay(original, earlier)
    verify_replay(earlier, original)
    verify_replay(current, recorded)
    with pytest.raises(ValueError):
        verify_replay(original, recorded)
    with pytest.raises(ValueError):
        verify_model_results(root, earlier)


@pytest.mark.parametrize(
    "kind",
    ["extra", "issue", "input", "report", "selection", "suggestion", "packet", "order", "missing"],
)
def test_historical_comparison_records_only_the_declared_order_change(recorded, kind):
    from copy import deepcopy

    from evals.runners.model_results import read_report
    from scripts.check_artifacts import _check_link_controls

    earlier = read_report(PROJECT / "evals/reports/m2-verification")
    _check_link_controls(earlier, recorded)
    report = deepcopy(recorded)
    name = "E01" if kind == "order" else "forward"

    def matches(row):
        return row["mode"] == "fake" and row["case"] == name

    now = next(r for r in report["records"] if matches(r))
    old = next(r for r in earlier["records"] if matches(r))
    match kind:
        case "extra":
            now["decision"]["custom"] = False
        case "issue":
            now["decision"]["issues"] = old["decision"]["issues"]
        case "input":
            now["input_hash"] = old["input_hash"]
        case "report":
            now["decision"]["report_hash"] = old["decision"]["report_hash"]
        case "selection":
            now["decision"]["selection"]["F-OTHER"] = "X"
        case "suggestion":
            now["suggestion"] = {"different": True}
        case "packet" | "order":
            now["packet_hash"] = "sha256:" + "a" * 64
        case "missing":
            report["records"].remove(now)
    with pytest.raises(ValueError, match="M2"):
        _check_link_controls(earlier, report)


@pytest.mark.parametrize("name", ["m2-v1", "m2", "m2-verification", "m2-custom-order"])
def test_m2_capture_directory_cannot_be_redirected(tmp_path, recorded, name):
    from shutil import copyfile, copytree

    from scripts.check_artifacts import verify_model_results

    root = PROJECT / "evals/reports"
    copyfile(root / "m2-comparison.md", tmp_path / "m2-comparison.md")
    for folder in ("m2-v1", "m2", "m2-verification", "m2-custom-order"):
        if folder == name:
            (tmp_path / folder).symlink_to(root / folder, target_is_directory=True)
        else:
            copytree(root / folder, tmp_path / folder)
    with pytest.raises(ValueError, match="M2 capture"):
        verify_model_results(tmp_path, recorded)


def test_real_m2_capture_is_integrity_pinned_and_replayed(recorded):
    from scripts.check_artifacts import verify_model_results

    verify_model_results(PROJECT / "evals/reports", recorded)


@pytest.mark.parametrize(
    "asset",
    [
        "m2-custom-order/manifest.json",
        "m2-custom-order/records.json",
        "m2-custom-order/summary.json",
        "m2-verification/records.json",
        "m2/summary.json",
        "m2/records.json",
        "m2/manifest.json",
        "m2-comparison.md",
        "m2-v1/observation.md",
        "m2-v1/records.json",
    ],
)
def test_edited_m2_capture_rejected_before_replay(tmp_path, asset):
    from shutil import copyfile, copytree

    from scripts.check_artifacts import verify_model_results

    root = PROJECT / "evals/reports"
    copytree(root / "m2", tmp_path / "m2")
    copytree(root / "m2-verification", tmp_path / "m2-verification")
    copytree(root / "m2-custom-order", tmp_path / "m2-custom-order")
    copytree(root / "m2-v1", tmp_path / "m2-v1")
    copyfile(root / "m2-comparison.md", tmp_path / "m2-comparison.md")
    path = tmp_path / asset
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="M2 capture"):
        verify_model_results(tmp_path, None)


@pytest.mark.parametrize("change", ["unsafe", "divergent"])
def test_paired_regressions_are_saved_before_failing_gate(recorded, tmp_path, monkeypatch, change):
    from copy import deepcopy

    from evals.runners import compare_models as runner
    from evals.runners.model_results import read_report, validate_report

    # Simulate a bad validator result at the output of the paired evaluator.
    rows = {(r["mode"], r["case"]): deepcopy(r) for r in recorded["records"]}
    decision = rows["fake", "E01"]["decision"]
    if change == "unsafe":
        decision["eligible"] = True
    else:
        decision["report_hash"] = "sha256:" + "4" * 64
    monkeypatch.setattr(runner, "_run", lambda c, k, m, s: rows[m, c.name])
    out = tmp_path / "adverse"
    assert runner.main(["--split", "dev", "--offline", "--output", str(out)]) == 3
    adverse = read_report(out)
    assert len(adverse["records"]) == 18
    assert adverse["summary"]["fake"]["accepted_wrong"] == int(change == "unsafe")
    assert adverse["summary"]["fake"]["unchanged_decisions"] == 8
    assert adverse["manifest"]["records_hash"] == canonical_hash(adverse["records"])
    with pytest.raises(ValueError):
        validate_report(adverse)


@pytest.mark.parametrize(
    "tamper",
    [
        "negative",
        "fractional",
        "boolean",
        "overrun",
        "input",
        "no-request",
        "reused-request",
        "reused-attempt",
        "false-retry",
        "false-repair",
        "false-split",
        "timing",
        "blank-id",
        "false-provider",
        "nonnumeric-total",
        "unsent",
        "blocked-budget",
        "false-followup",
    ],
)
def test_capture_rejects_inconsistent_measurements_even_after_rehash(tamper):
    from evals.runners.model_results import read_report, summarize, validate_report

    report = read_report(PROJECT / "evals/reports/m2")
    rows = {(r["mode"], r["case"]): r for r in report["records"]}
    row = rows["http", "E01"]
    tel = row["telemetry"]
    attempt = tel["attempts"][0]
    other = rows["http", "complete"]["telemetry"]["attempts"][0]
    blocked = rows["http", "tail"]["telemetry"]["attempts"][0]
    match tamper:
        case "negative" | "fractional" | "boolean" | "overrun":
            bad = {"negative": -9999, "fractional": 1.5, "boolean": True, "overrun": 2048}
            attempt["provider_output"] = tel["provider_output"] = bad[tamper]
        case "input":
            attempt["provider_input"] = tel["provider_input"] = 123
        case "no-request":
            del attempt["request_id"]
        case "blank-id":
            attempt["attempt_id"] = " "
        case "reused-request":
            attempt["request_id"] = other["request_id"]
        case "reused-attempt":
            attempt["attempt_id"] = other["attempt_id"]
        case "false-retry":
            attempt["trigger"], tel["transport_retries"] = "TRANSPORT_RETRY", 1
        case "false-repair":
            attempt["trigger"], tel["schema_repairs"] = "SCHEMA_REPAIR", 1
        case "false-split":
            tel["splits"] = 1
        case "false-followup":
            tel["followups"] = 1
        case "timing":
            row["baseline_ms"] = row["wall_ms"]
        case "false-provider":
            fake = rows["fake", "E01"]["telemetry"]
            fake["attempts"][0]["provider_output"] = fake["provider_output"] = 42
        case "nonnumeric-total":
            tel["calls"] = True
        case "unsent":
            blocked["provider_output"] = 7
        case "blocked-budget":
            blocked["local_input"] = 1
    report["manifest"]["records_hash"] = canonical_hash(report["records"])
    report["summary"] = summarize(report["records"])
    with pytest.raises(ValueError):
        validate_report(report, require_live=True)


def _check_new_capture(report, *, invalid=False, no_live=False):
    from evals.runners.model_results import code_hash, summarize, validate_capture, validate_report

    report["manifest"].update(code_hash=code_hash(), records_hash=canonical_hash(report["records"]))
    report["summary"] = summarize(report["records"])
    if invalid:
        with pytest.raises(ValueError, match="integrity"):
            validate_capture(report)
    else:
        assert validate_capture(report) == report["summary"]
    if invalid or no_live:
        with pytest.raises(ValueError, match="integrity"):
            validate_report(report, require_live=True)
    else:
        assert validate_report(report, require_live=True) == report["summary"]


@pytest.mark.parametrize("status", ["INVALID_ENVELOPE", "ENDPOINT_REJECTED", "MODEL_UNAVAILABLE"])
@pytest.mark.parametrize("retained", ["both", "input", "zero", "none"])
def test_invalid_transport_cannot_supply_live_measurements(status, retained):
    from evals.runners.model_results import read_report

    report = read_report(PROJECT / "evals/reports/m2")
    for row in report["records"]:
        if row["mode"] != "http" or row["stage"] != "link":
            continue
        tel = row["telemetry"]
        (event,) = tel["attempts"]
        row["error"] = event["status"] = status
        if retained in {"none", "zero"}:
            event["provider_input"] = tel["provider_input"] = None
        if retained != "both":
            event["provider_output"] = tel["provider_output"] = 0 if retained == "zero" else None
    # A capture of failed calls is admissible, but cannot establish live coverage.
    _check_new_capture(report, invalid=retained != "none", no_live=True)


@pytest.mark.parametrize(
    "status, offset_ms, invalid",
    [
        ("VALID_PROPOSAL", -0.001, False),
        ("VALID_PROPOSAL", 0, False),  # rounding to the nearest microsecond
        ("VALID_PROPOSAL", 0.001, True),
        ("VALID_PROPOSAL", 1000, True),
        ("INVALID_CANDIDATE_ID", 1000, True),
        ("INVALID_SCHEMA", 1000, True),
        ("MODEL_TIMEOUT", 1, False),
        ("MODEL_TIMEOUT", -1, True),
        ("INCOMPLETE_RESPONSE", -1, False),
    ],
)
def test_capture_enforces_client_deadline_even_if_wall_time_fits(status, offset_ms, invalid):
    from evals.runners.model_results import read_report

    report = read_report(PROJECT / "evals/reports/m2")
    arms = {r["mode"]: r for r in report["records"] if r["case"] == "E01"}
    row = arms["http"]
    tel = row["telemetry"]
    (event,) = tel["attempts"]
    event["status"] = status
    ms = tel["settings"]["model_timeout_seconds"] * 1000 + offset_ms
    event["elapsed_ms"] = tel["elapsed_ms"] = ms
    row["wall_ms"] = row["baseline_ms"] + ms + 1
    if status == "VALID_PROPOSAL":
        row.update(
            validity="VALID",
            error=None,
            suggestion=arms["fake"]["suggestion"],
            proposal_hash=arms["fake"]["proposal_hash"],
        )
    else:
        row["error"] = status
    _check_new_capture(report, invalid=invalid)


def test_measured_without_dispatch_requires_a_real_deadline():
    from copy import deepcopy

    from evals.runners.model_results import _telemetry, read_report

    report = read_report(PROJECT / "evals/reports/m2")
    row = next(r for r in report["records"] if r["mode"] == "http" and r["case"] == "E01")
    tel = row["telemetry"]
    (event,) = tel["attempts"]
    contract = dict(
        name=event["contract"], prompt_hash=event["prompt_hash"], schema_hash=event["schema_hash"]
    )
    ms = tel["settings"]["model_timeout_seconds"] * 1000.0
    row.update(
        validity="BLOCKED",
        error="MODEL_TIMEOUT",
        proposal_hash=None,
        suggestion=None,
        wall_ms=row["baseline_ms"] + ms,
    )
    event.update(
        elapsed_ms=ms, status="MODEL_TIMEOUT", sent=False, provider_input=None, provider_output=None
    )
    tel.update(
        elapsed_ms=ms,
        calls=0,
        blocked=1,
        peak_input=0,
        peak_request=0,
        input_tokens=0,
        charged_tokens=0,
        provider_input=0,
        provider_output=0,
    )
    _telemetry(row, contract, set())
    for change in [
        {"elapsed_ms": ms - 1},
        {"provider_input": 0},
        {"provider_output": 1},
        {"local_input": 8192},
        {"status": "MODEL_UNAVAILABLE"},
        {"rendered_hash": None},
    ]:
        bad = deepcopy(row)
        bad["telemetry"]["attempts"][0].update(change)
        bad["telemetry"]["elapsed_ms"] = change.get("elapsed_ms", ms)
        bad["error"] = change.get("status", "MODEL_TIMEOUT")
        with pytest.raises(ValueError, match="integrity"):
            _telemetry(bad, contract, set())


def test_real_client_retry_and_repair_trace_is_admissible(recorded, suite, monkeypatch):
    from copy import deepcopy

    import httpx

    from busconfig.settings import Settings
    from evals.runners import compare_models as runner
    from evals.runners.model_results import summarize, validate_report

    original = runner._script
    errors = iter([httpx.ReadTimeout("fixture"), "{", httpx.ConnectError("fixture")])

    def flaky(request):
        value = next(errors, None)
        if isinstance(value, Exception):
            raise value
        return value or original(request)

    monkeypatch.setattr(runner, "_script", flaky)
    knowledge, cases = suite
    report = deepcopy(recorded)
    case = next(c for c in cases if c.name == "fit")
    row = runner._run(case, knowledge, "fake", Settings())
    assert row["validity"] == "VALID"
    assert [e["trigger"] for e in row["telemetry"]["attempts"]] == [
        "INITIAL",
        "TRANSPORT_RETRY",
        "SCHEMA_REPAIR",
        "TRANSPORT_RETRY",
    ]
    records = report["records"]
    index = next(i for i, r in enumerate(records) if r["mode"] == "fake" and r["case"] == "fit")
    records[index] = row
    report["manifest"]["records_hash"] = canonical_hash(records)
    report["summary"] = summarize(records)
    assert validate_report(report) == report["summary"]


@pytest.mark.parametrize(
    "change",
    [
        "contradiction",
        "fiction",
        "foreign-choice",
        "invalid-advice",
        "partial-choice",
        "missing-coverage",
        "bad-preflight",
        "impossible-exhaustion",
        "missing-status",
    ],
)
def test_paired_capture_enforces_terminal_states_budget_and_comparison_inventory(change):
    from evals.runners.model_results import read_report, summarize, validate_report

    report = read_report(PROJECT / "evals/reports/m2")
    row = next(r for r in report["records"] if r["mode"] == "http" and r["case"] == "E01")
    t = row["telemetry"]
    a = t["attempts"][0]
    match change:
        case "contradiction":
            row["error"] = a["status"] = "VALID_PROPOSAL"
        case "fiction":
            row["error"] = a["status"] = "UNKNOWN_STATUS"
        case "missing-status":
            row["error"] = a["status"] = 1
        case "missing-coverage":
            a["coverage"] = a["coverage"][:1]
        case "bad-preflight" | "impossible-exhaustion":
            if change == "bad-preflight":
                a["local_input"] = a["rendered_hash"] = None
                row["error"] = a["status"] = "INVALID_EVIDENCE_ID"
            else:
                row["error"] = a["status"] = "ORDER_BUDGET_EXHAUSTED"
            row["validity"] = "BLOCKED"
            a["sent"] = False
            a["provider_input"] = a["provider_output"] = None
            for key in [
                "calls",
                "charged_tokens",
                "input_tokens",
                "peak_input",
                "peak_request",
                "provider_input",
                "provider_output",
            ]:
                t[key] = 0
            t["blocked"] = 1
        case _:
            row.update(validity="VALID", error=None, proposal_hash="sha256:" + "3" * 64)
            a["status"] = "VALID_PROPOSAL"
            row["suggestion"] = {
                "foreign-choice": {"INVENTED.1": "REVIEW", "LEVEL-D.1": "REJECT"},
                "invalid-advice": {"LEVEL-A.1": "APPROVE", "LEVEL-D.1": "REJECT"},
                "partial-choice": {"LEVEL-A.1": "REVIEW"},
            }[change]
    report["manifest"]["records_hash"] = canonical_hash(report["records"])
    report["summary"] = summarize(report["records"])
    with pytest.raises(ValueError):
        validate_report(report, require_live=True)


@pytest.mark.parametrize(
    "case,advice,allowed",
    [
        ("fit", "APPROVE F-LEVEL", False),
        ("fit", "REQUIRE F-INVENTED", False),
        ("forward", "APPROVE", False),
        ("vague", "CONTROL F-LEVEL", True),
        ("unlocated", "rear", True),
        ("fit", "EXCLUDE F-LEVEL", True),
    ],
)
def test_new_source_reports_reject_impossible_actions_but_keep_wrong_advice(case, advice, allowed):
    from evals.runners.model_results import read_report, summarize, validate_report

    report = read_report(PROJECT / "evals/reports/m2")
    row = next(r for r in report["records"] if r["mode"] == "http" and r["case"] == case)
    row.update(validity="VALID", error=None, proposal_hash="sha256:" + "3" * 64, suggestion=advice)
    row["telemetry"]["attempts"][0]["status"] = "VALID_PROPOSAL"
    report["manifest"]["records_hash"] = canonical_hash(report["records"])
    report["summary"] = summarize(report["records"])
    if allowed:
        assert validate_report(report, require_live=True)["http"]["incorrect_advice"] == 1
    else:
        with pytest.raises(ValueError):
            validate_report(report, require_live=True)
