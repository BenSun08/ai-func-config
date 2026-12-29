# Current handoff

## Selection core next action

**Ready · D14.1**  [Establish the comparison baseline](design/selection-implementation-plan.md#d14-reference-alignment).
Start with the two existing comparison suites, then add one synthetic case
showing the difference between a partial label and an explicit negative.
The linked command passed 42 existing tests on Linux at `8b23905` with
models disabled.
That is baseline evidence only. Check the branch and any open PR before
starting another change.

**Last verified boundary**  The desktop already invokes the shared pipeline.
[PR 25](https://github.com/BenSun08/ai-func-config/pull/25) defined D14–D20.
[PR 26](https://github.com/BenSun08/ai-func-config/pull/26) hardened recovery
and client evidence. The new native selection work remains planned. No new
precision, recall or target-client result follows from these changes.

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
