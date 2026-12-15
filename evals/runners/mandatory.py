"""Execute the frozen invariant and fault scenarios, including real PG and Chromium."""

import argparse
import json
from pathlib import Path

import pytest

from evals.runners.references import GOLD, digest, encode, read_json

PIN = "3f85b9953778b9fc02f4b77f62b4cccb5daaaeb4a6115eeae914724519ebb2e0"
ALL_PASSED = dict(setup="passed", call="passed", teardown="passed")


def manifest():
    raw = (GOLD / "mandatory.json").read_bytes()
    if digest(raw) != PIN:
        raise ValueError("Mandatory scenario binding changed")
    data = read_json(raw)
    keys = {
        f"{letter}{n:02d}"
        for letter, count in (("E", 42), ("O", 5), ("C", 5))
        for n in range(1, count + 1)
    }
    if set(data) != keys or any(not case["nodes"] for case in data.values()):
        raise ValueError("Missing scenario")
    return data


def summarize_nodes(stages, status):
    matrix = manifest()
    expected = {node for c in matrix.values() for node in c["nodes"]}
    scenarios = {}
    for key, case in matrix.items():
        failures = [n for n in case["nodes"] if stages.get(n) != ALL_PASSED]
        scenarios[key] = dict(passed=not failures, count=len(case["nodes"]), failures=failures)
    return dict(
        manifest_sha256=PIN,
        gate=(
            type(status) is int
            and status == 0
            and set(stages) == expected
            and all(r["passed"] for r in scenarios.values())
        ),
        exit_code=status,
        missing=sorted(expected - stages.keys()),
        unexpected=sorted(stages.keys() - expected),
        nodes=stages,
        scenarios=scenarios,
    )


def verify_receipt(result):
    if result.get("gate") is not True or encode(result) != encode(
        summarize_nodes(result["nodes"], result["exit_code"])
    ):
        raise ValueError("Unverified or inconsistent scenario receipt")


class _Capture:
    """Record phase outcomes only. Never persist a dump of runner locals."""

    def __init__(self):
        self.nodes = {}

    def pytest_runtest_logreport(self, report):
        node = self.nodes.setdefault(report.nodeid, {})
        if report.when in node:
            node[report.when] = "repeated"
        elif hasattr(report, "wasxfail"):
            node[report.when] = "expected failure marker"
        else:
            node[report.when] = report.outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    path = parser.parse_args().output
    path.parent.mkdir(parents=True, exist_ok=True)
    # Let pytest expand each selector again. A missing or new parameter is detectable.
    tests = dict.fromkeys(node.split("[")[0] for c in manifest().values() for node in c["nodes"])
    capture = _Capture()
    with path.open("x", encoding="utf-8") as target:
        code = pytest.main(["-q", "--tb=short", *tests], plugins=[capture])
        result = summarize_nodes(capture.nodes, int(code))
        json.dump(result, target, ensure_ascii=False, sort_keys=True, indent=2)
        target.write("\n")
    print("Mandatory report", path)
    if not result["gate"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
