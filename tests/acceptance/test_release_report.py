"""Check the reader-facing version of the frozen release report."""

from collections import Counter
from pathlib import Path

import pytest

from evals.runners.references import digest, encode, read_json
from evals.runners.study import protocol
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
    monkeypatch.setattr(report, "_artifact", lambda path: encode(data[path.name]))

    def check():
        files = {name: digest(encode(obj)) for name, obj in data.items()}
        return report.checked("development", dict(data["manifest.json"], files=files))

    with pytest.raises(ValueError, match="Wrong metric"):
        check()
    totals["complete_order"] = [1, 1]
    assert check()[0] == data["summary.json"]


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
    text = report.invariant_report(read_json((report.OUT / "mandatory.json").read_bytes()))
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


@pytest.fixture
def frame(tmp_path, monkeypatch):
    """Give the reader a synthetic one-case frame. Never run a held-out order."""
    original = report.OUT
    monkeypatch.setattr(report, "OUT", tmp_path)

    def save(file, value):
        path = tmp_path / file
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = encode(value)
        path.write_bytes(raw)
        return digest(raw)

    spec = protocol()
    scores = dict(
        complete_order=[1, 1],
        useful_completion=[1, 1],
        correct_unresolved=[0, 0],
        critical_acceptance=[0, 0],
    )
    result = dict(
        metrics=scores,
        failures=[],
        violations=0,
        resources=dict(breaches=[]),
        human_review_seconds=None,
    )
    monkeypatch.setattr(report, "grades", lambda *args: "synthetic grades")
    monkeypatch.setattr(report, "replay", lambda *args: "synthetic replay")
    monkeypatch.setattr(report, "advice_report", lambda *args: "synthetic advice")
    (tmp_path / "mandatory.json").write_bytes((original / "mandatory.json").read_bytes())

    def seal():
        pins = {"protocol": save("protocol.json", spec)}
        runtime = spec["source"]["runtime"]
        software = dict(
            **spec["source"],
            commit="c" * 40,
            python="3.12.1",
            system="Darwin",
            architecture="arm64",
        )
        for split in ("development", "validation", "test"):
            row = dict(
                discovery={"function": {"metrics": scores}},
                observations={"function": {"issues": [{"code": "ALLOCATION_FIELD_CONFLICT"}]}},
            )
            summary = dict(
                split=split,
                gate=True,
                orders=1,
                discovery={"function": result},
                candidates={"row": {"qualified": False}, "hybrid": {"qualified": False}},
            )
            files = {
                name: save(f"{split}/{name}", obj)
                for name, obj in (("sample.json", row), ("summary.json", summary))
            }
            manifest = dict(
                software=software,
                split=split,
                gate=True,
                policy="function",
                orders={"sample": {}},
                files=files,
                freeze=spec["freeze"],
                mandatory=spec["mandatory"],
            )
            pins[split] = save(f"{split}/manifest.json", manifest)
        pins["advisory"] = {"summary.json": save("advisory/summary.json", {})}
        choice = dict(
            policy="function",
            model="disabled",
            runtime=runtime,
            k=20,
            protocol=pins["protocol"],
            freeze=spec["freeze"],
            mandatory=spec["mandatory"],
            validation_sha256=pins["validation"],
        )
        pins["decision"] = save("decision.json", choice)
        save("receipts.json", pins)

    seal()
    return tmp_path, spec, seal


def test_platform_and_hashes_stay_in_the_receipt_table(frame):
    body = report.render()
    assert "first validation attempt failed" in body
    assert "v0.1-first/validation/manifest.json" in body
    assert "Development and validation reused" in body
    assert "ALLOCATION_FIELD_CONFLICT" in body
    assert "The application, answer files" not in body
    assert "246.106" in body and "270.537" in body
    assert "field conflict count was **1**" in body
    table = body.split("| Input | Recorded value |\n", 1)[1].splitlines()
    assert len(table) == 9
    assert all(row.startswith("| ") and row.endswith(" |") and row.count("|") == 3 for row in table)
    assert "| Interpreter and platform | Python 3.12.1 on Darwin arm64 |" in table


