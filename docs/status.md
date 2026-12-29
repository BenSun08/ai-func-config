# Current handoff

## Selection core next action

**Ready · D15.2**  [Compile nine-system Word chapters](design/selection-implementation-plan.md#d15-native-inputs).
Check the branch and open PRs, then run
`uv run --frozen pytest -q tests/integration/test_docx_parser.py tests/desktop/test_intake.py`.
Reopen the old library and the new chapter inventory. Keep H independent.

**D15.1 · `codex/d15-native-calibration`**, base `ec3b47f`, Linux, Python
3.12, disabled models. [Calibrated schedules](guides/desktop.md#calibrated-schedules)
are available to the reader. Workstation integration follows in D15.3.
`uv run --frozen pytest -q tests/desktop/test_native_orders.py` (52 cases) checks
the old reader's rejection of all four native layouts, drawing extents, drift,
and 82 hand-labelled current cells including six missing values. Twelve
historical or planned cells supplied no current proof. In a synthetic
nine-group pipeline check, historical formulas retained all nine picks.
An unresolved current action blocked all nine, including eight unaffected
groups. Measure independent retention in D18. The four standard
Prism ledger, link, knowledge, decision and validation digests match the base.
[D14 reports](operations/desktop-quality.md#native-comparison-reports)
retain 18 correct and 18 blank exclusions across the four exposed orders.
These are development controls. There is no old native score or AI gain.

## Desktop next action

**Separate target checks**  D02, D11 and [D12.3](operations/desktop.md#install-on-the-test-machines)
need matching disconnected Windows 10 22H2 and 11 x64 [client records](operations/desktop.md#check-both-client-records)
for the same candidate. Server rehearsals are supplemental. No installer has
been published. [D13.2–3](operations/desktop-quality.md) lack eligible blind
families, frozen registration and target evidence. Never enroll exposed controls.

## Service next action

**Separate release checks**  Investigate [M1/M2 replay and intermittent browser failures](history/verification-through-pr26.md#service-next-action)
before service release. For shared code, compare against the unchanged base.
Preserve original pins. These open checks do not prevent isolated desktop work.

## Updating this handoff

Replace the active entry as work advances. Include the task, branch or PR,
observed result and command, remaining gap and next executable action.
Keep detailed output in the PR. [Earlier evidence](history/verification-through-pr26.md)
is available by task ID. Use the [task map](README.md) for other work.
