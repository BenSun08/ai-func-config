# Native selection implementation · D14–D20

[Current task](../status.md) · [Design and exit criteria](selection-core.md#9-implementation-slices) · [Verification](../guides/contributing.md#select-verification-by-impact) · [Delivery](../guides/contributing.md#review-and-hand-off)

Use the current task ID to open one section. The numbered steps are suggested
reviewable increments. The design owns the contract and phase exits. The
handoff owns progress. A task number or a passing smoke test alone proves
neither implementation nor acceptance.

| Work | Inputs needed | Can proceed independently |
| --- | --- | --- |
| [D14](#d14-reference-alignment) | Existing desktop and independent scorer | Synthetic reference alignment needs no live model or client installation |
| [D15](#d15-native-inputs) | Current intake and library contracts | Reader fixtures can proceed alongside D14. Use D14 controls to compare versions |
| [D16](#d16-order-facts-and-experience) | D15 source locations and keys | Develop rules on synthetic facts while readers stabilize |
| [D17](#d17-retrieval-and-version-choice) | Published catalog, evidence and D16 rules | Exact and lexical paths work without semantic services |
| [D18](#d18-whole-order-proof) | D17 complete candidate domains | Exercise constraint proofs with isolated fixtures first |
| [D19](#d19-model-proposals) | D17 local evidence checks and disabled comparison path | Mock the adapter separately. Revalidate through D18 before counting choices |
| [D20](#d20-paired-evaluation) | D14 controls plus the strategies being compared | Test the scorer on synthetic arms early. Blind claims require independent evidence |

For each step, pin the baseline and a negative case before editing. Follow
the linked tests, add missing cases and apply the impact matrix. Compare
before and after under identical inputs. Keep old readers, frozen scores
and service callers reproducible. Continue with the next ready step in
scope. A blocked external gate stays open.

## D14 Reference alignment

Read [reference reconciliation](selection-core.md#7-reference-reconciliation)
and [scoring](selection-core.md#8-measurement-and-promotion). Trace
[desktop comparison](../../src/busconfig/desktop/comparison.py) and the
[independent scorer](../../evals/desktop/score.py). R0 is the first result
before review, Rn is confirmed, H is an independent reference.

**D14.1 · Establish the baseline.** Record the base SHA and run from the
checkout root with the [local environment](../guides/contributing.md#prepare-a-change).

```sh
uv run --frozen pytest -q tests/desktop/test_comparison.py tests/acceptance/test_desktop_quality.py
```

Create synthetic rows outside production inputs. Include a group with one
selected version and one blank, a group with explicit negatives, and a
wrong-version selection. At the original baseline the desktop diagnostic
can accept the partial positive while strict scoring quarantines it.
Reproduce the difference, pin the agreed strict expectations and show
which behavior changes. Keep the raw diagnosis available. Never teach
the runtime to read evaluation labels.

**D14.2 · Reconcile the inventory.** Exercise the independent native
reference reader against an invented catalog. Cover numeric prefixes,
slash placeholders, repeated local keys across systems, parent conflicts,
missing and duplicate versions, reordered rows and changed library versions.
Retain source rows, all exclusion reasons and a deterministic primary reason.

**D14.3 · Prove isolation and counts.** Check the strict and coverage
reports plus separately adjudicated mappings. Account for both sides of
the inventory. A wrong revision adds one FP and one FN. An abstention on
a known positive adds one FN. Compare R0 and Rn separately. Replacing or
removing H must leave R0 and delivery content unchanged. Version changed
scoring semantics without rewriting earlier results.

## D15 Native inputs

Read [source profiles and contracts](selection-core.md#2-data-flow). Start
at [intake](../../src/busconfig/desktop/intake.py), [library](../../src/busconfig/desktop/library.py)
and [the original profiles](../guides/desktop.md#library-and-order-profiles).

1. **D15.1** Accept calibrated synthetic vehicle, pin, switch and logic
   layouts. Prove reuse, drift detection, mixed-order rejection and source
   locations including merged cells, history and unresolved images.
2. **D15.2** Compile synthetic Word chapters into complete version groups
   across nine systems. Reject ambiguous ownership and preserve effective
   text, version identity and source order. Reopen old and new snapshots.
3. **D15.3** Connect file selection, publication, binding, replay and audit
   views. Test cancellation, incompatible inputs and changed source bytes.
   Compare the unchanged standardized path separately from native coverage.

Start with [intake tests](../../tests/desktop/test_intake.py), [XLSX](../../tests/integration/test_xlsx_parser.py)
and [DOCX](../../tests/integration/test_docx_parser.py). For UI and host edits
include the corresponding workstation checks.

## D16 Order facts and experience

Use [evidence and rule scope](selection-core.md#3-experience-and-retrieval)
and [experience publication](../guides/desktop.md#experience-authoring).

1. **D16.1** Preserve subject, direction, effective interval, negation,
   timing and counterevidence. Test two devices with the same signal name.
2. **D16.2** Separate verified derivations, binding rules and retrieval hints.
   Check positive, counterexample, missing-evidence and regression cases.
   Show the difference between a retrieved rule and one that changed a decision.

Start with [interpretation](../../tests/unit/test_order_interpretation.py),
[rules](../../tests/unit/test_rules.py) and [experience](../../tests/desktop/test_experience.py).

## D17 Retrieval and version choice

Follow [retrieval](selection-core.md#3-experience-and-retrieval) and
[decision rules](selection-core.md#5-decision-rules).

1. **D17.1** Inventory every group and preserve unmatched demands. Test a
   correct revision ranked last, an unrequested singleton and truncated
   preparation. Keep an exact and lexical baseline for optional retrieval arms.
2. **D17.2** Check applicability before choosing a version. Require an
   unresolved differentiating condition to produce a question. Record the
   first stage that lost or introduced a choice.

Start with [retrieval](../../tests/unit/test_retrieval.py), [candidate checks](../../tests/unit/test_candidate_validation.py)
and [whole-order results](../../tests/desktop/test_r0.py).

## D18 Whole-order proof

Follow [constraint closure, recovery and review](selection-core.md#6-whole-order-validation).

1. **D18.1** Prove that a blocked component preserves only independent
   choices. Add a shared resource, dependency cycle, missing edge and budget
   exhaustion. Independently challenge the retained choices.
2. **D18.2** Trace a correction through revalidation, restart and both exports.
   Preserve R0, prevent confirmation with hard conflicts and prove that both
   workbooks reopen against the same Rn.

Start with [planner](../../tests/unit/test_planner.py), [validator](../../tests/unit/test_order_validation.py),
[R0](../../tests/desktop/test_r0.py), [review](../../tests/desktop/test_review.py),
[recovery](../../tests/desktop/test_recovery.py) and [exports](../../tests/desktop/test_exports.py).

## D19 Model proposals

Read the [proposal boundary](selection-core.md#4-model-evidence-adapter).
Keep [legacy advice](../../src/busconfig/desktop/advice.py) as a control.

1. **D19.1** Use mocked transport to test redaction, scoped batches, invalid
   references, refusal, budget and uncertain dispatch. Disabled runs make
   zero calls. Recovery must not silently resend a potentially billed request.
2. **D19.2** Demonstrate a locally verified proposal that legitimately
   changes R0 and an invented claim that cannot. Compare with disabled and
   legacy runs under the same pins. Retain fallback outcomes.

Start with [provider tests](../../tests/desktop/test_providers.py) and
[R0](../../tests/desktop/test_r0.py). No live credentials are needed here.

## D20 Paired evaluation

Read [measurement and promotion](selection-core.md#8-measurement-and-promotion)
and the [independent quality protocol](../operations/desktop-quality.md).

1. **D20.1** Exercise the [study runner](../../evals/desktop/study.py)
   on matched synthetic arms. Reconcile every gained and lost correct version,
   extra, wrong version, miss, exclusion and failed attempt. Separate nominal
   mode, actual model participation and fallback.
2. **D20.2** Report capability, observed deltas, supported gains and absolute
   quality separately. No shrinking coverage, new critical errors or trading
   precision for recall. Preserve an explicit insufficient-evidence result
   when independent families, paired observations or target checks are missing.

Start with [quality controls](../../tests/acceptance/test_desktop_quality.py)
and [reference comparison](../../tests/desktop/test_comparison.py). D20
development evidence never closes the D13 blind or Windows client gates.
