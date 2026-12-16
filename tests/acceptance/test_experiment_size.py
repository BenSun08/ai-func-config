"""Archive verification checks even the first read against its byte limit."""

from pathlib import Path

import pytest

from evals.runners import study
from evals.runners.references import encode


@pytest.mark.parametrize("name", ["manifest.json", "E01.json.gz", "attempt.jsonl", "summary.md"])
def test_reject_oversize_before_read_or_hash(tmp_path, monkeypatch, name):
    if name != "manifest.json":
        (tmp_path / "manifest.json").write_bytes(encode({"files": {name: "0" * 64}}))
    huge = tmp_path / name
    with huge.open("wb") as target:
        target.truncate(64 * 1024**2 + 1)
    original = Path.open

    def guarded(path, *args, **kwargs):
        if path == huge:
            pytest.fail("oversize archive entry opened")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded)
    with pytest.raises(ValueError, match="artifact size"):
        study.verify(tmp_path, "development", revision={"commit": "a" * 40})


@pytest.mark.parametrize("name", ["decision.json", "receipts.json"])
def test_sealed_command_bounds_files_before_decoding(tmp_path, monkeypatch, name):
    from tests.acceptance.test_release_gates import _sealed_decision

    command, verifier = _sealed_decision(tmp_path, monkeypatch)
    target = tmp_path / name
    with target.open("ab") as stream:
        stream.truncate(study.MAX_ARTIFACT_BYTES + 1)
    original = Path.open

    def guard(path, *args, **kwargs):
        if path == target:
            pytest.fail("Opened oversized file before checking seal")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    with pytest.raises(ValueError, match="artifact size"):
        command.run()
    verifier.assert_not_called()


def test_advice_bounds_manifest(tmp_path, monkeypatch):
    from evals.runners import advisory

    monkeypatch.setattr(advisory, "REPORTS", tmp_path)
    monkeypatch.setattr(study, "MAX_ARTIFACT_BYTES", 256)
    root = tmp_path / "development"
    root.mkdir()
    (root / "manifest.json").write_bytes(encode({"orders": {"record": "x" * 512}}))
    with pytest.raises(ValueError, match="artifact size"):
        advisory._orders("development")


def test_advice_bounds_expanded_baseline(tmp_path, monkeypatch):
    import gzip

    from evals.runners import advisory

    monkeypatch.setattr(advisory, "REPORTS", tmp_path)
    monkeypatch.setattr(study, "MAX_ARTIFACT_BYTES", 256)
    root = tmp_path / "development"
    root.mkdir()
    path = root / "record.json.gz"
    path.write_bytes(gzip.compress(encode({"function": "x" * 512})))
    assert path.stat().st_size < study.MAX_ARTIFACT_BYTES
    with pytest.raises(ValueError, match="Large observation"):
        advisory._baseline("development", "record")
