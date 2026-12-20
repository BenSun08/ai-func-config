"""Check the reader-facing version of the frozen release report."""

from pathlib import Path

import pytest

from scripts import release_report as report


def test_release_count_retains_unknown_denominator():
    assert report.count([0, 0]) == "0/0"
    assert report.count([0, 5]) == "0/5"
    assert report.count([1, 5]) == "1/5"


def test_release_markdown_rejects_a_changed_denominator(monkeypatch):
    totals = {"complete_order": [1, 2]}
    result = dict(
        metrics=totals,
        failures=[],
        violations=0,
        resources=dict(breaches=[]),
        human_review_seconds=None,
    )
    data = {
        "summary.json": dict(split="development", gate=True, orders=1, discovery={"row": result}),
        "manifest.json": {"orders": {"synthetic": {}}},
        "synthetic.json": {"discovery": {"row": {"metrics": {"complete_order": [1, 1]}}}},
    }
    monkeypatch.setattr(report, "read", lambda p: data[Path(p).name])
    with pytest.raises(ValueError, match="Wrong metric"):
        report.checked("development")
    totals["complete_order"] = [1, 1]
    assert report.checked("development")[0] == data["summary.json"]


def test_show_families_without_averaging_order_rates():
    def example(family, correct, open_cases):
        arm = {"metrics": {"complete_order": [correct, 1], "correct_unresolved": open_cases}}
        return {"family": family, "discovery": {"function": arm}}

    rows = {
        "A": example("tag", 1, [0, 0]),
        "B": example("tag", 0, [1, 1]),
        "C": example("call", 1, [0, 0]),
    }
    text = report.families(rows, ["function"])
    assert "| tag | 2 | 1/2 | 1/1 |" in text
    assert "| call | 1 | 1/1 | 0/0 |" in text


def test_every_mandatory_scenario_has_its_counts_and_owner():
    text = report.invariant_report()
    assert "127 distinct tests" in text
    assert text.count("\n| E") == 42
    assert text.count("\n| O") == text.count("\n| C") == 5


@pytest.mark.parametrize("replacement", ["0/0", "", "0/4", "0/3\n0/3"])
def test_release_report_drift_is_a_gate_failure(tmp_path, monkeypatch, replacement):
    output = tmp_path / "report.md"
    monkeypatch.setattr(report, "render", lambda: "0/3\n")
    output.write_text("0/3\n", encoding="utf-8")
    report.verify(output)
    output.write_text(replacement + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Release report"):
        report.verify(output)


def test_platform_and_hashes_stay_in_the_receipt_table(monkeypatch):
    from hashlib import sha256

    # Inspect the reader-facing assembly without running a held-out order.
    decision = dict(policy="function", model="disabled", runtime="runtime", protocol="protocol")
    inputs = {
        "decision.json": decision,
        "receipts.json": dict(
            protocol="protocol", decision=sha256(b"test").hexdigest(), test="cohort"
        ),
        "protocol.json": {
            "source": {"runtime": "runtime"},
            "measurement_version": 2,
            "first_attempt": report.first_attempt(),
        },
        "test/manifest.json": {
            "software": dict(
                commit="c" * 40,
                python="3.12.1",
                system="Darwin",
                architecture="arm64",
                runtime="runtime",
                lock="lock",
            )
        },
    }
    scores = dict(
        complete_order=[1, 1],
        useful_completion=[1, 1],
        correct_unresolved=[0, 0],
        critical_acceptance=[0, 0],
    )
    summary = {
        "discovery": {"function": {"metrics": scores, "violations": 0}},
        "candidates": {"row": {"qualified": False}, "hybrid": {"qualified": False}},
    }
    monkeypatch.setattr(report, "read", inputs.__getitem__)
    monkeypatch.setattr(report, "_artifact", lambda _: b"test")
    monkeypatch.setattr(report, "checked", lambda _: (summary, {}))
    for name in ("grades", "replay", "advice_report", "invariant_report"):
        monkeypatch.setattr(report, name, lambda *args: "synthetic section")
    body = report.render()
    assert "first validation attempt failed" in body
    assert "v0.1-first/validation/manifest.json" in body
    assert "Development and validation reused" in body
    table = body.split("| Input | Recorded value |\n", 1)[1].splitlines()
    assert len(table) == 9
    assert all(row.startswith("| ") and row.endswith(" |") and row.count("|") == 3 for row in table)
    assert "| Interpreter and platform | Python 3.12.1 on Darwin arm64 |" in table
