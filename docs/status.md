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
D08 passed (#18), 129 desktop tests per platform, including 18 workbook
pair tests. Text encoding, workbook export and integrity passed 47 locally.
D09 passed (#19), 135 desktop tests per platform including six independent
comparison cases. Both changes passed five native Windows Server tests.
D10 passed (#20), 176 desktop and five native tests on Windows Server.
D11.1–3 integrated. Run the [native order](guides/desktop.md#workstation-checks)
and begin [D12.1](design/desktop-implementation-plan.md#d12-offline-delivery-and-rehearsal)
with the locked Windows runtime. D02 and D11 client gates remain open until
tested on both disconnected targets.

- D11 on `0bfe8a3`, Linux, Python 3.12.14, model disabled.
  `uv run --frozen pytest -q tests/desktop` passed 179 and
  `uv run --frozen pytest -q desktop/tests/test_ui.py` passed four using
  Chromium with the native bridge simulated. Core passed 1,581. Rust 1.94.0
  passed four host tests, Windows MSVC cross-check and GNU x64 release build.
  The service browser run passed 115/117. Two approval timeouts passed
  separately on both `f8bc3e9` and the current tree. Full repeat pending.
- D10 [model connections](guides/desktop.md#optional-model-connection) on
  `085cbde`, Linux, Python 3.12.14. `uv run --frozen pytest -q tests/desktop`
  passed 176 including 41 provider tests. `python scripts/check_repo.py core`
  passed 1,581. Model contracts and service wire behavior passed 77 on
  disposable PostgreSQL 16.2. Mocked advice, no live inference or billing.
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

Investigate existing M1 and M2 replay discrepancies before service release verification.
The full `uv run --frozen pytest -q tests/integration` run after D06 on
Linux, PostgreSQL 16.2 and disabled models passed 3,160 and failed 11.
All 11 are in `tests/integration/test_model_comparison_report.py`.
The same selector on the unchanged `f8bc3e9` tree and D10, with the same
interpreter and lock, returned the same 97 passes and 11 failures by ID.
Preserve the historical M2 controls while investigating their identity pins.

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
