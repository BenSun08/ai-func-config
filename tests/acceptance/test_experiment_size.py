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
