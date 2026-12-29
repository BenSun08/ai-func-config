# Contributor workflow

[Resume](../status.md) · [Select checks](#select-verification-by-impact) · [Investigate failures](#investigate-a-failure) · [Deliver](#review-and-hand-off) · [CI scope](#pull-request-automation)

## Prepare a change

1. Read the request and inspect `git status -sb`, `git remote` and
   `git log -3 --oneline`. Inspect the existing branch, diff and related
   open PR. For a read-only review or preview, report findings without
   changing files, branches or remote state.
2. For authorized implementation verify the remote and default branch.
   Fetch the base, for example `git fetch origin main`. Resume relevant
   work or start a scoped branch from the fetched base on a clean checkout,
   e.g. `git switch -c feature/topic origin/main`. Preserve unrelated edits
   and staged files. Isolate overlapping work before proceeding.
3. Open the [current task](../status.md) or a [specific route](../README.md).
   Identify the contract, callers, observable success, failure case and
   adjacent behavior at risk. For a bug, reproduce on synthetic inputs.
   Work in the smallest change that delivers a verifiable outcome.

Use the checkout root, Python 3.12 and uv. Use `python3` or `py -3.12` if
needed. For code, `python scripts/check_repo.py setup` syncs the locked
environment and runs the local doctor. The helper handles a read-only
default cache. For direct uv commands in that environment set
`export UV_CACHE_DIR="$PWD/.uv-cache"` in Bash or
`$env:UV_CACHE_DIR = "$PWD/.uv-cache"` in PowerShell. Set
`BUSCONFIG_MODEL_MODE=disabled` for local checks. Use mock model transports.

## Select verification by impact

Run a focused test while iterating, then cover every affected boundary.
The paths in the [task map](../README.md) and [native selection plan](../design/selection-implementation-plan.md)
give starting selectors. Use fresh temporary outputs. Never print secrets,
connection strings or resolved Compose settings.

| Change | Evidence to collect |
| --- | --- |
| Markdown only | `python scripts/check_repo.py docs` needs only Python. Check the changed routing, instructions and command examples manually. The checker covers indexed pages, inline local links and simple headings, not external URLs or command behavior. |
| Code or tooling | Run `python scripts/check_repo.py quick` during development and `python scripts/check_repo.py core` before the PR. Both check docs, lockfile, Ruff and native XLSX/DOCX parsers. Core runs all unit tests. Add the relevant suites below. |
| Desktop worker, IPC, state, intake, selection, review or exports | `uv run --frozen pytest -q tests/desktop` exercises the portable worker and persistence. **Core excludes this suite.** No PostgreSQL needed. |
| Shared pipeline or contracts | Test both callers. Include the desktop suite, affected service selectors and [service replay control](desktop.md#service-control). Explain differences in selections, evidence and eligibility. |
| Independent scoring or comparison | `uv run --frozen pytest -q tests/desktop/test_comparison.py tests/acceptance/test_desktop_quality.py`. Include unknowns, wrong revisions, fallback, failed attempts and a leakage control. See [quality evidence](../operations/desktop-quality.md). |
| Workstation UI or native bridge | `uv run --frozen pytest -q desktop/tests/test_ui.py` uses Chromium. Follow [workstation checks](desktop.md#workstation-checks) and [Windows host checks](desktop.md#windows-host) for affected native behavior. |
| Installer, recovery or client evidence | `uv run --frozen pytest -q desktop/tests/test_installer.py desktop/tests/test_acceptance.py` and the affected [installation rehearsals](../operations/desktop.md). Verify interrupted operations and recovery. |
| Service persistence, API or browser | Use the [disposable PostgreSQL setup](../operations/database.md) and `uv run --frozen pytest -q tests/integration`. For browser changes add [Chromium](../operations/environment.md#configure-the-full-test-suite) and `uv run --frozen pytest -q tests/browser`. |
| Service evaluation or frozen artifacts | Run affected acceptance files and `uv run --frozen python -m scripts.check_artifacts`. Compare with the [recorded service failures](../history/verification-through-pr26.md#service-next-action). |
| Linux release | [Prepare the dedicated Linux host](../operations/environment.md#configure-the-full-test-suite), then run `bash scripts/verify.sh` including deployment and recovery rehearsals. |

Verify the observed output against the task's exit evidence. For example,
reopen an exported workbook, compare its selected revisions with Rn and
check that changing H cannot affect its contents. A successful process
exit alone cannot prove those properties.

## Investigate a failure

- Keep the command, environment, failing test IDs and first useful error.
  Reproduce with the same inputs, lock and settings on an isolated unchanged
  base. An older failure report helps identify what to reproduce on the current base.
- Fix introduced failures, retain a reproducer and repeat the focused test
  and affected regressions. Investigate intermittent failures without
  retrying until a pass hides the problem. Never weaken a gate, alter frozen
  answers or drop a difficult case to make a check pass.
- If an external dependency is missing, record the exact unchecked behavior
  and next command. Keep that gate open and advance independent authorized
  work. A skip, empty collection, mock or unavailable machine proves no
  target result. Escalate only decisions or access the agent cannot resolve.

## Review and hand off

1. **Review the change.** Inspect the working diff and new files, including
   tests, documentation and generated output. Check compatibility, ownership,
   failure paths, evidence isolation, recovery and deployment effects. Report
   defects by severity, location and impact. Fix findings in scope, retest
   and review the revised diff. For read-only requests stop at findings.
2. **Leave a restart point.** Update the canonical page when behavior changes.
   Replace the relevant [handoff entry](../status.md#updating-this-handoff)
   when task state, evidence or blockers change. Use the branch or task ID
   before the PR exists. Keep long evidence in the PR. Avoid status-only
   commits to record the SHA of the same change.
3. **Stage and commit.** Stage explicit files or hunks. Inspect
   `git diff --cached --stat` and `git diff --cached`. Run
   `python scripts/check_repo.py review` on the nonempty index. It checks
   sensitive paths and whitespace. Inspect contents for private text,
   credentials and unexpected binaries yourself. Commit only verified work.
4. **Review the whole branch.** Refresh the verified base. For `origin/main`,
   use `git merge-base origin/main HEAD` and supply the resulting commit as
   `SHA` to `python scripts/check_repo.py review --base SHA`. Review
   `git diff origin/main...HEAD`. Reconcile upstream conflicts without
   rewriting shared history and rerun affected checks on the integrated change.
5. **Push and open or update the PR.** Check destination, visibility, branch
   rules and deployment triggers. Push the authorized topic branch with
   `git push -u origin HEAD`. Use the connected GitHub tools or `gh pr create`
   with the [template](../../.github/pull_request_template.md). Reuse the PR
   for further fixes on this task. Never include sensitive logs or inputs.
6. **Resolve and verify.** Follow checks and review comments on the latest
   head. Reproduce failures, fix, retest, review, commit and push. Recheck
   permissions, expected head, required reviews, checks and deployment
   effects before merging. Never bypass protection or treat self-review as
   independent approval. Merge when authorized and satisfied. Fetch the
   target, verify the merged changes and any triggered checks or authorized
   deployments. Use a corrective PR for rollback.
7. **Continue within scope.** For ongoing work, follow the updated handoff
   from the verified base. Keep a blocked PR open with its missing evidence.
   Continue independent work without treating that PR as merged. Stop when
   the requested scope is complete or no safe authorized step remains.

## Pull request automation

[Repository checks](../../.github/workflows/checks.yml) runs on PRs with
read-only contents access, synthetic inputs and no production deployment.
Linux checks the merge delta, core, portable desktop, installer inputs,
scoring controls and Chromium. Windows Server jobs exercise the host,
portable tests, installation and recovery. Inspect each job separately.
They do not certify disconnected Windows 10/11, real model quality, a
PostgreSQL service release or a blind study.

## Guidance sources

The [Codex prompting guide](https://github.com/openai/openai-cookbook/blob/main/examples/codex/prompting/README.md)
explains durable instructions. The [workflow guide](https://github.com/openai/openai-cookbook/blob/main/examples/codex/workflow_review/README.md)
separates those instructions from plans. [Using Goals](https://github.com/openai/openai-cookbook/blob/main/examples/codex/goals/README.md)
describes measurable completion. The task IDs, commands and gates here
belong to this repository.
