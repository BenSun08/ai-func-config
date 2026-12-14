"""Generate the exact workbook inventory used in the local UI demonstration."""

import json
import subprocess
import sys
from hashlib import sha256


def test_demo_cli_supplies_a_fresh_replayable_review(tmp_path):
    target = tmp_path / "local"
    command = [sys.executable, "-m", "synthetic.renderers.review", "--output", str(target)]
    subprocess.run(command, check=True, capture_output=True)
    inventory = target / "manifest.json"
    assert inventory.is_file()
    frozen = inventory.read_bytes()
    data = json.loads(frozen)
    for item in data["files"]:
        assert sha256((target / item["path"]).read_bytes()).hexdigest() == item["sha256"]
    for case in ("review-tag", "review-missing"):
        assert {
            i["role"]
            for i in data["files"]
            if i["path"].startswith(f"orders/{case}/")
            and i["business_revision"] == f"Mica-{case}-R1"
        } == {"logic", "trim"}
    copied = target / "upload-knowledge"
    inputs = json.loads((copied / "knowledge-inputs.json").read_bytes())
    names = {"knowledge-inputs.json", "library-layout.json"} | {
        inputs[k]["original_path"] for k in ("library", "attributes", "experience", "compositions")
    }
    assert {p.name for p in copied.iterdir()} == names and len(names) == 6
    for name in names:
        assert (copied / name).read_bytes() == (target / "knowledge" / name).read_bytes()
    assert subprocess.run(command, capture_output=True).returncode == 2
    assert inventory.read_bytes() == frozen
