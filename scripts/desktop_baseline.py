"""Replay the service on synthetic inputs without writing any archived observations."""

import json
import platform
import subprocess
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.serialization import canonical_json
from busconfig.orders.native import load_native_order
from busconfig.pipeline import run_pipeline, write_draft
from evals.runners.ablate_retrieval import measured_result, run_smoke
from scripts.check_artifacts import _fixture, read

RECEIPT = Path("docs/examples/desktop/service-baseline.json")


def measure():
    """Keep complete output hashes. The legacy smoke comparison removes elapsed_ms only."""
    with TemporaryDirectory() as folder:
        root = Path(folder)
        native, knowledge = _fixture(root)
        draft = run_pipeline(load_native_order(native / "orders/E01", knowledge), knowledge)
        manifest = write_draft(draft, root / "fresh")
        saved = read(Path("docs/examples/m1/E01/manifest.json"))
        pairs = {}
        for observation in run_smoke(native, knowledge, root / "pairs"):
            case = observation["case_id"]
            archived = read(Path("evals/reports/m1") / (case + ".json"))
            pairs[case] = {
                label: sha256(measured_result(value)).hexdigest()
                for label, value in (("archived", archived), ("fresh", observation))
            }
        return {
            "archived": saved,
            "fresh": manifest,
            "selections": dict(draft.decision.payload.selections),
            "eligible": draft.validation.approval_eligible,
            "budget": draft.plan.budget.model_dump(),
            "row_limit": draft.plan.row_limit,
            "preparation_limit": draft.preparation.limit,
            "paired_sha256": pairs,
        }


def capture():
    return {
        "base": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "platform": platform.system(),
        "python": platform.python_version(),
        "uv": subprocess.check_output(["uv", "--version"], text=True).strip(),
        "libraries": {
            package: version(package)
            for package in ("ai-func-config", "openpyxl", "python-docx", "pydantic")
        },
        "observations": measure(),
    }


def main():
    expected = read(RECEIPT)
    current = capture()
    print(json.dumps(current, ensure_ascii=False, indent=2, sort_keys=True))
    if canonical_json(current["observations"]) != canonical_json(expected["observations"]):
        raise SystemExit("Service observations differ from D00.1. Investigate before continuing.")
    print("Service observations match D00.1, including the known M1 archive mismatch.")


if __name__ == "__main__":
    main()
