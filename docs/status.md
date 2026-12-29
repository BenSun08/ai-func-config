# Current handoff

The source checkout contains the Python 0.1.1 service and CLI. The
[Windows desktop](design/desktop.md) is specified only. Start at the
[task map](README.md). The [old service ledger](history/progress.md) is historical.

## Desktop next action

The [implementation plan](design/desktop-implementation-plan.md) is ready.
No desktop phase is complete. Start [D00.1](design/desktop-implementation-plan.md#d00-baseline-and-fixtures)
by recording the service baseline on the implementation branch. Then build
the nine-system synthetic fixtures. Windows and blind quality remain untested.

The plan passed `python scripts/check_repo.py docs`. A one-off check
verified 14 connected phases, 42 tasks, Q1–24 coverage and test selectors.

Service baseline on Linux at `d73886c`, Python 3.12.14, model disabled.
`python scripts/check_repo.py setup` succeeded. The `quick` and `core`
checks passed 221 and 1,581 tests respectively, with overlapping coverage.
`uv run --frozen pytest -q tests/acceptance/test_m1_pipeline.py` had 34 passes
and two existing failures before edits, the E01 byte comparison and the paired
smoke comparison. Fresh E01 retained the same order and `LEVEL-A.1` selection.
The knowledge ID changed from `3af2c1ee…` to `fe016e2b…`. All four smoke cases
had different knowledge and trace hashes. The artifact check below reproduced
`Draft differs from fresh native replay`. Frozen files remain unchanged.

## Service next action

Investigate the existing M1 native replay discrepancy before release verification.
Reproduce with `BUSCONFIG_MODEL_MODE=disabled uv run --frozen python -m scripts.check_artifacts`.
Compare the knowledge identity and decision in a fresh temporary draft with
`docs/examples/m1/E01/`. Preserve frozen evidence. A new reference needs its
own documented version and provenance. Then rerun the affected acceptance cases
and the complete [Linux verification](operations/environment.md#configure-the-full-test-suite).

## Current evidence

Before this reorganization, `uv run --frozen pytest tests/unit -q` passed
1,456 tests on Linux. Artifact replay failed with `Draft differs from fresh native replay`.
The synthetic order matched and the knowledge snapshot identity differed.
No target Windows test or new AI quality measurement has been performed.

## Repository reorganization checks

Local Linux, Python 3.12, disabled model. The counts overlap.

- `python scripts/check_repo.py setup` succeeded with a read-only home cache.
  `python scripts/check_repo.py quick` passed 221 tests including the cache fallback.
- `python scripts/check_repo.py core` passed the documentation, lock and
  Ruff checks plus 1,579 tests before the two cache checks were added. `python scripts/check_repo.py review` passed.
- With a disposable local PostgreSQL database, `uv run --frozen pytest -q`
  passed 140 tests in `tests/integration/test_{revision_repository,docx_parser,xlsx_parser}.py`.
  The separate run of `tests/acceptance/test_{operations_evidence,release_report}.py`,
  `tests/unit/test_rules.py` and `tests/browser/test_review_flow.py` passed 92 tests.
- Repeated the [draft commands](guides/m1-demo.md). Both versions select
  `LEVEL-A.1` for E01. The artifact check above still fails at the same comparison.
  The complete Linux release rehearsal remains unverified.