def test_standalone_reader_checks_the_raw_protocol_before_parsing(frame):
    root, spec, _ = frame
    output = root / "report.md"
    output.write_text(report.render())
    report.verify(output)
    spec["quality"]["max_critical_acceptances"] = 1
    (root / "protocol.json").write_bytes(encode(spec))
    with pytest.raises(ValueError, match="Changed protocol.json seal"):
        report.verify(output)


@pytest.mark.parametrize(
    "field", ["freeze", "quality", "resources", "cutoffs", "mandatory", "lock"]
)
def test_prior_policy_cannot_be_changed_by_resealing_the_current_setup(frame, field):
    _, spec, seal = frame
    if field == "lock":
        spec["source"]["lock"] = "f" * 64
    else:
        spec[field] = "other"
    seal()
    with pytest.raises(ValueError, match="Changed measurement controls"):
        report.render()


def test_disclose_the_actual_runtime_pair_after_resealing(frame):
    _, spec, seal = frame
    original = read_json(
        (
            Path(__file__).resolve().parents[2] / "evals/reports/v0.1-first/protocol.json"
        ).read_bytes()
    )["source"]["runtime"]
    spec["source"]["runtime"] = "f" * 64
    seal()
    body = report.render()
    assert "The application, answer files" not in body
    assert f"First runtime | `{original}`" in body
    assert f"Current runtime | `{'f' * 64}`" in body


@pytest.mark.parametrize(
    "file",
    [
        "decision.json",
        "mandatory.json",
        "test/manifest.json",
        "validation/summary.json",
        "development/sample.json",
        "advisory/summary.json",
    ],
)
def test_report_inputs_reject_changed_bytes_even_with_the_same_meaning(frame, file):
    root, _, _ = frame
    path = root / file
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Changed .* seal"):
        report.render()


@pytest.mark.parametrize(
    "file,field,reason",
    [
        ("decision.json", "runtime", "Unbound decision"),
        ("decision.json", "k", "Unbound decision"),
        ("test/manifest.json", "runtime", "Unbound acquisition software"),
        ("development/manifest.json", "freeze", "Unbound split"),
    ],
)
def test_resealing_one_file_does_not_change_the_experiment(frame, file, field, reason):
    root, _, _ = frame
    path = root / file
    data = read_json(path.read_bytes())
    receipts = root / "receipts.json"
    pins = read_json(receipts.read_bytes())
    if field == "runtime" and "software" in data:
        data["software"][field] = "f" * 64
    else:
        data[field] = "other"
    raw = encode(data)
    path.write_bytes(raw)
    pins["decision" if file == "decision.json" else file.split("/")[0]] = digest(raw)
    receipts.write_bytes(encode(pins))
    with pytest.raises(ValueError, match=reason):
        report.render()


@pytest.mark.parametrize("replacement", [b"{", b"[[]]"])
def test_check_external_matrix_before_decoding(frame, monkeypatch, replacement):
    root, _, _ = frame
    gold = root / "gold"
    gold.mkdir()
    (gold / "mandatory.json").write_bytes(replacement)
    monkeypatch.setattr(report, "GOLD", gold)
    with pytest.raises(ValueError, match="Changed mandatory.json seal"):
        report.render()


def test_do_not_drop_a_source_identity_from_all_manifests(frame):
    _, spec, seal = frame
    del spec["source"]["harness"]
    seal()
    with pytest.raises(ValueError, match="Changed source inventory"):
        report.render()


def test_each_report_input_is_read_once(frame, monkeypatch):
    root, _, _ = frame
    counts = Counter()
    read = report._artifact

    def monitor(path):
        if path.is_relative_to(root):
            counts[path] += 1
        return read(path)

    monkeypatch.setattr(report, "_artifact", monitor)
    report.render()
    assert counts == Counter(p for p in root.rglob("*") if p.is_file())
