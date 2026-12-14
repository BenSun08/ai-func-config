"""Reproduce M1 artifacts from the native synthetic inputs and independent references."""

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


def main():
    pin = verify_example(Path("docs/examples/m1/E01"))
    verify_smoke(Path("evals/reports/m1"), pin)
    print("Reproduced the native draft, paired cases, signed scores and recorded summary.")


if __name__ == "__main__":
    main()
