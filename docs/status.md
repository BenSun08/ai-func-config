# Current handoff

The Python 0.1.1 service and the [Windows desktop](design/desktop.md)
have independent gates. Start at the [task map](README.md).

## Desktop next action

D00–D01 merged in #11. D02.1–3 [host and test entry](guides/desktop.md#windows-host)
are implemented on base `c905bcb`. **D02 acceptance is open** for the disconnected
Windows 10 and 11 x64 runs of `desktop/tests/host.ps1` with OS, WebView2
and build receipts. Next [D03.1](design/desktop-implementation-plan.md#d03-project-store-and-recovery)
can start independently with the SQLite schema and writer lock.

- Linux, Rust 1.94.0, Python 3.12, disabled model. In `desktop/src-tauri`,
  `cargo fmt --check`, `cargo test --locked` (4) and `cargo check --locked --target x86_64-pc-windows-msvc --all-targets`
  passed. The latter checks compilation without Windows linking or execution.
  `uv run --frozen pytest -q tests/desktop` passed 25.
- D01 [pipe v1](guides/desktop.md#worker-protocol-v1) and identity tests
  passed 81. Core passed 1,581 on Linux.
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
