"""Historical release evidence needs a separate, reviewed root of trust."""

import gzip

import pytest

from evals.runners import advisory, study
from evals.runners.references import digest, encode
from scripts import check_artifacts as check


@pytest.fixture
def archive(tmp_path, monkeypatch):
    """Exercise the joins only. No study acquisition, label access or inference."""
    root = tmp_path / "reports"
    root.mkdir()
    monkeypatch.setattr(study, "REPORTS", root)
    monkeypatch.setattr(advisory, "REPORTS", root)
    source = dict(runtime="application", harness={}, lock="lock", protocol="text")
    build = dict(**source, python="python", system="os", architecture="arch")
    protocol = dict(
        freeze=study.SNAPSHOT,
        source=source,
        mandatory="fixture",
        model="disabled",
        cutoffs={"default": 20},
    )
    monkeypatch.setattr(study, "_mandatory", lambda: "fixture")
    pins = {}
    (root / "mandatory.json").write_bytes(encode({}))
    (root / "protocol.json").write_bytes(encode(protocol))
    pins["protocol"] = digest(encode(protocol))
    checked = []

    def inspect(folder, split, *, expected_digest):
        assert expected_digest == digest((folder / "manifest.json").read_bytes())
        checked.append(split)
        return {"comparison": "retain function", "policy": "function", "gate": True}

    monkeypatch.setattr(study, "verify", inspect)
    for index, split in enumerate(("development", "validation", "test"), 1):
        head = str(index) * 40
        (root / split).mkdir()
        ledger = dict(
            software=dict(**build, commit=head),
            gate=True,
            orders={},
            policy="function",
            split=split,
        )
        (root / split / "manifest.json").write_bytes(encode(ledger))
        pins[split] = digest(encode(ledger))
    (root / "receipts.json").write_bytes(encode(pins))
    decision = study.decision()
    (root / "decision.json").write_bytes(encode(decision))
    pins["decision"] = digest(encode(decision))
    controls = {k: pins[k] for k in advisory.SPLITS}
    data = dict(
        software=dict(**build, commit="4" * 40),
        inputs=controls,
        observations={k: {} for k in advisory.SPLITS},
    )
    advice = root / "advisory"
    advice.mkdir()
    (advice / "observations.json.gz").write_bytes(gzip.compress(encode(data), mtime=0))
    (advice / "attempt.jsonl").write_bytes(encode(advisory._registration(data)) + b"\n")
    (advice / "summary.json").write_bytes(encode({"totals": "fixture"}))

    def audit(document, inputs, *, revision):
        assert document == data and inputs == controls
        study.equal(document["software"], revision, "Wrong model capture build")
        checked.append("advisory")
        return {"totals": "fixture"}

    monkeypatch.setattr(advisory, "audit", audit)

    def seal():
        pins["advisory"] = {p.name: digest(p.read_bytes()) for p in advice.iterdir() if p.is_file()}
        raw = encode(pins)
        (root / "receipts.json").write_bytes(raw)
        return digest(raw)

    return root, pins, seal, checked


def test_recheck_three_archives_and_advice_without_reexecution(archive):
    _, _, seal, checked = archive
    check.verify_experiment(seal(), "4" * 40)
    assert checked == ["development", "validation", "test", "advisory"]


def test_tie_advice_to_acquisition_commit(archive):
    _, _, seal, _ = archive
    with pytest.raises(ValueError, match="Wrong model capture build"):
        check.verify_experiment(seal(), "5" * 40)


def test_recheck_enforces_live_observation_limit(archive, monkeypatch):
    _, _, seal, _ = archive
    monkeypatch.setattr(advisory, "MAX_OBSERVATION_BYTES", 5)
    with pytest.raises(ValueError, match="Invalid advice observations"):
        check.verify_experiment(seal(), "4" * 40)


