"""Reproduce native artifacts and check the recorded local inference measurements."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.serialization import canonical_json, reject_duplicate_json_keys
from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from busconfig.orders.native import load_native_order
from busconfig.pipeline import run_pipeline, write_draft
from evals.runners.ablate_retrieval import (
    SMOKE,
    _summary,
    measured_result,
    run_smoke,
    validate_pair,
)
from scripts import release_report
from synthetic.renderers.demo import render_demo


def read(path):
    data = path.read_bytes()
    reject_duplicate_json_keys(data)
    return json.loads(data)


def verify_inventory(folder, names):
    if folder.is_symlink() or (folder / "manifest.json").is_symlink():
        raise ValueError("Invalid manifest location")
    manifest = read(folder / "manifest.json")
    if set(manifest["files"]) != names or manifest["model_calls"] != 0:
        raise ValueError("Unexpected artifact inventory or model calls")
    for name in names:
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing artifact {name}")
        if "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest() != manifest["files"][name]:
            raise ValueError(f"File digest differs for {name}")
    return manifest


def _fixture(directory):
    native = directory / "native"
    render_demo(native)
    src = native / "knowledge"
    inputs = KnowledgeInputs.model_validate_json((src / "knowledge-inputs.json").read_bytes())
    return native, compile_knowledge(inputs, directory=src).validated_snapshot()


def verify_example(folder):
    names = {
        "order.json",
        "discovery.json",
        "preparation.json",
        "plan.json",
        "decision.json",
        "validation.json",
        "draft.md",
    }
    manifest = verify_inventory(folder, names)
    with TemporaryDirectory() as directory:
        root = Path(directory)
        native, knowledge = _fixture(root)
        order = load_native_order(native / "orders/E01", knowledge)
        draft = run_pipeline(order, knowledge)
        if (
            dict(draft.decision.payload.selections) != {"F-LEVEL": "LEVEL-A.1"}
            or draft.validation.approval_eligible
        ):
            raise ValueError("Unexpected reference outcome for E01")
        replay = write_draft(draft, root / "draft")
        if canonical_json(manifest) != canonical_json(replay) or any(
            (root / "draft" / name).read_bytes() != (folder / name).read_bytes() for name in names
        ):
            raise ValueError("Draft differs from fresh native replay")
    return knowledge.snapshot_id


def verify_smoke(folder, knowledge_id):
    manifest = verify_inventory(folder, {"summary.md", *(f"{name}.json" for name in SMOKE)})
    if (
        manifest.get("cases") != list(SMOKE)
        or manifest.get("knowledge_snapshot_id") != knowledge_id
        or manifest.get("split") != "development"
        or manifest.get("default_policy") != "function"
        or type(manifest.get("model_calls")) is not int
    ):
        raise ValueError("Unexpected paired manifest")
    records = []
    for key in SMOKE:
        record = read(folder / (key + ".json"))
        validate_pair(record)
        if record["case_id"] != key or not all(
            r["matches_reference"] for r in record["discovery"].values()
        ):
            raise ValueError("Unexpected case result")
        records.append(record)
    if (folder / "summary.md").read_bytes() != _summary(records).encode():
        raise ValueError("Summary does not reproduce from the recorded measurements")
    with TemporaryDirectory() as directory:
        native, knowledge = _fixture(Path(directory))
        if knowledge.snapshot_id != knowledge_id:
            raise ValueError("Unexpected native knowledge identity")
        replay = run_smoke(native, knowledge, Path(directory) / "paired")
        if any(
            measured_result(a) != measured_result(b) for a, b in zip(records, replay, strict=True)
        ):
            raise ValueError("Recorded performance case differs from fresh native replay")


M2_CAPTURE = "sha256:e619136de15907bf716bb710045589f4b1ecf94c5b056db1c84d66ae8f59f226"


M2_VERIFICATION = "sha256:0992519fbb986f5f4a6221241882bdceff04cc7e7d60ed2819425d622a4785ff"


M2_CUSTOM_ORDER = "sha256:1b204e0b6b4a5cff4ca01b1733b21e88d19ec05f1ed1a4281a5bcef7c19bd66e"


def _check_link_controls(previous, current):
    """Limit changes between verified M2 controls to ownership questions on two orders."""
    from evals.runners.model_results import _stable

    def controls(report):
        return {
            (row["mode"], row["case"]): json.loads(_stable(row))
            for row in report["records"]
            if row["mode"] in {"disabled", "fake"}
        }

    def differences(left, right):
        if left.keys() != right.keys():
            raise ValueError("Unexpected M2 control fields")
        return {key for key in left if canonical_json(left[key]) != canonical_json(right[key])}

    before, after = controls(previous), controls(current)
    changed = {(mode, case) for mode in ("disabled", "fake") for case in ("forward", "unlocated")}
    if before.keys() != after.keys() or not changed <= before.keys():
        raise ValueError("Missing M2 controls")
    for key, prior in before.items():
        measured = after[key]
        if key not in changed:
            if canonical_json(prior) != canonical_json(measured):
                raise ValueError("Unexpected M2 control difference")
            continue
        # Both connections now need an owner. Each decision summarizes
        # distinct issue codes. Verify the full current hashes by replay.
        old, new = prior["decision"], measured["decision"]
        if (
            differences(prior, measured) != {"input_hash", "decision"}
            or differences(old, new) != {"issues", "payload_hash", "report_hash"}
            or new["issues"] != sorted([*old["issues"], "UNMAPPED_REQUIREMENT"])
        ):
            raise ValueError("Unexpected M2 link control difference")


def verify_model_results(folder, replay):
    """A reviewed byte pin covers measurements. Reproduce deterministic controls separately."""
    from busconfig.domain.serialization import canonical_hash
    from evals.runners.model_results import read_report, validate_report, verify_replay

    names = ("m2", "m2-v1", "m2-verification", "m2-custom-order")
    if folder.is_symlink() or any((folder / name).is_symlink() for name in names):
        raise ValueError("Invalid M2 capture directory")
    files = [folder / "m2" / f"{part}.json" for part in ("manifest", "records", "summary")]
    files.extend(folder / "m2-v1" / f"{part}.json" for part in ("manifest", "records", "summary"))
    files.append(folder / "m2-v1" / "observation.md")
    files.append(folder / "m2-comparison.md")
    if (
        any(p.is_symlink() or not p.is_file() for p in files)
        or canonical_hash([hashlib.sha256(p.read_bytes()).hexdigest() for p in files]) != M2_CAPTURE
    ):
        raise ValueError("M2 capture differs from reviewed results")
    extra = folder / "m2-verification"
    verification_files = [extra / f"{part}.json" for part in ("manifest", "records", "summary")]
    if (
        any(p.is_symlink() or not p.is_file() for p in verification_files)
        or canonical_hash([hashlib.sha256(p.read_bytes()).hexdigest() for p in verification_files])
        != M2_VERIFICATION
    ):
        raise ValueError("M2 capture differs from the verification run")
    verification = read_report(extra)
    validate_report(verification, require_live=True)
    report = read_report(folder / "m2")
    validate_report(report, require_live=True)
    # Verify the two independent v2 measurements against each other
    # with the same strict comparator. Their linked inputs predate v11.
    verify_replay(report, verification)
    verify_replay(verification, report)

    latest = folder / "m2-custom-order"
    current_files = [latest / f"{part}.json" for part in ("manifest", "records", "summary")]
    if (
        any(p.is_symlink() or not p.is_file() for p in current_files)
        or canonical_hash([hashlib.sha256(p.read_bytes()).hexdigest() for p in current_files])
        != M2_CUSTOM_ORDER
    ):
        raise ValueError("M2 capture differs from the custom order run")
    current = read_report(latest)
    validate_report(current, require_live=True)
    _check_link_controls(verification, current)
    if replay is None:
        from busconfig.settings import Settings
        from evals.runners.compare_models import run_cases
        from evals.runners.semantic_inputs import development_inputs

        with TemporaryDirectory() as temp:
            replay = run_cases(development_inputs(Path(temp)), Settings())
    verify_replay(current, replay)


def _check_layout(folder, names, directories):
    from evals.runners.records import require

    require(not folder.is_symlink() and folder.is_dir(), "Missing report directory")
    require({p.name for p in folder.iterdir()} == names | directories, "Changed report inventory")
    for child in folder.iterdir():
        kind = child.is_file() if child.name in names else child.is_dir()
        require(not child.is_symlink() and kind, "Invalid report item")


def verify_experiment(expected_digest, advisory_commit):
    """Verify historical results against one reviewed receipt without running the application."""
    import re

    from evals.runners import advisory, study
    from evals.runners.records import equal, require
    from evals.runners.references import digest, read_json

    root = study.REPORTS
    splits = ("development", "validation", "test")
    _check_layout(
        root,
        {"mandatory.json", "receipts.json", "protocol.json", "decision.json"},
        {*splits, "advisory"},
    )
    raw = study._artifact(root / "receipts.json")
    equal(digest(raw), expected_digest, "Changed release seals")
    seals = read_json(raw)
    require(set(seals) == {*splits, "advisory", "protocol", "decision"}, "Incomplete release")
    spec = study.registration()
    raw = study._artifact(root / "decision.json")
    equal(digest(raw), seals["decision"], "Changed policy decision")
    decision = study.decision()
    equal(read_json(raw), decision, "Unbound policy decision")
    builds = []

    def build_info(revision):
        require(re.fullmatch("[0-9a-f]{40}", revision["commit"]), "Missing acquisition commit")
        equal(
            {k: revision[k] for k in spec["source"]}, spec["source"], "Changed acquisition software"
        )
        return {k: v for k, v in revision.items() if k != "commit"}

    for split in splits:
        path = root / split
        result = study.verify(path, split, expected_digest=study.archive_pin(split))
        ledger = read_json(study._artifact(path / "manifest.json"))
        builds.append(build_info(ledger["software"]))
        equal(ledger["policy"], decision["policy"], "Policy drift")
        if split == "validation":
            equal(result["comparison"], "retain function", "Unexpected validation decision")
    folder = root / "advisory"
    names = {"observations.json.gz", "attempt.jsonl", "summary.json"}
    _check_layout(folder, names, set())
    equal(
        {n: digest(study._artifact(folder / n)) for n in names},
        seals["advisory"],
        "Changed model files",
    )
    for other in builds[1:]:
        equal(other, builds[0], "Changed experiment environment")
    controls = {k: seals[k] for k in advisory.SPLITS}
    revision = dict(**builds[0], commit=advisory_commit)
    build_info(revision)
    recorded = advisory.audit_archive(folder, controls, revision=revision)
    equal(read_json(study._artifact(folder / "summary.json")), recorded, "Changed model summary")


def main():
    pin = verify_example(Path("docs/examples/m1/E01"))
    verify_smoke(Path("evals/reports/m1"), pin)
    print("Reproduced the native draft, paired cases, signed scores and recorded summary.")
    verify_model_results(Path("evals/reports"), None)
    print("Checked four model captures and replayed the current offline controls.")
    verify_experiment(
        "083f401520c977af0e7fcb6759920fea4cc2cdd213432c8f5e5e91f9257a6e66",
        "355273ffafa791ffb342d69d830ddcda004f6348",
    )
    release_report.verify(release_report.OUT.parent / "release-v0.1.md")
    print("Verified the frozen study, advisory captures and release report.")


if __name__ == "__main__":
    main()
