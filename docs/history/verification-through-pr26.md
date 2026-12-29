# Verification record through PR 26

Archived from `8b23905`. The commands and next actions below refer to that
checkout. Resume work from the [current handoff](../status.md).

The Python 0.1.1 service and the [Windows desktop](../design/desktop.md)
have independent gates. Start at the [task map](../README.md).

## Selection core next action

[Core design and acceptance](../design/selection-core.md) reviewed the desktop
baseline at `65b2062`. The existing workstation already calls the shared
pipeline. Native engineering layouts, Word publication, pre-decision model
evidence and the new evaluation comparisons are **planned**. Start with
[D14](../design/selection-core.md#9-implementation-slices) using synthetic
layout variations and an isolated reference reconciler. Preserve D00–D13.

Local Linux review with models disabled passed 136 tests using
`.venv/bin/python -m pytest -q -p no:cacheprovider --tb=short tests/desktop/test_{intake,r0,providers,comparison,experience}.py tests/acceptance/test_desktop_quality.py`
(Bash brace expansion). `python scripts/check_repo.py docs` checks the
documentation links. No new selection quality claim or client qualification.

## Desktop next action

Resume at [D12.3](../operations/desktop.md#install-on-the-test-machines). Build
one full candidate and one kit. Test them disconnected on clean Windows
10 22H2 and 11 x64 clients. Retain manual observations and
[verify both records](../operations/desktop.md#check-both-client-records).
D02, D11 and D12 remain open on those targets. No installer has been
published. Recheck both targets after a build change.

The [recovery drill](../operations/desktop.md#install-on-the-test-machines)
now interrupts one delivery four times and checks the destination as well
as the journal. Use a fresh kit with 11 child exits per round. Reauthorize
the original directory after interrupted backup, restore or upgrade.
Preserve unidentified files from older builds for review. The
[record checker](../operations/desktop.md#check-both-client-records) and D13
now require 17 distributions, including all four export reopen timings.
On Linux the ten independent checks went from eight failures on
`65b2062` to ten passes. Three synthetic rounds left one delivery pair
and no unregistered database copies per round. The original project
and published backups verified. The store, recovery and release bundle
tests passed 66 cases. The separate PostgreSQL workbook and text checks
passed 47. Repeat client verification on every new installer build.

[D13](../operations/desktop-quality.md) has **insufficient evidence** in all
three modes and all nine systems. One exposed development family, no blind
orders. Leave D13.2–3 open. They require the checked build, independent
families and labels, a frozen registration and authorization for actual
provider traffic. Do not tune or enroll using Prism.

| Completed work | Evidence on synthetic data |
| --- | --- |
| D00–01 #11 | Baseline and pipe passed. Reproduction notes below. |
| D02 #12 | Host and worker recovery passed on [Windows Server](../guides/desktop.md#host-rehearsal-record). |
| D03–05 #13–15 | Storage, intake and experience passed. 41, 59 and 83 desktop tests respectively on Server. |
| D06–07 #16–17 | R0 and review passed. 96 then 111 desktop tests per OS. Shared computation passed 125 and service review passed 30 locally. |
| D08–09 #18–19 | Paired export and isolated comparison passed. 129 then 135 desktop tests per OS. Service text and export checks passed 47. |
| D10 #20 | 176 desktop, five Windows native and 77 local service model tests passed. Only mock advice exercised. |
| D11.1–3 #21 | [Workstation](../guides/desktop.md#workstation-checks) on `77099d4` passed 182 portable tests per OS. WebView2 ran six real file picks, correction, confirmation, D1, pair readback and restart. |
| D12.1–2 #22 | [Installed rehearsal](../operations/desktop.md#supplemental-installer-rehearsal) on `4b0bb53`. Three complete Server repetitions, eight real child exits each. The VM had active adapters and preinstalled Python and WebView2. |
| D13.1 #23 | Inventory, eligibility, collection, scoring and diagnostics implemented. [Reproduce](../operations/desktop-quality.md#current-scope-and-reproduction) without opening any blind labels. |

- D11–12 follow-up. A short or narrow viewport hid the project or model
  mode. Both stay visible through the [keyboard workflow](../guides/desktop.md#workstation-checks)
  at 640 × 420 CSS pixels with simulated 1.5 scaling. Both the normal
  and compact runs recovered one correction and one pair after lost
  replies. Linux Chromium passed eight workstation tests with the real
  worker and simulated bridge. The Windows script now exercises cancelled
  replacement, invalid template recovery and a separate conflict order.
  Client DPI and disconnected installation checks remain open.
  Local `quick` passed 221, `core` 1,581, desktop 195, installer and client
  checks 37, quality 36 and service anchor and workbook checks 354.
  Rust 1.94.0 passed four local tests and built the GNU x64 host.
- D13 `84f081b` passed `uv run --frozen pytest -q tests/desktop` (195)
  on Linux and Windows Server 2025. Five native host tests also passed.
  The [installed MSVC build](https://github.com/BenSun08/ai-func-config/actions/runs/52530198016/job/162521380641)
  passed three recovery rounds. The 19 input workbooks and manifest matched
  across platforms. The four disabled orders on each platform produced
  36 raw groups, 18 comparable correct choices, 18 blank exclusions
  and zero dispatches per platform. Both historic Windows and
  canonical Prism hashes remain excluded from blind use.
  The [quality suite](../../tests/acceptance/test_desktop_quality.py) passed
  36 on Linux with Python 3.12.14. Non-ASCII processor names preserve
  the client record hash across D12 and D13. Existing evaluation capture,
  origin and release gate controls passed 141.
- D12 PR checks on Python 3.12 and Rust 1.94.0. Windows Server 2025
  passed five native and 194 portable tests plus the installed rehearsal.
  Linux passed core 1,581, portable 194, installer and acceptance 35, and
  Chromium seven with the Tauri bridge simulated. The local GNU x64 ZIP
  and separate-WebView2 installer matched all 1,790 payload hashes.
  Wine 10 ran the bundled Python recovery exercise once and reproduced
  the normalized 19 D00 workbooks byte for byte. This covers worker
  compatibility only. The local build network cannot fetch the Microsoft
  component. The Windows builder verified and embedded it.
- D00 on service base `f8bc3e9`. Setup passed. With models disabled,
  `uv run --frozen python -m scripts.desktop_baseline` reproduced the
  [service control](../guides/desktop.md#service-control) through D13.
  M1 had 34 passes and two existing failures. Artifact verification
  still stops at E01. No frozen answer was changed.

## Service next action

Investigate existing M1 and M2 replay discrepancies before service release verification.
The full `uv run --frozen pytest -q tests/integration` runs after D06 and
D12 on Linux with PostgreSQL 16.2 and disabled models each passed 3,160
and failed 11. All 11 are in `tests/integration/test_model_comparison_report.py`.
The same selector on the unchanged `f8bc3e9` tree and D10, with the same
interpreter and lock, returned the same 97 passes and 11 failures by ID.
Preserve the historical M2 controls while investigating their identity pins.

Reproduce with `BUSCONFIG_MODEL_MODE=disabled uv run --frozen python -m scripts.check_artifacts`.
Compare the knowledge identity and decision in a fresh temporary draft with
`docs/examples/m1/E01/`. Preserve frozen evidence. A new reference needs its
own documented version and provenance. Then rerun the affected acceptance cases
and the complete [Linux verification](../operations/environment.md#configure-the-full-test-suite).

The browser service is unchanged by workstation UI work. With Chromium
156.0.8078.79, PostgreSQL 16.2 and disabled models, `uv run --frozen pytest -q tests/browser`
varied from 115 to 116 passes out of 117 on earlier runs. The later D12
repeat passed 111 and failed six (approval dialogs, import and run
navigation). An untouched `f8bc3e9` control passed 116 and failed one
approval dialog. These default runs were **not** green.

A separate diagnostic held `/assets/app.js` on the second whole-order
review page of `test_download_is_the_requested_snapshot`. Both checkouts
posted the native form and returned `ORIGIN_REQUIRED`. With 125 ms between
browser actions, both had six passes and the same one failed run-navigation
case among the seven affected selectors. A diagnostic wait for
`DOMContentLoaded` before clicking submit yielded 7/7 on each checkout.
This supports a service startup timing issue, without proving the cause of
every intermittent failure. No service test, page or origin check was
changed. Investigate protecting native form submission before the module
loads while keeping early file selection available.

## Historical evidence

Before this reorganization, `uv run --frozen pytest tests/unit -q` passed
1,456 tests on Linux. Artifact replay failed with `Draft differs from fresh native replay`.
The synthetic order matched and the knowledge snapshot identity differed.
That evidence predates the desktop work and contains no client or AI quality measurement.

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
- Repeated the [draft commands](../guides/m1-demo.md). Both versions select
  `LEVEL-A.1` for E01. The artifact check above still fails at the same comparison.
  The complete Linux release rehearsal remains unverified.
