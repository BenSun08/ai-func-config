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
