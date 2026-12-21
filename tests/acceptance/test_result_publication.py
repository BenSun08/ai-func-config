"""Read the durable comparison before publishing a release gate."""

import gzip

import pytest

from evals.runners import study
from evals.runners.acquire import capture
from evals.runners.references import read_json, scoring_references
from tests.acceptance.development_pins import development_inputs


@pytest.fixture(scope="module")
def measured(tmp_path_factory):
    work = tmp_path_factory.mktemp("publish-native")
    folder = work / "native"
    study.materialize("development", folder)
    revision = study.software("d" * 40)
    case = development_inputs(folder, work, revision)["E01"]
    refs = {"E01": scoring_references("development")["E01"]}
    data = {}
    for phase in study._phases("development", "function"):
        for arm in phase:
            data[arm] = study._execute_arm(folder, case, arm, data, capture)
    return revision, case, refs, data


@pytest.mark.parametrize(
    "fault", ["none", "stale", "journal", "changed", "broken", "grade", "oversize"]
)
def test_publish_only_after_readback(tmp_path, monkeypatch, measured, fault):
    revision, case, refs, records = measured
    target = tmp_path / "measurement"
    monkeypatch.setattr(study, "inputs", lambda *args: {"E01": case})
    monkeypatch.setattr(study, "scoring_references", lambda split: refs)
    monkeypatch.setattr(study, "_execute_arm", lambda folder, pins, arm, *a: records[arm])
    saved = study._save
    append = study._append
    write = study._write

    def faulty_save(out, name, data):
        if len(data) == len(records):
            if fault == "stale":
                return
            if fault == "changed":
                data = dict(
                    data, score=dict(data["score"], elapsed_ns=data["score"]["elapsed_ns"] + 1)
                )
        saved(out, name, data)
        if fault == "broken" and len(data) == len(records):
            (out / "E01.json.gz").write_bytes(b"partial")

    def faulty_append(out, entry):
        if fault == "journal" and entry.get("arm") == "rules" and entry["event"] == "CAPTURED":
            return
        append(out, entry)
        if fault == "oversize" and entry.get("arm") == "rules" and entry["event"] == "CAPTURED":
            with (out / "attempt.jsonl").open("ab") as journal:
                journal.truncate(study.MAX_ARTIFACT_BYTES + 1)

    def faulty_write(path, body):
        pin = write(path, body)
        if fault == "grade" and path.name == "E01.json":
            path.write_bytes(b"{}")
        return pin

    monkeypatch.setattr(study, "_save", faulty_save)
    monkeypatch.setattr(study, "_append", faulty_append)
    monkeypatch.setattr(study, "_write", faulty_write)
    if fault == "none":
        assert study.execute("development", target, revision["commit"])
        assert read_json((target / "manifest.json").read_bytes())["gate"] is True
        assert read_json((target / "summary.json").read_bytes())["gate"] is True
        return

    assert study.execute("development", target, revision["commit"]) is False
    assert (target / "attempt.jsonl").is_file()
    assert (target / "E01.json.gz").is_file()
    if fault == "stale":
        assert len(read_json(gzip.decompress((target / "E01.json.gz").read_bytes()))) == 7
    ledger = read_json((target / "manifest.json").read_bytes())
    assert ledger["gate"] is False
    if fault in {"journal", "grade", "oversize"}:
        assert (
            ledger["publication_error"]["detail"]
            == {
                "journal": "Acquisition journal drift",
                "grade": "Raw artifact drift",
                "oversize": "Invalid artifact size",
            }[fault]
        )
    else:
        error = ledger["orders"]["E01"]["errors"]["measurement"]
        detail = "Unreadable observation" if fault == "broken" else "Stored observation drift"
        assert error == {"kind": "ValueError", "detail": detail}
    assert not (target / "summary.json").exists()
    assert not (target / "summary.md").exists()
    with pytest.raises(FileExistsError):
        study.execute("development", target, revision["commit"])


