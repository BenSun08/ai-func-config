"""Verify the on-disk M1 evidence before accepting local or CI tests."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.contracts import (
    AssessmentPreparation,
    DecisionRevision,
    LinkedOrder,
    SelectionPlan,
    ValidationReport,
)
from busconfig.domain.invariants import validate_report_binding
from busconfig.domain.serialization import (
    canonical_hash,
    canonical_json,
    reject_duplicate_json_keys,
)
from busconfig.pipeline import Draft, write_draft
from busconfig.retrieval.candidates import DiscoveryTrace
from evals.runners.ablate_retrieval import SMOKE, score_only, validate_pair
from evals.types import build_anchor_suite


def read(path):
    data = path.read_bytes()
    reject_duplicate_json_keys(data)
    return json.loads(data)


def verify_inventory(folder, names):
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


def verify_example(folder):
    m = verify_inventory(
        folder,
        {
            "order.json",
            "discovery.json",
            "preparation.json",
            "plan.json",
            "decision.json",
            "validation.json",
            "draft.md",
        },
    )
    d = DecisionRevision.model_validate_json((folder / "decision.json").read_bytes())
    report = ValidationReport.model_validate_json((folder / "validation.json").read_bytes())
    validate_report_binding(d, report)
    p = AssessmentPreparation.model_validate_json((folder / "preparation.json").read_bytes())
    trace = DiscoveryTrace.model_validate_json((folder / "discovery.json").read_bytes())
    order = LinkedOrder.model_validate_json((folder / "order.json").read_bytes())
    plan = SelectionPlan.model_validate_json((folder / "plan.json").read_bytes())
    draft = Draft(order, trace, p, plan, d, report, canonical_hash(plan))
    with TemporaryDirectory() as directory:
        replay = write_draft(draft, Path(directory) / "draft")
        if replay != m:
            raise ValueError("Unexpected example metadata, rendering or decision bindings")
    if (
        dict(d.payload.selections) != {"F-LEVEL": "LEVEL-A.1"}
        or report.approval_eligible
        or p.order_content_hash != canonical_hash(read(folder / "order.json"))
        or p.discovery_hash != canonical_hash(trace)
        or trace.order_content_hash != p.order_content_hash
        or p.preparation_hash != read(folder / "plan.json")["preparation_hash"]
        or m["payload_hash"] != d.payload_hash
        or m["report_hash"] != report.report_hash
        or m["knowledge_snapshot_id"] != d.payload.knowledge_snapshot_id
    ):
        raise ValueError("Draft or reference pins differ")
    return m["knowledge_snapshot_id"]


def verify_smoke(folder, knowledge_id):
    m = verify_inventory(folder, {"summary.md", *(f"{name}.json" for name in SMOKE)})
    cases = {c.case_id: c for c in build_anchor_suite().cases}
    if tuple(m["cases"]) != SMOKE or m["knowledge_snapshot_id"] != knowledge_id:
        raise ValueError("Unexpected paired manifest")
    for key in SMOKE:
        record = read(folder / (key + ".json"))
        validate_pair(record)
        case = cases[key]
        if (
            record["case_id"] != key
            or record["manifest"]["reference_hash"] != canonical_hash(case)
            or record["manifest"]["knowledge_snapshot_id"] != knowledge_id
            or not all(r["matches_reference"] for r in record["discovery"].values())
        ):
            raise ValueError("Unexpected case result or reference")
        row = DiscoveryTrace.model_validate_json(canonical_json(record["traces"]["row"]))
        expected = score_only(row, case)
        expected.pop("elapsed_ms")
        actual = record["fixed"]["score_only"]
        if any(actual[k] != v for k, v in expected.items()):
            raise ValueError("Recorded signed-score replay does not reproduce")


def main():
    pin = verify_example(Path("docs/examples/m1/E01"))
    verify_smoke(Path("evals/reports/m1"), pin)
    print("Verified native draft, digests, model-free paired cases and signed-score replay.")


if __name__ == "__main__":
    main()
