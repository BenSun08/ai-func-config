# Current handoff

## Selection core next action

**Ready · D16.1**  [Order facts and experience](design/selection-implementation-plan.md#d16-order-facts-and-experience).
Check the branch and open PRs, then run
`uv run --frozen pytest -q tests/desktop/test_native_orders.py tests/desktop/test_native_workstation.py`.
Start with two devices sharing a signal. Trace subject, direction, timing,
negation and counterevidence across the four sources. Keep H independent.

**D15 · `codex/d15-original-workstation`**, after [calibrated schedules](https://github.com/BenSun08/ai-func-config/pull/31)
and [Word publication](https://github.com/BenSun08/ai-func-config/pull/32). The
[original document walkthrough](guides/desktop.md#original-document-walkthrough)
covers publication, preview, binding, replay and audit. On Linux, Python
3.12, model disabled, three exposed Quartz orders including mixed choices
gave 27 TP, zero FP/FN. An uncertain action excluded one blank group and
withheld all eight other positives. Across the four cases precision was
27/27 and recall 27/35. Investigate independent retention in D18.
A separate negative control (`QUARTZ-NEG`) kept eight correct picks
and ignored a historical positive. G8 remains [pending negative evidence](../src/busconfig/domain/order_demands.py)
without signed coverage of every instance. Preserve that safeguard
in D16.1. The old reader rejected the originals.
These development controls establish no prior native score or AI gain.
All four standard Prism cases match the ledger, links, knowledge,
decisions and validation at `ec3b47f`.
The known M1 difference remains unchanged.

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
