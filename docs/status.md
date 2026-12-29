# Current handoff

The Python 0.1.1 service and the [Windows desktop](design/desktop.md)
have independent gates. Start at the [task map](README.md).

## Desktop next action

D00–D01 passed (#11). D02 host merged (#12) with
[Windows Server evidence](guides/desktop.md#host-rehearsal-record).
Disconnected Windows 10 and 11 x64 acceptance remains open.
D03 passed (#13) including 41 Windows Server protocol and storage tests.
D04 passed (#14) with 59 desktop tests on Linux and Windows Server.
D05 passed (#15), 83 desktop tests on Linux and Windows Server including
collective conflicts, exclusions and expiry.
D06 passed (#16), 96 desktop tests each on Linux and Windows Server.
Shared computation checks passed 125 locally. The 9,000 ID paging
regression and 34 related protocol and R0 checks also passed.
D07 passed (#17), 111 desktop tests on Linux and Windows Server. Local
service review and approval checks passed 30.
D08 (#18) passed 129 desktop tests on Linux and Windows Server including 18 pair publication
cases. Text encoding, workbook export and integrity passed 47 on disposable
PostgreSQL 16.2. Repeat interrupted publication with the installer.
D09.1–3 passed locally. Next [D10.1](design/desktop-implementation-plan.md#d10-model-connections)
pins advisory connections and keeps credentials outside project data.

- D09 [independent comparison](guides/desktop.md#independent-comparison)
  on Linux, Python 3.12.14, disabled model. On top of `be3436d`,
  `uv run --frozen pytest -q tests/desktop` passed 135 including six new
  comparison tests. `python scripts/check_repo.py core` passed 1,581.
  Rust 1.94.0 passed formatting, four native tests and the Windows MSVC
  target check. No human reference was used to compute a decision.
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