@pytest.mark.parametrize(
    "part",
    [
        "receipts",
        "decision",
        "mixed",
        "journal",
        "summary",
        "raw",
        "root_extra",
        "extra",
        "advice_drift",
        "different_policy",
    ],
)
def test_unbound_historical_report_fails(archive, part):
    root, pins, seal, _ = archive
    original = seal()
    advice = root / "advisory"
    if part == "receipts":
        (root / "receipts.json").write_bytes(encode({}))
    elif part == "decision":
        pins["decision"] = digest(b"{}")
        (root / "decision.json").write_bytes(b"{}")
    elif part in {"mixed", "different_policy"}:
        manifest = root / "test" / "manifest.json"
        ledger = study.read_json(manifest.read_bytes())
        if part == "mixed":
            ledger["software"]["harness"] = {"surprise.py": "changed"}
        else:
            ledger["policy"] = "hybrid"
        manifest.write_bytes(encode(ledger))
        pins["test"] = digest(encode(ledger))
    elif part == "root_extra":
        (root / "also.json").write_bytes(b"{}")
    elif part == "extra":
        (advice / "partials.json").write_bytes(b"{}")
    elif part == "journal":
        (advice / "attempt.jsonl").write_bytes(b"")
    elif part == "summary":
        (advice / "summary.json").write_bytes(b"{}")
    elif part == "advice_drift":
        obs = advice / "observations.json.gz"
        data = study.read_json(gzip.decompress(obs.read_bytes()))
        data["software"]["lock"] = "other"
        obs.write_bytes(gzip.compress(encode(data)))
    else:
        (advice / "observations.json.gz").write_bytes(b"invalid")
    if part not in {"receipts", "raw"}:
        original = seal()
    with pytest.raises(ValueError):
        check.verify_experiment(original, "4" * 40)


@pytest.mark.parametrize("field", ["receipts", "model", "journal", "summary", "split"])
def test_first_historical_read_is_bounded(archive, monkeypatch, field):
    from pathlib import Path

    root, _, seal, _ = archive
    expected = seal()
    huge = {
        "receipts": root / "receipts.json",
        "model": root / "advisory/observations.json.gz",
        "journal": root / "advisory/attempt.jsonl",
        "summary": root / "advisory/summary.json",
        "split": root / "development/manifest.json",
    }[field]
    with huge.open("wb") as target:
        target.truncate(64 * 1024**2 + 1)
    original = Path.open

    def watch(path, *args, **kwargs):
        if path == huge:
            pytest.fail("Oversized evidence opened before checking size")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", watch)
    with pytest.raises(ValueError, match="artifact size"):
        if field == "split":
            advisory._orders("development")
        else:
            check.verify_experiment(expected, "4" * 40)


@pytest.fixture
def artifact_command(archive, monkeypatch):
    monkeypatch.setattr(check, "verify_example", lambda folder: "example")
    monkeypatch.setattr(check, "verify_smoke", lambda folder, pin: None)
    monkeypatch.setattr(check, "verify_model_results", lambda folder, replay: None)
    return archive


def test_artifact_command_rejects_a_different_complete_experiment(artifact_command):
    _, _, seal, checked = artifact_command
    seal()
    with pytest.raises(ValueError, match="Changed release seals"):
        check.main()
    assert not checked


def test_artifact_command_checks_the_report_after_the_receipts(artifact_command, monkeypatch):
    from scripts import release_report

    root, _, seal, checked = artifact_command
    verify = check.verify_experiment
    monkeypatch.setattr(check, "verify_experiment", lambda *args: verify(seal(), "4" * 40))
    monkeypatch.setattr(release_report, "OUT", root)
    monkeypatch.setattr(release_report, "render", lambda: "13/14")
    (root.parent / "release-v0.1.md").write_text("14/14", encoding="utf-8")
    with pytest.raises(ValueError, match="Release report differs from records"):
        check.main()
    assert checked == ["development", "validation", "test", "advisory"]


