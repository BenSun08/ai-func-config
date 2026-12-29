# Contributor workflow

## Prepare a change

Inspect `git status -sb`, `git remote` and `git log -3 --oneline`.
Check the issue or request and [current handoff](../status.md). Select a
[task route](../README.md) and define one observable result, an important
failure case and regression scope. Read the nearest contract and its callers.
Use an existing task branch or start a scoped branch from the verified base,
for example `git switch -c feature/topic origin/main` on a clean checkout.
Preserve unrelated edits. A read-only review stops at findings.

Use Python 3.12 and uv from the project root. Substitute `python3` or
`py -3.12` for `python` where needed. Run `python scripts/check_repo.py setup`
to sync the locked environment and run the local doctor. The setup, quick
and core commands use the ignored `.uv-cache/` when the default uv cache is
read-only. An explicit `UV_CACHE_DIR` takes precedence. For direct uv calls
in such a shell set it to a writable directory, e.g. `export UV_CACHE_DIR="$PWD/.uv-cache"`.
Dependency updates need an intentional lockfile change. Keep credentials in ignored files. Never print environment
files, resolved Compose configuration or connection strings.

## Select verification by impact

| When | Command and scope |
| --- | --- |
| Markdown only | `python scripts/check_repo.py docs` checks indexed topics, local inline Markdown links and simple heading fragments. No services or packages needed. Inspect changed prose and commands too. |
| Local iteration | `python scripts/check_repo.py quick` adds lock, lint, formatting, repository controls, identity, rules and native XLSX/DOCX tests. |
| Code or tooling before PR | `python scripts/check_repo.py core` includes all unit tests and the two parser suites. Both presets disable models. Add targeted tests for the specific behavior. |
| Service changes | Follow [database setup](../operations/database.md) for an isolated PostgreSQL test database. Run `uv run --frozen pytest tests/integration -q` with the test URL set. |
| Browser changes | With the same test database and [Chromium setup](../operations/environment.md#configure-the-full-test-suite), run `uv run --frozen pytest tests/browser -q`. Exercise affected states and inspect results at relevant sizes. |
| Generated evidence or evaluation | Run affected acceptance tests and `uv run --frozen python -m scripts.check_artifacts` with `BUSCONFIG_MODEL_MODE=disabled`. Compare to a matched baseline and account for exclusions and changed failures. |
| Release | [Prepare the Linux host](../operations/environment.md#configure-the-full-test-suite), then `bash scripts/verify.sh`. This includes deployment and restore rehearsals on a dedicated target. |

For a bug, reproduce on synthetic inputs and verify the fix with a regression
test. For a feature, cover the intended result and failure case. If a check
fails, isolate the failing case and compare against the unchanged base. Fix
regressions, rerun and record any independent blockers. A local pass covers
only the checks run. Keep release, target platform and AI claims separate.

## Review and hand off

1. Inspect `git diff` plus new files. Check invariants, caller compatibility,
   error paths, evidence boundaries, migrations and rollback. Report defects
   by severity, impact and location. Fix issues within scope. For a requested
   read-only review, leave files and remote state untouched.
2. Update the canonical page and [status](../status.md) with actual commands,
   results, limitations and the next actionable step. Keep extended evidence
   in the PR. Do not append new sessions to the archived ledger.
3. Stage only intended paths. Run `python scripts/check_repo.py review` and
   inspect `git diff --cached --stat` and `git diff --cached` before committing.
   The guard checks whitespace and sensitive **paths**. Inspect contents
   manually for sensitive text and unintended binaries. Ignore rules do not
   protect tracked files. Never include private inputs in synthetic examples.
4. Commit the verified change. Fetch the expected base, run
   `git merge-base origin/main HEAD` and pass that SHA to
   `python scripts/check_repo.py review --base SHA` for the whole branch.
   Inspect the cumulative diff. Verify the existing remote's identity and
   visibility, branch rules, workflows and deployment triggers.
5. For authorized implementation push the topic branch to the established
   remote (`git push -u origin HEAD`). Open or update one PR against the
   confirmed base with the [template](../../.github/pull_request_template.md).
   Use the connected GitHub tools or `gh pr create`, inspect checks and
   feedback, fix failures and repeat verification on the latest head.
6. Before merging verify required checks, reviews, branch policy and deploy
   effects again. Never bypass protection or approve your own PR as an
   independent reviewer. Merge only when authorized and satisfied. Verify the
   target commit and any triggered checks. Record a blocker when permissions
   or an external review are missing. Use a corrective PR for rollback.

Do not post private material or secrets. Avoid automated production deployment
unless explicitly authorized for that target. Workflow skills require an
explicit request. The historical plan and past goal do not grant permissions.

## Pull request automation

[Repository checks](../../.github/workflows/checks.yml) runs on pull requests
with read-only content access. It checks the merge result against its first
parent, installs from the lockfile, then runs `core` and `tests/desktop` on Linux.
The [workstation checks](desktop.md#workstation-checks) add a local Chromium
workflow on Linux and a native picker and WebView2 order on Windows Server.
The Windows job also runs the portable desktop suite, synthetic client
record checks including Windows text encodings, and
[locked host checks](desktop.md#windows-host). A separate Windows Server job builds
the [offline installer](../operations/desktop.md) and runs the installed
host, order and recovery scripts in its disposable profile. Linux also
checks the package inputs and [desktop scoring controls](../operations/desktop-quality.md)
with disabled models. No build or project is uploaded. All checkouts
omit private input directories. The jobs use no project credentials, external
models, database services or deployment steps. The service, browser and release
checks above still need their own environments.
