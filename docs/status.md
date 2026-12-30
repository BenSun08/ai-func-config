# Current handoff

## Selection core next action

**Ready · D16.2 historical regression**  [Order facts and experience](design/selection-implementation-plan.md#d16-order-facts-and-experience).
Compare a tested draft against an earlier R0 before publication. Preserve
the input pins and budget. Expose lost choices and lost eligibility without
writing a new decision. Start with `uv run --frozen pytest -q tests/desktop/test_rule_trace.py`.

**D16.2 · `codex/d16-device-rules`**  [Device rules](guides/desktop.md#same-device-rules)
distinguish derivations, binding effects and review hints.
Run `uv run --frozen pytest -q tests/desktop/test_scoped_experience.py`.
On Linux with the model disabled, all 30 single-rule comparisons agreed
with separate publications. A hard rule was retrieved 15 times and
active five times. Four active effects and two missing prerequisites
changed decisions. Three other orders kept their choices and lost
eligibility. Five hints prompted review without changing a decision.
Where only a pin list described the trigger, blank polarity kept eight
explicit choices without activating the rule or enabling confirmation.
An expired or future rule did not erase unrelated choices. Publication
rejects a fixed endpoint that contradicts its inherited conditions.
A device rule cannot use a disconnected pin or a reserved switch
entry through another sheet. A disabled channel with a missing entry
type stays inactive while an available sibling keeps its own evidence.
The prototype selected and confirmed all nine groups with ＮＣ。 on
the only pin. The fix raised a question, kept the target empty and
refused confirmation. The named NC/001 endpoint stayed usable.

On a separate exposed 12-order synthetic panel, holding each order fixed,
a hint gave 97 TP, zero FP and four FN. A falling-edge rule alone gave
93 TP, three FP and eight FN. The full same-device rule gave 101 TP and
zero FP/FN with the same two blanks excluded. It withheld both unknown
targets and kept 16 independent choices lost by the initial prototype.
No incorrect confirmations on this arm. See the PR for controls and limits.

A broader rule tested on four original Quartz orders kept 27 TP, zero FP
and eight FN with one blank excluded. It blocked three otherwise eligible
orders. On the separate QUARTZ-NEG control, the same rule added eight
misses. Multiple blockers still need independent proof in D18.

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
