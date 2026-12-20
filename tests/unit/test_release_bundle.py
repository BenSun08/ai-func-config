"""Release kit construction from the checkout, before transferring anything to Linux."""

import hashlib
import json
import subprocess
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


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


def test_package_checks_its_commit_without_admitting_local_files(tmp_path):
    from scripts.package_release import ASSEMBLY, package
    from scripts.release_files import FIXED, ReleaseError

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path)

    # Minimal isolated input tree. Never add the local env or the unused workbook.
    git("init", "-q")
    for name in [*FIXED, *ASSEMBLY, "src/busconfig/__init__.py"]:
        file = tmp_path / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes((ROOT / name).read_bytes())
    source = tmp_path / "synthetic/worlds/core.yaml"
    git("add", "--", *FIXED, *ASSEMBLY, "src/busconfig")
    git(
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
    archive = tmp_path / "known.tgz"
    package(tmp_path, archive)
    original = archive.read_bytes()
    with tarfile.open(archive) as stream:
        meta = json.load(stream.extractfile("kit/origin.json"))
        assert meta["candidate"] is False
        assert not any(".env" in name or "leave.xlsx" in name for name in stream.getnames())
    with pytest.raises(FileExistsError):
        package(tmp_path, archive)
    assert archive.read_bytes() == original

    original_world = source.read_bytes()
    for staged in (False, True):
        source.write_bytes(original_world + b"\n")
        if staged:
            git("add", "--", "synthetic/worlds/core.yaml")
        altered = tmp_path / "altered.tgz"
        with pytest.raises(ReleaseError):
            package(tmp_path, altered)
        assert not altered.exists()
        unpublished = tmp_path / f"working-{staged}.tgz"
        package(tmp_path, unpublished, candidate=True)
        with tarfile.open(unpublished) as stream:
            assert json.load(stream.extractfile("kit/origin.json"))["candidate"] is True
        source.write_bytes(original_world)
        git("add", "--", "synthetic/worlds/core.yaml")

    (tmp_path / "pyproject.toml").write_text("changed")
    with pytest.raises(ReleaseError):
        package(tmp_path, tmp_path / "dirty.tgz")
    unpublished = tmp_path / "candidate.tgz"
    package(tmp_path, unpublished, candidate=True)
    with tarfile.open(unpublished) as stream:
        meta = json.load(stream.extractfile("kit/origin.json"))
        assert meta["candidate"] is True

    forgotten = tmp_path / "src/busconfig/forgotten.py"
    forgotten.write_text("absent from index")
    with pytest.raises(ReleaseError):
        package(tmp_path, tmp_path / "extra.tgz", candidate=True)
    forgotten.unlink()
    config = tmp_path / "src/busconfig/__init__.py"
    config.unlink()
    config.symlink_to(tmp_path / ".env")
    with pytest.raises(ReleaseError):
        package(tmp_path, tmp_path / "redirect.tgz", candidate=True)
    for name in ("dirty.tgz", "extra.tgz", "redirect.tgz"):
        assert not (tmp_path / name).exists()
