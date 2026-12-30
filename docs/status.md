# Current handoff

## Selection core next action

**Ready · D16.2 publication**  [Order facts and experience](design/selection-implementation-plan.md#d16-order-facts-and-experience).
Run `uv run --frozen pytest -q tests/desktop/test_experience.py tests/unit/test_rules.py`.
Require a reviewed counterexample for each new hard rule and reject
dependency cycles. Preserve existing release hashes. Then separate verified
same-device derivations and review hints from binding effects.

**D16.2 · `codex/d16-rule-impact`**  [Rule comparison](guides/desktop.md#check-a-rules-effect)
is available on R0. Run `uv run --frozen pytest -q tests/desktop/test_rule_trace.py`.
On synthetic Quartz under Linux with the model disabled, removing a
redundant rule left all nine choices unchanged. With only a setting in
the fourth group, removing the same rule dropped that group and blocked
confirmation. A conflict affected eight other groups. Nine-node limits
on either side left impact unverified. No blind or model result.

**D16.1**  [Device evidence](guides/desktop.md#device-evidence) keeps
order branches and reviewed prerequisites separate. Missing qualifiers
cannot isolate competing values. On five exposed
Quartz variants against `b375729`, 24 TP, 1 FP and 18 FN became 42 TP
with zero FP/FN. Both excluded two blank groups. The original four
Quartz orders retained eight FN on an uncertain action. Keep unsigned
QUARTZ-NEG G8 pending and revisit independent retention in D18.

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
