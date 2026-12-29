# Current handoff

## Selection core next action

**Ready · D15.1**  [Calibrate synthetic native order layouts](design/selection-implementation-plan.md#d15-native-inputs).
Check the branch and open PRs, then run
`uv run --frozen pytest -q tests/desktop/test_intake.py tests/integration/test_xlsx_parser.py`.
Pin the standard path before adding new readers. Keep H outside ingestion.

**D14.3 · `codex/d14-strict-coverage`**, base `00ae5c9`, Linux, Python 3.12,
disabled models.
[D14.1](https://github.com/BenSun08/ai-func-config/pull/28) aligned strict
blank exclusions. [D14.2](https://github.com/BenSun08/ai-func-config/pull/29)
reconciled both inventories. Recheck [D14 reports](operations/desktop-quality.md#native-comparison-reports)
with `uv run --frozen pytest -q tests/unit/test_reference_report.py tests/desktop/test_reference_isolation.py`
(54 passed).
The synthetic ten-positive control gives 6 TP, 2 FP, 2 FN and 8/10 comparable
positives. An independently mapped miss changes combined recall to 6/9
and leaves strict recall at 6/8. Swapping and withdrawing H preserved R0
and both delivery files byte for byte. The four exposed Prism controls
retain 18 correct and 18 blank exclusions. Production selection is unchanged.
These diagnostics establish no blind result, model gain or client evidence.

## Desktop next action

**Separate target checks**  D02, D11 and [D12.3](operations/desktop.md#install-on-the-test-machines)
need matching disconnected Windows 10 22H2 and 11 x64 [client records](operations/desktop.md#check-both-client-records)
for the same candidate. Server rehearsals are supplemental. No installer has
been published. [D13.2–3](operations/desktop-quality.md) lack eligible blind
families, frozen registration and target evidence. Never enroll exposed controls.

## Service next action

**Separate release checks**  Investigate [M1/M2 replay and intermittent browser failures](history/verification-through-pr26.md#service-next-action)
before service release. For shared code, compare against the unchanged base.
Preserve original pins. These open checks do not prevent isolated D14 work.

## Updating this handoff

Replace the active entry as work advances. Include the task, branch or PR,
observed result and command, remaining gap and next executable action.
Keep detailed output in the PR. [Earlier evidence](history/verification-through-pr26.md)
is available by task ID. Use the [task map](README.md) for other work.
