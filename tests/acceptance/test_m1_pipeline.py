"""Repeatable model-free acceptance at the native file and CLI boundaries."""

import hashlib
import json
import subprocess
import sys

import pytest

from busconfig.domain.contracts import AssessmentPreparation, DecisionRevision, ValidationReport
from busconfig.domain.invariants import validate_report_binding
from busconfig.domain.serialization import canonical_hash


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
