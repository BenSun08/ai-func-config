# Current handoff

## Selection core next action

**Ready · D14.2**  [Reconcile native reference inventories](design/selection-implementation-plan.md#d14-reference-alignment)
against the union of both sides. Preserve every location and exclusion.

**D14.1 · `codex/d14-reference-alignment`**, base `3685981`, Linux, Python 3.12,
models disabled. `uv run --frozen pytest -q tests/desktop/test_comparison.py tests/acceptance/test_desktop_quality.py`
passed 42 before and 43 after. A selected version with one blank was accepted
by the old diagnostic and excluded by the frozen scorer. The new strict view
excludes it while retaining the original diagnosis in separate columns.
The matched synthetic control has 6 TP, 2 FP, 1 FN and one excluded group.
Quick passed 221, core 1,581 and `uv run --frozen pytest -q desktop/tests/test_ui.py`
passed 9 with Chromium. Production selections are unchanged.
No blind, model-gain or client evidence follows.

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
