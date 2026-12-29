# Current handoff

The Python 0.1.1 service and the [Windows desktop](design/desktop.md)
have independent gates. Start at the [task map](README.md).

## Desktop next action

D00 and D01 passed on Linux. Next [D02.1](design/desktop-implementation-plan.md#d02-windows-host)
starts the Windows host. [D03](design/desktop-implementation-plan.md#d03-project-store-and-recovery)
can proceed independently. Windows and blind quality remain unverified.

- D01 on `c7cb4a8`. `uv run --frozen pytest -q tests/desktop tests/unit/test_identity_contracts.py`
  passed 81 including real child exchanges, failure paths and grant expiry.
  See [pipe v1](guides/desktop.md#worker-protocol-v1).

- D00 on service base `f8bc3e9`, Python 3.12.14, model disabled.
  `python scripts/check_repo.py setup` and `quick` passed (221 tests).
  `uv run --frozen python -m scripts.desktop_baseline` reproduced the
  [service receipt and known differences](guides/desktop.md#service-control).
  M1 acceptance had 34 passes and the two existing failures. Artifact
  replay still stops on E01. No archived file was changed.
- `uv run --frozen pytest -q tests/desktop tests/unit/test_selection_contracts.py`
  passed 47. The Prism inventory has one development family and zero
  eligible blind families.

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
