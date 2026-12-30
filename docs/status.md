# Current handoff

## Selection core next action

**Ready · D16.2 device rules**  [Order facts and experience](design/selection-implementation-plan.md#d16-order-facts-and-experience).
Check conditions on the same device and branch. Keep derivations,
hard requirements and review hints separate through independent validation.
Use `uv run --frozen pytest -q tests/desktop/test_rule_trace.py tests/desktop/test_schedule_facts.py`.

**D16.2 · `codex/d16-reviewed-experience`**  [Reviewed publication](guides/desktop.md#experience-authoring)
requires a distinct engineer-supplied counterexample per new hard rule.
Run `uv run --frozen pytest -q tests/desktop/test_experience.py tests/desktop/test_native_orders.py`.
Linux synthetic checks reject a missing counterexample, an impossible
pair of versions and dependency cycles on overlapping dates. The checks
include typed order values outside the library and refuse an assignment
that contradicts the trigger. A missing exception operand withholds
the effect. Old authoring receipts replay at their original
pins. New bindings and runs require reviewed rows. Both Prism
profiles have separate four-case receipt checks. The workbook's new
column changes the knowledge and decision identities.

**D16.2 rule impact**  [Compare a single rule](guides/desktop.md#check-a-rules-effect)
on a pinned R0. Removing a redundant rule preserved all nine Quartz
choices. Removing a necessary rule left eight and blocked confirmation.

**D16.1**  [Device evidence](guides/desktop.md#device-evidence) keeps
order branches and reviewed prerequisites separate. Missing qualifiers
cannot isolate competing values. On five exposed
Quartz variants against `b375729`, 24 TP, 1 FP and 18 FN became 42 TP
with zero FP/FN. Both excluded two blank groups. The original four
Quartz orders retained eight FN on an uncertain action. Keep unsigned
QUARTZ-NEG G8 pending and revisit independent retention in D18.

**Open · D16.1 wording**  On synthetic Quartz, keep the current
demands and set logic F8 to 请勿提示, vehicle F7 to 禁止安装 and pins E6
to 不得接线. The workstation incorrectly confirms nine choices. Recheck
these cells individually and together before any release. See [PR 35](https://github.com/BenSun08/ai-func-config/pull/35).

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
