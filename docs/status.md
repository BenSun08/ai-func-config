# Current handoff

## Selection core next action

**Ready · D14.3**  [Prove isolation and counts](design/selection-implementation-plan.md#d14-reference-alignment).
Run the [ten-positive control](design/selection-core.md#7-reference-reconciliation)
on the independent side. Check R0, confirmed Rn, strict and separately
adjudicated scores. Change and remove H without changing R0 or delivery.

**D14.2 · `codex/d14-inventory`**, integrated base `7d401a3`, Linux, Python 3.12,
models disabled. `uv run --frozen pytest -q tests/unit/test_reference_alignment.py tests/unit/test_passive_ooxml.py`
passed 86. The [native reader](operations/desktop-quality.md#native-reference-inventory)
preserves both inventories and quarantines conflicting ownership, unknown
marks and unverified releases. A repeated number in another system stays
independent. An invented order and catalog are sufficient for these checks.
[D14.1](https://github.com/BenSun08/ai-func-config/pull/28) retained the old
diagnosis and aligned blank exclusions. Its matched control has 6 TP, 2 FP,
1 FN and one excluded group. No blind, model-gain or client evidence follows.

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
