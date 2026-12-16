"""Read the durable comparison before publishing a release gate."""

import gzip

import pytest

from evals.runners import study
from evals.runners.acquire import capture
from evals.runners.references import read_json, scoring_references


@pytest.fixture(scope="module")
def measured(tmp_path_factory):
    work = tmp_path_factory.mktemp("publish-native")
    folder = work / "native"
    study.materialize("development", folder)
    revision = study.software("d" * 40)
    case = study.inputs("development", folder, work, revision)["E01"]
    refs = {"E01": scoring_references("development")["E01"]}
    data = {}
    for phase in study._phases("development", "function"):
        for arm in phase:
            data[arm] = study._execute_arm(folder, case, arm, data, capture)
    return revision, case, refs, data


@pytest.mark.parametrize("fault", ["none", "stale", "journal", "changed", "broken", "grade"])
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
    if fault in {"journal", "grade"}:
        assert (
            ledger["publication_error"]["detail"]
            == {
                "journal": "Acquisition journal drift",
                "grade": "Raw artifact drift",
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
