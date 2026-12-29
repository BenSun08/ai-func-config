"""Contributor controls run on disposable repositories with invented paths only."""

import subprocess

import pytest

from scripts import check_repo


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def test_docs_check_routing_fragments_and_boundaries(tmp_path):
    docs = tmp_path / "docs"
    guides = docs / "guides"
    guides.mkdir(parents=True)
    for page in ("AGENTS.md", "README.md"):
        (tmp_path / page).write_text("[start](docs/README.md)")
    (docs / "README.md").write_text("[Guide](guides/task.md)")
    (guides / "task.md").write_text(
        "# Try it\n[here](#try-it)\n[remote](https://example.org)\n```\n[x](missing)\n```"
    )
    assert not list(check_repo.doc_errors(tmp_path))
    (docs / "stray.md").write_text("[x](guides/task.md#absent)")
    (guides / "extra.md").write_text("[x](../../../outside)\n[y](missing.md)")
    errors = "\n".join(check_repo.doc_errors(tmp_path))
    for reason in ("topic directory", "missing heading", "missing from", "outside", "missing.md"):
        assert reason in errors


@pytest.mark.parametrize(
    "path",
    [
        "private/foo",
        "tests/training_set/order",
        ".env.dev.local",
        "a/.env",
        "traces/log",
        r"Tests\Training_Set\file",
    ],
)
def test_private_paths_are_blocked(path):
    assert check_repo.private_path(path)


def test_review_checks_index_and_committed_delta_without_disclosing_names(tmp_path):
    git(tmp_path, "init", "-q")
    git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "--allow-empty",
        "-qm",
        "base",
    )
    with pytest.raises(SystemExit, match="Empty diff"):
        check_repo.review(tmp_path, None)
    (tmp_path / ".env.example").write_text("EXAMPLE=\n")
    git(tmp_path, "add", ".env.example")
    private = tmp_path / "private"
    private.mkdir()
    (private / "sample").write_text("invented\n")
    check_repo.review(tmp_path, None)
    git(tmp_path, "add", "private/sample")
    with pytest.raises(SystemExit, match="Private inputs") as blocked:
        check_repo.review(tmp_path, None)
    assert "sample" not in str(blocked.value)
    git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "-qm",
        "test",
    )
    with pytest.raises(SystemExit, match="Private inputs"):
        check_repo.review(tmp_path, "HEAD^")


def test_review_fails_on_whitespace(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "example").write_text("line  \n")
    git(tmp_path, "add", "example")
    with pytest.raises(subprocess.CalledProcessError):
        check_repo.review(tmp_path, None)


@pytest.mark.parametrize("writable", [True, False])
def test_cache_fallback_respects_explicit_settings(tmp_path, monkeypatch, writable):
    monkeypatch.setattr(check_repo.os, "environ", {})
    monkeypatch.setattr(check_repo, "ROOT", tmp_path)
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: str(tmp_path / "missing"))
    monkeypatch.setattr(check_repo.os, "access", lambda path, mode: writable)
    check_repo.prepare_cache()
    assert check_repo.os.getenv("UV_CACHE_DIR") == (
        None if writable else str(tmp_path / ".uv-cache")
    )
    monkeypatch.setenv("UV_CACHE_DIR", str(tmp_path / "custom"))
    check_repo.prepare_cache()
    assert check_repo.os.getenv("UV_CACHE_DIR") == str(tmp_path / "custom")