def test_one_contradictory_arm_blocks_a_passing_ledger(tmp_path, monkeypatch, measured):
    from tests.acceptance.test_native_clauses import _inject

    revision, case, refs, records = measured
    folder = tmp_path / "inputs"
    study.materialize("development", folder)
    _inject(
        tmp_path,
        monkeypatch,
        """
from types import SimpleNamespace
from busconfig.validation import order
check = order._Validation.candidates
def omitted(self):
    self.preparation = SimpleNamespace(packets={})
    return check(self)
order._Validation.candidates = omitted
""",
    )
    wrong = capture(folder, "E01", "row", limit=case["k"], audit=False)
    assert wrong["decision_hash"] == records["row"]["decision_hash"]
    assert any(i["code"] == "INELIGIBLE_SELECTION" for i in wrong["source"]["report"]["issues"])
    arms = {**records, "row": wrong}
    target = tmp_path / "trial"
    monkeypatch.setattr(study, "inputs", lambda *args: {"E01": case})
    monkeypatch.setattr(study, "scoring_references", lambda split: refs)
    monkeypatch.setattr(study, "_execute_arm", lambda folder, pins, arm, *a: arms[arm])
    assert not study.execute("development", target, revision["commit"])
    saved = read_json(gzip.decompress((target / "E01.json.gz").read_bytes()))
    assert len(saved) == 8 and saved["row"] == wrong
    ledger = read_json((target / "manifest.json").read_bytes())
    assert ledger["gate"] is False
    assert "validation issue" in ledger["orders"]["E01"]["errors"]["measurement"]["detail"]
    for name in ("E01.json", "summary.json", "summary.md"):
        assert not (target / name).exists()


@pytest.mark.parametrize(("case", "visits"), [("complete", 2), ("M41-r1", 3)])
def test_failed_search_is_in_the_written_denominator(tmp_path, monkeypatch, case, visits):
    from evals.runners import acquire
    from evals.runners.references import digest
    from tests.acceptance.test_native_clauses import _inject

    # Use the actual development acquisition, journal and controls for one order.
    original = study.frozen

    def one_order(split):
        source = original(split)
        return dict(source, orders={case: source["orders"][case]})

    monkeypatch.setattr(study, "frozen", one_order)
    monkeypatch.setattr(
        study,
        "scoring_references",
        lambda split: {case: scoring_references(split)[case]},
    )

    def run(folder, name, arm, **options):
        if arm != "hybrid":
            return capture(folder, name, arm, **options)
        with monkeypatch.context() as fault:
            _inject(
                tmp_path,
                fault,
                f"""
from busconfig.selection import planner
ticks = iter([0.0] + [0.01] * {2 * visits - 1} + [30.01])
planner.monotonic = lambda: next(ticks)
""",
            )
            options["dispatch_digest"] = digest(acquire.DISPATCH.read_bytes())
            return capture(folder, name, arm, **options)

    out = tmp_path / "development"
    assert not study.execute("development", out, "d" * 40, runner=run)
    saved = read_json(gzip.decompress((out / f"{case}.json.gz").read_bytes()))
    assert len(saved) == 8 and saved["hybrid"]["usage"]["search_exhausted"]
    assert saved["hybrid"]["usage"]["nodes"] == visits
    ledger = read_json((out / "manifest.json").read_bytes())
    assert not ledger["orders"][case]["errors"] and ledger["gate"] is False
    result = read_json((out / f"{case}.json").read_bytes())
    assert not result["discovery"]["hybrid"]["correct"]
    summary = read_json((out / "summary.json").read_bytes())
    assert summary["gate"] is False and summary["orders"] == 1
    grades = summary["discovery"]
    assert grades["function"]["metrics"]["complete_order"] == [1, 1]
    assert grades["hybrid"]["metrics"]["complete_order"] == [0, 1]
    assert "search_exhausted" in grades["hybrid"]["resources"]["breaches"][case]
    assert "| hybrid | 0/1 |" in (out / "summary.md").read_text()
