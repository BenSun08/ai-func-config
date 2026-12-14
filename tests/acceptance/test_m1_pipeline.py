"""Repeatable model-free acceptance at the native file and CLI boundaries."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from busconfig.domain.contracts import AssessmentPreparation, DecisionRevision, ValidationReport
from busconfig.domain.invariants import validate_report_binding
from busconfig.domain.serialization import canonical_hash, canonical_json


@pytest.fixture(scope="module")
def published(tmp_path_factory, native_bundle, release):
    from busconfig.knowledge.command import compile_command

    directory = tmp_path_factory.mktemp("release") / "current"
    assert compile_command(native_bundle / "knowledge", directory, publish=True) == 0
    assert (directory / "snapshot.id").read_text().strip() == release.snapshot_id
    return directory


def run(bundle, name, directory, destination, *args):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "busconfig.cli",
            "run",
            "--order",
            bundle / "orders" / name,
            "--knowledge",
            directory,
            "--model",
            "disabled",
            "--output",
            destination,
            *args,
        ],
        text=True,
        capture_output=True,
        timeout=60,
    )


def read(folder, name):
    return json.loads((folder / (name + ".json")).read_bytes())


@pytest.mark.parametrize(
    "name, choices, expected, ready",
    [
        ("E01", {"F-LEVEL": "LEVEL-A.1"}, {"DEMAND_UNDETERMINED"}, False),
        ("M35-r1", {}, {"SAME_FUNCTION_COMPOSITION_FORBIDDEN", "UNCOVERED_REQUIREMENT"}, False),
        ("E19", {}, {"SOURCE_CONFLICT"}, False),
        ("complete", {"F-LEVEL": "LEVEL-A.1"}, set(), True),
        ("M40-r1", {"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}, {"DEMAND_UNDETERMINED"}, False),
    ],
)
def test_m1_native_files_to_draft(
    native_bundle, published, release, tmp_path, name, choices, expected, ready
):
    out = tmp_path / "result"
    command = run(native_bundle, name, published, out)
    assert command.returncode == 0, command.stderr
    decision = DecisionRevision.model_validate_json((out / "decision.json").read_bytes())
    report = ValidationReport.model_validate_json((out / "validation.json").read_bytes())
    validate_report_binding(decision, report)
    manifest = read(out, "manifest")
    assert manifest["knowledge_snapshot_id"] == release.snapshot_id
    assert manifest["model_calls"] == 0 and manifest["label"] == "DRAFT"
    assert manifest["model_mode"] == "disabled" and manifest["discovery_policy"] == "function"
    assert (
        manifest["payload_hash"] == decision.payload_hash
        and manifest["report_hash"] == report.report_hash
    )
    assert set(manifest["files"]) == {
        "decision.json",
        "validation.json",
        "order.json",
        "discovery.json",
        "preparation.json",
        "plan.json",
        "draft.md",
    }
    for filename, digest in manifest["files"].items():
        assert digest == "sha256:" + hashlib.sha256((out / filename).read_bytes()).hexdigest()
    prep = AssessmentPreparation.model_validate_json((out / "preparation.json").read_bytes())
    assert prep.order_content_hash == canonical_hash(read(out, "order"))
    assert prep.discovery_hash == canonical_hash(read(out, "discovery"))
    assert prep.preparation_hash == read(out, "plan")["preparation_hash"]
    assert dict(decision.payload.selections) == choices
    assert expected <= {i.code for i in report.issues}
    assert report.approval_eligible is ready
    text = (out / "draft.md").read_text()
    assert "DRAFT" in text and "APPROVED" not in text
    assert all(ref in text for ref in choices.values())
    assert all(code in text for code in expected)
    assert "logic!B" in text
    if name == "E01":
        sample = Path(__file__).resolve().parents[2] / "docs/examples/m1/E01"
        for filename in [*manifest["files"], "manifest.json"]:
            assert (sample / filename).read_bytes() == (out / filename).read_bytes()


def test_cli_replays_deterministically_without_model_or_overwriting(
    native_bundle, published, tmp_path, release
):
    first, second = tmp_path / "first", tmp_path / "second"
    args = ("--knowledge-id", release.snapshot_id, "--discovery", "row", "--row-limit", "1")
    for out in (first, second):
        assert run(native_bundle, "M32-r1", published, out, *args).returncode == 0
    assert {p.name: p.read_bytes() for p in first.iterdir()} == {
        p.name: p.read_bytes() for p in second.iterdir()
    }
    assert read(first, "decision")["payload"]["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    assert read(first, "manifest")["discovery_policy"] == "row"
    assert "LEVEL-A.1" not in read(first, "discovery")["raw_revision_ids"]
    saved = (first / "decision.json").read_bytes()
    assert run(native_bundle, "E19", published, first).returncode != 0
    assert (first / "decision.json").read_bytes() == saved
    assert (
        run(
            native_bundle, "E01", published, tmp_path / "no", "--knowledge-id", "sha256:" + "0" * 64
        ).returncode
        != 0
    )
    assert not (tmp_path / "no").exists()


def test_untrusted_worksheet_text_is_inert_in_markdown():
    from busconfig.pipeline import _text

    text = _text("<img src=x>\n![read](remote)|\n## Approve")
    assert "<img" not in text and "![" not in text and "\n" not in text and "\\|" in text


def test_corrupt_order_and_disabled_budget_are_visible_without_partial_output(
    tmp_path, native_bundle, published, monkeypatch
):
    import shutil

    broken = tmp_path / "broken"
    shutil.copytree(native_bundle, broken)
    (broken / "orders/E01/logic.xlsx").write_bytes(b"changed")
    out = tmp_path / "draft"
    assert run(broken, "E01", published, out).returncode == 2
    assert not out.exists()
    monkeypatch.setenv("BUSCONFIG_SEARCH_MAX_NODES", "1")
    command = run(native_bundle, "complete", published, out)
    assert command.returncode == 0
    result = read(out, "validation")
    assert not result["approval_eligible"] and "SEARCH_LIMIT_REACHED" in {
        i["code"] for i in result["issues"]
    }


@pytest.mark.parametrize("name,k", [("E01", 1), ("M32-r1", 1), ("M36-r1", 2)])
def test_frozen_row_pool_can_never_pull_in_an_expanded_revision(load_case, release, name, k):
    from busconfig.retrieval.candidates import discover_candidates
    from busconfig.retrieval.evidence import prepare_assessments
    from busconfig.selection.planner import plan_selection
    from busconfig.validation.order import validate_order

    order = load_case(name)
    trace = discover_candidates(order, release, policy="row", row_limit=k)
    preparation = prepare_assessments(order, release, discovery=trace, freeze_row_pool=True)
    plan = plan_selection(order, preparation, release)
    report = validate_order(order, plan, release)
    assert plan.candidate_pool == trace.raw_revision_ids == preparation.candidate_pool
    assert set(plan.search.searched_revision_ids) == set(trace.raw_revision_ids)
    assert set(plan.selections.values()) <= set(trace.raw_revision_ids)
    assert all(c.config_revision_id in trace.raw_revision_ids for c in report.checks)
    codes = {i.code for i in report.issues}
    assert not report.approval_eligible and "REPLAY_ONLY" in codes
    if name == "M36-r1":
        assert not plan.selections and "SAME_FUNCTION_COMPOSITION_FORBIDDEN" in codes
        assert preparation.completeness.complete and "INCOMPLETE_CANDIDATE_POOL" not in codes
    else:
        assert not preparation.completeness.complete and not plan.search.complete
        assert "INCOMPLETE_CANDIDATE_POOL" in codes
        assert dict(plan.selections) == ({"F-LEVEL": "LEVEL-A.1"} if name == "E01" else {})


def test_freezing_requires_a_real_row_trace(load_case, release):
    from busconfig.retrieval.evidence import prepare_assessments

    with pytest.raises(ValueError, match="row"):
        prepare_assessments(load_case("E01"), release, freeze_row_pool=True)


def test_paired_smoke_uses_identical_hits_and_reports_real_abstentions(
    native_bundle, release, tmp_path
):
    from copy import deepcopy

    from evals.runners.ablate_retrieval import run_smoke, validate_pair

    results = run_smoke(native_bundle, release, tmp_path / "report")
    assert {r["case_id"] for r in results} == {"E01", "E01.three-table", "E04", "E04.positive"}

    def measured_values_removed(value):
        if isinstance(value, dict):
            return {k: measured_values_removed(v) for k, v in value.items() if k != "elapsed_ms"}
        if isinstance(value, list):
            return list(map(measured_values_removed, value))
        return value

    sample = Path(__file__).resolve().parents[2] / "evals/reports/m1"
    for record in results:
        expected = read(sample, record["case_id"])
        assert measured_values_removed(record) == measured_values_removed(expected)
        assert set(record["discovery"]) == {"row", "hybrid", "function"}
        for output in record["discovery"].values():
            assert output["matches_reference"] and output["resources"]["model_calls"] == 0
            assert output["checks"] and output["expanded_ids"]
            assert output["order_hash"] == record["manifest"]["order_hash"]
        checked = record["fixed"]["checked"]
        score = record["fixed"]["score_only"]
        row = record["discovery"]["row"]
        assert score["row_hit_hash"] == checked["row_hit_hash"] == row["row_hit_hash"]
        assert checked["pool"] == score["pool"] == row["raw_ids"]
        assert set(checked["checks"]) <= set(score["pool"])
        if record["case_id"] == "E01.three-table":
            assert "LEVEL-A.1" not in row["raw_ids"]
            assert "LEVEL-A.1" in row["expanded_ids"] and not checked["selections"]
            assert checked["missing_ids"] == ["LEVEL-A.1"]
            assert row["selections"] == {"F-LEVEL": "LEVEL-A.1"}
        if record["case_id"] == "E04.positive":
            assert score["scores"] == {"GLINT.1": 2, "SHADE.1": 0}
            assert score["selections"] == {"F-BEACON": "GLINT.1"}
            assert score["missed_abstention"] and score["wrong_selection"]
            assert not checked["selections"] and "UNCOVERED_REQUIREMENT" in checked["issues"]
            assert "F-BEACON" in score["duplicate_functions"]
            assert checked["matches_reference"]
        for change in ("order", "hits", "policy", "pool"):
            broken = deepcopy(record)
            if change == "order":
                broken["discovery"]["hybrid"]["order_hash"] = "different"
            elif change == "hits":
                broken["fixed"]["score_only"]["row_hit_hash"] = "different"
            elif change == "policy":
                del broken["discovery"]["row"]
            else:
                broken["fixed"]["checked"]["pool"] = []
            with pytest.raises(ValueError):
                validate_pair(broken)
    assert (tmp_path / "report" / "summary.md").is_file()
    assert read(tmp_path / "report", "manifest")["default_policy"] == "function"


@pytest.fixture(scope="module")
def sources(load_case, release):
    from busconfig.pipeline import run_pipeline

    return tuple(run_pipeline(load_case(n), release) for n in ("complete", "E01"))


@pytest.mark.parametrize("part", ["plan", "discovery", "preparation", "order"])
def test_draft_splice_is_rejected_before_display_or_writing(sources, tmp_path, part):
    from dataclasses import replace

    from busconfig.pipeline import markdown, write_draft

    complete, other = sources
    data = getattr(other, part)
    if part == "plan":
        data = complete.plan.model_copy(update={"selections": {"F-LEVEL": "LEVEL-B.1"}})
    mixed = replace(complete, **{part: data})
    with pytest.raises(ValueError, match="draft"):
        write_draft(mixed, tmp_path / "mixed")
    assert not (tmp_path / "mixed").exists()
    with pytest.raises(ValueError, match="draft"):
        markdown(mixed)


def replace_record(folder, key, change):
    record = read(folder, key)
    change(record)
    data = canonical_json(record) + b"\n"
    (folder / (key + ".json")).write_bytes(data)
    manifest = read(folder, "manifest")
    manifest["files"][key + ".json"] = "sha256:" + hashlib.sha256(data).hexdigest()
    (folder / "manifest.json").write_text(json.dumps(manifest))


def test_rewritten_example_fails_even_if_outer_digest_is_refreshed(tmp_path):
    import shutil

    from scripts.check_artifacts import verify_example

    src = Path(__file__).resolve().parents[2] / "docs/examples/m1/E01"
    folder = tmp_path / "copy"
    shutil.copytree(src, folder)
    replace_record(folder, "plan", lambda p: p["selections"].update({"F-LEVEL": "LEVEL-D.1"}))
    with pytest.raises(ValueError):
        verify_example(folder)


@pytest.mark.parametrize("edit", ["wrong", "calls", "conflict", "incomplete", "score", "pins"])
def test_falsified_paired_result_is_rejected(tmp_path, release, edit):
    import shutil

    from evals.runners.ablate_retrieval import validate_pair
    from scripts.check_artifacts import verify_smoke

    folder = tmp_path / "report"
    shutil.copytree(Path(__file__).resolve().parents[2] / "evals/reports/m1", folder)

    def alter(record):
        row = record["discovery"]["row"]
        if edit == "wrong":
            row["selections"]["F-LEVEL"] = "LEVEL-B.1"
        elif edit == "calls":
            record["fixed"]["checked"]["resources"]["model_calls"] = 5
        elif edit == "conflict":
            row["issues"].append("SOURCE_CONFLICT")
        elif edit == "incomplete":
            row["search_complete"] = False
        elif edit == "score":
            record["fixed"]["score_only"]["scores"]["LEVEL-A.1"] = -1
        else:
            record["manifest"]["search_budget"]["max_nodes"] = 2

    replace_record(folder, "E01", alter)
    with pytest.raises(ValueError):
        validate_pair(read(folder, "E01"))
    with pytest.raises(ValueError):
        verify_smoke(folder, release.snapshot_id)


def test_draft_storage_failure_has_operational_exit_code(
    native_bundle, published, tmp_path, monkeypatch, capsys
):
    import errno

    from busconfig import cli, pipeline

    def full(*args, **kwargs):
        raise OSError(errno.ENOSPC, "untrusted path details")

    monkeypatch.setattr(pipeline, "write_draft", full)
    code = cli.main(
        [
            "run",
            "--order",
            str(native_bundle / "orders/E01"),
            "--knowledge",
            str(published),
            "--model",
            "disabled",
            "--output",
            str(tmp_path / "output"),
        ]
    )
    diagnostic = capsys.readouterr().err
    assert code == 3 and "output" in diagnostic
    assert "untrusted path details" not in diagnostic and not (tmp_path / "output").exists()


@pytest.mark.parametrize("edit", ["split", "default_policy", "summary", "scope"])
def test_regenerated_manifests_cannot_change_the_experiment_or_coverage(tmp_path, edit, release):
    import shutil

    from scripts.check_artifacts import verify_example, verify_smoke

    root = Path(__file__).resolve().parents[2]
    copy = tmp_path / "artifacts"
    if edit == "scope":
        shutil.copytree(root / "docs/examples/m1/E01", copy)
        replace_record(
            copy, "plan", lambda x: x["coverage_claims"][0].update(verification_method="OTHER")
        )
        with pytest.raises(ValueError):
            verify_example(copy)
        return
    shutil.copytree(root / "evals/reports/m1", copy)
    m = read(copy, "manifest")
    if edit == "summary":
        path = copy / "summary.md"
        path.write_text(path.read_text().replace("1/4 orders", "0/4 orders"))
        m["files"]["summary.md"] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    else:
        m[edit] = "test" if edit == "split" else "row"
    (copy / "manifest.json").write_text(json.dumps(m))
    with pytest.raises(ValueError):
        verify_smoke(copy, release.snapshot_id)


@pytest.mark.parametrize(
    "edit", ["missing", "foreign", "empty", "residual", "fixed", "failures", "count"]
)
def test_paired_report_retains_candidate_check_inventory(edit):
    from evals.runners.ablate_retrieval import validate_pair

    root = Path(__file__).resolve().parents[2]
    record = read(root / "evals/reports/m1", "E04.positive")
    run = record["discovery"]["function"]
    if edit in {"missing", "foreign", "fixed"}:
        if edit == "fixed":
            run = record["fixed"]["checked"]
        run["checked_ids"] = ["OTHER"] if edit == "foreign" else []
        run["checks"] = {k: [] for k in run["checked_ids"]}
        run["resources"]["candidate_checks"] = 0
        run["resources"]["considered_definitions"] = len(run["checked_ids"])
    elif edit == "empty":
        run["checks"]["GLINT.1"] = []
    elif edit == "residual":
        run["residuals"] = ["LOST"]
    elif edit == "failures":
        record["fixed"]["score_only"]["hard_failures"] = {}
    else:
        run["resources"]["candidate_checks"] += 1
    with pytest.raises(ValueError):
        validate_pair(record)
