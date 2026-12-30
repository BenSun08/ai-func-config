# Current handoff

## Selection core next action

**Open · D16.1 wording**  On synthetic Quartz, keep the current
demands and set logic F8 to 请勿提示, vehicle F7 to 禁止安装 and pins E6
to 不得接线. The workstation incorrectly confirms nine choices. Recheck
these cells individually and together before any release. See [PR 35](https://github.com/BenSun08/ai-func-config/pull/35).
Start with `uv run --frozen pytest -q tests/desktop/test_schedule_facts.py`.
Check questions and older quotations alongside direct demands. Preserve
unrelated choices and require a fresh binding before a new decision.
Keep older revisions reproducible. Then continue with [D17.1](design/selection-implementation-plan.md#d17-retrieval-and-version-choice).

**D16.2 · `codex/d16-release-regression`**  [Historical comparison](guides/desktop.md#compare-a-draft-with-a-prior-order)
replays a tested workbook against a same-library R0 without publishing,
calling a model or writing a revision. Publication repeats the selected
comparison and keeps its digest with the local command receipt. Run
`uv run --frozen pytest -q tests/desktop/test_release_checks.py tests/desktop/test_scoped_experience.py`.
On a complete synthetic Quartz order, an unresolved ban cost all nine
choices. A second draft repeated an explicit demand, kept all nine
and still lost eligibility. A retained active rule cannot hide a new
rule outside the order's date or scope. An inconsistent latest R0 or
a missing completion event prevents automatic comparison. The selector
locks during comparison and publication. Warnings survive a failed
refresh or a lost response through the original command receipt.
For retirements and removed rows, check affected dates separately.
The [single-rule check](guides/desktop.md#check-a-rules-effect)
distinguishes retrieval, activation and a change of decision. Thirty
comparisons agreed with separate publications. Five review hints
changed no decisions.

**D16 measurements**  Linux, exposed synthetic development cases, model
disabled. The [device reader](guides/desktop.md#device-evidence) against
`b375729` moved precision from 150/155 to 201/201 and recall from 150/217
to 201/217 across 28 runs. Both excluded 29 blanks. Eligibility fell
from 17 to nine orders. Eligible orders matching nine known versions
rose from six to nine. Correct versions on confirmed orders fell from
142 to 81. Eleven orders retained 88 correct proposals but now need
review after dropping five wrong and six unscored choices. Three new
confirmations accounted for 27 of the 51 recovered versions.
The [reviewed profile](guides/desktop.md#experience-authoring)
changed experience and evidence identities. Decisions and scores matched across
the migration. No blind, model or target-client result.

On a separate 12-order panel the [same-device rule](guides/desktop.md#same-device-rules)
gave 101 TP and zero FP/FN with two blanks excluded after correcting
16 misses in a prototype. These arms are separate from the 28 runs.
A broader rule still adds eight misses on QUARTZ-NEG. Keep vehicle G8
pending without signed coverage. In the regular 28 runs, an uncertain
action and a second event without a setting still cost eight positives
each. Revisit independent retention in D18.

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
