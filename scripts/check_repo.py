"""Small, model-free contributor checks. Run from any directory with Python 3.12."""

import argparse
import os
import re
import subprocess
import sys
from functools import cache
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
# Frozen reports link to these names. Author the content only in topic directories.
LEGACY = {
    "Bus_Config_AI_Detailed_Design_EN_v3.md",
    "database.md",
    "decisions.md",
    "environment.md",
    "model-endpoint.md",
    "review-demo.md",
}
TOP_LEVEL = LEGACY | {"README.md", "status.md", "evaluation-protocol.md"}
TOPICS = {"design", "examples", "guides", "history", "operations", "reference"}
QUICK_UNITS = (
    "tests/unit/test_check_repo.py",
    "tests/unit/test_identity_contracts.py",
    "tests/unit/test_rules.py",
)
PARSERS = (
    "tests/integration/test_docx_parser.py",
    "tests/integration/test_xlsx_parser.py",
)


def prose(path: Path):
    """Only inline Markdown links in prose. Never execute or fetch a link."""
    fence = None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        marker = line.lstrip()[:3]
        if fence:
            if marker == fence:
                fence = None
        elif marker in {"```", "~~~"}:
            fence = marker
        else:
            yield number, line


@cache
def headings(path: Path) -> set[str]:
    anchors = set()
    for _, line in prose(path):
        if match := re.match(r"^#{1,6}\s+(.+)", line):
            title = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", match[1])
            slug = re.sub(r"[^\w -]", "", title.lower().strip()).replace(" ", "-")
            anchors.add(slug)
    return anchors


def doc_errors(root: Path):
    """Check the public docs tree, report links and contributor entry points."""
    docs = root / "docs"
    index = (docs / "README.md").read_text(encoding="utf-8")
    pages = [root / "AGENTS.md", root / "README.md", *docs.rglob("*.md")]
    pages.extend((root / "evals/reports").rglob("*.md"))
    pages.extend((root / ".github").glob("*.md"))
    for page in sorted(pages):
        name = page.relative_to(root)
        if page.parent == docs and page.name not in TOP_LEVEL:
            yield f"{name}: move this page to a topic directory"
        if page.is_relative_to(docs) and page.parent != docs:
            topic = name.parts[1]
            if topic not in TOPICS:
                yield f"{name}: unknown topic directory"
            if (
                topic not in {"examples", "history"}
                and f"]({name.relative_to('docs').as_posix()})" not in index
            ):
                yield f"{name}: missing from docs/README.md"
        for number, line in prose(page):
            for match in re.finditer(r"\]\(([^)\s]+)\)", line):
                url = urlsplit(match[1])
                if url.scheme or url.netloc:
                    continue
                target = (page.parent / unquote(url.path)).resolve() if url.path else page
                if not target.is_relative_to(root) or not target.exists():
                    yield f"{name}:{number}: missing or out-of-tree link {match[1]}"
                elif url.fragment and target.suffix == ".md":
                    if unquote(url.fragment) not in headings(target):
                        yield f"{name}:{number}: missing heading {match[1]}"
                if (
                    target.parent == docs
                    and target.name in LEGACY
                    and (page.name != "evaluation-protocol.md" and name.parts[0] != "evals")
                ):
                    yield f"{name}:{number}: link directly to the topic page"


def private_path(path: str) -> bool:
    name = PurePosixPath(path.casefold().replace("\\", "/"))
    return (
        name.parts[:2] == ("tests", "training_set")
        or name.parts[0] in {".uv-cache", "private", "runtime", "traces"}
        or name.name == ".env"
        or (name.name.startswith(".env.") and name.name != ".env.example")
    )


def review(root: Path, base: str | None):
    """Check staged changes, or the committed delta against an explicit base."""
    revisions = ["--cached"]
    if base:
        commit = subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}"],
            cwd=root,
            text=True,
        ).strip()
        revisions = [commit, "HEAD"]
    diff = ["git", "diff", "--no-renames", *revisions]
    names = subprocess.check_output([*diff, "--name-only", "-z", "--"], cwd=root)
    changed = [os.fsdecode(name) for name in names.split(b"\0") if name]
    if not changed:
        raise SystemExit("Empty diff. Stage intended files or specify a different --base.")
    if any(map(private_path, changed)):
        raise SystemExit("Private inputs or runtime data changed. Exclude them before delivery.")
    subprocess.run([*diff, "--check", "--"], cwd=root, check=True)
    print(f"Checked {len(changed)} changed paths for private locations and whitespace.")


def prepare_cache():
    """Keep explicit uv settings. A read-only home is common in cloud workspaces."""
    if "UV_CACHE_DIR" in os.environ:
        return
    directory = Path(subprocess.check_output(["uv", "cache", "dir"], cwd=ROOT, text=True).strip())
    parent = next(path for path in (directory, *directory.parents) if path.exists())
    if not os.access(parent, os.W_OK):
        os.environ["UV_CACHE_DIR"] = str(ROOT / ".uv-cache")
        print("Using .uv-cache/ because the default uv cache is read-only.", flush=True)


def run(*args: str):
    print("+", *args, flush=True)
    subprocess.run(
        args, cwd=ROOT, check=True, env={**os.environ, "BUSCONFIG_MODEL_MODE": "disabled"}
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=["setup", "docs", "quick", "core", "review"])
    parser.add_argument(
        "--base", help="compare this commit to HEAD instead of inspecting the index"
    )
    args = parser.parse_args()
    if args.base is not None and args.check != "review":
        parser.error("--base is for review only")
    if args.check == "review":
        review(ROOT, args.base)
        return
    if args.check == "setup":
        prepare_cache()
        run("uv", "sync", "--locked")
        run("uv", "run", "--frozen", "busconfig", "doctor")
        return
    errors = list(doc_errors(ROOT))
    if errors:
        raise SystemExit("\n".join(errors))
    print("Documentation map and local links passed.")
    if args.check == "docs":
        return
    prepare_cache()
    run("uv", "lock", "--check")
    uv = ("uv", "run", "--frozen")
    run(*uv, "ruff", "check", ".")
    run(*uv, "ruff", "format", "--check", "src", "synthetic", "evals", "tests", "scripts")
    units = ("tests/unit",) if args.check == "core" else QUICK_UNITS
    run(*uv, "pytest", "-q", *units, *PARSERS)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
