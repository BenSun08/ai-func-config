# Current handoff

## Selection core next action

**Ready · D16.2**  [Order facts and experience](design/selection-implementation-plan.md#d16-order-facts-and-experience).
Run `uv run --frozen pytest -q tests/unit/test_rules.py tests/desktop/test_experience.py`.
Distinguish retrieval, activation and a measured change of decision.
Keep derivations scoped to one device, test exceptions and missing evidence,
and keep hints out of proofs.

**D16.1 · `codex/d16-order-facts`**  [Device evidence](guides/desktop.md#device-evidence)
covers new original bindings and read-only recovery of older ones.
A composed request keeps its branch active. A reviewed prerequisite
clears only its own missing evidence, with the original cells preserved.
Competing rows with incomplete qualifiers need evidence from both sides.
A setting alone cannot override a missing prerequisite.
Run `uv run --frozen pytest -q tests/desktop/test_schedule_facts.py`.
On Linux with Python 3.12 and the model disabled, five exposed Quartz
variants against `b375729` went from 24 TP, 1 FP and 18 FN to 42 TP,
zero FP/FN. Both excluded the same two blank groups. Separate terminals
and time windows recovered the missing picks. Negation removed the FP.
Six further wording cases kept 48 TP and zero FN, with four blanks
excluded. Two FP fell to zero. All six now require review.
Four event variants went from 0 to 33 TP and 33 to zero FN, zero FP
on both sides, with three blanks excluded. Four repeat-press controls
kept 25 TP, eight FN and one blank exclusion. Two FP fell to zero.
These variants belong to one exposed family. Across all 28 scored
runs including Prism, 217 positives and six negatives were comparable.
Excluding 29 blank groups, precision rose from 150/155 to 201/201
and recall from 150/217 to 201/217. Eligibility fell from 17 to nine.
Of 11 newly blocked orders, five lost a false positive and six lost an
unlabeled choice. Three other orders gained eligibility. These counts
describe only the synthetic mix. They establish no blind or AI gain.

The four original Quartz orders stayed at 27 TP, zero FP, 8 FN and one
blank exclusion. The uncertain action still withholds eight other positives.
A required second event without a setting can do the same. Revisit
independent retention in D18. Keep QUARTZ-NEG G8 pending without signed
coverage. All four standard Prism results and the D00 service control
match the base, including the known M1 archive difference.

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
