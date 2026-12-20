"""Release kit construction from the checkout, before transferring anything to Linux."""

import hashlib
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LAYOUT = "config/layouts/mica-function-library-v1.json"


@pytest.fixture(scope="module")
def kit(tmp_path_factory):
    from scripts.package_release import package

    folder = tmp_path_factory.mktemp("deployment")
    archive = folder / "kit.tgz"
    receipt = package(ROOT, archive, candidate=True)
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == receipt
    with tarfile.open(archive) as stream:
        for entry in stream:
            assert entry.isfile() and entry.mode == 0o444 and entry.name.startswith("kit/")
        stream.extractall(folder, filter="data")
    return folder / "kit"


def test_installer_and_demo_are_external_to_runtime(kit):
    from scripts.demo_api import read_demo
    from scripts.release_files import verify_bundle

    receipt = verify_bundle(kit)
    assert (
        receipt["commit"]
        == subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    )
    assert type(receipt["candidate"]) is bool
    assert set(receipt["runtime"]) == set(
        subprocess.check_output(
            ["git", "ls-files", "src/busconfig"], cwd=ROOT, text=True
        ).splitlines()
    )
    assert (
        receipt["runtime"]["src/busconfig/operations/monitor.py"]
        == hashlib.sha256((ROOT / "src/busconfig/operations/monitor.py").read_bytes()).hexdigest()
    )
    names = [p.relative_to(kit).as_posix() for p in kit.rglob("*") if p.is_file()]
    for name in names:
        assert not any(
            part in name.lower()
            for part in (".env", ".git", "gold", "evals/", "tests/", "synthetic/", "__pycache__")
        )
    assert len(receipt["demo"]) == 13
    knowledge, orders = read_demo(kit / "demo")
    assert len(knowledge) == 6 and set(orders) == {"E01", "M35-r1", "E19", "review-tag"}
    assert "scripts/smoke.py" in names
    assert "scripts/release_wheels.py" in names
    assert "scripts/check_artifacts.py" not in names


@pytest.mark.parametrize("case", ["damaged", "unexpected", "missing", "link", "extra_source"])
def test_release_verifier_checks_every_path(kit, case, tmp_path):
    from shutil import copytree

    from scripts.release_files import ReleaseError, verify_bundle

    root = copytree(kit, tmp_path / "kit")
    file = root / "deploy/compose.yaml"
    if case == "damaged":
        file.chmod(0o600)
        file.write_bytes(file.read_bytes() + b"\n")
    elif case == "unexpected":
        (root / ".env").write_text("private")
    elif case == "missing":
        (root / "demo/orders/E01/logic.xlsx").unlink()
    elif case == "link":
        file.unlink()
        file.symlink_to(kit / "deploy/compose.yaml")
    else:
        (root / "src/busconfig/extra.py").write_text("extra")
    with pytest.raises(ReleaseError):
        verify_bundle(root)


def test_clean_kit_bytes_do_not_depend_on_output_name_or_wall_clock(tmp_path, monkeypatch):
    import time

    from scripts.package_release import package

    a = tmp_path / "first.tgz"
    b = tmp_path / "another-location.tgz"
    left = package(ROOT, a, candidate=True)
    with monkeypatch.context() as m:
        m.setattr(time, "time", lambda: 1_200_000_000)
        right = package(ROOT, b, candidate=True)
    assert left == right
    assert a.read_bytes() == b.read_bytes()
    with pytest.raises(FileExistsError):
        package(ROOT, a, candidate=True)
    assert a.read_bytes() == b.read_bytes()


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True)


@pytest.fixture
def checkout(tmp_path):
    from scripts.package_release import ASSEMBLY
    from scripts.release_files import FIXED

    # Include the actual source modules imported by the renderer.
    git(tmp_path, "init", "-q")
    runtime = git(ROOT, "ls-files", "src/busconfig").splitlines()
    inputs = sorted({*FIXED, *ASSEMBLY, LAYOUT, *runtime})
    for name in inputs:
        file = tmp_path / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes((ROOT / name).read_bytes())
    git(tmp_path, "add", "--", *inputs)
    git(
        tmp_path,
        "-c",
        "user.name=Synthetic",
        "-c",
        "user.email=demo@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--no-verify",
        "-qm",
        "fixture",
    )
    (tmp_path / ".env").write_text("private")
    (tmp_path / "leave.xlsx").write_text("private")
    return tmp_path


def assemble(checkout, archive, *, candidate=False, error=None, pythonpath="src"):
    # Production uses the module CLI. Only the internal rehearsal can request a candidate.
    args = ["-m", "scripts.package_release", "--output"]
    if candidate:
        args = [
            "-c",
            "import sys; from pathlib import Path; "
            "from scripts.package_release import ROOT, package; "
            "print(package(ROOT, Path(sys.argv[1]), candidate=True))",
        ]
    result = subprocess.run(
        [sys.executable, "-B", *args, archive],
        cwd=checkout,
        env={"PATH": os.environ["PATH"], "PYTHONPATH": str(pythonpath)},
        capture_output=True,
        text=True,
    )
    if error:
        assert result.returncode == 1 and error in result.stderr, result
        assert not archive.exists()
        return
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == hashlib.sha256(archive.read_bytes()).hexdigest()
    with tarfile.open(archive) as stream:
        meta = json.load(stream.extractfile("kit/origin.json"))
        assert meta["commit"] == git(checkout, "rev-parse", "HEAD").strip()
        assert not any(".env" in name or "leave.xlsx" in name for name in stream.getnames())
        return meta


