# Current handoff

## Selection core next action

**Ready · D17.1b**  [Resume large assessments](design/selection-core.md#33-双向召回和完整性).
Start with `uv run --frozen pytest -q tests/unit/test_catalog_retrieval.py tests/desktop/test_r0.py`.
Interrupt a calibrated run after 500 groups. Preserve the remaining
groups and newly reached dependencies. Reopen it and compare the complete
R0 with a single run on the same inputs and sufficient total budget. Keep
explicit limits binding and verify the entire order before confirmation.

**D17.1a · `codex/d17-retrieval-inventory`**  The
[catalog scan](reference/retrieval-baseline.md#native-catalog-scan) registers
all groups and preserves each unresolved clause. On two exposed synthetic
panels the old row search found 0/2 and 0/3 current Chinese leads. The
new scan found 2/2 and 3/3, including negative mentions. No lead alone
enabled a function. Both arms selected a correct version ranked 24th of
24. A separate 501-group run left one group pending at the 500 limit
and allowed no confirmation. Pin, direction and message role need separate
checks. A generic direction in a different device's column once retrieved
a silent heading. The same wording in a current request must still work.
Run `uv run --frozen pytest -q tests/desktop/test_native_orders.py`.

A reviewed multiword value was lost when the query split into words.
Run `uv run --frozen pytest -q tests/unit/test_catalog_retrieval.py tests/desktop/test_native_orders.py`.
Check partial identifiers, shared values and adjacent settings with
different fields. On 24 exposed synthetic clauses, the scan recovered
10 of 10 expected clause and group pairs, up from one on `2f670a8`.
Neither run added a pair on the 15 distractors. A separate test caught
an array item being treated as a new request. Check multiline arrays
and neighboring requests. All 26 review cases passed after correcting
14 matching errors and three extra citations. A lead gives the group
an assessment without proving demand.

The first Windows package omitted the inventory module. The source
[allowlist](operations/desktop.md#produce-a-candidate) now includes it.
Run `uv run --frozen pytest -q desktop/tests/test_installer.py` when
adding a worker module. The local test starts a copy of the listed
sources without loading the editable checkout.

Compared with `42d3b65` on Linux, both strategies checked 539 of 540
versions across 29 exposed variants of one synthetic family. Both
reopened all 29 drafts with the model disabled. Of 262 groups, 247 were
positive, two negative and 13 outside strict scoring. Both had 198 TP,
zero FP and 49 FN. The local checks passed for 46 misses. Three lacked
verified conditions. Both confirmed 15 orders, including three unsafe
confirmations with a competing version still unverified. Those three
targets were outside strict scoring. A silent extra group blocked one
otherwise complete order. More leads alone did not fix these failures.

A separate eight-order masking check used known assembly orientations
and two competing revisions per target. Each arm chose 8/8 correct
versions with full evidence. Removing the orientation from both
sources and damaging one sibling's condition left no proof of the
correct target. Both arms still confirmed all eight orders with four
correct and four wrong versions. Count 4 TP, 4 FP and 4 FN for those
eight masked targets alone. The 64 other choices remained correct.

For [D17.2](design/selection-implementation-plan.md#d17-retrieval-and-version-choice)
recheck an unverified competing revision, a silent singleton and the
same dependency with and without its trigger.

**D16.1 · `codex/d16-schedule-wording`**  [Current wording](guides/desktop.md#device-evidence)
keeps direct prohibitions, questions and quotations separate on native
orders. Run `uv run --frozen pytest -q tests/desktop/test_schedule_facts.py tests/desktop/test_scoped_experience.py`.
On a separate set of 12 synthetic Quartz orders with one changed cell
each, erroneous confirmations fell from nine to zero. All three
affirmative controls confirmed. Both readings kept 99 correct versions
and excluded the nine disputed targets. This exposed set does not test
general language understanding. A regression also caught stale
exceptions after review. Clarifying a missing action now distinguishes
a ban on the current event from one on the next press. Both outcomes
survived reopening. In **复核确认**, open **核对经验规则** for the
displayed revision. The initial and last confirmed tabs show historical
checks. Only the current working tab offers confirmation. A quotation
alongside a prohibition stays unresolved in candidate evidence. Recover
interrupted exports before rebinding older native projects. Keep
historical receipts pinned.

In another 12 synthetic orders only pins E6 varied. A first attempt
missed four NC markers in notes and confirmed all four orders.
The corrected reader withheld S2 in all six ambiguous cases and
confirmed all six named endpoints. All 96 other choices stayed the
same. Check both （ＮＣ） and NC/001 when changing the peer reader.

For device exceptions, run `uv run --frozen pytest -q tests/desktop/test_scoped_experience.py -k 'disputed_trigger or direct_ban or explicit_exception_state'`.
Four of eight new workstation checks initially lost all proposals.
A pin excluded for maintenance and an explicit ban on the requested
action now each retain seven other choices. An isolated action
question with 不适用 or NOT_APPLICABLE in 例外 keeps eight. All
four still refuse confirmation. A blank, slash or 未知 cannot
establish the exception state.

In 20 paired synthetic orders designed after this review, these
exception and prohibition checks recovered 37 correct versions
on five orders. Across 150 positives,
correct choices rose from 32 to 69 with no wrong versions. We excluded
30 disputed targets and checked they stayed empty. Eleven orders still
lost all 81 of their labelled versions. Both readings confirmed only
the same positive control. Keep this diagnostic separate from the
28-order comparison below.

For the separate display check, run `uv run --frozen pytest -q tests/desktop/test_scoped_experience.py -k rule_summary_keeps`.
The eight-cell summary once hid the only matching maintenance exception
among 140 sources. Check both the ban and the input's maintenance cell.
Only that input should show **命中例外** when ten other outputs carry
ordinary or identical maintenance labels.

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

**D16 measurements**  We ran 28 exposed synthetic orders on Linux
with the model disabled. At `b375729`, first-run exact-version precision
was 150/155 and recall was 150/217. The first device reader reached
201/201 and 201/217. The [current reading](guides/desktop.md#device-evidence)
reached 217/217 on both. We included six known negatives and excluded
29 blanks. A wrong revision counts as both a miss and a wrong choice.
The last 16 recoveries came from two orders used in development.
QUARTZ-CHECK asks an action question. ACTIVE_NO_EXCEPTION lacks a
setting for a second event. Each retained eight correct versions,
left S5 open and refused confirmation.

Confirmed orders fell from 17 to nine. Orders confirmed with nine
known correct versions rose from six to nine. Correct versions in
confirmed orders fell from 142 to 81. Of the 19 orders awaiting review,
17 retained eight correct proposals each, 136 in total. The two
unlabelled Prism orders had no selections. We matched the four source
hashes and library per order. The [reviewed profile](guides/desktop.md#experience-authoring)
changed experience and evidence identities without changing scores.
No blind, model or target-client result.

On a separate 12-order panel the [same-device rule](guides/desktop.md#same-device-rules)
gave 101 TP and zero FP/FN with two blanks excluded. On QUARTZ-NEG, a
broader rule repeating an explicit demand now keeps eight choices.
Vehicle G8 remains unsigned, so S9 stays open and the order cannot be
confirmed. On two further probes an explicit prohibition ruled out
every matching device. Both disputed groups stayed empty and the
other seven choices returned on each order. The same check applies
when a switch and timing rule omits the pin field. A sole prohibited
pin still rules out that device. Another usable pin or another matching
device keeps the disputed trigger open.

A separate wording test went from 65 to 81 correct versions out of
98. Two orders failed preview on both sides because their time cells
held text. Replacing only those cells with numeric zero in a separate
check gave 90/98 correct versions, up from 74/98. All nine disputed
targets stayed empty and the orders stayed in review. Keep these
panels separate from the 28 orders above.

Eight misses remain on W06. One device requires S5 and a second asks a
question about it. S5 remains required and lacks a verified version.
For [D18.1](design/selection-implementation-plan.md#d18-whole-order-proof)
recheck the S6 to S4 dependency activated by a partial selection before
retaining the other choices.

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
