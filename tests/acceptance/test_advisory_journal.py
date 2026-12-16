"""A terminated advice comparison keeps its prior observations and attempted order."""

import gzip

import pytest

from evals.runners import advisory
from evals.runners.references import digest, encode, read_json


def _setup(monkeypatch, tmp_path):
    folder = tmp_path / "development"
    folder.mkdir()
    revision = dict(commit="a" * 40, harness={"scripts/capture_evaluation.py": "b" * 64})
    ledger = dict(software=revision, orders={n: {"pins": {"k": 1}} for n in ("one", "two")})
    raw = encode(ledger)
    (folder / "manifest.json").write_bytes(raw)
    monkeypatch.setattr(advisory, "REPORTS", tmp_path)
    monkeypatch.setattr(advisory, "SPLITS", ("development",))
    monkeypatch.setattr(advisory, "git_head", lambda: revision["commit"])
    monkeypatch.setattr(advisory, "software", lambda _: revision)
    monkeypatch.setattr(advisory, "archive_pin", lambda _: digest(raw))
    monkeypatch.setattr(advisory, "verify", lambda *a, **k: True)
    monkeypatch.setattr(advisory, "materialize", lambda *a: None)
    return tmp_path / "advice"


@pytest.mark.parametrize("signal", [KeyboardInterrupt, ValueError, None])
def test_partial_advice_is_durable_and_single_use(monkeypatch, tmp_path, signal):
    out = _setup(monkeypatch, tmp_path)
    calls = []

    def capture(folder, name, policy, *, limit, audit, advice, dispatch_digest):
        assert dispatch_digest == "b" * 64
        assert policy == "function" and limit == 1 and not audit and advice
        calls.append(name)
        if signal and name == "two":
            raise signal("Sample interruption")
        return dict(order=name, status="synthetic")

    monkeypatch.setattr(advisory, "capture", capture)
    monkeypatch.setattr(advisory, "audit", lambda *a, **k: {})
    if signal:
        with pytest.raises(signal):
            advisory.run(out)
    else:
        advisory.run(out)
    events = [read_json(line) for line in (out / "attempt.jsonl").read_bytes().splitlines()]
    names = ["REGISTERED", "STARTED", "CAPTURED", "STARTED"]
    if signal is not KeyboardInterrupt:
        names.append("FAILED" if signal else "CAPTURED")
    assert [e["event"] for e in events] == names
    assert events[0]["orders"] == {"development": ["one", "two"]}
    assert events[3]["order"] == "two"
    data = read_json(gzip.decompress((out / "observations.json.gz").read_bytes()))
    rows = data["observations"]["development"]
    assert rows["one"] == dict(order="one", status="synthetic")
    assert events[2]["sha256"] == digest(encode(rows["one"]))
    if signal is KeyboardInterrupt:
        assert set(rows) == {"one"}
    elif signal:
        assert rows["two"] == {"error": "ValueError"}
        assert events[-1]["kind"] == "ValueError"
    else:
        assert rows["two"]["status"] == "synthetic"
        advisory.verify_journal(out, data)
        log = out / "attempt.jsonl"
        log.write_bytes(b"\n".join(log.read_bytes().splitlines()[:-1]) + b"\n")
        with pytest.raises(ValueError):
            advisory.verify_journal(out, data)
    assert (out / "summary.json").is_file() == (signal is None)
    with pytest.raises(FileExistsError):
        advisory.run(out)
    assert calls == ["one", "two"]


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        ("stale", "Advice observation drift"),
        ("changed", "Advice observation drift"),
        ("metadata", "Advice observation drift"),
        ("truncated", "Invalid advice observations"),
        ("corrupt", "Invalid advice observations"),
        ("missing", "Invalid advice observations"),
        ("symlink", "Invalid advice observations"),
        ("oversize", "Large advice observations"),
        ("journal", "Advice journal drift"),
    ],
)
def test_summary_requires_the_final_snapshot_and_journal(monkeypatch, tmp_path, fault, reason):
    out = _setup(monkeypatch, tmp_path)
    path = out / "observations.json.gz"
    save = advisory._save
    calls = []
    audited = []

    def capture(folder, name, *args, **kwargs):
        calls.append(name)
        return dict(order=name, changed=False)

    def faulty_save(directory, name, data):
        if "two" not in data["observations"]["development"]:
            return save(directory, name, data)
        if fault == "stale":
            return  # The previous order's valid gzip remains in place.
        saved = read_json(encode(data))
        if fault == "changed":
            saved["observations"]["development"]["two"]["changed"] = 0
        if fault == "metadata":
            saved["extra"] = True  # Not covered by the per-order journal hashes.
        save(directory, name, saved)
        if fault == "truncated":
            path.write_bytes(path.read_bytes()[:-1])
        elif fault == "corrupt":
            path.write_bytes(b"not gzip")
        elif fault in {"missing", "symlink"}:
            moved = path.rename(out / "moved.gz")
            if fault == "symlink":
                path.symlink_to(moved)
        elif fault == "oversize":
            limit = len(encode(saved)) - 1
            assert path.stat().st_size < limit
            monkeypatch.setattr(advisory, "MAX_OBSERVATION_BYTES", limit)
        elif fault == "journal":
            (out / "attempt.jsonl").write_bytes(b"")

    monkeypatch.setattr(advisory, "capture", capture)
    monkeypatch.setattr(advisory, "_save", faulty_save)
    monkeypatch.setattr(advisory, "audit", lambda data, *a, **k: audited.append(data) or {})
    with pytest.raises(ValueError, match=reason):
        advisory.run(out)
    if fault == "stale":
        persisted = read_json(gzip.decompress(path.read_bytes()))
        assert set(persisted["observations"]["development"]) == {"one"}
        assert read_json((out / "attempt.jsonl").read_bytes().splitlines()[-1])["order"] == "two"
    assert not audited and not (out / "summary.json").exists()
    with pytest.raises(FileExistsError):
        advisory.run(out)
    assert calls == ["one", "two"]


def test_summary_audits_reopened_records(monkeypatch, tmp_path):
    out = _setup(monkeypatch, tmp_path)
    captured = {}

    def capture(folder, name, *args, **kwargs):
        captured[name] = dict(order=name, changed=False)
        return captured[name]

    def audit(document, pins, *, revision):
        rows = document["observations"]["development"]
        assert rows == captured
        assert all(rows[name] is not captured[name] for name in rows)
        return {"development": {"totals": {"orders": len(rows)}}}

    monkeypatch.setattr(advisory, "capture", capture)
    monkeypatch.setattr(advisory, "audit", audit)
    advisory.run(out)
    summary = read_json((out / "summary.json").read_bytes())
    assert summary["development"]["totals"]["orders"] == 2
    path = out / "observations.json.gz"
    body = gzip.decompress(path.read_bytes())
    data = read_json(body)
    pins, revision = data["inputs"], data["software"]
    assert advisory.audit_archive(out, pins, revision=revision) == summary
    path.write_bytes(gzip.compress(body + b"\n"))
    with pytest.raises(ValueError, match="Non-canonical advice observations"):
        advisory.audit_archive(out, pins, revision=revision)