def test_package_rejects_a_different_checkout_even_for_a_candidate(checkout):
    from scripts.package_release import package
    from scripts.release_files import ReleaseError

    for candidate in (False, True):
        archive = checkout / "mixed.tgz"
        with pytest.raises(ReleaseError, match="checkout"):
            package(checkout, archive, candidate=candidate)
        assert not archive.exists()


def test_clean_checkout_kit_is_identical_for_cli_and_rehearsal(checkout):
    archive = checkout / "known.tgz"
    other = checkout / "second.tgz"
    assert assemble(checkout, archive)["candidate"] is False
    assert assemble(checkout, other, candidate=True)["candidate"] is False
    assert archive.read_bytes() == other.read_bytes()


@pytest.mark.parametrize("staged", [False, True])
def test_package_binds_the_rendered_layout_to_its_commit(checkout, staged):
    source = checkout / LAYOUT
    original = source.read_bytes()
    source.write_bytes(original + b"\n")
    if staged:
        git(checkout, "add", "--", LAYOUT)
    assemble(checkout, checkout / "dirty.tgz", error="differ from the named commit")
    archive = checkout / "working.tgz"
    meta = assemble(checkout, archive, candidate=True)
    assert meta["candidate"] is True
    name = "demo/upload-knowledge/library-layout.json"
    with tarfile.open(archive) as stream:
        assert stream.extractfile("kit/" + name).read() == source.read_bytes()
    assert meta["demo"][name] == hashlib.sha256(source.read_bytes()).hexdigest()
    if staged:
        source.write_bytes(original)
        assemble(checkout, checkout / "index.tgz", error="differ from the named commit")


@pytest.mark.parametrize(
    "name", [LAYOUT, "templates/experience_rules.xlsx", "synthetic/renderers/fixtures.py"]
)
def test_package_requires_rendering_inputs_even_for_a_candidate(checkout, name):
    (checkout / name).unlink()
    assemble(checkout, checkout / "missing.tgz", candidate=True, error="Expected regular file")


def test_package_does_not_read_an_untracked_layout(checkout):
    git(checkout, "update-index", "--force-remove", "--", LAYOUT)
    assemble(checkout, checkout / "working.tgz", candidate=True, error="tracked assembly")


def test_package_detects_a_second_change_to_a_candidate_during_rendering(checkout):
    # Keep the candidate dirty on both reads. The renderer changes one of its
    # inputs after it has already generated the demo from the previous bytes.
    renderer = checkout / "synthetic/renderers/review.py"
    with renderer.open("a") as file:
        file.write(
            "\noriginal = export_review\n"
            "def export_review(folder):\n"
            "    result = original(folder)\n"
            f"    source = Path({LAYOUT!r})\n"
            "    source.write_bytes(source.read_bytes() + b'\\n')\n"
            "    return result\n"
        )
    assemble(checkout, checkout / "changed.tgz", candidate=True, error="changed during assembly")


def test_package_rejects_renderer_runtime_from_another_checkout(checkout):
    assemble(checkout, checkout / "mixed.tgz", pythonpath=ROOT / "src", error="checkout")


@pytest.mark.parametrize("staged", [False, True])
def test_package_checks_its_own_world_and_manifest(checkout, staged):
    source = checkout / "synthetic/worlds/core.yaml"
    source.write_bytes(source.read_bytes() + b"\n")
    if staged:
        git(checkout, "add", "--", "synthetic/worlds/core.yaml")
    assemble(checkout, checkout / "dirty.tgz", error="differ from the named commit")
    assemble(checkout, checkout / "invalid.tgz", candidate=True, error="world digest differs")
    manifest = source.with_name("manifest.json")
    data = json.loads(manifest.read_bytes())
    data["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(data))
    if staged:
        git(checkout, "add", "--", "synthetic/worlds/manifest.json")
    assert assemble(checkout, checkout / "working.tgz", candidate=True)["candidate"] is True


def test_package_checks_its_commit_without_admitting_local_files(checkout):
    (checkout / "pyproject.toml").write_text("changed")
    assemble(checkout, checkout / "dirty.tgz", error="differ from the named commit")
    assert assemble(checkout, checkout / "candidate.tgz", candidate=True)["candidate"] is True

    forgotten = checkout / "src/busconfig/forgotten.py"
    forgotten.write_text("absent from index")
    assemble(checkout, checkout / "extra.tgz", candidate=True, error="tracked runtime files")
    forgotten.unlink()
    config = checkout / "src/busconfig/__init__.py"
    config.unlink()
    config.symlink_to(checkout / ".env")
    assemble(checkout, checkout / "redirect.tgz", candidate=True, error="Expected regular file")
