# From a source cell to a signed workbook

Mica is a fictional bus configuration library. This exercise uses four
separate orders. It shows why a correct choice for one function can
still leave an order unready for approval.

## Choose a route

- **Read a result.** Open the [Linux rehearsal](../examples/operations/deployment.json).
  Find `demo.scenarios`, then compare `demo.history` with the current
  `demo` receipt. The [delivery record](../operations/release-readiness.md) identifies
  the source commit, measured recovery point and example files.
- **Run the automated demonstration.** Follow the [private runbook](../operations/runbook.md)
  through **Disposable rehearsal**. The receipt is
  `$work/trial/rehearsal.json`. The approved original and replay
  workbooks are under `trial/demo/` and `trial/replay/`. No model
  or knowledge of the expected answers is needed by the application.
- **Use the application.** Follow steps 1–4 of the same runbook.
  Inspect the four orders under **订单工作台**. Get their exact order
  IDs from `$work/demo/report.json`. Keep them unchanged until after
  step 6. Use a new order for each experiment below. For a development
  installation follow the [browser walkthrough](review-demo.md).
- **Run without services.** Try the [native draft](m1-demo.md) in the
  source checkout. It covers import and validation only.

The source checkout contains guides, tests, evaluation evidence
and renderers. The Linux kit contains the application, operator
scripts and the subset of native inputs below. The kit has no
evaluation runner or answer key.

## Four orders