@pytest.mark.parametrize("split", ["development", "validation"])
@pytest.mark.parametrize("missing", ["directory", "manifest", "pin"])
def test_default_paired_readback_never_replaces_missing_evidence(
    tmp_path, monkeypatch, split, missing
):
    root = tmp_path / "reports" / "v0.1"
    root.mkdir(parents=True)
    monkeypatch.setattr(study, "REPORTS", root)
    receipts = root / "receipts.json"
    receipts.write_bytes(encode({} if missing == "pin" else {split: "b" * 64}))
    if missing == "manifest":
        (root / split).mkdir()

    def stop(*args):
        pytest.fail("Readback attempted fresh acquisition")

    monkeypatch.setattr(study, "git_head", stop)
    monkeypatch.setattr(study, "execute", stop)
    with pytest.raises(ValueError, match="Not a regular artifact|Missing archive pin"):
        study.run_paired(split)
    assert (root / split).exists() == (missing == "manifest")
    assert not (root / split / "manifest.json").exists()


@pytest.mark.parametrize("where", ["default", "test", "other", "auxiliary", "sibling", "link"])
def test_explicit_development_output_cannot_fill_a_hole_in_the_archive(
    tmp_path, monkeypatch, where
):
    reports = tmp_path / "reports"
    root = reports / "v0.1"
    root.mkdir(parents=True)
    monkeypatch.setattr(study, "REPORTS", root)
    (root / "receipts.json").write_bytes(encode({"development": "b" * 64, "test": "c" * 64}))
    linked = tmp_path / "alias"
    linked.symlink_to(root, target_is_directory=True)
    out = {
        "default": root / "development",
        "test": root / "test",
        "other": root / "validation",
        "auxiliary": root / "extra",
        "sibling": reports / "v0.1-first" / "development",
        "link": linked / "development",
    }[where]
    monkeypatch.setattr(study, "git_head", lambda: pytest.fail("Reached acquisition"))
    with pytest.raises(ValueError, match="archive"):
        study.run_paired("development", out)
    assert not out.exists()


def test_explicit_fresh_development_path_uses_current_controls(tmp_path, monkeypatch):
    out = tmp_path / "fresh"
    calls = []
    monkeypatch.setattr(study, "git_head", lambda: "f" * 40)

    def record(*args):
        calls.append(args)
        return True

    monkeypatch.setattr(study, "execute", record)
    study.run_paired("development", out)
    assert calls == [("development", out, "f" * 40)]
    with pytest.raises(ValueError, match="No paired test run"):
        study.run_paired("test", out)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "route", ["case", "alias", "parent", "nested-parent", "existing", "dangling", "valid"]
)
def test_paired_output_never_creates_intermediate_archive_entries(tmp_path, monkeypatch, route):
    reports = tmp_path / "reports"
    archive = reports / "v0.1"
    archive.mkdir(parents=True)
    (archive / "receipts.json").write_text("{}")
    monkeypatch.setattr(study, "REPORTS", archive)
    link = tmp_path / "archive-link"
    link.symlink_to(archive, target_is_directory=True)
    upper = tmp_path / "REPORTS"
    if not upper.exists():
        # Case-sensitive volume. Still exercise an alias of the existing directory.
        upper.symlink_to(reports, target_is_directory=True)
    assert upper.samefile(reports)
    leaf = tmp_path / "leaf"
    leaf.symlink_to(tmp_path / "absent")
    outside = tmp_path / "fresh"
    targets = {
        "case": upper / "v0.1" / "development" / "out",
        "alias": link / "new" / "out",
        "parent": archive / "hole" / ".." / ".." / ".." / "fresh",
        "nested-parent": link / "hole" / ".." / ".." / ".." / "fresh",
        "existing": tmp_path,
        "dangling": leaf,
        "valid": tmp_path / "new" / "fresh",
    }
    seen = []
    before = sorted(reports.rglob("*"))

    def create(split, out, commit):
        out.mkdir(exist_ok=False, parents=True)
        seen.append(out)
        return True

    monkeypatch.setattr(study, "git_head", lambda: "e" * 40)
    monkeypatch.setattr(study, "execute", create)
    if route in {"case", "alias", "existing", "dangling"}:
        with pytest.raises((ValueError, FileExistsError)):
            study.run_paired("development", targets[route])
        assert not seen
    else:
        study.run_paired("development", targets[route])
        target = targets[route] if route == "valid" else outside
        assert target.is_dir() and seen == [target.resolve()]
    assert sorted(reports.rglob("*")) == before
    assert not leaf.exists() and leaf.is_symlink()