In the kit, `demo/upload-knowledge/` holds the six files of one
knowledge release. The smoke client imports and publishes this
synthetic version locally. For a manual trial reuse the published
snapshot, or follow [knowledge intake](review-demo.md#review-an-order)
on a new installation. Create a new order, leave optional signals
empty and upload the listed files **together** from one folder in
`demo/orders/`. Confirm each role and its business revision.
Inspect the mapping, start the run and open **查看审核结果**.

| Folder | Workbooks and business revision | What to verify |
|---|---|---|
| `E01` | `logic.xlsx`, `M31-r1` | At `logic!B4`, follow the momentary input, `DIAL-A` and sequence `[0,2,5,0]`. Only `LEVEL-A.1` passes for `F-LEVEL`. Four other functions still need applicability evidence. |
| `M35-r1` | `logic.xlsx`, `M35-r1` | Compare `B7` and `C7`. `GLINT.1` is momentary but does not reset on clear. `SHADE.1` resets but latches. Keep the selection empty. Look for `SAME_FUNCTION_COMPOSITION_FORBIDDEN`. |
| `E19` | `logic.xlsx` and `pins.xlsx`, `Mica-dispute-r1` | Both sources are current. `logic!B4` says `DIAL-A` and `pins!B4` says `DIAL-B`. Check both assertion IDs, `SOURCE_CONFLICT` and no selection. |
| `review-tag` | `logic.xlsx` and `trim.xlsx`, `Mica-review-tag-R1` | Check `logic!B4` and the chalk socket at `trim!C4`. `INK.1` needs slate. `INK.2` and `WAX.1` both qualify. Four signed exclusions leave just the tag to review. |

All four **initial** drafts reject approval with `APPROVAL_BLOCKED`.
Check the individual stages INGEST, ASSESS, PLAN and VALIDATE.
Retrieving an alternative makes its evidence available for comparison.
Selection needs a compatible complete revision. One function has
one selection slot even when it controls multiple devices. Different
functions may share an obligation if their connection and combined
behavior pass the [composition checks](../reference/engineering-validation.md#connected-behavior).

## Replace the driver

Use a separate copy of the tag order. In **站牌照明**, examine the
checks and choose `INK.2`. Record the synthetic reason, preview,
then confirm. Inspect **全单审核**. Approve this revision, request
an approved workbook and wait for it in **版本与导出**.

Keep that result open. In another tab change the choice to `WAX.1`
with a reason. Verify the preview shows just that replacement.
Confirm and check the saved result. The input generation remains
1. The decision, payload hash and validation hash change. The
current approval is empty. The signed `INK.2` record is historical.

The smoke client also attempts approval with the old decision
and then with the new decision and old validation. Both return
HTTP 409. Verify `history.rejections` contains `STALE_REVISION`
and `STALE_VALIDATION` in that order. In the browser reload the
latest decision, read the new checks and approve that revision
separately. A stale edit has its own [two-tab exercise](review-demo.md#review-an-order).

## Inspect the export and replay

Open [the recovered `approved.xlsx`](../examples/operations/approved.xlsx)
read-only, alongside the [rehearsal receipt](../examples/operations/deployment.json).
Use the [column reference](../reference/export-columns.md).
The earlier [TRIAL workbook](../../tests/fixtures/exports/approved.xlsx)
belongs to a different order and shows the earlier driver.

1. In **Configuration Results**, filter `selected` to true.
   There is one `F-TAG` row, for `WAX.1`. Other eligible options
   remain visible when you clear the filter.
2. In **Coverage**, find the single `VERIFIED` requirement.
   **Open Issues** has headers and no data rows.
3. In **Match Evidence**, trace the reviewer, parent revision,
   two source locations and passing socket and enable checks.
4. In **Run Manifest**, compare the order, knowledge, decision,
   validation and approval against the receipt. All sheets carry
   the `APPROVED` label.
5. Follow [restore and replay](../operations/runbook.md#6-restore-beside-the-original).
   The restored original must keep its exact manifest and file
   digest. A new export has a fresh job ID. Compare its five sheet
   hashes with the original. There is no additional run or approval.

In LibreOffice Calc, keep only `TRUE` in the `selected` filter.
On row 8, read across from `WAX.1` to `COMPLETE_SUPPORTED`.
Clearing the filter reveals the rejected `INK.1` and the
alternative `INK.2`. Compare the revision at the top with
`decision_revision_id` in the manifest.

![Recovered APPROVED workbook filtered to one selected row, F-TAG with WAX.1 and COMPLETE_SUPPORTED](../examples/operations/calc-recovered.png)

## Turn a review into a reproducible correction

Try this only on a **new synthetic E19 order**. Assume a separate
fictional inspection confirms `DIAL-A`. In **补充或更正事实**, choose
the conflicting binding, enter that value, record the inspection
basis and explain the decision. Save, wait for validation and
reopen the evidence. The new generation can select `LEVEL-A.1`.
Both original claims remain. Other unanswered questions still
block approval. Without inspection evidence, leave the conflict open.

In this separate browser exercise, generation 2 shows the choice
on the left and the original `logic!B4` and `pins!B4` claims on the
right. Return to **全单审核**. The [whole order on a narrow screen](../examples/operations/review-remaining.png)
shows one choice and four functions still awaiting evidence.

![F-LEVEL after a recorded correction. LEVEL-A.1 is selected and both DIAL-A and DIAL-B remain in the evidence pane.](../examples/operations/review-correction.png)

### Follow up on reviewer feedback

- Record the source ID, version, role, native cell or paragraph,
  scope, order and knowledge snapshot, revision and check. Include
  expected behavior, observed behavior, evidence and disposition.
- For an order-specific correction, use the review event. For an
  incorrect document, upload a new version with a reason. Recheck
  all affected facts, applicability, manual tests, choices and gaps.
  A material correction can invalidate them immediately. See
  [review transitions](../reference/review-transitions.md).
- For a recurring problem, author an independent synthetic case and
  its expected decision or refusal first. Review the mapping, parser,
  [attribute, rule or template](knowledge-authoring.md) involved.
  Keep the old revision. For a knowledge change assign a fresh
  version, update the input manifest and verify source hashes.
  Compare the old and proposed versions on the new case, related
  counterexamples and previously passing cases. Include unknowns,
  wrong acceptances and unresolved cases.
- Publish a reviewed synthetic version locally only after checking
  the evidence and recording a reason. Associate it explicitly with
  a separate order, confirm the mapping and rerun. Inspect the
  new validation before approval. Retain the earlier decision and
  export for comparison. A local CLI compilation alone does not
  change the application's release or any order binding.

A manual behavior conclusion needs an eligible check, the exact
configuration and instance, a tested scope, evidence and a PASS
or FAIL. A hard failure cannot be waived. The system never learns
a rule or changes a library silently from reviewer activity.

## Limits to explain at handoff

- Native, profiled workbooks and [structured DOCX](../reference/docx-profile.md)
  are required. Scans, macros, template workbooks, ambiguous
  tracked changes, hidden material and inaccessible content need
  rejection, correction or review. Formula values are never
  calculated. A blank cell supplies no evidence of absence.
- [Registered clauses](../reference/source-language-templates.md) and bounded
  [behavior checks](../reference/engineering-validation.md) have finite coverage.
  Unsupported prose, arbitrary arithmetic, unbounded timing and
  feedback loops cannot establish an automatic pass. Narrow the
  claim or obtain evidence for the exact supported check. The
  application cannot invent or rebind a configuration.
- The [real model comparison](../../evals/reports/m2-comparison.md)
  showed no usable gain. Successful scripted cases exercise the
  acceptance path. In the [frozen v0.1 study](../../evals/reports/release-v0.1.md)
  the retained function policy completed 3/9 validation and 5/6
  held-out orders. In `kite-62`, refusing a combination was correct
  but another function missed `SHADE.1`. The optional comparison
  sent 14 requests over 23 paired orders, with seven timeouts and
  no accepted advice. Human review effort remains unknown.
- The 0.1.1 application retains that default with the model disabled.
  No new held-out estimate follows from deploying it. These examples
  demonstrate traceability and specific refusal paths on invented
  inputs. They cannot establish real fleet accuracy, safety approval,
  hardware compatibility, shared access or production capacity.
