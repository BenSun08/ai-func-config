# Independent review record

All references are local commits. Each review reads the cumulative changes against
the design and the parent task. An implementation pass and regression evidence
are separate from reviewer acceptance. Severity and line references refer to the
reviewed version. The [progress ledger](../progress.md) records verification runs.

## T16 cumulative review

Three independent read-only reviews of
`4e22bd61a4488543c4f92c3f76c3c9590748bf70` through
`196a4f52f0e2327161a0754c0175db86e7d69700` requested the
following checks. All reproductions use synthetic data. A reader
can find the [repair runs](../progress.md#t16-cumulative-review-and-operator-checks)
in the T16 ledger.

| ID and severity | Evidence at the reviewed commit | Disposition and required recheck |
| --- | --- | --- |
| T16-FW-01 · P2 | `operations/monitor.py:136–156` could accept the served name at or beyond the deadline after JSON processing or connection close. A delayed match falsely confirmed the provider. | Start the clock before setup and check after close and matching. Exercise both limits, equality, late completion and a timely positive. |
| T16-FW-02 · P3 | `scripts/drill_worker.py:127–159` accepted an otherwise successful retry with no model diagnosis or a mismatched profile. | Require `MODEL_UNAVAILABLE` on the completed retry in both interruption cases. Check a timeout separately. |
| T16-SHIP-OBS1 · P3 | `tests/acceptance/test_operations_evidence.py:63–100` accepted removal or substitution of reported host, wheel and build-project data. | Check the fixed platform, valid host fields, exact wheel plan and build identity derived from the runtime. The receipt alone cannot independently measure a machine. |
| T16-SHIP-OBS2 · P3 | A private macOS pytest directory inherited group 0. Two operator tests failed until the reviewer used the intended primary group. | Added the directory precondition to [environment setup](../environment.md#configure-the-full-test-suite). Keep the ownership checks. |
| T16-FR01 · P1 | `operations/inventory_sources.py:100` and `persistence/artifacts.py:79` called the current publication check for prior installations. This blocked backup, decisions, packetless function pages and connected workbook verification. | Require exact archived knowledge and evidence without granting authority for new work. Test native and API releases, approvals, mixed inventories, drafts and damaged files. |
| T16-FR02 · P2 | `api/orders.py:37–38` checked eligibility before matching the CREATE key. `api/intake.py:249–265` denied both the first upload and an empty rebind. | Return the original exact receipt. Reject a changed actor or body for the same key. Offer an explicit, audited way to submit all documents with a replacement pin. |

`t16_full_ship` approved the delivery path with two suggestions.
The reviewer ran 270 offline checks, compared two 572,777-byte
archives and checked the CLI, E01 and retained measurements.
`t16_full_worker` requested corrections after 235 checks,
including work on correction history and effective scope.
`t16_full_recover` requested changes after 327 offline checks,
a separate source proof and nine receipt assertions. The recovery
reviewer used real domain projections and substitute database rows.
The operator and reviewer checks of archived receipts do not
establish a new live installation.

### T16 integration review

`t16_final_gate` approved
`4e22bd61a4488543c4f92c3f76c3c9590748bf70` through
`af6fe59bbce313150a804a962175cacdf6ed5882` for local integration.
Only five documents changed after the grouped run on `1c68630`.
The reviewer verified the two log digests, the counts and the
25 warnings. The review reproduced the two old capture failures
and passed 104 offline checks plus nine assertions on recorded
deployment and recovery results. Two clean builds of the source
archive matched at 575,977 bytes. In a package assembled from the
later candidate, only the commit field of `origin.json` changed.
Use the [original source and digest](../release-readiness.md#reproduce-this-installation).

The reviewer checked the registration histories, six Git evidence
pins, all 17 measures on each split, the restored approval and five
worksheets, 12 worker attempts and two expired leases. This review
did not repeat the live services or collect new evaluation data.

**T16-DOC-COUNT · P3 · Confirmed.** At `af6fe59`,
`docs/progress.md:100–101,184,1310–1312` paired the number of
test names from both documents with the file count from the plan.
That obscured the two additional design paths. The [recheck](../progress.md#t16-doc-count--count-the-plan-and-design-paths-separately)
found both files in all four revisions and ran both modules.
No test or score changed. Independent wording recheck pending.

### T16 installation and handoff review

All three reviewers independently approved
`4e22bd61a4488543c4f92c3f76c3c9590748bf70` through
`aefb29e9bac6357f9b12b91d83dcc8be16d17177` for local integration.
The 12 paths changed since `95accef` contain the handoff evidence
and documentation. All three reconstructed the 575,977-byte
archive with the digest in the [kit record](../examples/operations/kit.json).

| Reviewer | Independent checks and result |
|---|---|
| `t16_full_ship` | Two packages from a clean clone matched. Installed a separate 0.1.1 wheel and verified 165 application files, six migrations and three prompts. Passed 96 unit and four evidence tests. Rejected 14 build-record changes and eight invalid installations. Checked 22 Bash blocks, 17 commands in both privilege modes, the 17 measures on all three frozen splits and the seven delivery files. |
| `t16_full_recover` | Passed 66 checks of maintenance, history, recovery and receipts. Reproduced four initial revisions and 11 assertions. Four incorrect E19 resumptions failed. Two correct resumptions wrote one review. With old data from `4e22bd6`, two drafts and one signed workbook matched byte for byte. Rechecked empty-order retry and reassociation. |
| `t16_full_worker` | Passed 123 checks. Verified twelve distinct attempts, the two expired leases, retry inputs and both outage diagnoses. The late reply added no revision. The 30 s budget held for the accepted run. Replayed four orders, including 11 original assertions. Verified historical and current approvals, the five sheets, correction and learning instructions. |

The worker reviewer omitted one test requiring Git objects outside
the source archive and compared the same inputs across two commits.
The delivery reviewer and the implementation run executed that
test with Git history. The version 0.1.0 metadata seen in the
original development environment matched its older checkout.
The deployment and candidate environments both used 0.1.1.

These were offline reviews. Two reviewers applied the deployment
and restore assertions to existing receipts. The recovery review used
in-memory rows for the additional history checks. The [live exercises](../progress.md#t163--reproduce-a-delivery-from-the-tested-source)
ran separately on private PostgreSQL, Chrome, Calc and Linux.
The [cumulative findings](#t16-cumulative-review) remain
FIXED_AND_VERIFIED. No new blocking or acceptance-related issue
was found. Repeated listing is faster, but the cost of the first
read still applies. See [measurements and limits](../progress.md#t16-picker--display-installed-releases-across-pages).

### T16-OBS · Acceptance gate

After that review, the full acceptance group found a test
failure on the same commit. The group blocked integration.

**T16-OBS · P2 · Confirmed.** In
`tests/acceptance/test_observation_scope.py:49–69`, the fault
injector expected two values and a single label. The linker now
returns the invalid flag as well as the dispute flag and retains
sets of labels and owner claims. Both `complete` and `E01` failed
in capture before the evaluator could check the injected owner.
The [targeted repair](../progress.md#t16-obs--test-an-incorrect-instance-owner)
preserves both flags and changes the owner and labels only in
the synthetic worker. Require the recorded incorrect owners and
the evaluator's native instance error. No change to the application,
scoring or frozen data.

**Independent recheck on `1c686306e1ee7bc7dfe522cd60de78e93ba1c7d7`.**
`obs_scope_recheck` approved the repair for the next T16 gate.
Using two separate Git archives, the reviewer reproduced both
capture failures on `aefb29e` and passed the 21-test module on
the candidate with the model disabled. Both original development
orders scored correctly. `E01` remained ineligible for approval
with four open items. The injected orders kept their assertions,
sources, instance IDs, scopes, links and component versions.
Both failed specifically at `link_evidence.verify_links` during
measurement. Four further controls showed that either removing
the injection or bypassing the owner check would fail the tests.
There was no new finding.

The reviewed commit passed all four [test groups](../progress.md#t16-grouped-verification), including both fault cases. **FIXED_AND_VERIFIED.**

### Independent recheck through 95accef

Three reviewers returned APPROVED on
`95accefc6844458f6375a7bf89950269b0d1bc10` for the software changes
after `fcdeb74`. The independent tests used isolated archives with
synthetic files and in-memory repository boundaries. See the
[PostgreSQL, HTTP and browser regressions](../progress.md#t16-fw-03--recheck-installed-readers)
for the separate application runs.

- **T16-FW-03 — FIXED_AND_VERIFIED.** The workflow reviewer
  `t16_full_worker` repeated both earlier failures and ran 260
  offline checks. Summary, detail, reassociation and clarification
  agreed. Rejected answers performed no writes. A full upload
  recovered the order once, including an exact retry. Old signatures,
  prior generation links and the independent Python registry survived.
- **T16-SHIP-OBS3, T16-SHIP-OBS4 and T16-SHIP-OBS5 —
  FIXED_AND_VERIFIED.** The delivery reviewer `t16_full_ship`
  ran 283 checks, verified the path limits and changed only the
  compilation verifier. The list reflected both changes of eligibility.
  A change during assembly rejected the read. Two reads each of
  four bad records gave 409 and no partial result entered the cache.
  Both HTML routes and the API agreed. Invalid request and storage
  diagnostics stayed separate.
- `t16_full_recover` ran 242 offline checks. Both v11 regressions
  reproduced on `fcdeb74` and failed closed on `95accef`. Five
  function views, v9 orders, original signatures under concurrent
  knowledge restrictions and full replacement retained their
  expected scope. Three reprints matched the original bytes.
  Five damaged records each failed twice, then the intact list loaded.

The software correction branch fast-forwarded into
`codex/t16-release-readiness` from `196a4f5` to `95accef` with
clean worktrees. Local main was still `4e22bd6` at that point.
The following installation evidence has a separate review.

### Independent recheck through fcdeb74

Three reviewers inspected the cumulative change from `4e22bd6` and
the corrections after `196a4f5`. The following results apply to
`fcdeb74b503bb3660a7965f943ed212d4eecf35d`. The independent runs
used offline checkouts, real synthetic documents and in-memory
storage substitutes. Verification requiring a full Git checkout,
PostgreSQL, Chrome or the Linux host is recorded separately.

- `t16_full_recover` approved after 379 tests. **T16-FR01 and
  T16-FR02 — FIXED_AND_VERIFIED.** All eight v2 receipts created
  by the earlier software passed inventory. Six required review
  before reuse and two remained eligible. Both mixtures of rules
  and six rehashed errors were rejected. Ten functions, two drafts
  and a signed export retained their original evidence. All three
  reprints were byte identical. The synthetic signature stayed current
  until supersession. Repeated creation and replacement of an empty
  order advanced once. A different author or request conflicted.
  A normal order could not use the exception. The separate user
  actions tested ordinary, v9 and v11 orders.
- `t16_full_ship` approved after 280 delivery and 54 knowledge
  tests. **T16-SHIP-OBS1 and T16-SHIP-OBS2 — FIXED_AND_VERIFIED.**
  All twelve modified receipt values failed. The release list
  passed concurrency, eviction at 51 records, metadata, restart
  and independent command checks. Candidate assembly agreed across
  two archives. A modified Compose file failed verification.
  The review identified three further improvements below.
- `t16_full_worker` requested changes after 120 focused and 259
  regression tests. **T16-FW-01 and T16-FW-02 — FIXED_AND_VERIFIED.**
  Six timing boundaries and both worker retries behaved as specified.
  Only the expected unavailability code passed. The worker reviewer
  also exercised the v11 rebind repair, partial upload and mismatched
  policy controls, then demonstrated a separate problem on review.

| ID | Reproduced at fcdeb74 | Required outcome |
|---|---|---|
| T16-FW-03 · P2 | `orders/native.py:70–82` skipped the Mica registry and parser when an editor retained a custom language setting. Review accepted a new absence answer after either changed. The order was already ineligible for signature. | Check the actual source layouts on summary, detail and command paths. Block the change without a write. Keep independent Python profiles separate. |
| T16-SHIP-OBS3 · P3 | `environment.md` omitted the path rules for the operator tests. A reviewer saw 36 path refusals with the correct group inside the checkout, then passed all 280 cases outside. | Describe the absolute path, group, allowed characters and checkout boundary. Test the same parent and permissions on both sides. |
| T16-SHIP-OBS4 · P3 | Replacing only `SnapshotCompilation._verify` within a running process changed eligibility but left the previous displayed status. Deployment already requires a restart. | Refresh display status on a change of this verifier. Preserve independent command checks. |
| T16-SHIP-OBS5 · P3 | A changed installation with the same ID returned HTTP 422 for altered membership and truncated data, while trailing space returned 409. All three refused the bytes. | Treat invalid installed records as HTTP 409 on both release lists. Preserve underlying validation diagnostics outside this presentation boundary. |

See the [new regressions](../progress.md#t16-fw-03--recheck-installed-readers).
Independent confirmation passed on `95accef` as recorded above.

### T16 knowledge repair after recheck

T16-FR01 now distinguishes a verified earlier installation from
authority to make a new decision. Inventory, decision pages, functions
without packets, connected traces and signed or draft workbooks can
read the exact original. A mismatched digest, native reference,
projection, membership or workbook still prevents verification.
New publication, associations, edits, signatures and runs require
an eligible release. T16-FR02 now checks prior commands first and
permits [explicit replacement](../api.md#recover-an-order-after-a-knowledge-change)
with the first or complete upload. Retained roles cannot be silently
reinterpreted. The [repair evidence](../progress.md#t16-fr01-and-t16-fr02--knowledge-history-and-first-upload)
includes failures, permanent regressions and probes using the prior
program. Independent software verification passed on `fcdeb74`.
Rehearse recovery with the updated delivery before closing T16.3.

### T16-REPLAY · Cumulative test failure

A current v11 order failed the rebind check on `196a4f5`. Its
workbooks were reproducible. The early check in `workflow/stages.py`
allowed only v9 and the job version omitted the custom reader.
The [local repair](../progress.md#t16-replay--reader-version-on-a-retained-order)
requires an exact replay for either policy and pins both in the
queue. Independent rechecks confirmed that mismatched readings
and registry changes block reassociation. Review of the same
order exposed the separate T16-FW-03 issue above.

## M4 source and knowledge checks

Two fresh read-only reviewers checked the early features across their
current boundaries at `dc176fd7528bcecd7c69137ea16fa432a45e6a50`.
`native_release_review` covered T03–04 from
`556b6a964b68d759a2a92761c7042656727d9178`.
`knowledge_release_review` covered T05–06 from
`b010c5d1dd1e4973880873db9eb91ba2b8794bc6`.
Both compared the actual tree with the plan and design. They used
in-memory fictional Office documents, reviewed catalog inputs, snapshot
replay and the deterministic order pipeline. They reached validation
eligibility without signing in a database. Neither ran the evaluation.
Both requested changes. The two reports of a Word field conflict are
one issue. See [owner checks](../progress.md#current-execution).

| ID | Priority | Initial evidence at dc176fd and required action |
|---|---|---|
| M4-T04-R1 | P2 | Native review. `ingest/docx_parser.py:493–522`, `knowledge/snapshots.py:245–274`. Two active revisions survived when one spelling had surrounding whitespace. Check both headings and all units before membership while preserving historical inclusion. |
| M4-T04-R2 / T05-PUB-02 | P1 | Both reviews. `knowledge/compiler.py:256–298,409–420` compared one run at a time. `snapshots.py:277–283` displayed both conflicting values. A citation of the first could allow approval. Check the final label within one physical paragraph during import and replay. |
| T05-PUB-01 | P2 | Knowledge review. `knowledge/engineering.py:92–101` accepted a Boolean requirement with the same code as a globally defined preference. `retrieval/evidence.py:288–316` then raised on a valid order. Compare the contracts before publication and again on reload. |
| M4-T03-R1 | P1 | Native review. `ingest/xlsx_parser.py:410–441,676–684`. A scope caption touching current data followed by unfamiliar column names let a signed historical or planned row decide current demand. Recheck the original before signing and retain the single-column literal control. |
| T06-LINK-01 | P1 | Knowledge review. `domain/order_linking.py:88–98,165–169`. A custom profile matched false and numeric locations as absent. Different nontext device labels enabled a structural join. Preserve evidence and block invalid identities on import and replay. |
| T06-LINK-02 | P1 | Knowledge review. `domain/order_sources.py:257–296`, `order_linking.py:100–117`, `order_demands.py:280–325`. The generic interface could hide an outside-catalog owner behind a dedicated ID or an explicit declaration. Check conflicts independently of unrelated actions and catalog availability. |

The last two reproductions concern the public Python interface with
custom profiles. The fixed Mica entry point blocked the corresponding
controls. The initial table records the review requests. Each owner
reproduction, fix and subsequent independent decision is tracked separately.

### M4 knowledge repairs before recheck

Owner at `dc176fd` confirmed M4-T04-R1 and the shared
M4-T04-R2 / T05-PUB-02 finding. Change `7881bf1` checks
the complete catalog before filtering and uses one current
paragraph view for behavior and label recognition. Both padded active
declarations and conflicting revised labels now block the release.
A unique revised label keeps its original block IDs.

For T05-PUB-01 the owner reproduced three crashes on disk
after `7881bf1`. The supplement declared `awake_step` for
LEVEL-A.1. Adding the global definition alone sufficed. A Boolean
preference, display-only Boolean and required string each let a
reviewed release through and then failed discovery. The repair
checks the projected comparison contract in the shared catalog
enrichment step. All three now yield `ENGINEERING_REVIEW_INVALID`
with the revision and code, and a compatible release reaches the
planner. Reject a mismatched role again on pinned replay. These
repairs await independent recheck.

### M4 source follow-up at 75dc325

`knowledge_release_review` re-ran native DOCX, XLSX and the order
pipeline on `dc176fd..75dc325`, with historical modules from
`dc176fd` as controls. This was an independent read-only check
with in-memory fictional files. The T03 worksheet changes in
progress were outside the checked paths.

- **T05-PUB-01 · APPROVED · FIXED_AND_VERIFIED.** Cross-function,
  unused and conflicting definitions fail before publication and
  again on replay. Compatible Boolean requirements can still select
  A.1 and B.1. Changing one to false prevents approval.
- **M4-T04-R1 · APPROVED by the knowledge reviewer.** The test
  exercised mixed case, tabs, full-width space and a nonbreaking
  space. The complete library also blocks a second active revision
  outside the release. A historical or omitted lifecycle still works.
- **T05-PUB-02 / M4-T04-R2 · original case verified.** The reviewer
  recompiled both old conflicting snapshots from the historical code.
  Both were refused on replay. New inserts, deletes, replacements,
  repeated fields across tables, valid longer names, scoped labels
  with units and split values behaved as intended.
- **T05-PUB-02-R · P2 · CHANGES_REQUESTED.** At
  `knowledge/compiler.py:271–307` and `snapshots.py:171–183`,
  the new check still accepts a separately pinned snapshot where the
  second field run says it is a paragraph or names a different cell.
  Recomputing the changed references, projection and pin can hide
  a contradictory second label. The original pin blocks the modified
  data. Check the physical XML location against the stored form,
  including uncited fields. Retest nested tables and inserted paragraphs.

For **M4-T03-R1** the owner confirmed that old or planned signatures
could appear in a complete current table. The first repair still allowed
a second note cell beside the caption. Both cases now require review.
See the [implementation record](../progress.md#current-execution) for
the version change and rechecks. The independent disposition is pending.

### M4 native recheck at 25416e1

`native_release_review` independently compared the committed
T03 paths with `dc176fd` via Git objects. Across eight two-function
cases, three unsafe approvals lost eligibility. The five other
outcomes held. Seventeen boundaries, thirteen order eligibility
checks and the value and formula probes supported the original fix.
The reviewer requested two changes. No HTTP or database work was
claimed by the reviewer.

- **M4-T03-R1a · P2.** At `xlsx_parser.py:434–465` a repeated
  single-field heading at B7 discarded an earlier pending caption.
  The B6 binding DIAL-B entered two current facts. Retain the earliest
  start on every exit. Cover historical and planned captions, notes
  and subsequent headings in both parser versions.
- **M4-T03-R1b · P2.** At `xlsx_parser.py:590–601,725–729` the
  unmapped blocks lost hidden row and column flags and warnings about
  hidden numeric zero. This impaired audit even though signature
  refusal worked. Carry the same visibility evidence through both
  paths. Include the stored receipt and unresolved formula output.

The owner reproduced both. The corrected paths passed focused and
related checks.

### M4-T03-R1, R1a and R1b · APPROVED · FIXED_AND_VERIFIED

`native_release_review` repeated the independent read-only check at
`cf3f934da474b2bf2f9ace08f3a3569f3fbd2605` against `dc176fd`
and `25416e1`. All three false historical or planned approvals
were refused, while the current signed exclusion still passed.
Six follow-up caption cases retained A5:B8 and excluded DIAL-B
from current facts. Five kinds of value in each parser retained
visibility, one diagnostic per hidden row and the correct cache
evidence. The reviewer used in-memory synthetic probes and
read source code only. The reviewer did not run pytest, HTTP,
PostgreSQL, a signature transaction or an evaluation.

The implementation owner separately ran the 403-case regression,
including service checks for first approval, correction and
prior signature replay in `tests/integration/test_link_groups.py`.

**M4-T03-DOC1 · P3 · FIXED_AND_VERIFIED.** The earlier entry
at `cf3f934` lines 95–100 counted all eight controls as changed.
Corrected it against the reviewer's comparison. Three lost
eligibility. Five kept their original eligibility, including
one historical positive now blocked earlier at structural review.

### M4-T15-DEV · Owner regression

At `25416e1` the development execution path in
`evals/runners/study.py:105–142,438–464` still required the old
package policy while the capture reported v26. This corrupted the
measurement of an exhausted search, despite the reduced fixture
tests passing. P2. Bind the correct expectation in the runner
and check the old controls independently on archive readback.
The implementation removed the temporary fixture override.

**M4-T15-DEV and M4-T03-DOC1 · APPROVED · FIXED_AND_VERIFIED.**
`study_release_followup` checked `4e22bd6..1fc907c`,
including `25416e1` and `cf3f934`. The reviewer compared
the fixed study objects, protocol, receipt and manifest pins,
mandatory evidence, three split inventories and advisory hashes.
Nine in-memory probes exercised control swaps, missing or wrong
digests and the quality gate. A two-row probe retained the timeout
and refused the regression from two correct orders to one.
This independent review did not rerun any frozen acquisition.
The corrected source report separates the three eligibility
changes from the five controls without a change.

**M4-T15-CLI1 · P3 · CHANGES_REQUESTED.** At `1fc907c`,
`evals/runners/study.py:623–633` chose execution when the
paired directory was absent. A missing development directory
could cause fresh measurement during a readback. Validation
would hit the different registration first. The held-out runner
remained read-only. The owner reproduced the dispatch with
a stop before acquisition. Default to readback even for a missing
directory. Refuse explicit paired output anywhere under the
reports tree.

The independent recheck at `1b7e384` approved default readback
(**M4-T15-CLI1 · FIXED_AND_VERIFIED**). Fourteen read failures
left the inventory unchanged. Prior control and denominator tests
still passed. Two related P2 changes were requested for explicit
output at `study.py:632–637,435`.

- **M4-T15-CLI1a.** A different capitalization referred to the
  same real archive directory on the test volume. Compare actual
  file identities along the existing path.
- **M4-T15-CLI1b.** Parent traversal could leave a directory in
  the archive even with a destination outside it. Create only
  the checked path and verify the full archive inventory against
  the pre-command listing. Repeat via a link.

The owner independently reproduced both problems with a private
folder and verified the repair.

**M4-T15-CLI1a and M4-T15-CLI1b · APPROVED ·
FIXED_AND_VERIFIED.** The independent reviewer reproduced
the issues on `1b7e384` and `89d7d4e`. On `a44ac23`, 23 explicit
paths and 14 missing default inputs covered case variants on the
test volume, indirect parent traversal and dangling output links.
Archive contents, file identities and modes survived the checks.
This does not establish resistance to a concurrent filesystem
change. The probes did not run the study.

### T05-PUB-02-R · Owner verification

The owner reproduced the second label problem on `25416e1`
at disk readback. The independent report concerned a
different pin. The original pin rejected the changes throughout.
The repair verifies the ordered inventory, part, paragraph, run,
table and cell before deriving a candidate or extracting a value.
The owner verified rejection of an inconsistent separately pinned
snapshot, rejection during attribute import and successful replay
of the valid nested and inserted content.

**M4-T04-R1, M4-T04-R2 / T05-PUB-02 and T05-PUB-02-R ·
APPROVED · FIXED_AND_VERIFIED.** `knowledge_release_review`
and `native_release_review` independently checked `270023b`
including `7881bf1` and `75dc325`. Tests included 15 malformed
locator variants, ten lifecycle cases, 17 field checks and ten
snapshot cases. Six inconsistent snapshots failed and four valid
controls passed. Nested tables and inserted text survived the
71-block native example. The earlier engineering definition check
remained approved.

**T05-PUB-02-R2 / T05-PUB-02-R1 · P2 · CHANGES_REQUESTED.**
The reviewers independently found the same order defect in
`ingest/docx_parser.py:632–713` at `270023b`. Positions were
checked one by one. A run numbered two could precede run one,
with an intervening deletion. The reconstructed label differed
from the native order and an inconsistent separately pinned
catalog could allow `A.1`. The original pin still refused changes.
The owner reproduced reverse order, re-entry, paragraph overlap,
a missing marker and inconsistent metadata on one wrapper.
Verify the entire stream before projecting a label.

**T05-PUB-02-R2 and T05-PUB-02-R1 · APPROVED ·
FIXED_AND_VERIFIED.** On `89d7d4e` the two reviewers confirmed the
order and revision fixes. The knowledge review rejected 23 invalid
cases at both gates. The native review checked 10, 15 and 11
contradictory variants, also at both gates. It compared 11 earlier
libraries at each of `270023b` and `1b7e384`. The canonical bytes
remained identical. Controls included nested tables, empty cells,
repeated revision IDs and correctly ordered inline revisions.

**T05-PUB-02-R3 · P2 · CHANGES_REQUESTED.** The native reviewer
found a second boundary problem on `89d7d4e`.
`ingest/docx_parser.py:731–782` compared the text of ancestors
without verifying their occurrences or a consistent level assignment.
A unit could cite an earlier function with the same title. The
function count could be zero or exceed the available headings.
An appendix could be detached from an open configuration even
though the declared levels left no room for a boundary.

The original pin rejected the modified bytes. A separately pinned
report could drop a conflicting field that blocked native import.
The owner reproduced this with a second `resets_on_clear` table
after GLINT.1. Verify ancestor block IDs, function counts, sibling
order and profile mappings before projecting fields. Include an
empty function, levels 2 and 4 with an intervening heading, skipped
levels, a path through level nine and a legacy report with no
counts. The owner also found that the draft import's new optional
profile argument needed the same owner and revision checks as
publication. Both gates now share the check.

**T05-PUB-02-R3 · APPROVED · FIXED_AND_VERIFIED.**
On `b44ac57`, both reviewers independently rejected the original
cases. The native reviewer exercised all 36 layout level pairs,
59,049 five-heading sequences, 9,072 count checks and 11 earlier
snapshots from each of two commits. Five valid documents were
published and reloaded. Three conflicting ones blocked. The
knowledge reviewer verified 2,520 outline checks, the 13-unit
example byte for byte and 193 tests, excluding five tests
requiring additional shared inputs. A standalone report lacking
a layout can admit more than one possible style assignment.

### T05-PUB-02-R4–R6 · Configuration boundaries and validity

The knowledge reviewer requested changes at `b44ac57`. The
owner confirmed all three. A separately pinned input is needed
for the snapshot cases. The original pin rejected changed bytes.

- **R4 · P1.** `domain/contracts.py:708–720` treated a same-title
  sibling as a descendant. With configuration level 3, an
  immediate level 2 heading also named DC.1 closed that unit.
  The native result failed validation, yet a separately pinned
  projection could include the external paragraph. Use the
  heading occurrence and depth when checking the exact body.
  Repeat with a sibling, a genuine deeper subheading and no
  legacy counts. A table cell cannot end a configuration.
- **R5 · P2.** `ingest/docx_parser.py:579–590,732–786`.
  An empty body or one space failed on native import but passed
  independently pinned replay. Check for current, nonblank
  text in a paragraph or run, including on uncited units.
  Include deletion-only, subheading-only and insertion controls.
- **R6 · P2.** `knowledge/compiler.py:516–523` checked only
  revision IDs. Direct import accepted GLINT under two functions,
  two PULSE versions with the same revision or two active
  declarations. The ordinary publication gate already rejected
  them. Apply the whole-library check before indexing attributes.
  Include legal distinct revisions under one function, missing
  layout, function and heading key consistency.

The owner checked native publication, direct imports with and
without a layout and disk readback.

**R4, R5 and R6 · APPROVED · FIXED_AND_VERIFIED.**
Both independent reviewers reproduced the old failures and
approved `2a2c208`. The native reviewer checked 252 combinations
of same-title headings, 16 empty bodies inside and outside the
published subset and all 36 valid layout pairs. Each of two
older commits supplied 11 compatible snapshots. Nine valid
native cases published and reloaded. Twelve invalid cases
produced only issues and drafts. The knowledge reviewer ran
216 tests, excluding five shared-input cases, compared both
attribute paths, added an unlisted fourteenth unit and
rechecked the 13-unit example byte for byte. At 512 units
they observed no major slowdown. A standalone report cannot
verify additional name mappings available only in an external
profile. Publication and snapshot replay supply that profile.

### T06-LINK-01 and T06-LINK-02 · Owner verification

The public interpreter and deterministic pipeline reproduced
both P1 reports. With an unqualified alias, a supplied false or
zero location could lead to `A.1`. Two differently typed devices
could collapse at one endpoint. A label of `F-WATER` could also
disappear behind `F-TAG`. The same eligibility error occurred
with an outside-catalog declaration or an unowned property.
These checks stopped at the validation report.

Additional owner checks found two ways to lose physical scope.
Distinct sets of labels with no single name both compared as
empty, and a shared unknown marker could serve as a controller
or signal ID. The correction retains the full label sets and
blocks incomplete identities. All affected tests use artificial
order and knowledge inputs.

**T06-LINK-01 and T06-LINK-02 · APPROVED ·
FIXED_AND_VERIFIED** for the original identity and single-row
cases. `knowledge_release_review` checked `1b9f3a4` against
`270023b` with 116 and 118 checks and 16 earlier receipts.
All 16 replayed exactly. Twelve required reinterpretation for
fresh approval. Three Mica orders and a simple custom control
retained their original policies.

### T06 cross-row and signed claims

The same independent review requested changes on three new
P1 cases at `1b9f3a4`. Each could make a synthetic decision
eligible despite missing or contradictory evidence. The owner
reproduced all three through deterministic validation.

- **T06-LINK-02-R.** `domain/order_demands.py:313–357`.
  A component owned by F-WATER had another row declaring
  F-TAG required. A third row supplied trim for F-TAG.
  All six row orders allowed A.1. Check the declaration against
  every owner on the accepted component, including labels and
  aliases. Reject conflicting exclusion as well as activation.
- **T06-LINK-03.** `domain/order_linking.py:504–516`,
  `retrieval/evidence.py:448–450` and
  `validation/candidate.py:461–485`. An unassigned TAG-1 with a
  demand used TAG-2's trim. A matching ID is valid. With different
  IDs require an assignment and coverage for the right instance.
- **T06-LINK-04.** `domain/order_linking.py:95–130`,
  `domain/order_demands.py:112–138`. An extra device label
  erased the signed false fitment for F-TAG. A compatible true
  fitment could also fail. Check each reviewed subject with its
  own signer and test both column orders.

The owner also verified the reviewer's concern about alternate
identities. An unusable signal or connection could disappear
when the other key was complete. Test false, zero and whitespace
on both paths.

**T06-LINK-02-R, 03 and 04 · APPROVED · FIXED_AND_VERIFIED.**
`knowledge_release_review` checked `b05c754` from `1b9f3a4`.
The probes covered both signed Booleans, competing policies,
two independent demands, same and different IDs, group owner
conflict and exact credit on the independent row. The review
passed 285 and 132 tests. The first adjacent attempt lacked
45 shared fixture setups. No pass is claimed for those setups.
T06-LINK-05–07 concern alternate addresses, shared cells and
development receipt compatibility. T06-PERF-01 concerns copies
of evidence for functions outside the catalog. Track them
separately before integration.

### T06-LINK-05–07 and T06-PERF-01 · Scope, clause evidence and replay

On `b05c754`, `knowledge_release_review` requested changes for
three cases. The owner reproduced each and the allocation cost.
The two incompatible builds are confined to an unmerged branch.

- **T06-LINK-05 · P1.** `domain/order_sources.py:264–272` and
  `domain/order_linking.py:133–185`. With a common four-field
  signal, one row declared F-TAG and supplied `CTRL/K.`. Another
  supplied its trim. A.1 was eligible. A complete endpoint and
  only one signal field produced the same error. Use the same
  endpoint grammar in recognition and validation. Check the
  signal as a unit. Exercise partial, complete and absent keys.
  Five additional owner tests distinguish signed inapplicability.
- **T06-LINK-06 · P2.** `domain/order_demands.py:247–286`,
  `domain/contracts.py:1460–1495`. A declaration and a SET on
  separate lines in one unlabelled cell shared a native assertion.
  The second pass could replace the selected fact with a demand or
  reference. LinkedOrder rejected missing or duplicate residuals.
  Preserve the first fact for that row. Check both line orders,
  a blank label, outside-catalog text and a baseline.
- **T06-LINK-07 · P2.** `domain/order_sources.py:40–42,310–313`,
  `domain/contracts.py:1521–1523`. Four of ten provisional v10
  ledgers made on `1b9f3a4` failed reconstruction on `b05c754`.
  Six others and 16 pre-v10 receipts succeeded. Inspect transient
  bytes with the original producer. Use v11 for the completed
  reader and reject the ambiguous v10 token. See the
  [support boundary](../decisions.md#t06-link-07--development-receipts).
- **T06-PERF-01 · P3.** `domain/order_demands.py:327–329`
  replicated the whole group's evidence even for functions with
  no root in the catalog. The reviewer observed 66,820 references
  for 256 outside-catalog names. The owner used one label and
  measured 66,563 before and 259 after the fix, retaining all
  256 residuals. These are counts of references, not bytes.
  No exhaustion or timeout was observed.

**T06-LINK-05, 06, 07 and T06-PERF-01 · APPROVED ·
FIXED_AND_VERIFIED.** `knowledge_release_review` rechecked
`22a2d2a`. Invalid secondary keys blocked completion. Complete
or omitted alternatives and evidence on separate components
remained valid. The mixed-line cases retained the source
questions. The reviewer checked 53 actual synthetic ledgers
from three older commits. The application refused all 26 private
v10 ledgers, reproduced the other 27 byte for byte and identified
13 requiring new interpretation for fresh validation. In the
reviewer's case all 256 residuals remained with 260 references
on the catalog root. The independent run passed 473 tests.
Forty-five cases using shared inputs were excluded. T06-NA-01
is a separate low-priority recommendation on applicability.

### T06-NA-01 · P3 · Applicability evidence

In `domain/order_sources.py:260–282` at `22a2d2a`, a typed
inapplicable pin on a signed unfitted device allows a reviewed
exclusion. The same marker on its location or other identity
columns requires review. The independent reviewer requested a
clear boundary and controls. The owner confirmed both cases,
including the unqualified alias, and preserved the conservative
interpretation. Document the conditional blank rule and require
both citations. No runtime change. **APPROVED · FIXED_AND_VERIFIED.**
At `39ac1da` the independent reviewer ran 25 targeted checks
and 14 native probes, including absent and incorrect signatures.

**T06-NA-01-D · P3.** The reviewer flagged ambiguous wording
in `source-language-templates.md:100–102`. Signal ID and
component ID differ. The assertion at
`test_generic_identity.py:130–134` survives as `MISSING`
with its source. Name both identity IDs and distinguish
the missing assertion from an identity claim. The reviewer
confirmed the wording at `62ba61f` against the verified
behavior. **APPROVED · FIXED_AND_VERIFIED.**

### M4-T10-REPLAY · P1 · Reproduce the current deterministic controls

At `1b9f3a4` the owner reproduced a failure in
`scripts/check_artifacts.py:150–151` and the real capture test.
The same commands at `270023b` passed. The old link decisions
lack the new ownership questions. Comparing their hashes to
today's deterministic output made the full gate fail. Changing
the old hashes would misrepresent the measured inference.
Preserve the existing byte pins. Check the original v2 controls
in both directions and make a fresh [development measurement](../model-endpoint.md#current-custom-order-comparison).
Validate the two changed inputs and issue lists separately from
the complete replay. Exercise edits to each capture, directory
redirection and changes to unrelated decisions and packets.
**APPROVED · FIXED_AND_VERIFIED.** A fresh independent reviewer
checked `62ba61f..e463383` and ran 108 passing comparison tests.
Each of `2fd23e9`, `9cd6a22`, `e51dfd3` and `39ac1da` reproduced
its 18 offline controls under the original runner. The code, records
and reference digests and all three file pins agreed. The original
unlocated-to-front error remains visible. On both link orders
the new questions cite `pins!A4` with `C4` and `pins!A5` with `C5`.
The v10 to v11 step changed the policy field, with dependent
input and report hashes. The reviewer found six stable record
changes across all three modes and rejected 20 coordinated edits
after recalculating hashes and summaries. They checked the saved
HTTP records. Only the owner ran the new live experiment.

### T07-M1-OBS-01 · P2 · A declaration does not assign a nearby fact

A fresh reviewer examined `dc176fd..e463383`. In
`retrieval/evidence.py` (owner index and function excerpts)
and `retrieval/candidates.py` (row scores and exact matches),
a custom logic cell containing `FUNCTION F-BEACON REQUIRED`
and `SET resets_on_clear = FALSE` with no device owner gave a
unit of support to GLINT.1 and a penalty to SHADE.1. A separate
assigned TRUE could lose its vote. All three saved preparations
treated FALSE as support. The candidate and order checks still
required clarification. Confirmed on the original commit.

Use the v11 residual and the linked instance to separate the
declaration from the fact. Preserve the cited question and both
candidates. Keep absent, blank and unregistered labels neutral.
An observation owned by another device can support its actual
family. Test both line and document orders, expansion at a limit
of one, and deserialization of all three preparations.
**APPROVED · FIXED_AND_VERIFIED.** On `2bed79d`, the reviewer
independently observed neutral scores, restored expansion and
preservation of the demand, assigned facts and their scores.
The saved files in all three modes agreed with fresh preparation
and independent whole-order validation.

### T07-M1-REF-02 · P3 · Unused completeness source

The reviewer also flagged a provenance risk between
`domain/order_linking.py::_observations`,
`retrieval/evidence.py::OrderIndex` and `validation/order.py`.
Confirmed by adding a policy for the second label Key on a
custom F-TAG row without a current native Fitted field. The
decision stayed the same but the policy reference changed the
validation report hash. Reproduced with the field missing,
historical or planned. Require current native evidence on the
same row for an identity citation. Exercise those three cases,
a projected SET and positive controls for both a Boolean and
a blank field. The signed fitment rule stays separate.
**APPROVED · FIXED_AND_VERIFIED.** The same review confirmed
that only a current native field on the same source row can
supply the citation. A cited blank cannot sign an exclusion.

The independent recheck ran 381 tests against
`e463383..2bed79d`, including both original reproductions. The
reviewer also checked English and Chinese declarations, linked
rows across documents, aliases and repeated evidence. All seven
baseline orders replayed byte for byte. The two affected old
traces and plans were refused. Preparing them again succeeded.
The five other traces and validation reports stayed unchanged.
This pass used isolated synthetic data and no live services.

### T07-M1-DOC-03 · P3 · Distinguish replay from approval

The reviewer found that the [progress log](../progress.md#order-evidence-after-linking)
at `2bed79d` overstated two older orders' eligibility and
reported evidence counts as root counts. The owner re-created
the orders in `dc176fd` and checked them in both later commits.
Only the signed case remained eligible. All four sizes had one
root. The reviewer checked the corrected log separately from
the fixed code comparison. **APPROVED · FIXED_AND_VERIFIED.**

## T16 preflight

Three independent read-only reviewers examined
`4e22bd61a4488543c4f92c3f76c3c9590748bf70` through
`3c7c9775be71bae64c6b83e5ab4ec416b456c07c`. No reviewer changed files,
ran tests or interacted with services. This pass preceded the new
receipts. It excluded the pending UI repair. R05 and R06 corroborate
other reports. The initial review requested changes on thirteen distinct issues.
PF-03, PF-04 and the operational crash scenarios are hypotheses
pending experiments. Other reports are source findings pending
owner confirmation. Each resolution is tracked separately below or in the follow-up reviews.

| ID | Priority | Reviewer | Location at review | Trigger, consequence and required check |
|---|---|---|---|---|
| T16.2-R01 | P1 | `preflight_recovery` | `inventory_jobs.py:186–197 → export/proof.py:99–102` | The signed_legacy_export history from manual_versions loses effective status. Current manual proof rules reject even the original READY workbook, blocking the entire backup. Check the bound original and exact bytes independently without authorizing new use. Test mismatched originals and a historical signature. |
| T16.2-R02 | P1 | `preflight_recovery` | `inventory_sources.py:130–153` | A pre-ledger context with two header keys and opaque baselines fails OrderContext validation. Preserve untyped metadata and check the complete document shapes recognized by migration 003. Cover false, zero, null, incomplete fields and a genuine missing historical file. |
| T16.2-R03 | P2 | `preflight_recovery` | `inventory.py:65–76,166–190` | An interrupted CLARIFY or its REVIEW can have a matching request identity with wrong parent evidence, changed values or a different knowledge version. A resumed operation might fail despite a successful inventory. Check parent-bound snapshots and replayability, including legitimate retired evidence. Requires a mixed write. No such normal HTTP transaction was observed. |
| T16.2-R04 | P2 | `preflight_recovery` | `inventory_jobs.py:37–54` | The runner checks ASSESS and PLAN limits and provenance before publishing, but a mixed checkpoint on a later cancellation or failure can pass inventory. Check the recorded policy, limits and stage links, including older runs. Inject mismatches prior to cancellation. |
| T16-PF-01 | P1 | `preflight_release` | `scripts/package_release.py:28–42,77–110` | The demo renderer reads a layout outside the Git identity comparison and can read another root. A harmless layout edit yields changed bytes marked clean. Bind renderer inputs and root. Exercise staged and unstaged changes and another tree. |
| T16-PF-02 | P2 | `preflight_release` | `scripts/rehearsal.py:172–185` | Failure to discard one installation skips all remaining cleanup. Try each verified instance independently and fail the receipt. Cover first and middle failures. |
| T16-PF-03 / T16.2-R05 | P2 | `preflight_release`, `preflight_recovery` | `scripts/restore.py:21–33, release_transfer.py:104–115` | A new copy under umask 077 can be readable by the operator but unreadable by UID 10001. Document the transfer modes and exercise restoration from an independently copied archive as a different UID. |
| T16-PF-04 | P2 | `preflight_release` | `scripts/release.py:116–195` | A host-side interruption can release the local lock while a one-off maintenance job remains. Exclude unfinished jobs and unexpected volume users before starting admissions. Test a live maintenance container. Inconsistent output was not demonstrated. |
| T16-W01 / T16.2-R06 | P1 | `preflight_workers`, `preflight_recovery` | `workflow/stages.py:106–125, api/knowledge.py:51–64, workflow/files.py:61–79` | A process killed during input parsing or before an object rename can leave a temporary file in the persistent store. Even after queue recovery this blocks subsequent backups. Isolate workspace and atomic writes. Retain unexpected bytes for investigation. Test hard loss during materialization, retry and restore. |
| T16-W02 | P2 | `preflight_workers` | `scripts/release.py:318–322, scripts/demo_api.py:174–262` | Ordinary smoke with HTTP assistance creates knowledge and a run before rejecting the pin. Check the live profile before writing. Test zero new records or calls, keeping reprint separate. |
| T16-W03 | P2 | `preflight_workers` | `scripts/drill_worker.py:193,241–251,295–302,339–355` | An unavailable tunnel or a single timeout can look like model shutdown after the relay is removed. Distinguish persistent unreachability from verified provider exit. Exercise transient failure, tunnel loss and a stopped process. |
| T16-W04 | P2 | `preflight_workers` | `operations/monitor.py:35–63,335–349` | Known blockers, including ALLOCATION_FIELD_CONFLICT and RESIDUAL_DEMAND, collapse to OTHER. Check the first report through the CLI and preserve unknown-text redaction. |
| T16-W05 | P2 | `preflight_workers` | `scripts/release.py:198–201,310–312` | An outstanding provider reply can outlast the 20-second stop even after cancellation. Checking only that no task is running can conceal forced loss. Verify exit status and allow in-flight work to finish. Test late completion and exit 137. |

### Targeted recheck at 9b27e4a

Three independent reviewers read the pinned checkout
`9b27e4a231d4dbc678693829c7684e18cc8a5b3c` against the two
bases above, the design, plan, contracts, implementation and
regressions. All three requested changes. They used Git objects
and source inspection. The engine and loss reviewers also ran
isolated in-memory probes. No reviewer operated a service, ran
pytest or changed the checkout. The operator rehearsals and
their receipts were outside this pass.

- `t16_lineage_recheck` confirmed R01's historical-only read and
  the original R02–04 paths. Three narrower data issues remained.
- `t16_engine_recheck` found the original PF-01–04, R05, W02 and
  W05 paths covered. The reviewer checked 32 wheels, the staged
  transfer, cleanup failures, running maintenance, startup refusal
  and forced exit controls, and found a new admission gap.
- `t16_loss_recheck` confirmed the W01/R06, W04 and UI1 repairs
  in code. W03's original forwarding and confirmation checks were
  present. A partial HTTP response could still yield a false
  successful outage receipt. No loss during a real deployment
  or normal application write was inferred from injected states.

| ID | At the reviewed commit | Correction and verification |
|---|---|---|
| T16.2-R02b · P2 | `operations/inventory_sources.py:144–174` used Python equality where migration 003 compares JSON text. It could omit a registered old document for a numeric or Boolean header or reject a document with extra metadata. | Compare only the legacy header's text projection. Keep the typed source and full metadata hash. Check columns recognized by the migration, typed nulls, nested values and missing originals against real registrations. |
| T16.2-R03b · P2 | `operations/inventory_lineage.py:37–83` accepted a matching pending answer on a hard failure, or a number in place of a Boolean. Resume would reject it. | Check the stored condition, demand state and eligible manual subject. Exercise low-level writes, real resume refusals and legitimate historical answers. |
| T16.2-R04b · P2 | `operations/inventory_jobs.py:28–36,141–156` missed ASSESS advice from another attempt with the same profile. Cancellation left the wrong origin in the audit. | Verify against the original completed attempt, including bound v2 output. Test absent, swapped, current and pre-binding results. Keep lease material out of reports. |
| T16-W03a · P2 | `scripts/drill_relay.py:52–69` recorded a disconnect after an HTTP 100 or partial response as no answer. Confirmed with an in-memory stream. | Count the first byte before parsing, without consuming or recording it. Test the real HTTP reader on a local socket pair, simulated reset and no response. |
| T16.3-B1-R1 · P2 | `scripts/release_engine.py:137,166–167,185–197` accepted a single build or missing layers. `scripts/drill_worker.py:401` actually used that path. Confirmed with an engine substitute. | Require two builds and compare the installed layer sequence on admission. Include the interruption drill. Check missing, changed and reordered layers, changed software and image, and repeat cold builds on Linux. |
| T16.3-UI1a · P3 risk | `tests/browser/test_native_profiles_ui.py:19–27` could inspect the intercepted route before the browser requested the module. No failing run was observed at this point. | Wait for the request, verify the held route, select both files before continuing and check the result with Chromium. |
| T16-W02a · P3 guidance | `docs/contracts.md:1855–1868` describes an internal client that expects its callers to have checked the model profile. | Direct operators to the checked host command. Bound the lower-level invocation to the client container. |

### Targeted recheck at 7d965e2

The same three reviewers independently compared
`7d965e29a426d7b5ad5809d9560e7df754e7e6b9` to `9b27e4a` and the
T16 base. They read the source, design, tests and contracts and
used in-process synthetic probes. None ran pytest, touched a live
service or edited the checkout. The following dispositions apply
to the findings at `9b27e4a`.

| Reviewer | Disposition | Evidence |
|---|---|---|
| `t16_lineage_recheck` | R02b, R03b, R04b · FIXED_AND_VERIFIED | Migration 003 and the old headers agreed in eight probes. The wrong Boolean, hard failure and resolved demand were refused. Seven additional attempt probes and both sides of `ff3d726` explain the two v2 formats. See [owner checks](../progress.md#t162-r02b04b--reconcile-the-backup-with-the-recorded-generation). |
| `t16_engine_recheck` | B1-R1, W02a · FIXED_AND_VERIFIED | Approved. Each installation purpose rejected 19 malformed records before allocation. Valid double build and independent stop passed. Three mixed model profiles refused ordinary smoke before any write. Both host and worker commands now require two builds. |
| `t16_loss_recheck` | W03a, UI1a · FIXED_AND_VERIFIED | Approved. Eleven relay probes and 16 exit sequences distinguished the first response byte from a closed connection. The browser test holds the exact pending script and selects both files before release. See [owner checks](../progress.md#t163-b1-r1-w03a-and-follow-up-operator-checks). |

The lineage reviewer requested changes on R03c. The engine
reviewer also found a new diagnostic issue. Both reproduced
locally. Neither observation proves a bad record was produced
through the standard interface.

| ID and severity | Evidence at `7d965e2` | Correction and required regression |
|---|---|---|
| T16.2-R03c · P2 | `operations/inventory_lineage.py:45–61` missed the projected fact check in `review/clarifications.py:54–56`. An interrupted second answer addressing the original `Socket` instead of `socket` could pass inventory but fail resume. The reviewer reproduced this with a linked order and a condition substitute. | Share the recorded target check. Require rejection with the old ID and successful readback and resume with the effective ID. Use actual PostgreSQL, matching request and snapshot hashes, and a valid parent in both cases. |
| T16.3-B1-R1a · P3 | `scripts/release_engine.py:200` read a field of a non-object JSON root. Installation failed before creation but `scripts/release.py:407–414` did not catch AttributeError. | Check the root type. The [CLI regression](../progress.md#t163-b1-r1a--diagnose-the-receipt-before-reading-fields) at `94ab5eb` checks fixed diagnostics and no new instance for null, Boolean, number, list and string. |

### Targeted recheck at 6fef1fd

Two reviewers compared `7d965e2` with
`6fef1fd8bc788f06a853a951f412bc80493979bf` on the clean
checkout and approved the two corrections. Their read-only Git
and in-memory checks were independent of the owner's tests and
of the Linux rehearsals. Neither reviewer used live services.

- **T16.2-R03c · FIXED_AND_VERIFIED**. `t16_lineage_recheck`
  exercised the second, third and fourth answers against both
  versions with real linked records and a substitute condition.
  The old inventory accepted all three outdated targets. The new
  one rejected all three. Current IDs passed. Parent records and
  original assertions were unchanged. Another 212 comparisons
  found no change to current input targeting. See
  [PostgreSQL and UI checks](../progress.md#t162-r03c--a-second-answer-must-name-the-effective-field).
- **T16.3-B1-R1a · FIXED_AND_VERIFIED**. `t16_engine_recheck`
  exercised the CLI and JSON decoder in memory. Sixteen non-object
  records across the two installation purposes returned 1 with
  one diagnostic and no instance or image operation. Ten malformed
  objects also failed. Valid records passed. Changes to the second
  image, software and layer order were refused. Stop remained
  independent of the receipt and rejected exit 137.

### Handoff checks at 6fef1fd

Two additional independent reviewers checked `4e22bd6..6fef1fd`
against the deployment, recovery, application and evidence contracts.
They read the source and ran isolated in-memory checks. Their findings
do not claim a live installation. The first reviewer approved. The
second requested changes before integration.

- `handoff_lineage` repeated eight answers on E01, including boolean
  and sequence values with zero. Effective answer counts were
  1, 1, 2, 2, 3, 4, 4 and 4. Another 4,500 floating-point
  serializations and four-stage histories from workflow v1 and v5
  passed. A changed row limit of 19 was refused. **T16-LH-S01 · P3**
  is a coverage suggestion for `test_release_inventory.py:152–167`,
  `test_resume_clarification.py:46–99` and `test_restore.py`.
  Test a committed clarification with its review interrupted across
  independent restoration. Replay it twice and expect one review.
- **T16-W06 · P2 · confirmed.** `handoff_integrity` found identical
  responses and an outdated approval in a previously rendered view
  after an edit or replacement. See `api/exports.py:32–46`,
  `ui/templates/history.html:10–16,35–37` and
  `ui/assets/app.js:285–321,409`. A historical file could appear
  current to the operator. Expose validity in the same read as the
  attachment. Test a second tab, a changed report and deliberate
  historical download after refresh.
- **T16-W07 · P2 · risk reproduced in a controlled test.**
  `handoff_integrity` found that a relay write plus a stale response
  had passed with a simulated timeout at 30 seconds followed by a
  relay receipt at 32. The 34-second observation window exceeded
  the model budget. See `scripts/drill_worker.py:230–243,254–269`,
  `scripts/drill_relay.py:75–95` and `workflow/runner.py:106,135–141`.
  In memory, timeout, provider unavailability and rejection of an
  invalid candidate all incremented the same counter. Require the
  worker's verdict on the same attempt, deadline and usage.
  No previous real reply was shown to have been misclassified.

### Handoff rechecks

- **T16-W06 · FIXED_AND_VERIFIED**. `handoff_integrity` independently
  approved `6fef1fd..f9ddeb0`. The reviewer compared four old and new
  attachment responses, classified 32 version cases and ran 12 operator
  client probes and 13 browser simulations. The same bytes and ETag
  carried different current flags as the approval changed. Both
  directions of status change refused the handoff. Explicit historical
  download still worked. Repeated clicks issued one request. Each
  operator client required an explicit current response. A read
  snapshot cannot account for later writes. The reviewer used Git
  objects and in-memory substitutes. The [owner's two-page Chrome
  and PostgreSQL tests](../progress.md#t16-w06--verify-the-displayed-approval-again-on-transfer)
  exercised real browser and application behavior separately.

- **T16-W07 · corrected in `397d43a`**. `handoff_integrity`
  independently compared `f9ddeb0..397d43a`. The previous code
  had accepted 19 invalid samples in each of the cancellation
  and unattached checkpoint branches. The new driver refused
  all 38, accepted five delivered replies in each branch and
  kept rejection of a proposal distinct from transport failure.
  The review included seven timing and diagnostic checks, nine
  missing or mismatched bindings and five relay comparisons.
  The reviewer found no additional business writes or model
  text in diagnostics. The operator still needs to confirm
  delivery on the dedicated model.
- **T16-W07-R1 · P2 · reproduced**. The same independent reviewer
  requested changes to `scripts/drill_worker.py:287–319,339–355,366–374`.
  At `397d43a`, starting the request after 29.95 seconds of preflight,
  timing out at 30 seconds and killing the worker 0.15 seconds
  later still passed the simulated request interruption. A kill
  during checkpoint publication could be misclassified. No
  change to a published decision or misclassification in a real
  drill was observed. Bound the full interval through confirmed
  exit using the verified profile. Exclude early release and
  completed assessments. Exercise the exact deadline and delayed
  exit observation. Both W07 checks used fixed Git objects and
  in-memory simulations. The reviewer did not operate a service.

- **T16-W07-R1 · FIXED_AND_VERIFIED**. `handoff_integrity` approved
  `397d43a..dc176fd` in an independent recheck. At 29.95 seconds
  of preflight and 30.15 seconds through worker exit the old
  driver accepted the interruption. The new one refused it
  without restarting the worker or returning a success receipt.
  In-memory probes covered 36 timing boundaries, six relay
  changes, two prior results, three wrong exit codes and twelve
  identity and timeout cases. The delivered-reply branches still
  rejected 19 invalid samples and accepted five valid replies
  each. Seven adverse cancellation cases failed as expected.
  These checks used Git objects without running a live service.
- **M4-EV-01**. `m4_cross_evidence` separately approved the
  correction at `dc176fd`, comparing the corrected guide,
  the owner's collection record and both unchanged test files.
  The reviewer did not run the suite.
- **T16-W07 · FIXED_AND_VERIFIED**. On the independent
  [clean installation](../progress.md#interruption-with-the-dedicated-cpu-model),
  each delivered reply had a worker receipt for the first
  ASSESS attempt, within its timeout. The profile and both usage
  counts matched. Killing the worker with a held request gave
  no receipt and a confirmed exit before timeout. See the [three
  cases](../examples/operations/worker-restart.json). The model
  process and SSH forward were observed separately.
- **T16-LH-S01 · FIXED_AND_VERIFIED**. Exercised the suggested
  [interruption across restoration](../progress.md#recover-an-interrupted-clarification)
  on a separate five-order installation. The two real HTTP
  resumes had the same response. The new site recorded a single
  REVIEW. The original kept its pending event after restart.
  This was a manual Linux exercise. The automated four-order
  acceptance fixture retains its original counts.

### Preflight dispositions

The following dispositions close the findings raised at
`3c7c977`. The checks above identify the review scope at each
intermediate commit. The [clean handoff](../release-readiness.md)
and [Linux evidence](../examples/operations/deployment.json)
use the corrected source. The original confirmations of code
defects and the separate failure-injection experiments have
different scopes.

| IDs | Disposition | Resolution and owner verification |
|---|---|---|
| T16.2-R01, R02 | FIXED_AND_VERIFIED | `7d81d06` preserves the original historical signature and bytes while withholding current approval rights. Covered mixed metadata and corrupt or missing files. See also `394f282` for R02b. |
| T16.2-R03, R04 | FIXED_AND_VERIFIED | `e3836bc`, `394f282` and `6fef1fd` check the parent command, recorded knowledge and link policy, limits, checkpoint chain and exact successful attempt on incomplete histories. The R03b/c and R04b cases include valid legacy histories. |
| T16-PF-01 | FIXED_AND_VERIFIED | `24e1137` binds the layout, renderer checkout and every assembly input. Checked changes to the index, files and renderer location and compared two clean archives. |
| T16-PF-02 | FIXED_AND_VERIFIED | `43813e0` schedules every verified teardown, retains errors, and withholds success on failure. Injected failures at the first and middle sites and verified removal after the clean trial. |
| T16-PF-03, T16.2-R05 | FIXED_AND_VERIFIED | `43813e0` stages an independently copied archive for a different UID. Reproduced restricted-file refusal, checked exact bytes, imported a verified copy and compared approvals and manifests. |
| T16-PF-04, T16-W02, W05 | FIXED_AND_VERIFIED | `6074a0f` excludes active maintenance and refuses enabled-model smoke before writes. Confirmed no new orders, workflows or exports, a delayed graceful exit and rejection of forced loss. |
| T16-W01, T16.2-R06 | FIXED_AND_VERIFIED | `aa5bb08` isolates parsing and atomically publishes complete Linux objects. Forced loss during order and knowledge materialization and before publication. Checked retry and recovered originals. |
| T16-W03 | FIXED_AND_VERIFIED | `0dfdc8d` and `7d965e2` require process exit confirmation, an unchanged forward and three no-byte observations. Rechecked after cancellation and hard worker loss with the dedicated model. See [restart evidence](../examples/operations/worker-restart.json). |
| T16-W04 | FIXED_AND_VERIFIED | `764dfb0` keeps known first-report blockers distinct and masks free text. Checked the CLI with and without later validations. |

The additional UI1 and B1 defects were found by the operator.
The reviewers checked the fixes in `3b84740` and `9b27e4a` and
the follow-up changes in `7d965e2` and `94ab5eb`. Both are
FIXED_AND_VERIFIED. The clean checkout exercised delayed script
loading in Chrome and repeated cold builds on Linux, including
the worker interruption exercise.

### M4 evaluation and delivery boundary

`m4_cross_evidence` independently approved `4e22bd6..397d43a`
for T15 and its T16 interface. The check covered source and report
identities, the protocol, the two archived application versions,
default and runtime settings, evaluation isolation, packaging,
the scenario register and the learning example. The reviewer
read Git objects and independently decoded the saved reports
without executing the application, the model or the held-out set.
The new operator receipts and live installation were outside
this check.

- Initial validation retained all 72 observations, eight
  `KeyError` and one `ValueError` and no aggregate score. The
  corresponding 161 pairs across both rounds kept their
  choices, candidate pools, search completion and approval
  eligibility. Recomputed denominators and sums matched the
  archive. Three strategies achieved 3/9 on validation. The
  committed decision preceded the 5/6 held-out measurement.
  The checker confirmed 52 groups and 381 passed phases on the
  archived matrix. Repeat the mandatory scenarios on main.
- The v0.1 and handoff versions have different source digests.
  The operational inventory includes the source prefix and uses
  a different JSON representation from the evaluation collector.
  The latter cannot measure the new application retrospectively.
- **M4-EV-01 · P3 · FIXED_AND_VERIFIED**. The hard-coded count in
  `docs/environment.md:190–197` omitted two cases. The owner
  collected six deployment and three recovery nodes, including
  maintenance exclusion and file loss. Describe the command by
  purpose. Count its results from each run.

### M4 order and review boundary

`m4_cross_domain` independently approved the T07–T14 paths used
by the four orders in `4e22bd6..397d43a`. This pass checked
selection cardinality, branch planning and independent validation,
model isolation, evidence retention, human replacement, approval
invalidation and the workbook reader. The reviewer decoded the
original E01 and M35-r1 cells from Git, including `logic!B4` and
`logic!B7/C7`. Both earlier TRIAL workbooks had the five expected
sheets and thirteen configuration rows. The signed example had
one `INK.2` and verified coverage. The cleared draft had no
selection and three blockers. Both matched their stored hashes.
This static check and independent readback used no services or
test runner. The later WAX.1 demonstration and new operator
receipts have separate checks.

## T15.2 · First validation measurement at 630cd00

Independent reviewer `validation_citations` returned
**CHANGES_REQUESTED**. The reviewer checked the original validation
manifest and ten payloads. With inference disabled, the private
`diagnose.py` examined 63 checked observations without running a
new order. Among 132 exclusions and 138 direct comparisons, 132
kept the same failure. The other six all concerned the input to
PULSE.1 on alder-32. The review examined observation validity and
the stop, without measuring adoption or opening the test cases.

| ID | Evidence, trigger and impact | Remediation and verification target |
| --- | --- | --- |
| T15-VC01 · P1 | `measurement.py:143–164` demanded the same failure after allocation. The original supply value at logic!B4 differs from CALL-EDGE. RELAY.1 adds a conflicting input from logic!B5 and pins!B4. The combined operand has no single value. Six observations could not pass the reader. | Keep the mismatch. Reconstruct the exact field on its original instance with all seven citations, require the conflict and reject changed values, references, reason or owner. |
| T15-VC02 · P1 | `disposition.py:37–62` only expected incomplete retrieval. `retrieval/preparation.py:79–102,115–126,148–166` also stops on an assessed exclusion without a proven failure. Even after repairing the field check, the F-LAMP stop was rejected. | Derive that issue and its affected owners independently. Check a concurrent truncated search, a second real failure, an unassessed fixed-pool revision, changed scope and spurious visits. |
| T15-DIAG01 · P1 | First-party replay of `comparison.py:109` raised `KeyError` on eight orders without optional issue lists. No summary could be produced. | Mirror the optional paper field in both diagnostics. Exercise absent and populated lists and read the nine failed records with no application call. |
| T15-VC03 · P2 | `selection/planner.py:396–417` leaves both functions at NEEDS_EVIDENCE on alder-32. The raw values are recoverable from the candidate checks, but the reported issue asks for missing context. The frozen paper requires a reasoned conflict. | Preserve the quality miss. The independent application investigation below confirms a need to explain the conflicting requirements. It does not justify asserting complete search. |

The source investigation ran
`env PYTHONPATH="$PWD" .venv/bin/python -BP "$work/reviews/validation_citations_private/diagnose.py"`
on 630cd00. The six exceptional inputs were in row, function,
hybrid, fixed, audit and rules. The disabled attribute control
retained both candidates. The score replay had no engineering
authority. Earlier and planned wiring could not support the current
interface.

Independent reviewer `validation_behavior_gate` examined the
application contract on 261aeb8 with Git objects, an archive of
`src/busconfig` and `python3 -I -B -S -`. The reviewer checked the
runtime hashes, 145 journal entries, all 72 captures and 1,424
candidate checks across 63 application runs. No business flow was
repeated. **VB-01 · P2** confirms the missing explanation at
`retrieval/preparation.py:89–127`, `selection/planner.py:396–417`,
`pipeline.py:155–163` and `export/report.py:170–222,296–323`.
The order and joint field values, retained citations and zero
visits justified a stop. The unvisited SEND.1 branch could not
activate FOLLOW.1 or establish infeasibility. The seven report issues
did not identify the two contradictory fields. §§9.5 and 17.3
require an actionable clarification. Reproduce with independent
native cases. Check both sets of citations, approval denial,
field correction, repeated validation and the resulting draft.

**VB-02 · quality observation · REJECTED_WITH_RATIONALE** as
a separate contract defect. On four blocked orders the planner
retained no unconstrained partial selections without a feasible
whole-order witness. On alder-84 the current interface was blank.
Using a prior or planned connection would violate scope. These
conservative results still lose plan or relation credit. Preserve
the original expectations, limits and losses.

T15-VC01, T15-VC02 and T15-DIAG01 await independent recheck on the
measurement repair. Review the distinct VB-01 and T15-VC03 application
work separately before binding a new measurement to that build.

## T15.2 · Competing claims at b5c07f6

Independent reviewer `t15_merged_pre_registration` returned
**CHANGES_REQUESTED** on `cf0b87a..b5c07f6`. Three P2 findings
concerned the assessment of additional synthetic orders under the
registered grammar and library. They show valid refusals that the
measuring code could not explain. The probes do not demonstrate
an incorrect approval or a failure on the untouched population.

| ID | Observed behavior and source | Correction and regression |
| --- | --- | --- |
| T15-MR01 | `link_evidence.py:49–62,94–123` made pair decisions in isolation. With two F-LEVEL rows at MOON/P.1 and a third marked /, the application left three identities open. The evaluator expected a structural match. | Check support across every pair and competing row, retaining the registered alias exception. Change the method or drop a citation to test rejection. |
| T15-MR02 | `search_evidence.py:15–40,92–102,138–169` and `disposition.py:185–204` required a single available operand. A second subject providing count_once correctly blocked SEND.1. With no alternative the rule issue had scope mica, which the observer rejected. | Resolve only a single supported parent fact. Check the rule-scoped finding and its citations on a failed search. Check that STORE.1 can still win. |
| T15-MR03 | `search_evidence.py:138–169,181–212` omitted permission to share CALL-EDGE. The four visits under the ordinary count request include a rejected SEND.1 and PULSE.1 pair. The announced-only request has three visits and no winner. Both were marked invalid observations. | Check both ports against the actual allocations. Verify both revisions, eight port citations and any other simultaneous failure on the prefix. Record only catalog functions as affected functions. |

With an isolated archive, local imports and disabled inference, the
reviewer ran `python -B -m pytest -p no:cacheprovider -q --tb=short`
on 66 related tests in 42.18 s, `git diff --check` and private probes
`static.py`, `dev_sample.py`, `repro.py`, `resource.py` and `combo.py`.
In addition to 11 synthetic examples, eight arms on each of M32,
M36 and M40 gave function completion 3/3 and two useful plans in
two positive cases. Checked and score replay matched 2/3 and 0/3
plans. The reviewer rejected 21 mutations and reproduced two reasons
on a single branch. The review covered the freeze and registration
inputs, without database, model, validation or test execution.

See [the repair checks](../progress.md#t152--verify-competing-claims-before-registration).
The [independent recheck](#t152--recheck-at-ae4ec67) follows.

## T15.2 · Recheck at ae4ec67

Independent reviewer `t15_merged_pre_registration` **APPROVED**
`ae4ec671a44dcbc38cca70c6a15a3e912131c858` for registration
and acquisition only. T15-MR01, T15-MR02 and T15-MR03 are
**FIXED_AND_VERIFIED** with no new blocking finding. The result
does not cover the formal study or release decision.

The original reviewer rechecked the three corrections in an isolated
archive. All 16 original probes, four new competing groups and
23 additional development captures passed. In particular, removing
FOLLOW.1 did not remove the port conflict. An allocated RELAY.1
connection still worked. A pruned search retained its first failure
without claiming to have checked a second port. Historical and
planned fields did not authorize a current operand. The reviewer
rejected 22 rehashed records and four rehashed substitutions of
link methods and scope. Independent graph checks on 1,000 mixed
groups and three 128-row groups agreed on 48,979 pairs.

On this version see `link_evidence.py:65–101,137–161`,
`search_evidence.py:16–129,171–184,264–295,317–352` and
`disposition.py:185–204`. The reviewer verified import paths,
cumulative `git diff --check`, the protocol, mandatory receipt and
frozen inputs. With `python -B`, private scripts `static.py`,
`recheck.py`, `cross.py`, `links.py` and `group.py` covered 45 native
captures and four score replays. The related pytest selection
passed 37 checks in 114.90 s with `-p no:cacheprovider -q --tb=short`.
This recheck used development data only. It did not run a database,
server, model or full CI. Restart protection used simulated archives.

## T15.2 · Measurement recheck at b3ec1f2

Independent reviewer `validation_citations` examined
`261aeb8..b3ec1f2` in an isolated archive. The reviewer matched
46 files, 145 and 225 journal events, 72 first-validation observations
and 14 development grades. All 209 targeted tests passed and all 19
additional mutations were rejected. The largest decompressed
validation record was 18,423,009 bytes. The oversized control failed.

**T15-VC01, T15-VC02 and T15-DIAG01 · FIXED_AND_VERIFIED.**
The review confirmed 132 checked exclusions and six transitions
from a direct mismatch to a joint conflict. Only a checked revision
with no other proven failure contributes its owner to the stop.
A missing optional list never waives the question for each open
function. The failed archive remains failed. Offline diagnostic
counts for the three policies were 3/9 complete and 5/6 correct
abstentions each. The original refusal on alder-32 lost credit.
This review did not cover the separate VB-01 application change.

**T15-MR-REPORT01 · P2 · CHANGES_REQUESTED.** In
`scripts/release_report.py:450–467,505–511,590–591`, changing
the critical acceptance threshold from zero to one left an
existing report valid with a stale receipt. Replacing the
runtime and recalculating its dependent seals also left an
unconditional claim that the application stayed fixed. The
reviewer reproduced both using a development-only synthetic
report of 24,170 bytes. Registration separately refused the
stale protocol. No real held-out result had been issued.

Verify the exact protocol before interpreting it. Compare every
fixed control with its first value and show both runtimes.
Repeat the two mutations and check substitutions of each
intermediate report input. Recheck the correction independently.

## T15.2 · Standalone report recheck at 3c36995

**T15-MR-REPORT01 · FIXED_AND_VERIFIED.** Independent reviewer
`validation_citations` approved `b3ec1f2..3c36995`. On a full
synthetic development frame both report paths rejected a stale
threshold and a resealed change to that threshold. The corrected
report showed both runtime identities, accepted the revised text
and rejected the old copy. All 81 targeted tests passed. Each of
53 current inputs was read once. All 52 child records were rejected
before decoding when damaged. There were 115 expected refusals.
This review covered standalone assembly. Final archive replay still
requires the reviewed receipt root.

**T15-MR-MATRIX01 · P3 · confirmed.** At
`scripts/release_report.py:319–328`, invalid external matrix
bytes triggered decoder or type errors before the digest check.
Both prevented rendering. Verify that the matrix digest fails
first with the same bounded read used for the other inputs.

The review also found two controls delegated to the full archive
check. Rebuilding all dependent seals with a different decision
cutoff or dropping the harness field allowed standalone rendering.
Neither path could validate the old text. Check the decision
cutoff and source inventory directly and cover both in the same
recheck. No test population, model or service ran.

## T15.2 · Matrix recheck at 59e25eb

**T15-MR-MATRIX01 · FIXED_AND_VERIFIED.** Reviewer
`validation_citations` approved `3c36995..59e25eb`. Both
standalone paths rejected six damaged matrices before decoding.
A resealed cutoff change, including a float or string in place of
the integer, failed. Removing either the harness or the protocol
identity or adding a source field failed. The reviewer verified
the two legitimate runtime identities and unchanged positive
report bytes on a 14-order development frame. Threshold swaps,
history changes and 52 child input replacements all failed.

The 31 targeted tests and private controls used the previously
verified validation manifest digest in reconstructing the five
first-round digests. The reviewer checked the first inventory root
and development files, without rereading original validation files
in this round. No new study, model or service ran.

## T15.2 · Joint questions across application versions

**VB-01 and T15-VC03 · application explanation FIXED_AND_VERIFIED.**
The application reviewer confirmed the new field-level guidance
without a change to selection or approval. See the
[application recheck](#vb-01--application-recheck-at-1b35266).
The original cases and credit losses remain part of measurement
history. Verify the updated observer independently against the
integrated application before registering a second attempt.

## T15.2 · Second registration review at e21ae4d

**APPROVED for registration and paired development and validation.**
Independent reviewer `t15_merged_pre_registration` reviewed the
cumulative diff against fc9c38d. The reviewer checked the protocol,
application boundary, recorded failures, new explanatory evidence,
scoring and report tests. This approval covers the measurement code.
The observed results and the policy decision need a separate review.

The reviewer compared the working application with local main at
`fc9c38d7e91138d20d2dcfcc845d0757403ca628` and the original
archive with `630cd004a09439d0278c24981d104e98b7b79279`.
The independent reconstruction checked all 184 observations
and 370 journal entries. It recovered eight KeyError failures
and one ValueError on the first validation. The 63 processing
records for validation contained 1,424 checks. Only seven records
on one order require two new questions each under the revised
application.

The isolated copy excluded the reserved test sources and answers.
The reviewer ran all 87 focused checks and 24 additional native
captures on synthetic development inputs. Two devices with equal values kept four
distinct questions with 12 references apiece. Exchanging their
positions did not transfer the facts. The checks distinguished
zero from false. Cross-device substitutions and the removal of each
of the 12 references were rejected even with updated digests.
The attributes control kept the reason NO_REVIEWED_DEFINITION.
It cannot establish an independent engineering exclusion.

The reviewer checked `measurement.py:534–620`, `disposition.py:41–129`,
`decision_inventory.py:326–335,396–398`, `comparison.py:247–269`
and `study.py:499–583` in `evals/runners`. All 28 negative probes
were rejected, including changes to the runtime and configuration
versions, comparator and operands. There were no new P0–P3 findings.

Reconcile the 184 new deterministic observations before measuring
advice. Retain the first attempt as recorded, including the missing
validation score. Investigate any change beyond the approved build,
independently derived explanations, their dependent identities and
measured clocks. Human effort is still UNKNOWN.

## T15 · Cumulative feature review at 7a37af4

**CHANGES_REQUESTED for the report.** Three independent reviewers
examined `fc9c38d7e91138d20d2dcfcc845d0757403ca628` through
`7a37af404e33e69f35e1f58c7b65412f0457af21`. Each confirmed the
branch, ancestor, cumulative whitespace check and imports from a
private archive. All three upheld the measurement and the policy
choice. They made no model call, database or browser run, application
acquisition or change to a report directory. Their checks of the
single test execution cover the Git objects and available evidence.

### Independent evidence

- `t15_chain_final` · **APPROVED**, T15-CHAIN-FINAL-7a37af40.
  The reviewer examined 16 Git objects, checked nine inventories of
  151 application and 44 measurement files, and rebuilt all 800
  journal events from 374 deterministic and replay observations and
  23 advice pairs. The first archive matches 630cd00. Inputs and
  references are unchanged since 4073477. The reviewer reproduced
  all 77 native order files across 29 orders and ten families.
  Each isolated probe saw one order and six knowledge inputs.
  Neither evaluator nor renderer was importable. The reviewer
  inspected 125 runtime or capture modules and 26 scoring modules.
  All E01–E42 owners and expectations matched. The mandatory
  receipt covered 52 groups and 134 assignments with 127 distinct
  nodes and 381 phases. The reviewer rejected 2,042 mutations of
  the phase and exit records. The independent history, event and
  isolation checks used `strict_history.py`, `strict_events.py`
  and `isolation_review.py`. All 146 targeted tests passed in
  26.94 s with acquisition, subprocess and network access blocked.
- `t15_semantics_final` · **APPROVED**, with the P3 below.
  The reviewer ran 47 targeted tests and four original record
  checks. Nine rehashed semantic mutations were rejected. The
  scripts `independent.py` and `controls.py` checked all 133 metric
  fractions, 75 discovery records, 184 paired historic observations,
  23 fixed replays and 23 model pairs. On kite-62 the planner
  examined only the root. It correctly rejected a combination on
  F-LEVEL but lost the independently qualified SHADE.1. The reviewer
  also verified the two joint value conflicts on alder-32, missing
  assembly relationships on alder-84 and four omitted independent
  choices on the other validation misses.
- `t15_math_final` · **CHANGES_REQUESTED**. The reviewer ran
  `python -BP run_m.py`, `advice_m.py`, `history_m.py` and 31
  targeted checks in an independent archive. The reviewer verified
  all six executing builds and recalculated 2,299 metric pairs
  across 75 discovery and 46 ablation records plus 1,330 pairs
  for the original development run. The reviewer matched both
  fixed pools, ten families, 23 lost order and policy combinations,
  57 links, seven discovery budget rows and the earlier costs.
  Assisted process totals were 206.025 s for development and
  239.145 s for validation. Of these, advice took 174.571 and
  202.992 s. I checked the three sets of clocks in the saved pairs.
  The reviewer confirmed seven metered replies, seven timeouts,
  zero usable suggestions and zero decision changes.

### Confirmed findings on the measured report

**T15-MATH-03 · P2.** `scripts/release_report.py:100,301–313`
used the broad label Wrong readiness for the fraction in
`evals/runners/judge.py:398`. The denominator covers only cases
whose reference required a block. A separate check at lines 360–362
flags any incorrect proposal marked ready. I reopened the
[rule control on alder-67](../../evals/reports/v0.1/validation/alder-67.json).
The reference permits a solution. Removing FOLLOW.1 leaves the
RELAY.1 connection but loses a necessary dependency. The application
still marked that control ready. The report showed 0/6 without
identifying this other failure. Display both, verify the gate against
the individual cases and test an omitted failure. Show the
[M40-r1 failure](../../evals/reports/v0.1/development/M40-r1.json)
separately. PULSE.1 was checked but absent from the initial expansion
and lacked the rule needed to justify it. Retain both negative
controls outside the policy comparison.

**T15-MATH-01 and T15-FS-DISPLAY01 · P3.**
`scripts/release_report.py:172–196` used Complete for a search flag
next to Complete for whole-order credit. I traced the former to
`scripts/capture_evaluation.py:222`. On kite-62 search finished,
the draft was blocked and whole-order credit was zero. Label both
flags directly, explain the omitted choice and check the rendered
row alongside 5/6 whole-order credit.

**T15-MATH-02 · P3.** `scripts/release_report.py:362–427` and
`evals/runners/advisory.py:182–211` showed client blocks alone in
the advice table. A packet can be rejected before any client attempt.
The status counts retained these outcomes but the columns failed
to account for one development and two validation orders. Separate
absent packets, preflight rejections, blocked attempts and sent
requests. Verify 6+1+0+7 and 0+2+0+7 and reject a relabelled attempt
even if the sum is unchanged.

Recheck the generator, Markdown and tests independently before
closing these findings. No change to application code, registered
scoring, decisions, model output, test seals or references is needed.

## T15 · Report corrections at 3aa1e18

Re-review from `7a37af404e33e69f35e1f58c7b65412f0457af21`
to `3aa1e18baad369050e6099136541d4f4226cfa60` on
`codex/t15-evaluation`. Separate private archives with the candidate
interpreter and the archive's own packages. No collection, model,
database or browser run. The application, registered inputs, grading
and measurements are unchanged.

**T15-MATH-01, T15-MATH-02 and T15-MATH-03 · FIXED_AND_VERIFIED.**
The original independent reviewer `t15_math_final` returned **APPROVED**.
The reviewer checked the Git range and unchanged seal paths, ran
`python -BP -m pytest -q -p no:cacheprovider --tb=short tests/acceptance/test_release_report.py`
(42 passed, 5.43 s), checked Ruff lint and formatting on both changed
Python files and reproduced the report with
`python -BP -m scripts.release_report | cmp - evals/reports/release-v0.1.md`.
All 61 link targets and the case notes anchor were present.

The independent `check_fix.py` script checked 75 discovery and 46
knowledge control results against original observations and separate
references. All 23 rows without full credit, both listed failed
controls, the gate failures in all four arms and the advice partition
matched. On alder-67 the dependency failure and wrong readiness are
visible beside the narrower 0/6. On M40-r1 the explanation preserves
the receiver check and the missing basis for adding PULSE.1.
Seven timeouts count as dispatches with unknown cost in tokens.
The reviewer exercised 12 further negative cases through `probes.py`.
All were rejected. A positive control placed a blocked client
attempt in its own column.

**T15-FS-DISPLAY01 · FIXED_AND_VERIFIED.** The original reviewer
`t15_semantics_final` returned **APPROVED** for all four IDs. After
checking four import paths the reviewer ran the same 42 focused
tests, regenerated and checked the 445 lines and 61 links and
independently reconciled the six orders, 46 controls and 23 pairs.
On kite-62 there was no best plan. F-LEVEL had no qualifying
candidate. SHADE.1 qualified on F-BEACON, yet the draft contained
no choices. The report retains the observed 5/6 whole-order result.
The rule controls both selected PULSE.1 and kept RELAY.1 but lost
FOLLOW.1. Only alder-67 already had PULSE.1 in its initial pool and
was incorrectly ready. Separate in-memory tests rejected inserted
and deleted attempts and six denominator errors. A genuinely blocked
client was correctly counted.

Both reviewers checked the repair against actual observations. No
new confirmed finding. These are display and accounting repairs.
The observed choice omissions and the deliberately weakened controls
remain disclosed in the measured report. Neither reviewer claims
another full end-to-end run or a Linux deployment.

## EG and M0 · Cross-feature review at b4a8d33

**CHANGES_REQUESTED** for the combination, EG-01–06 checks
passed. Independent `eg_joint_cache_check` examined
452cc2a..b4a8d33 and followed up the joint findings after
a23f44b. The review found one remaining data consistency
defect in T02. It did not establish a regression or an
incorrect current approval.

**EGJC-M0-N01 (P2)**. At `synthetic/inputs.py:21–38,347–359`
and `synthetic/renderers/fixtures.py:28–46,128–130,292–305`,
change just M32-r1 pins D6 and repin the YAML digest.
Loading 1.0e-400 gave zero. Writing 9007199254740993,
1.0000000000000002 or 0.0 gave 9007199254740992, 1 and 0.
The first two pairs had identical workbooks, order IDs
and linked order hashes. Nonfinite inputs became missing
with a complete parse and no issues. The reviewer recommends
checking the original number and preserving native types
or refusing before publication. Check the current and
historical columns separately and keep the previous bundle.

From a clean archive with local imports the reviewer used
`python -B -m pytest -p no:cacheprovider` on test_joint,
test_mixed and related cases (20 passed), test_upgrades
and related cases (33 passed), test_cross_qualifiers (six
passed) and test_fixture_numeric (five failed, four passed).
The control rendering matched the original 29 files.
Ruff and format checks covered 149 files.

The HTTP, PostgreSQL and Chromium exercises reopened five
export versions. In one order, 13 raw names identified 15
distinct evidence keys. The correct links went to logic
B4 and B5 and trim B7 and D7. D11 had only unresolved
source and context. The v22 and v23 readers could not
authorize a first signature after the upgrade. Repeating
an upload without replacing the source failed. The v24
to v25 replacement preserved 46 issues in generation two.
A correction in generation three allowed signing. Old
receipts and files survived unchanged. The reviewer used
the older Git readers with the candidate service. Full
older installations, load, Office, model, held-out business
evaluation and remote CI were outside this review.

## VB-01 · Current fields against a joint requirement

**CHANGES_REQUESTED** on the application from `cf0b87a`. Two
independent read-only reviewers (`validation_citations` and
`validation_behavior_gate`) examined the original T15 validation.
The application tree was identical in the archived run. This
application correction covers the diagnostic portion of T15-VC03.

**VB-01 · P2.** A participant specified a supply input and steady
power. The current joint request allocated an edge input and
no steady power. The evidence survived in the comparisons. At
`retrieval/preparation.py:89–127` and `selection/planner.py:396–417`,
the sole explanation pointed to missing context. The Markdown and
workbook consumed that incomplete explanation. The refusal blocked
approval, but the reviewer could not identify the actionable facts
from the seven reported issues.

Verify the order and allocated values on the same instance. Retain
the check and source IDs, ask the participants what needs correction,
and preserve the refusal and any lost credit. Use independently
authored native examples. Recheck actual approval, edits, worker
compatibility, both views and workbook output before integration.

## VB-01 · Application recheck at 1b35266

Independent reviewer `validation_behavior_gate` approved
`cf0b87a..1b35266`. **VB-01 and the application explanation
in T15-VC03 · FIXED_AND_VERIFIED.** Eight tests passed in an
isolated archive with two database cases excluded. Independent
synthetic probes covered a second layout, historical and planned
connections, zero and false, overlapping native disputes,
two instances, limited preparation, a zero-node budget and
a forced proposal. Four corrections left four, three, two,
one and finally zero field questions. Only the fully corrected
order yielded both choices. The reviewer checked the real workbook
projection and the 35- and 430-test records. Those runs overlap.
Database and browser behavior came from the implementation runs.
No validation acquisition, held-out run or inference occurred.
The original T15 refusal and loss of credit remain visible.

**VB-R1-01 · P3 · improvement.** In
`ui/templates/function.html:14–19` and
`validation/composition.py:208–225`, two identical conflicts on
different lamps had separate IDs and correct links but repeated
wording. Identify each instance in the view using the same label
as the correction menu. Verify both participant pages, the order
and all four corrections.

**VB-R1-02 · P3 · readability.** At
`export/report.py:31–55,259–321` the documented hard exclusion
label was correct, but its summary could suggest a conclusive
joint failure. When the only failure is in the prefilter, cite
the unresolved joint comparison explicitly. Reopen the draft
and verify the status, summary and separate evidence rows.

## VB-01 · Corrections and workbook recheck at a266039

**CHANGES_REQUESTED.** Independent `validation_behavior_gate`
reviewed `1b35266..a266039` and exercised the actual templates
and five packaged workbooks. Eight tests passed without the two
database cases. In two-lamp inputs four separate corrections
removed one question apiece before any choice could be approved.
The reviewer also checked the 111 export and 113 UI records.

**VB-R1-01 · original two-lamp case verified.** The question links
and menus now identify each lamp. Check the additional boundary
below before closing the whole item.

**VB-R1-02 · FIXED_AND_VERIFIED.** The hard prefilter still
excludes the candidate. Only the absence of a proven failure
together with an affected check permits the joint uncertainty
label. Reopening the workbook preserved the marked evidence.

**VB-R2-01 · P3 · confirmed.** In `ui/presentation.py:144–155,217–225`
and `ui/templates/answers.html:15–16`, add `SET input = supply`
to the button request in a v2 order with one lamp. The lamp
question had its instance label. The menu counted only eligible
options on this function and omitted it. The submitted ID was
correct. Use the very same fact reference for the visible label
and select the option by its text in a real browser.

**VB-R2-02 · P3 · compatibility risk · REJECTED_WITH_RATIONALE**
as a supported release regression. With `export/report.py:43–57,245–251`
and `export/workbook.py:98–138`, a draft bearing this new issue
and the intermediate summary from `1b35266` cannot be reproduced
by the new reader. The reviewer reconstructed the prior projection.
Only the unmerged feature could issue that combination. Local main
`cf0b87a` had no such issue. The three tracked export fixtures are
identical across the boundary. The feature tests used temporary
files and disposable schemas. No retained deliverable, shared
deployment or user migration relies on this intermediate output.
For a development draft from that commit, use the issuing checkout
to verify it. Preserve the receipt and exact reconstruction checks.
Do not introduce a weaker readback or another supported version
for this transient combination.

## VB-01 · Label recheck at ca34ae0

**APPROVED** for local integration. Independent reviewer
`validation_behavior_gate` inspected `a266039..ca34ae0`. Eight
focused cases passed in a separate archive with the two database
cases excluded. Six native synthetic probes included single and
double lamps, partial conflict, repeated fields across functions
and typed Booleans. The reviewer rendered the actual templates
and compared a correction with the original read-only revision.
The reviewer also checked the failing browser record, three focused
passes, the 114 UI results and 111 export results. Browser and
database execution came from the implementation runs.

**VB-R1-01, VB-R1-02 and VB-R2-01 · FIXED_AND_VERIFIED.**
Three cards, two links and the correction menu agreed. Only the
target fact changed. The other device retained its value. Further
conflicts blocked approval. The reviewer packaged and reopened
a draft. PULSE.1 kept the prefilter failure and an unknown joint
comparison. STORE.1 retained a proven failure and its original text.

**VB-R2-02 · REJECTED_WITH_RATIONALE** as a release regression.
The reviewer confirmed the intermediate byte incompatibility,
the absence of that issue on the prior main, identical tracked
example receipts and the isolated test boundary. This does not
establish the absence of private copies of the development build.
Use its original reader for any such draft. No outstanding blocker.

## M0 · Native line endings at b4a8d33

**APPROVED** for T01, T02 and M0 on 642b4a4..b4a8d33 and
the cumulative changes from 40ef44c. Independent reviewer
`m0_key_check` found **M0-02R19–21 FIXED_AND_VERIFIED**.
At `synthetic/inputs.py:106,185–227,243–297,316–331`, both
entry points inspect the full multiline key, distinguish a
unit from an indexed path and accept a list of readings.

In an archive of b4a8d33 the reviewer checked local imports
and used `python -B -m pytest -p no:cacheprovider -q --tb=short`.
The focused 110 checks, all 338 anchor checks and 196 related
checks passed. Two database controls were outside this review.
The reviewer ran adjacent.py (37), prior probes (74) and
independent_keys.py (10) at both entry points. Rejected retries
left content, file identity and modification time intact in
54 cases. Across nine families, the highest median for a pair
at 32,767 characters was 176.04 ms.

The fixture command and the comparison with all 29 files
passed, including the process without evals. The reviewer
inspected 54 native cells, 13 titles, M38's two submissions,
M42's historical scope and 12 single-order inputs. Ruff,
format and diff checks passed. No Office GUI, model, held-out
evaluation or external services were used.

**M0-DOCX-CRLF-01 (P3, confirmed)**. In
`synthetic/renderers/fixtures.py:237,247–248`, use the key in
`json.dumps({"Expected (℃)": 3}, separators=(",", "\r\n: "))`
in the function name and attribute label. The source and
sheets preserve it, but reopening Word shows two breaks at
one CRLF. JSON semantics and repository examples are unchanged.
The wording at `docs/synthetic-data.md:88–91` needs to account
for Word. Normalize line breaks only when writing Word and
read back the title, body, label, value and spreadsheet.

## M0 · Key boundaries and successive readings at 63415a7

**CHANGES_REQUESTED** by independent `m0_decimal_check` on
a1e149e..63415a7. T01 and M0-01, 03 and 04 retained approval.
The reviewer repeated 74 public R17–18 cases (20 accepted
and 54 refused), including a readback of the original text
and unchanged files on rejected retries.

**M0-02R19 (P2)**. At `synthetic/inputs.py:101–106,244–248,
273–297` a line break between a JSON key and its colon hid a
spaced path. Both entry points admitted a quoted answer
index or CorrectAnswer[0] followed by a spaced dot and value.
The text reached E01 logic!B4. Treat JSON whitespace
consistently and test LF and CRLF as well as a single line.

**M0-02R20 (P2)**. At lines 112–114, 249–257 and 273–297 a
temperature or superscript power in an escaped JSON key
failed after its decoded form had already passed. The same
literal key passed in the source cell. Inspect the key once
and retain the original spelling.

**M0-02R21 (P2)**. At lines 185–224 and 244–248 a measured
value of [3.5] or 3.5, 4.5 before another measurement failed
as a note, a heading and a function name. Check both value
shapes against numeric path members, including input[3.5].

The reviewer ran `python -B -m pytest -p no:cacheprovider
-q --tb=short` for 101 focused, 329 anchor and 196 related
checks, excluding two PostgreSQL tests. The new adjacent.py
had 17 differences across 37 cases including four observations
on titles containing JSON. The review reopened 29 files, 54
source cells, 13 headings and the M38 and M42 history. Nine
timing samples reached 32,767 characters. Ruff, format and
diff passed. No Office, model, database or business evaluation.
See [the repair checks](../progress.md#m0-02r1921--inspect-each-quoted-key-once).

## EG-06 · Evidence for first-table headings at a1e149e

**CHANGES_REQUESTED** by independent `eg06_structural_check`
for 2e9d68e..a1e149e. **EG06-FC-01 is FIXED_AND_VERIFIED**.
The reviewer ran 36 checks for the original failures, v1/v2
reports, formula boundaries and version pins. Another 11
independent probes covered vertical ranges, merges, missing
caches, links, replay and budgets. Eight value reports matched
the W64 reader byte for byte. Ruff, format and diff passed.

**EG06-SC-01 (W66, P2)**. In `ingest/xlsx_parser.py:574–595`
the value reader obtained results for the first headings.
Lines 478–507 stopped the affected mappings. Lines 670–683
and 730–768 recorded only the later table and body cells.
A stale value in pins!J2:K2 or J3:K3 disappeared from the
evidence. Four array and data table cases in
`local/test_first_band.py` failed. The adjacent F4 connection
retained its current scope.

In `local/test_header_evidence.py` a data table at trim!C3:D3
had an independently readable cache. The HTTP preview,
PostgreSQL order and downloaded draft all omitted it and the
two source blocks. D4 remained unresolved, approval returned
409 APPROVAL_BLOCKED and the original bytes were intact.
Preserve every affected source once in v2 and cite its cache
issue. Keep v1 stable. The review did not repeat a database
upgrade, browser, full regression or business evaluation.
See [the repair and upgrade](../progress.md#eg-06-w66--retain-first-table-formula-evidence).

## M0 · Decimal readings and whole keys at 2e9d68e

**CHANGES_REQUESTED** by independent `m0_interval_check`
on e3d2c17..2e9d68e. T01 had no new blocking finding. The
original R14–16 probes passed. The following cases still
blocked acceptance of T02.

**M0-02R17 (P2)**. At `synthetic/inputs.py:167–197,217–221`
the decimal in `Measured (V): 3.5. Expected (V): 3.5.`
resembled a field path. A square-bracketed reading also caused
a false refusal. Both entry points refused the M31-r1 note.
At e3d2c17 the exact text survived at E01 logic!B4.
The reviewer counted 192 refusals among 432 positive cases.
Test signed, compact and bracketed readings alongside qualified
numeric field paths.

**M0-02R18 (P2)**. At lines 97–102, 178–179, 217–229 and
249–258 a quote or opening brace before a path resembled prose.
A spaced dot in `{"CorrectAnswer[0] . value": "LEVEL-A.1"}`
hid the field. Both loading and rendering admitted the label.
Escaped subscripts in JSON also reached the workbook. Check
the whole key, including its decoded string quotes. The reviewer's
15,092 combinations had 1,400 errors. The 7,392 unquoted
controls and 5,145 horizontal spacing checks passed.

In an isolated copy the reviewer used `python -B -m pytest -p
no:cacheprovider --tb=short -q` on test_anchor_integrity
(309 passed in 83.90 s) and related tests (196 passed in
59.03 s, two PostgreSQL cases excluded). The fixtures command
and `diff -qr` matched all 29 files. The review checked 54
source locations, 13 revision headings, both M38 submissions,
M42 history, 63 rejected retries, long paths and the earlier
interval controls. Ruff, format and diff passed. The reviewer
did not run Office, a database, a model or split evaluation.
See [the reproductions and repair](../progress.md#m0-02r1718--keep-readings-and-check-complete-quoted-keys).

## EG-06 · Structural formula ownership at e3d2c17

**CHANGES_REQUESTED** by independent `eg06_formula_check`
on 0a0fc04..e3d2c17. **EG06-JW-01 and JW-02 are
FIXED_AND_VERIFIED**. The downloaded draft had 454 evidence
rows. D11 survived only as unresolved text and context at
[0, 17). Empty, invalid and whitespace Boolean payloads got
422 before a generation was created. An absent value remained
missing and an explicit false in B4 survived signature.

The reviewer ran the prior reproductions, formula boundaries,
policy version and earlier report controls (24 passed in
49.76 s) and 29 native checks. Ruff, format and diff passed.
In a separate local PostgreSQL database, `python -PBu
upgrade/run24.py "$PWD/upgrade/check"` reproduced v23 to v24.
The first signature returned WORKBOOK_POLICY_CHANGED. Reusing
the original bytes gave IDENTITY_CONFLICT. Corrected inputs
signed in generation two. Earlier evidence, draft, receipt
and v5 export remained intact.

**EG06-FC-01 (W65, P2)**. At `ingest/xlsx_parser.py:666–668`
the structure reader cleared the ownership map. Header mapping
at 506 and 697–705 then trusted an apparent literal. An array
in C3:D3 with D3 cached as Signed by made trim!D4 CURRENT.
Scope followers and data followers at 754–768 also reproduced.
`pytest -p no:cacheprovider -q local/test_adjacent.py -s`
passed 32 and failed six on e3d2c17. All six failures reproduced
on 0a0fc04. This affected structure and provenance. The report
remained incomplete with no assertions. The v2 and two HTTP
controls passed. Preserve range ownership in both readers and
test each region without adding cache metadata to v1.
See the [repair evidence](../progress.md#eg-06-w65--preserve-formula-ownership-in-structural-reports).
The review excluded browser, performance, full regression,
model execution and split evaluation.

## M0 · Intervals and spaced paths at 0a0fc04

**CHANGES_REQUESTED** by `m0_enclosed_check` for
cd41456..0a0fc04. T01 had no new blocking issue. R11–13
reproductions passed, as did 287 anchor checks, 49 public
probes, 29 byte comparisons, 1,440 reserved and 720 ordinary
controls. The reviewer verified 54 source positions, 13
revision headings, M38 submissions, M42 history and retained
file identity after rejected retries. The first broader run
had 195 passes and two database setup errors, with the review
demo checked separately. The independent non-database group
passed 196, with two database cases left for the integrating
run. Ruff, format and diff checks passed. No model, external
service, Office GUI or held-out business evaluation was used.

**M0-02R14 (P2)**. At `synthetic/inputs.py:97,102,218–224`,
a closing parenthesis inside a quoted half-open interval
ended an outer group. In `interval_cases.py` both entry points
accepted `(input["answer"]["[09:00,10:00)"] = LEVEL-A.1)`.
E01 logic!B4 retained the annotation. The reviewer found
81 missed paths in 720 combinations. Recognize the whole
quoted index before enclosing punctuation.

**M0-02R15 (P2)**. Lines 192–195,202–204 treated a spaced
dot as a full stop even after an index. `review_cases.py`
reproduced an assignment to `input [ 0 ] . Expected (℃)`
in the sheet. The catalog key was rejected. Preserve the
adjacent path, and allow ordinary prose followed by a reading.

**M0-02R16 (P2)**. Lines 108–110,148–151 rejected a nonbreaking
space before a unit or reading, including a working header
and title from cd41456. A regular note survived. Accept single
line horizontal spacing without removing meaningful breaks.
All three findings are confirmed. See [the repair and native controls](../progress.md#m0-02r1416--preserve-intervals-and-spaced-paths).

## EG-06 · Joint review of formula boundaries at cd41456

Independent `eg_joint_wrapped_review` compared the branch with
452cc2a. Nine repository controls, one Chromium keyboard check
and four mixed PostgreSQL and HTTP probes passed. Those probes
included prior interpretation replay, shared assertion and fact
keys, v1–v5 evidence checks and corrected knowledge publication.
The review was interrupted before its final disposition.
These confirmed findings require a new review.

**EG06-JW-01 (W64, P2)**. At `ingest/xlsx_parser.py:384–414`,
a formula in trim!C8 with an empty result could join a later
table. The same formula at C9 could disprove its caption.
In five originals the historical signer in D11 became current.
The stored draft and downloaded workbook showed a current
source, fact and assertion for that signer. The formula blocked
approval. No incorrect signature was observed. Test ownership,
cached and uncached values, preview and strict recheck. Require
the original signer as unresolved evidence only.

**EG06-JW-02 (W64, P3)**. `ingest/xlsx_native.py:330–365`
distinguishes an explicitly empty Boolean from an absent
value element. Plan T03 omitted that distinction. A trim!C4
without a value element remained MISSING and an otherwise
valid order could sign. The empty element was rejected.
Clarify and test both, preserving false and zero as literals.

Reproductions from `local/nativecheck.py` and `local/test_joint.py`
used the real loopback service and a temporary PostgreSQL schema.
See the [repair evidence](../progress.md#eg-06-w64--keep-formula-outputs-from-joining-tables).

### EG-06 · W62 and W63 approval at 9de7e5a

**APPROVED** by independent `eg06_inner_wrap_review`. W62
and EG06-V22-01 (W63), both P1, are fixed and verified.
In `ingest/xlsx_parser.py:377–420` normalization applies to
detecting another table. The first table at lines 495–511
still needs the exact label. Source text and unresolved
spans survive at 526–541 and 640–669. First signatures
check originals at 110–138 and `workflow/stages.py:181–193`.
Replay at `api/review.py:206–219` keeps the terminal receipt.

In a fresh archive with isolated PostgreSQL the reviewer ran
`python -B -m pytest -p no:cacheprovider -q --tb=short
test_review22_refined.py test_output_adjacent.py -s` (18 passed).
Two new uploads got 409 WORKBOOK_POLICY_CHANGED.
`python -PBu upgrade/run23.py "$PWD/replay"` ran both
versions in sequence. Both old pending decisions refused
signature. Three unchanged replacements gave IDENTITY_CONFLICT.
Corrections signed in generation two. Old evidence, receipt
and v5 bytes matched, including file digest
`10a32273aed30dc7c12369a7ecfdcb7693745d039b5f1fa13bf9e1b0dedd16d6`.

The independent `test_independent_innerwrap.py` covered adjacent
tables, mixed labels, whitespace, punctuation, long cells, zero,
false, scopes, spans, HTTP signature and a stale ingest version.
The first run (18 pass, one failure) overwrote a mandatory
signer in a positive control. Keeping that rejection and adding
prose after the intact signer gave 19 passes and exact replay.
Focused tests in test_link_groups, test_native_order_policy and
test_xlsx_parser had 23 passes (168 deselected). The diff check
passed. Isolated scope words without supporting layout still
need author judgment. This review did not cover full regression,
browser, performance or concurrent load.

## M0 · Enclosed assignments and unit context at cd41456

**CHANGES_REQUESTED** by `m0_index_units_review` for
`9de7e5a..cd41456` and T01–02 since 40ef44c. R9 and R10
passed their original controls. The independent archive passed
251 anchor tests (49.29 s), 130 related tests (17.36 s), Ruff,
format, diff and 29 file comparisons. The reviewer verified
54 source positions, 13 headings, both M38 submissions and
M42 history. Failed retries retained 37 file sets. The 1,440
negative and 720 positive direct checks and nine scaling controls
passed. No evidence of contamination in the original pack.

**M0-02R11 (P2, confirmed)**. In `synthetic/inputs.py:206–212`
a bare separator split an inner assignment at the colon in
`(input["answer"]["09:00"] = LEVEL-A.1)`. The re-pinned
fixture loaded and reached E01 logic!B4. Nine of 15 private
`enclosed.py` controls failed. Check the full adjacent field
at every level while retaining ordinary time keys.

**M0-02R12 (P2, confirmed)**. Lines 102–105, 128–141 and
193–196 refused five legitimate `units.py` cases, including
`Expected (℃)` and signed powers in notes, titles and headers.
Check both spellings of degrees and powers. Reopen the sheet
and document without applying a unit conversion.

**M0-02R13 (P2, confirmed)**. Lines 125–142 and 188–195 lost
the index context. The reviewer verified that an assignment
to `input["Expected (°C)"]["09:00"]` reached logic!B4 while
the key `Expected (°C)["M31-r1"]` reached ConfigAttributes!C7:D7
and the first DOCX table. The opposite forms were refused.
Check the complete field under both entry points and preserve
a standalone reading. See [the reproduction and repair](../progress.md#m0-02r1113--check-enclosed-assignments).

No Office UI, database, external services, model or held-out
business evaluation was part of this review.

## M0 · Quoted indexes and units at 6ae5a3c

**CHANGES_REQUESTED**. Independent `m0_qualified_review` reviewed
`76f0e33..6ae5a3c` and the T01–02 changes since `40ef44c`. The
original R7–8 and earlier controls passed (21 and 18). The
reviewer confirmed 229 anchor tests in 64.90 s, 127 related
tests in 22.40 s and all 29 original files. Native inspection
verified 54 cells and 13 revision headings, two M38 submissions
and the M42 parent selection. Eight failed retries preserved
file identities, hashes and timestamps. Seven path forms at
three lengths through 32 KiB showed no apparent superlinear
growth. No contamination of the supplied fixtures was observed.

**M0-02R9 (P2, confirmed)**. In `synthetic/inputs.py:93,153–191`
a colon or equals sign in the index split an assignment too
early. Recomputing the synthetic manifest allowed
`input["answer"]["09:00"] = LEVEL-A.1` through both public entry
points into E01 logic!B4. Brackets inside a quoted index also
broke the adjacent path. Keep the complete quoted member while
checking the assignment and retain checks inside qualifiers.
Test ordinary time keys, multiple assignments and literal labels
in a previous sentence.

**M0-02R10 (P2, confirmed)**. At lines 94, 126–130 and 175–179
the check for a unit admitted only a word. The earlier loader
at `76f0e33` retained `Expected (°C)` and the reading in D3:D4
and the corresponding note and DOCX title. The new one refused
them, as well as percentages and m/s. Keep common unit syntax
distinct from a numbered order qualifier and reopen the files.

The review used private `pairs.py`, `structured.py`,
`adjacent.py`, `extra.py`, `prior_public.py`, `readback.py` and
`validpaths.py` in an isolated candidate. No business evaluation,
office UI, database or model was needed. See [the recheck](../progress.md#m0-02r910--check-qualified-assignments-and-units).

## EG-06 · Wrapped tokens at 76f0e33

**CHANGES_REQUESTED**. Independent `eg06_boundary_v22_review`
reviewed `8e207a7..76f0e33` against T03, T11–T14 and the native
workbook contract. An isolated PostgreSQL replay of the three
padded v21 records passed, including both pending signatures,
three identity conflicts and three corrected generations. The
reviewer confirmed W59–61. In separate groups, 16 output and
scope controls, 36 focused checks and eight adjacent cases passed.
A sparse D5 appeared in a draft with 22 issues and zero choices.
The first placement of the upgrade probe triggered its own path
guard. The reviewer moved the driver into a separate directory
and checked the origin of both imports before the replay.

**EG06-V22-01 (W63, P1, confirmed)**. In
`src/busconfig/ingest/xlsx_parser.py:377–380,395–418` the
second caption check used a space at each line break. D9
`HISTORICAL_\nREFERENCE` no longer matched. With a blank link in
C8, D11 became current evidence for `Signed by`. PostgreSQL and
HTTP accepted the signature and its replay, validation hash
`614e485c60678216cf8c1f20d9f3b720ffa4facc32717d43275c80acb4972eff`.
A pending v21 order could also receive its first signature under
v22. The reviewer's `test_review22.py` had four failures and five
passes in 13.96 s. This included a second planned table without
a link and a word split inside a header. Three first-table
controls retained strict mapping. Ignore whitespace in the
whole-cell comparison used to stop extraction, preserve source
spans and verify both the current and historical API paths.

See [the regression and upgrade results](../progress.md#eg-06-w63--recognize-wrapped-words-in-later-tables).

## EG-01 · Altered file after a partial summary at 8e207a7

**CHANGES_REQUESTED**. Independent review of 8e207a7 confirmed
RK01–06. In the isolated copy the reviewer compared 15 modules
at four earlier Git revisions and the seven candidate files.
Ruff, formatting and the change checks passed. In four groups
with `python -B -m pytest -p no:cacheprovider -q -s --tb=short`
13 passed and one failed. A first selector missed the browser
prefix. An initial private replay probe imported the old module
before changing its version. The reviewer corrected both and
asserted the actual version.

The seven-rule case retained 23 unique keys for 20 original
IDs with three pairs of roles. Chromium showed the correct
source spans in three views without B6. Two names for the
ambiguous property kept 13 links and only the valid operand.
A single wrong owner did not project. Two real operands kept
13 links for 12 IDs. Preview and commit agreed. A stale command
returned 409 and insufficient authority returned 403. Both
signed formats had 13 configurations, 354 evidence rows and
only WAX.1 selected. The stale job and lease were refused.

The reviewer also checked two v4 partial reports through the
queue. With issue support, the 25/26 summary kept 356 evidence
rows and 11 relevant links in v4 and v5. Without it, the 24/25
summary still allowed verification of the original. A v5 job
failed without a new file. Signature requests returned 409.
No full historical environment, load trial or Excel check.

**RK07 (P3)**. In `export/workbook.py:100–110,125–127` the
earlier projection could prevent the mismatch check in
`export/integrity.py:180–182`. A supplement without the
projected socket ID in the summary still had complete problem
evidence. v5 verified intact. Changing A6 or duplicating a
selected row and supplying a fresh digest incorrectly gave
`UNKNOWN_EVIDENCE` from v4. The original digest still gave
`MANIFEST_MISMATCH`. No altered file passed. Preserve the
file diagnosis after a successful comparison, including a
duplicate selection, without accepting any additional bytes.
See [the recheck](../progress.md#eg-01-rk07--diagnose-altered-supplementary-workbooks).

## M0 · Structured assignments at d8eb549

**CHANGES_REQUESTED**. The reviewer checked 8e74525 through
d8eb549. The 61 earlier examples agreed at load and render.
There were 46 rejections and 15 positive controls. The isolated
subprocess used a changed copy of an order and could not import
the evaluator. Adding even an empty evaluator module failed
the isolation assertion before writing. Both the child and
ordinary renderings matched the 29 files. The reviewer ran
197 anchors in 110.37 s and 107 related tests in 32.38 s.
Four long text cases retained their engineering content and
refused a final assignment. Six invalid inputs preserved the
existing pack.

The following confirmed findings came from 21 new, re-pinned
synthetic probes, with ten unwanted acceptances. There was no
observed leak in the delivered inputs. No database, held-out
measurements, live model or downstream approval was involved.

**M0-02R7 (P2)**. In `synthetic/inputs.py:83–91,121–131` a
field as a key could be forbidden yet accepted as the left side
of an assignment with a subscript, qualification or annotation.
The text of `input["answer"] = LEVEL-A.1`,
`outcome.acceptable_plans[0].F-LEVEL = LEVEL-A.1` or
`CorrectAnswer (M31-r1): LEVEL-A.1` survived both entry points
and appeared in E01 logic!B4. Check the trailing field before
each assignment and its individual components. Keep ordinary
instructions and references in an earlier sentence.

**M0-02R8 (P2)**. At `synthetic/inputs.py:49–69,85–118`, reserved
whole names such as Expected and GoldStandard were considered
only for the entire input. In their own line or path component
they reached logic!D3 with the answer in D4, ConfigAttributes
C7:D7 or the first DOCX function heading. Apply the same checks
to each independent field and open the native results. Keep
the uppercase identifier, units and normal expectations.

See [the follow-up](../progress.md#m0-02r78--qualified-names-and-assignments).

## EG-06 · Range outputs and a linked separator at 8e74525

**CHANGES_REQUESTED**. The independent review of 53861b2 to
8e74525 confirmed W56–58. It found two related failures. I
reproduced both and found W61 and W62 while checking the repair.

**W59 (EG06-V21-01, P2)**. In
`ingest/xlsx_native.py:628–636,710,752–759` a merged follower
was protected only when populated. For C4:D4 as both the
formula output and the merge, D4 with an empty Boolean cache
then became a numeric merged placeholder in
`ingest/xlsx_parser.py:515–527`. The stored draft recorded n/null.
Reject a merge that discards an owned output even without its
own expression. Test linked and unlinked outputs, no value,
an empty element and false.

**W60 (EG06-V21-02, P2)**. In `ingest/xlsx_native.py:544–565,757`
and `ingest/xlsx_parser.py:515–517,584–600`, D5 as the only
cell below D4 inside an array was omitted when its Boolean cache
was empty. Seven blocks instead of 14 reached the database and
the draft omitted D5. A link or cached zero brought the row back.
Use the validated owner map in both grid checks and extraction.
Test missing physical followers, hidden rows, the cross product
budget and data tables too.

The reviewer used an isolated copy with
`python -B -m pytest -p no:cacheprovider -q --tb=short` and
separate temporary directories. The original group passed 27
in 97.01 s and shared string and version controls passed nine
in 5.67 s. Native probes had five failures and three passes
in 9.46 s. HTTP and PostgreSQL probes had two failures and one
pass in 102.53 s. Both defective inputs still blocked signature.
Their drafts had 19 and 16 issues and zero selections. The
replacement control retained a signature on a failed upload,
allowed the same key after correction and retained the old
receipt after advancing to generation two. This review used
a simulated earlier type reading and did not rerun a browser,
the whole suite or concurrent clients.

**W61 (P1)**. At `ingest/xlsx_parser.py:342–366` the presence of
any grid row counted as continuity. A link on an otherwise blank
C8 or C9 of trim concealed a second scope in D9. The D11 text
`historical desk` became a KNOWN current signatory. A real HTTP
approval succeeded. Extending the grid for W60 alone brought
the same scope error to sparse arrays, though formula issues
prevented their approval. Changing the parsing decision alone
still allowed a first signature on an earlier report through
`workflow/stages.py:180–190`. Respect the original separation,
including slash and whitespace blanks. Use the same boundary
on the original file for a first signature and test it against
the old service. Recheck real zero and false as content.

**W62 (P1)**. In the same function, equality with an exact
caption also determined where extraction should stop. An
additional trailing space in `HISTORICAL_REFERENCE` made the
second signatory eligible again, even with the W61 gap fix.
D11 was current and the synthetic service signed it. Leading,
line-end and full-width whitespace also affected the preview.
Compare the displayed words conservatively at a possible later
boundary. Keep exact matching for accepting the first table,
retain source text and test both live and earlier first approval.

See [the repair and upgrade runs](../progress.md#eg-06-w5962--range-outputs-and-table-boundaries).

## EG-01 · Scalar eligibility and legacy reports at 53861b2

**CHANGES_REQUESTED**. The reviewer checked a8bd753 through
53861b2, in particular 8c67060 to 3567cbc and 35f31c7 to 53861b2.
P03–05, RK01 and RK02 passed their probes. RK03 and RK04 passed
the original triggers but had the following adjacent failure.

**RK05 · P2 confirmed**. At `review/issue_references.py:43–59,92–99`,
`api/views.py:52–75` and `export/evidence.py:519–537`, a condition
mentioned Fitted. Four devices had that property. Its sibling
socket caused activation. Only socket was projected. Naming the
rule after the apparent projection at trim B7 turned 11 IDs into
12 links on a signed exclusion. The B6 version linked correctly
but the report still added a fact. Naming a second rule after
the B6 assertion produced 15 links for 13 IDs. The API and
three browser pages displayed the unrelated B6. A single
count_once on F-TAG also failed the review because only F-CALL
can supply it. Apply the same native support and scope checks
as `validation/constraints.py:27–63` to both the issue and the
full evidence table. Preserve the signed exclusion. Verify
the linked rows, counts and same-name positive controls.

**RK06 · P2 confirmed**. A supplementary draft omitted one rule
source from its summary, retaining 26 of 27 IDs and complete
issue support. The original v4 writer produced a readable
83,634-byte workbook. In `export/workbook.py:100–108` the v5
constructor failed with UNKNOWN_EVIDENCE before trying v4.
The failure came through `export/report.py:86` and
`export/evidence.py:86,124`. Check the original issues and
allow exact earlier reconstructions. Reject unsupported new
claims and modified files even with an updated digest.

The reviewer used real PostgreSQL, HTTP, Chromium and queued
and direct exports. Signatures stayed blocked for the three
counterexamples. Positive and negative role controls included
403, 409 and preview matching commit. Signed v1–5 books each
had 13 configurations, 354 evidence rows, no issues and only
WAX.1 selected. The reviewer compared 15 historical modules
with Git and ran them in a current service. Legacy queues and
retained downloads behaved as expected. The two review groups
had four passes and five new failures, then eight passes and
two new failures. The initial browser sandbox limitation was
resolved by repeating that group with local Chromium access.
No full historical deployments or held-out measurements.
See [the follow-up](../progress.md#eg-01-rk0506--eligible-rule-inputs-and-partial-reports).

## M0 · Authored annotation boundaries at 35f31c7

**CHANGES_REQUESTED**. The reviewer checked cf36c81 through
35f31c7 and repeated the M0-02R1 and R2 triggers with both
entry points. All four were rejected. Re-rendering six rejected
updates left the 29 files unchanged. The evaluator-free input
copy reproduced all 29 files. Of the other checks 145 anchors
and 196 related tests passed. Two additional database cases
could not start without a test URL. The reviewer repeated the
group without those two. They are included in the linked
worktree regression. The reviewer verified M32–34 values,
M38 submissions, M42 history, 13 DOCX headings and M0-PERF-01.
IV512 and XFD1048576 allocated 262 and 16,390 cells respectively.
Both reopened with their original coordinates and widths.

- **M0-02R3 · P2 confirmed**. At `synthetic/inputs.py:101–128`,
  adding whitespace to an evaluator path let it reach C7 in
  ConfigAttributes and B4 in E01 logic. Check path segments
  inside text in both keys and values.
- **M0-02R4 · P2 confirmed**. At `synthetic/inputs.py:70–128`,
  qualified keys, multi-line headings, bracketed suffixes and
  tabbed assignments admitted a reserved field. It appeared
  in D3 above a revision, in C7 beside it, or in the first
  function heading. Check at field boundaries in both entry
  points and keep ordinary instructions.
- **M0-02R5 · P3 confirmed**. At `synthetic/inputs.py:73–98`,
  the prefix plan inside planetary caused both entry points
  to reject a ratio. Require a complete name.
- **M0-TEST-01 · P3 confirmed test gap**. At
  `tests/acceptance/test_anchor_integrity.py:348–365`, an
  inherited import path allowed the child to see the outer
  evaluator. The renderer worked without it. Make the test
  exercise and verify the isolated environment directly.
- **M0-02R6 · P2 confirmed in self-review**. In the first
  R4 repair, `synthetic/inputs.py:102–112` recognized compound
  names but missed a single field in `input.answer` and
  `Revision` followed by an Answer line. C7 and D3 displayed
  the labels alongside a revision. Cover structural delimiters,
  preserve normal words in prose and compare both outputs.

These were newly pinned synthetic mutations. No leak was observed
in the committed pack. See the
[reproductions and regression](../progress.md#m0-02r36--authored-annotation-boundaries).

## EG-06 · Formula outputs at cf36c81

**CHANGES_REQUESTED**. The independent reviewer examined
3567cbc through cf36c81 and used 9ae0dd3 as the earlier writer.
The first attempt at using 3567cbc as that writer failed the v4
version check because it already produced v5. The reviewer
retained the check, then exercised 9ae0dd3 and cf36c81 against
a single PostgreSQL schema and file store with real HTTP.
The old signed receipt and v4 download survived replacement.
Both pending first signatures failed, malformed replacements
returned 422 and all three repaired orders selected only
LEVEL-A.1. The fourth order preserved the three cache types and
the original evidence. All 90 native and style cases and 16
earlier controls passed. W52–55 were verified for their original
triggers including the W55 positive and negative controls.

- **W56 · EG06-V20-01 · P2 confirmed**. At
  `ingest/xlsx_native.py:341–362,688–707,743–746`, C4 owned
  an array or data table extending to D4. The native reader
  treated a Boolean with an empty value element in D4 as an
  invalid literal. Removing that element preserved the missing
  value and blocked signing. The same four cases failed on v19
  and v20, with and without a link. With the element present,
  HTTP returned 422 and left generation zero. On v19 another
  four failures involved the already corrected type loss.
  Respect the checked owner and retain the controls for invalid
  and unowned Boolean data.
- **W57 · EG06-V20-02 · P3 confirmed internally**. At
  `persistence/history.py:91–123`, reassigning a missing cache
  claim to known false normally failed. When B4 also had a
  display change, adding its ID to the D4 assertion allowed the
  alteration through `History.changed_reading`. Replacing its
  ID or omitting the assertion also passed with no display
  change. The reviewer used validated parse results and the
  real database. Web intake reconstructs the result from raw
  bytes. No external acceptance or erroneous signature was
  demonstrated. Check all claims tied to the restored type.

**W58 · P2 confirmed in self-review of the W56 candidate**.
At `ingest/xlsx_native.py:341–366`, extending the empty-cache
exception to every owned position also accepted four missing
shared-string indices in a 280-case comparison. No invented
value or approval was observed. Require the index even when an
array or data table owns the cell. Compare identical source
bytes before and after the policy change.

That independent review did not run the whole suite, a browser, model or
held-out evaluation. See the [repair evidence](../progress.md#eg-06-w5658--formula-outputs-and-stored-claims).

## EG-01 · Inventory of condition operands

**RK04 · P2 confirmed in self-review** of the RK01–03 candidate.
In `export/evidence.py:519–530`, a rule named after the projected
ID of steady_supply added a RULE_FACT to Match Evidence. Only
socket was registered. The issue linked just the rule and had
the correct source cells. The extra row falsely implied that
the supply was evaluated in that scope. A nested condition on
both paths supplied a positive control. A blanket removal of
projected facts would lose a real citation there.

Check the complete inventory as well as the issue links and the
browser. See [the repair and compatibility tests](../progress.md#eg-01-rk04--inventory-of-condition-operands).

## M0 · Input isolation at 8c67060

**CHANGES_REQUESTED** for T02 and M0. The independent reviewer
confirmed the four original reproductions were fixed. The range
was 40ef44c through ce81929 to 8c67060, with 556b6a9 as the
earlier producer of contract data. The seven relevant files
had not changed between 40ef44c and 9ae0dd3. In an isolated
archive, 221 tests passed in 63.01 s, including 96 anchors.

**APPROVED for M0-01, 03 and 04**. The earlier producer's 8,200
finite floats round-tripped bit for bit, including signed zeros
and subnormal values. The decision and assertion digest remained
`sha256:b07397e434915a01f85d0dbac662606928c3dee4e2a97f9aa7f88619a450f17d`.
The reviewer checked mixed nested values, a 512-bit integer,
four contract examples from each version and fresh report
binding. Twelve changes affecting just one member of a pair
were rejected. Renaming a whole development family remained
valid. AA, ZZ, AAA and XFD retained their scope and position.
The CLI ran without the evaluator package. All 29 files matched
the committed pack. Checks covered 74 order positions, 18 headers,
the rejected M38 duplicate and M42 history.

**M0-02R1 · P2 confirmed**. At `synthetic/inputs.py:88–101` and
`synthetic/renderers/fixtures.py:137–150,241–246`, a catalog
field key containing an evaluator path reached ConfigAttributes
C7 alongside LEVEL-A.1 in D7. The loader checked paths in string
values alone. Check keys too, with either path separator.

**M0-02R2 · P2 confirmed**. At `synthetic/inputs.py:68–101` and
`synthetic/renderers/fixtures.py:112–128,233–240`, 81 spellings
of registered labels were refused but separate authored inputs
admitted CorrectAnswer as an E01 scope, GroundTruthSelection as
a header and a CorrectAnswer assignment in the first DOCX
function heading. Validate the three scopes and dynamic headings.
Check both loading and rendering before publishing any files.

**M0-PERF-01 · P3 measured risk**. At
`synthetic/renderers/fixtures.py:49–57,129`, fitting a sparse
sheet through IV512 created 131,072 cells. Calculate widths from
written cells. The reviewer did not try the maximum rectangle or
observe a memory failure.

These were synthetic mutations with newly pinned hashes. The
existing pack did not contain the added labels. The reviewer
did not exercise external CI, Office rendering, a model, a live
database or any held-out business cases. See the
[follow-up](../progress.md#m0-02r--native-headings-and-sparse-sheets).

## EG-06 · Linked native ranges at 9ae0dd3

**CHANGES_REQUESTED** after an independent review of 8935b72
through 9ae0dd3. W49–51 passed. The reviewer saw six failures
among the 15 earlier boundary cases, and three failures among
six coordinate cases. Fifty v19 checks passed. With a shared
test database, an earlier draft with 17 issues retained its
evidence. First approval and partial replacement were refused.
Full replacement gave the seven real fields, a new generation
and a signed LEVEL-A.1 decision without issues. Three of five
nearby approval controls passed the gate as intended. The other
two remained blocked. Twelve title and scope checks and 14
coordinate checks passed.

New probe results on v19 were eight passes and eight failures.

- **W54 · EG06-V19-01 · P1 confirmed**. In
  `ingest/xlsx_native.py:625–661,820–845` and
  `ingest/xlsx_parser.py:462–471`, split the C4:D4 merge
  from A2:D2 into two merge collections. A link on the blank
  trim!D4 pointed to “trim desk”. On identical bytes, v18 found
  a missing value and F-BEACON needed evidence. v19 recorded a
  known signature and excluded F-BEACON. HTTP approval succeeded.
  The original SHA-256 was
  `ef85cef491e492605aaaf75263572003d2628fe42d7d60685b7394cf69ab29b4`.
  Hold integration and measurement until this is fixed.
- **W52 · EG06-V19-02 · P2 confirmed**. In
  `ingest/xlsx_native.py:822–845` and
  `ingest/xlsx_parser.py:551–554`, a separate hyperlink group
  for A4 hid the earlier C8 link. The trim evidence lost four
  cells. With a conditional color at C8, preview was complete
  with no issues, then validation refused the workbook. Without
  the mark, the incomplete inventory could pass approval.
- **W53 · EG06-V19-03 · P3 confirmed**. In
  `ingest/xlsx_parser.py:462–493`, removing a link target with
  a null assignment also reset the stored type of an uncached
  formula. Boolean, string and date caches looked numeric.
  The value remained missing.

Validate collection ownership before interpreting links, reconcile
the effective positions, and keep absent caches typed. Recheck
the prior reader, historical evidence, the new generation and both
approval paths. See the [repair evidence](../progress.md#eg-06-w5255--links-and-inherited-display).

## EG-01 · Condition citations at a8bd753

**CHANGES_REQUESTED** for T13–14. A fresh reviewer compared
a73cd7b with a8bd753. P03–05 passed. The two rejected parents
remained separate with a common lamp target. Unknown applicability
and a rule question could both name F-CALL. A paired exclusion
identified both owners. The reviewer also checked a same-name
composition, signed and pending exclusions, nine database and HTTP
cases, and two Chrome cases on loopback after a sandbox launch
failure. Original projections from 8daaf89, 0d310e3 and 40ef44c
and the candidate yielded four signed files. All replayed after
supersession, with 13 configuration rows and 354 evidence rows
each. Drafts had 343 evidence rows and seven issues. Older queue
and lease checks passed. These checks used the earlier projection
modules with the test service. They did not run four complete
historical deployments.

- **RK01 · P2 confirmed**. In `export/evidence.py:122–145`,
  `knowledge/rules.py:251–253` and `validation/constraints.py:197–213`,
  a socket rule named after its own supporting assertion or
  projected rule fact had one raw ID serving both purposes. E-313
  survived but E-099 or E-315 did not appear in the issue links.
  Ten raw IDs need eleven links here.
- **RK02 · P3 confirmed**. In `export/workbook.py:100–113` and
  `export/evidence.py:101–106`, the indicator rule named F-LAMP
  allowed a valid WAX.1 file. Duplicating its selected row and
  updating the file digest produced DUPLICATE_EVIDENCE when
  checking the older format. The rejection should identify
  multiple selections. An unrelated edit also lost its diagnostic.
- **RK03 · P2 confirmed**. In `api/views.py:45–79,170–194`, a
  rule named for another assertion or source block linked
  trim!B6 in the API and browser alongside logic!B4. That claim
  was unrelated. Signing remained blocked and direct and queued
  draft bytes matched.

The reviewer reproduced RK01 and RK02 with three failed controls
and six passes, then RK03 and the missing link through HTTP and
the browser. No evidence of changed business decisions. Resolve
roles from the recorded conflict and its condition, test both
directions of the collision, and stop legacy verification at the
oldest possible writer. Recheck with the real queue and earlier
receipts. See the [repair record](../progress.md#eg-01-rk0103--condition-citations).

## M0 · Independent foundation recheck at 40ef44c

**CHANGES_REQUESTED** for T01, T02 and M0 on
`107c8c9..556b6a9..40ef44c`. This review supplements the
historical T01 self-reviews. The reviewer worked from Git
objects with an isolated checkout and synthetic materials.
All 115 T01 cases and all 56 T02 cases passed. The reviewer
ran one of the latter in a smaller copy containing just its two
development references. The same 28 file hashes were obtained
with and without the evaluator package available. The reviewer
also checked four contract examples, 1,000 finite decimal values,
source identity, report binding, the 12 authored outcomes and
a duplicate submission from the M38 workbook. No service, model,
Office session, remote CI or held-out execution was part of this pass.

| ID | Observation at the reviewed version | Correction and required regression |
| --- | --- | --- |
| M0-01 P2 | `domain/contracts.py:40–44,64–67,507–513`, `domain/serialization.py:23–32`. Replacing a known zero with 1e-400 still satisfied the zero's payload hash. A long decimal could also become 1.0. Decimal and Fraction objects could enter a fact as floats. | Check input types recursively before conversion and verify decimal text before discarding its precision. Test old hashes, nested input, Python copies and finite floats. |
| M0-02 P2 | `synthetic/inputs.py:67–109`, `synthetic/renderers/fixtures.py:108–114`. An invented CorrectAnswer column in the development E01 source reached logic!D3:D4 after the author updated the input digest. ExpectedSelection, GoldAnswer and acceptablePlans also passed. | Reject reserved annotations as keys or headers before rendering. Preserve legitimate engineering labels and historical submissions. |
| M0-03 P3 risk | `evals/types.py:97–111`. The loader accepted a renamed family for E01.three-table after the variant and the split file changed together. The committed test separately checks both original pairs. | Verify both known pairs on load and isolate the relabelling test to development references. |
| M0-04 P2 | `synthetic/renderers/fixtures.py:90,108–114`. Adding a historical pins.b to pins.B overwrote current DIAL-A on M32 and reclassified the M36 column. | Check canonical native column coordinates and row references before writing. Reject aliases and out-of-sheet positions and keep legal multi-letter columns. |

The source bundle as committed had none of these added columns
or cross-family moves. These reproductions did not establish an
incorrect downstream approval. Follow the
[numeric checks](../progress.md#m0-01--preserve-numeric-facts-before-hashing)
and the [T02 checks](../progress.md#m0-0204--anchor-identity-and-input-isolation)
before closing M0.

## Earlier gate audit before the M4 freeze

Independent read-only trace at `452cc2a5ee7c019894a19951d3fcc38e4274b442`.
The reviewer located 108 named tests and checked the 28 native anchor
sources, historical M1/M2 artifact digests and workbook receipts.
This was a trace and synthetic probe pass, with no new claim about
model, database, browser or field performance. Changes requested.
Locations below refer to that tree under `src/busconfig`.

| Confirmed ID | Evidence and impact | Required correction and verification |
| --- | --- | --- |
| EG-01a P2 | `orders/native.py:32–38,133–153` and `api/intake.py:130–139` left controller, revision, connector, pin, endpoint and logic columns unmapped in an extended synthetic input. | Version the declared mapping, distinguish repeated pins and replay multiple endpoints under their correct scope. |
| EG-01b P2 | `orders/mica.py:139–145,220–242` had no separate change indicator and revision path. “No change” blocked a full current description. | Test metadata alongside complete text and explicit inheritance without a supplied baseline. |
| EG-01c P2 | The same entry path left five switch columns unmapped. Candidate checks alone did not exercise the source. | Separate physical positions, colors, modes, identifiers and state sequences through actual intake and replay. |
| EG-02 P2 | `knowledge/compiler.py:134–154`, `knowledge/rules.py:83–98` silently accepted six hidden or struck edits to three authoritative sheets into validated snapshots. | Reject ambiguity at the precise native target while keeping untouched content, rich text and inert display controls under test. |
| EG-03 P2 | `workflow/advice.py:44–77`, `workflow/records.py:108–115` lost request settings, latency, usage and validation details on ASSESS. | Record private per-attempt metadata. Test success, failure, retry, missing usage and restart. |
| EG-04 P2 | `api/knowledge.py:105–121` and `ui/templates/knowledge_detail.html:13` lost scope, explanation and target. Four public diagnostic categories used different internal spellings. | Preserve detail and publish a consistent classification with safe corrective guidance. Test E22, model rejection and blocked imports. |
| EG-05 P3 | Plan §5.5 and T10 reused nonempty outputs. Several authoring and setup notes described superseded stages. | Exercise fresh destinations and document current dependencies and historical evidence. |
| EG-06 P1 | At `8935b72` the order path in `ingest/xlsx_parser.py:75–85,469–547` and `orders/native.py:143–164` silently kept the last of two conflicting values and could treat hidden evidence as current. An actual prior service approved a synthetic hidden current statement. | Reject unrepresentable observations, block hidden evidence and new signatures, and test old and new approvals, unfinished runs and clean replacement. |

### EG-02 and EG-04 · Native sources and blocked imports

Independent review of `452cc2a..e0e0792` requested changes. Published
and legacy controls held. The reviewer ran 185 checks plus eight
browser checks, then found 20 failures among 34 additional unit and
CLI probes and seven failures among eight additional HTTP probes.
Three blocked inputs could still be published. Locations refer to
the candidate. Each row below is confirmed P2.

| ID | Trigger and impact | Correction and check |
| --- | --- | --- |
| V1 | `knowledge/authoring.py:117–129` missed default zero column width with all but Rules G overridden. | Check coverage of declared columns. Exercise the remaining hidden column and a complete explicit override. |
| V2 | `knowledge/authoring.py:93–106` dropped Office x14 conditional strike and invalid differential style references. | Read native ranges and styles without evaluating expressions. Check standard, x14 and unrelated ranges. |
| V3 | `knowledge/rules.py:113–127`, `rule_contracts.py:169–233` and `snapshots.py:427–433` lost rule rows on duplicate IDs, invalid owners, paths, types and cardinality conflicts. User text could impersonate the cardinality code. An out-of-range string index also lost its cell. | Carry typed codes and locators from validation, and check string indexes before decoding. Check all implicated targets and spoofed prose via compiler and UI. |
| V4 | `api/knowledge_issues.py:41–48` treated a legitimate `Rules!composition.yaml` as the rule workbook. | Match exact basenames before interpreting sheet names and test the stored document ID. |
| V5 | `knowledge/authoring.py:93–106` and `compiler.py:437` lost all five draft rows on a strike at G3 and hid other diagnostics. | Intersect marked ranges with active rows. Exercise multiple ranges, overlaps, hidden rows, header, unused cells and preserved unaffected assertions. |
| V6 | `knowledge/authoring.py:138–159` and `compiler.py:155–175` dropped duplicate rows including REJECTED, repeated cells or G7 under row 2. | Read native coordinates before scalar selection. Exercise implicit, duplicate and inconsistent coordinates. Additional maintainer tests found four silent acceptances of repeated or mixed value payloads, now covered at the same boundary. |

Repaired after `ff3d726`. All V1–V6 original reproductions
**FIXED_AND_VERIFIED** by independent recheck of
`452cc2a..e462c1b`. The original 42 probes passed, as did 292
additional checks, 22 browser and database checks, clean example bytes
and legacy receipt replay.

New probes at `e462c1b` required changes. Nine failures among 18
unit/CLI probes included six ambiguous approvals. Two of the other
nine were observational mixed-text cases. Six of seven browser probes
showed an empty issue list, publish button, HTTP 201 and one new
database record for invalid input.

| ID | Evidence and impact | Correction and check |
| --- | --- | --- |
| V1b confirmed P2 | `knowledge/authoring.py:171–187` treated negative or nonfinite widths as valid explicit overrides. | Validate defaults and explicit sizes. Exercise zero defaults, positive overrides, invalid widths and heights. |
| V6b confirmed P2 | `knowledge/authoring.py:51–58,251–276` could read only CONFIRMED at Rules!O2 and drop REJECTED from repeated or nested text in a run, shared string or scalar. | Inspect referenced payloads and direct cell contents. Keep valid multi-run text, pronunciation annotations and unused entries. Five more maintainer probes reproduced a nonbinary Boolean, invalid type or string index, and additional content. |
| V7 confirmed P2 | `knowledge/compiler.py:171–174` and `knowledge/authoring.py:275–277` treated Rules!O1 as a valid literal header despite the spreadsheet error type. | Require a literal header before comparing names. Exercise formula, error and literal headers in all three tables and verify HTTP refusal. |
| V8 suggestion P3 | `api/knowledge_issues.py:60–61` mentioned only formatting on an ambiguous cell. | Include safe hints on coordinates, values, headers and dimensions. Verify on an actual receipt. |

V1b, V6b, V7 and V8 **FIXED_AND_VERIFIED** on `671aed2`. All 67
prior probes passed, plus 338 affected checks, 23 browser and
PostgreSQL checks and byte comparison of all three clean outputs.
A new finding required another correction.

**V9 confirmed P2.** In `knowledge/authoring.py:110–121,317–321,361–367`
the dependency removed `x005F_` from shared text. It turned
`x005F_CONFIRMED` into a positive review, also across text runs,
and changed a header and an author's name. The reviewer reproduced
five differences in 18 native controls, including one complete escape
of uncertain intent. Three of six HTTP probes succeeded in publishing
the altered value. Compare visible shared text with the decoded value
before accepting a reference. Test the three affected fields,
unused entries and annotations.

Independent **APPROVED** at `8385381` over `452cc2a`. V9
**FIXED_AND_VERIFIED**. All 24 original V9 controls, 12 new scope
checks, 13 affected UI and receipt checks, one simulated earlier
release, and 308 knowledge and existing probe checks passed. The
three altered inputs had correct targets, no publish action, HTTP
409 and no new database row. Verified clean bytes, signed history
and new-key rejection. V1–V8 including V1b and V6b remain closed.

### EG-03 · Worker comparison evidence

Independent CHANGES_REQUESTED on `e0e0792..ff3d726`. The reviewer
confirmed the two defects in the earlier T10 client affect the new
worker record. Separate offline checks (185), expired-lease checks
(2), PostgreSQL with FastAPI and a restarted CLI (4), and cross-version
resumes from INGEST, ASSESS and PLAN (3) passed. The transport and
clock for the deadline probes were simulated. No live inference by
the reviewer.

| ID | Evidence and impact | Correction and check |
| --- | --- | --- |
| R1 confirmed P2 | `models/client.py:205–209`, `endpoint.py:75,147` charged 515 tokens and one call after four preflight requests with no inference dispatch. At 31 seconds `scripts/check_worker_advice.py:55–59` also reported a call. | Check time after serializing the request. Charge on handoff. Test that the final call is still available, the operator command declines the measurement and the archive validator distinguishes a measured timeout from impossible events. |
| R2 confirmed P2 | `models/client.py:214–231` allowed a proposal decoded at 31 seconds under a 30 second limit. | Time the completed schema decode and response construction. Reject responses at or beyond the deadline while retaining counts from a valid envelope. Test before, at and after. |
| N1 suggestion P3 | `models/endpoint.py:158–178` ignored apparent counts accompanying a refusal. | Document that an invalid envelope supplies no trustworthy usage. Compare refusals, bad usage and well-formed truncation. |

R1, R2 and N1 **FIXED_AND_VERIFIED** on `a96d058`. Independent
recheck passed the original 13 probes, 258 related tests, three
database controls, 16 serialization and decode boundaries and five
preflight and budget controls. Two extra checks exposed contradictory
measurements accepted by both capture and gate validation, even with
the current code hash and regenerated record hash and summary. These
were synthetic mutations in memory. The pinned historical results
were unchanged.

| ID | Evidence and impact | Correction and check |
| --- | --- | --- |
| R3 confirmed P2 | `evals/runners/model_results.py:186–195,507–519` admitted live evidence composed only of invalid envelopes with positive counts in the link stage. | Reject any reported counters, including zero, without a trustworthy response. Check single counters, both, no counters and correct rejection of insufficient live coverage. |
| R4 confirmed P2 | `model_results.py:382–398` accepted VALID_PROPOSAL at 121 seconds under a 120 second limit, changing useful comparison count from zero to one. | Check the client interval even when total wall time fits. Test rounded boundaries, late schema and semantic outcomes, truncation and reported usage on a late timeout. |

R3 and R4 **FIXED_AND_VERIFIED** at `0bd8171`. The reviewer ran
eight controls including historical artifact verification, 46 new
checks and 279 affected tests. Further full client output probes
uncovered two confirmed P2 producer issues. With a substituted
transport and clock on the E01 development input, both archive
readers rejected four of six genuine client records. Only the old
reader at `a96d058` admitted all six.

| ID | Evidence and impact | Correction and check |
| --- | --- | --- |
| R5 | `models/client.py:205–216,247–249,271–272` retained provider counts when HTTP close failed. An unavailable attempt caused capture rejection, even after recovery. | Accept the reply only on clean context exit. Retain the dispatch reservation. Test repeated close failures, retry success and connection failure. |
| R6 | `models/client.py:217–222,254–255` detected truncation or token mismatch just before the deadline but measured again after it. The strict reader rejected that terminal status. | Use one sample to decide and measure early terminal errors. Check before, at and after expiry, and keep separate decode timing for complete responses. |

Cumulative independent **APPROVED** at `a8ca331` over `e0e0792`.
R5/R6 **FIXED_AND_VERIFIED**. All six original full client records
passed both readers. Four lower-level and nine new record and timing
checks plus 75 prior controls passed (94 total), as did 287 affected
tests. The terminal time remained 119,999 ms and close failures
had no provider counts. Reused the earlier PostgreSQL and HTTP evidence.
The final recheck used a controlled clock and transport. R1–R4 and N1
remain closed.

### EG-01 · Review authority and residual rows at 234bf45

Independent review of `a8ca331..234bf45` confirmed the preceding
J and K corrections. Two additional P2 findings led to
CHANGES_REQUESTED. A stale approval was refused in the old code.
The draft export retained all four original cells.

| Confirmed ID | Evidence and impact | Required correction and verification |
| --- | --- | --- |
| L01 P2 | `api/views.py:43–61,154–155,196–197` and `review/service.py:31–50,149–165` checked the link marker only. A changed alias reviewer or owner still left a draft ready for approval. After signing, reconfirming an old mechanism returned 200 and invalidated the approval. | Check the ledger before displaying editability, previewing or accepting changes. Retain the earlier receipt and generation. Exercise a full replacement and retry. |
| L02 P2 | `api/views.py:63–90,129–141` and `ui/templates/decision.html:23–29` exposed IDs without original name and location for an unassigned row. Two identical labels had no online route to pins!A4/B4 and A5/B5. | Link the original clauses to their issue IDs and cells. Check a missing or unknown owner, repeated names, multiple spans and scope with the API and a browser. |

See [the local correction](../progress.md#eg-01-l01l02--actions-and-unassigned-rows).
Repeat independent review on the corrected branch.

### EG-01 · Checkpoint authority and non-demand rows at d6463f2

The `a8ca331..d6463f2` reviewer verified L01 and L02 on eleven
HTTP and Chromium checks. Full replacement, old approval replay,
new signature and download also worked. The reviewer isolated two
further problems in ten additional synthetic checks. Overall 18
passed and three failed. Verdict CHANGES_REQUESTED.

| Confirmed ID | Evidence and impact | Required correction and verification |
| --- | --- | --- |
| M01 P2 | `workflow/jobs.py:25–46,215,278` omitted the registry. After INGEST or PLAN, changing the owner or reviewer left the version unchanged. `workflow/stages.py:219–229,288–323` reused the old order. `runner.py:113–128` replaced an approved decision with an unreviewable draft. Original approval replay still worked. | Pin the registry digest. Exercise each checkpoint, active attachment, retry, unchanged continuation and replacement. Keep both pointers on failure. |
| M02 P2 | `domain/order_demands.py:290–303,336–345` correctly kept a baseline reference separate from a demand. `api/views.py:45–82` and `ui/templates/decision.html:23–37` could not locate six blocking issues on two unknown rows when there was no residual demand. | Resolve row and span citations by issue ID. Exercise identical baselines, absent descriptions, repeated clauses, working and historical scopes, keyboard links and desktop and narrow screens. |

See [the corrections](../progress.md#eg-01-m01m02--worker-authority-and-row-issues).
Repeat independent review on the combined changes.

### EG-01 · Validation evidence at fe8ef0e

The independent review of `a8ca331..fe8ef0e` repeated the M01 and
M02 triggers, including an authority change inside final publication
and eight baseline findings. The worker rolled back provisional writes
and kept approval replay. The browser reached the correct historical
rows. L01 and selected earlier K and J paths also held. Of 38 distinct
checks, 35 passed and three exposed the same new problem. Verdict
CHANGES_REQUESTED.

| Confirmed ID | Evidence and impact | Required correction and verification |
| --- | --- | --- |
| N01 P2 | `api/views.py:47–85,171–195` limited the source index to intake issues. `validation/order.py:171`, `validation/source_behavior.py:89–118` and `validation/composition.py:173–188` could cite original clauses or assertions after a clean intake. Opposing commands in E4, bilingual E4/E5 conflicts and a dependency opposed by a negative declaration all blocked approval correctly. On both decision and function pages the blockers had no source links. | Use the displayed issues and the pinned source ledger. Verify exact spans, row identity, historical replay and keyboard access. Do not infer rows from matching labels or add demands. |

See [the correction and real browser checks](../progress.md#eg-01-n01--locate-validation-evidence).
Repeat independent review on the combined changes.

### EG-06 · Scope anchors and redirected links at 40ef44c

**CHANGES_REQUESTED** on `8935b72..40ef44c`. The reviewer
verified W45–48, including the 16 earlier counterexamples.
The review covered 46 passing cases and exercised two v17 to
v18 upgrades with fresh schemas. Original K2 and C8 decisions,
fresh signatures, explicit replacement, new drafts, historical
approvals, corrections and ten independent file checks passed.
The next 15 boundary probes had six failures and nine passes.

**W49 · EG06-V18-01 · P2.** In `ingest/xlsx_native.py:543–558`
and `ingest/xlsx_parser.py:570` a merge at A2:H2 labelled B3:H3
but added an empty A4. The unmapped A3 stopped an otherwise
valid selection. HTTP approval returned 409. Moving only the
caption to B2:H2 allowed LEVEL-A.1. Check the whole caption on
its own row while preserving actual column data and orphans.

**W50 · EG06-V18-02 · P2.** In `ingest/xlsx_parser.py:203–207,
228–231,468–478` and `ingest/xlsx_native.py:647–654`, the
work estimate for Z1 and Z20 did not cover a second read after
Z1 redirected to A1 in A1:Z1. Both A:D and W:Z fixtures visited
520 positions under a limit of 320. Keep the original bound and
restore only actual linked blanks, including absent caches.

**W51 · P2.** During the repair the implementer also found
that `ingest/xlsx_parser.py:197–206` allowed a merge or link
past XFD. In the old order path a single XFE1 reference, a
range link and a merge ending in XFE passed. Check the last
column in preflight and retain the original member on refusal.

See [the v19 verification](../progress.md#eg-06-w4951--scope-anchors-and-redirected-links).

### EG-06 · Three worksheet boundaries at e245d59

**CHANGES_REQUESTED** on `8935b72..e245d59`. The reviewer confirmed
W42–44 **FIXED_AND_VERIFIED**. All 44 title cases passed. Both
readers blocked all 18 default or conditional conflicts. The table
matrix allowed two unaffected positions and blocked six. The
reviewer checked actual first signatures under v15 and v16 inputs,
signature and upload replay, partial and full replacement, correction,
six reopened v2 files, seven sparse boundaries and six invalid table
types. Another 48 selected checks passed. Earlier W1–41 reproductions
did not reopen. The wider independent probe failed 12 cases and
passed four controls. The following are confirmed.

**W45 · EG06-V17-01 · P2.** In `ingest/xlsx_native.py:805–843`,
A1 contributed a column to every row. After a shift to B2:H4,
a white conditional font in A4 or a default strike confined to A2:A4
gave a complete preview in `xlsx_parser.py:544–555`. The worker then
failed VALIDATE with WORKBOOK_POLICY_CHANGED and no decision. A
plain offset order could be signed. Use only the actual body columns
and check real B4, both title widths and harmless decoration.

**W46 · EG06-V17-02 · P2.** The same grid omitted K2 in a scope
merge A2:K2 with fields A:G. The preview and stored check missed
hidden, dark, conditional and table markers. With the conditional
font, a real approval succeeded even though B4 and D4 both used
that range. See also `xlsx_parser.py:354–394`. Check real merged
members on their own row. Keep their locations and test unrelated
scope groups, approval after an upgrade and correction.

**W47 · EG06-V17-03 · P2.** The editable reader restores missing
values on linked cells and counts those rows in
`xlsx_parser.py:443–464,544–555`. The marker grid used only
populated cells. An internal link alone at trim C8 with conditional
white ink produced a complete v1 import, a CURRENT block with
MISSING value and a successful signature. An explicit dark fill
blocked preview but passed stored inspection. Independent domain
issues blocked the v2 logic D5 example. Check the actual linked
grid without treating the link as content. Test both versions and
bound the additional work before projection.

**W48 · P3.** In `xlsx_parser.py:374–393` hidden columns could
mask a second marker on a mapped scope follower. With a hidden B
and inherited dark paper the reviewer could find B3 and B4 but
not B2. Report both causes, keeping the anchor and the real header.

No incorrect choice was demonstrated. See the [implementation and
verification](../progress.md#eg-06-w4548--native-worksheet-boundaries).

### EG-06 · Title extent at 8daaf89

**CHANGES_REQUESTED** on `8935b72..8daaf89`. The independent reviewer
confirmed W40 and W41 fixed. Sixteen focused and 23 adjacent checks
passed. Each kind of foreign source registration failed three times
without changing the prior generation, evidence or approval. Nine
exports reopened with their original hashes, execution and knowledge
versions, approvals and scopes. Seven approved files had only
LEVEL-A.1. Two drafts had no selection and 24 issues each.

**W42 · EG06-V16-01 · P2 · Confirmed.** In
`ingest/xlsx_native.py:786–819`, title membership arrived after
the projection of visibility markers. Hidden columns were intersected
with columns holding data. The preview in
`ingest/xlsx_parser.py:602–614` inspected all merged positions.
Fourteen of 44 probes failed. On an A1:K1 title over seven data
columns, v16 first signed a v15 draft with a hidden K (HTTP 200)
despite identifying K1 as obscured on a fresh upload. An inherited
dark background and a conditional strike also passed on new orders.
No incorrect configuration was demonstrated. Include all original
title members in both paths and test approval and replay separately.

**W43 · P2 · Confirmed.** In the same grid and
`ingest/xlsx_native.py:437–496`, unpopulated positions lacked
the complete style checks. I repeated the reviewer's 18 controls.
At B1 and K1 in a merge, B2 in a scope band and mapped blank D4,
Normal strike, dark index zero and conditional white ink passed.
Their populated counterparts failed. Check actual default and
conditional colors without substituting a value for a blank.

**W44 · W42-N1 · P3 · Confirmed discrepancy.** The reviewer raised
a possible exception for unpopulated named table B1:C1. I repeated
eight combinations. In `ingest/xlsx_native.py:512–532` the affected
table list covered unused cells. In
`ingest/xlsx_parser.py:535–536` that list blocked a flat title
where strict review passed. Apply the existing empty decoration
exception to tables. Retain merged title, scope and data controls.
See the [verification record](../progress.md#eg-06-w4244--title-and-blank-cells).

### EG-01 · Rule and function references at a73cd7b

**CHANGES_REQUESTED** on `8daaf89..a73cd7b`. The independent
reviewer reproduced P01, P02 and UI01 and marked the original
cases **FIXED_AND_VERIFIED**. Both conflicting driver directions,
an independent lamp demand, a dormant rule, the retained form,
keyboard navigation and cross-function conflict spans passed.
A two-parent test initially assumed all four combinations reached
the same check. Replaying the actual branches showed a separate
resource rejection before two distinct dependency failures.
Each named the right pair of parents. The reviewer reopened three
versions on one decision and checked previously signed receipts,
new requests, timeouts and changed bytes. This included real
Chromium, HTTP and PostgreSQL with isolated synthetic inputs.

**P03 · P2.** `review/branch_history.py:19–29,46–65` combined
two rejected alternatives and interpreted a shared ID as a rule.
In `validation/constraints.py:197–213` an exclusion already
cites F-LAMP. Rename the INK.2 rule in Rules!C2 to F-LAMP.
The WAX.1 branch cited only the third rule row, but the decision
and both function pages named both choices together. Check the
actual source block, rejected parent and original row links.

**P04 · P2.** Both native releases passed import and publication.
`export/evidence.py:83–87,389–390,465–469` reused a key for
the function and rule. Standalone generation raised
DUPLICATE_EVIDENCE. The worker returned EXPORT_REJECTED without
a file. With the WAX.1 rule inactive, the signed order failed
export as well. A distinct identifier restored both exports.
A new publication restriction alone would leave existing orders
unreadable on export. Preserve both identities, require evidence
for each actual link, and check current and historical copies.

**P05 · P2, found during verification.** A missing condition
on a hard rule uses its revision as the resolution target.
The exporter's generic owner lookup in `export/report.py:165–177`
treated it as a function or configuration. With the lamp rule
named F-CALL, the missing socket question appeared on SEND.1
and STORE.1. WAX.1 assigned it to the tag. LIGHT.1 left it
unattributed. All three orders remained blocked for approval.
Verify the rule's source before using its actual effect to link
the question. Keep ordinary applicability questions separate.

See the [verification record](../progress.md#eg-01-p0305--distinct-rule-references).

### EG-01 · Function evidence scope at a23f44b

**UI01 · P2 · Confirmed.** The browser regression in
`tests/browser/test_recovery.py:177` exposed a presentation error.
The shared issue card in `ui/templates/macros.html:16–26` listed
the tag requirement's logic B4 address on the F-LEVEL page.
Its API and excerpt showed only trim A6 through D6. A reviewer
could attribute a demand to an unrelated function. Keep the
order finding and keyboard link, qualify its scope, and check
the decision and both functions. See the
[verification record](../progress.md#eg-01-ui01--scope-of-an-uncovered-requirement).

### EG-01 · Independently required lamp at 0d310e3

**CHANGES_REQUESTED** on `8daaf89..0d310e3`. Q01 passed. The
original P01 scenario, two rejected choices, a direct hard demand,
a source conflict and the old queue passed. Five focused tests,
four Chrome cases and ten additional checks passed, including
draft and approved copies. Chrome required the local permission
for an isolated profile. The reviewer corrected assumptions
about missing interfaces and evidence separators before the run.
Older writer modules ran against the same isolated schema.

**P02 · P2 · Confirmed.** The independent reviewer reproduced four
failures. In `review/branch_history.py:16–39` the reader skipped
every target still required and looked up only literal rule IDs.
`knowledge/rules.py:288–294,326–333` cites source blocks for an
empty allowed domain. With F-LAMP independently required and a
three-node limit, the only rejected choice paired PULSE.1 with
INK.2. Both pages and all three workbook messages obscured this
distinction. All eleven evidence links remained. A reverse driver
case failed too. Without the independent demand the note omitted
the parent. A 409 on INK.2 and successful WAX.1 replacement showed
that approval checks still held. Join the saved rule source to the
guard and rejected choice. Retain current conflicts and verify
READY copies and incomplete jobs across versions. See the
[verification record](../progress.md#eg-01-p02--independent-child-demand).

### EG-01 · Branch history at c931f41

**CHANGES_REQUESTED** on `a23f44b..c931f41` for the adjacent P01
finding. The reviewer independently verified S02, S03 and
JOINT-O-S02. On both pages keyboard navigation reached logic B4
and B5 and trim B7 and D7. Eight draft keys resolved. Six of six
exclusion references were present in standalone checks. The
connected case, two profiles, multiple owners, inactive rules,
exceptions and alternate choices passed. A simulated v3 worker
with the earlier constraint code retained a one-key draft,
refused a late result and returned the old receipt. The new
revision reopened with eleven keys. The simulation did not
exercise a complete old service.

**P01 · P2 · Confirmed.** With a two-node budget the search
rejected INK.2 before trying WAX.1. It retained a lamp conflict,
with no selection, active requirement or edge. In
`ui/templates/answers.html:27–34` the reviewer saw a replacement
link instead of the valid applicability form. A consistent
negative returned HTTP 200 and a new generation. A contrary
answer returned 409. `ui/templates/macros.html:9–34` and
`export/report.py:177–191,288–293` lacked the branch context.
The full run chose WAX.1. The issue did not permit approval.
Keep failed attempts in both the plan and report. Distinguish
them from active obligations in the action controls, issue cards
and workbook. Reopen both old and new files. See the
[verification record](../progress.md#eg-01-p01--rejected-dependencies).

### EG-01 · Diagnostic search before allocation

**Q01 · P2 · Confirmed during development preflight.** In
`selection/planner.py:481–504` at `c931f41`, fixed-pool search
could visit the root and add coverage issues after a conflicting
negative prevented composition allocation. The same row trace
stopped normally in the application. Approval remained blocked.
The observation check rejected the extra visit. Require the actual
allocation result to be clear before exploring any pool. Test both
source layouts and preserve search for omissions alone.
The [ledger](../progress.md#eg-01-q01--fixed-pool-allocation)
records the reproducer. **FIXED_AND_VERIFIED** in the independent
review at `0d310e3`. Three disputed inputs changed from one visit
to none. An omitted candidate still allowed one visit. The full
undisputed pool kept three visits and SEND.1 with PULSE.1.
All fixed-pool results remained ineligible for approval.

### EG-01 · Further citation checks at a23f44b

The EG-01 reviewer approved the range from `a8ca331` to
`a23f44b` after 24 checks and 19 synthetic native scenarios.
The earlier counterexamples including O01 and S01 passed. Two
additional assertions exposed missing citations. The combined
review against `452cc2a` also approved this candidate, with one
overlapping suggestion. The [separate workbook review](#earlier-gate-audit-before-the-m4-freeze)
still requires corrective work before integration.

| ID | Trigger and impact | Correction and check |
| --- | --- | --- |
| S02 including JOINT-O-S02 P3 | `validation/constraints.py:197–223` cited only F-LAMP when a signed exclusion met LIGHT.1. The decision and function issue cards had no source links. The draft carried one key. Approval was correctly denied. | Keep the owner and cite the signed demand evidence, active rule and its proof. Exercise guarded and inactive choices, both review pages and draft index resolution. |
| S03 P3 | `validation/composition.py:634,649–655` returned UNKNOWN with none of six exclusion references when asked directly to check a joint selection. The application already rejected the allocation with citations. | Attach the exclusion to the joint observation and all related obligations. Test both layouts, the connected trace replay and unaffected allocations. |

The joint reviewer ran 341 checks including 13 Chromium cases.
The 54 native dispute scenarios across three retrieval policies
produced 162 observations. There were no false exact matches or
lost disputed families. A simulated prior reading followed by
current HTTP, PostgreSQL and export checks retained three readable
five-sheet workbooks and verified their hashes. Older knowledge
still requires operator review. Simulated queue versions v8–14
failed closed. The Calc comparison found 4,493 low-contrast
positions among 9,930. The marker pass caught all 4,493.
The reviewer used an endpoint double for retry telemetry and
reproduced the eight E01 files with the model disabled.
E01 remained ineligible. The complete example chose LEVEL-A.1.

### EG-01 · Incomplete identity and signed exclusions at 6a28fb2

Independent review of `a8ca331..6a28fb2`, 2026-12-16.
**CHANGES_REQUESTED**. The reviewer verified N01 and the earlier
M01–M02 repairs, including repeated spans, bilingual rows, historical
keyboard navigation, registry changes and receipt replay. Groups of
nine, five and three checks passed. A separate HTTP test and a
seven-case native probe confirmed the remaining mixed-identity gap.

| ID and status | Evidence at the reviewed commit | Change and verification |
| --- | --- | --- |
| O01 · P2 confirmed | `domain/order_linking.py:450,475–487` left the instance unassigned. The function conflicts survived in `domain/order_demands.py:309–325`. With A4 F-TAG, C4 UNKNOWN and E4 requiring F-LEVEL, `retrieval/evidence.py:58–66,137–149` and `retrieval/candidates.py:623–652,748–773` produced four exact-owner matches for F-LEVEL and no hybrid row. Three policies omitted F-TAG. A blank ID and negative declaration showed the same problem. Approval remained blocked. | Use cited native labels to identify the specific disputed row. Keep the affected catalog families. Test catalog boundaries, unknown values, the three policies, ordinary rows and version recovery. |
| S01 · P3 suggestion | `validation/composition.py:93–97,173–212` reported an excluded participant with only the request's evidence. The signed exclusion and ABSENT were still accessible on the function page. The approval decision was correct. | Include both sides in the validation issue when exclusion is the actual reason. Test the original trim and logic rows, the reason and continued signature denial. |

See [the correction and cross-version checks](../progress.md#eg-01-o01-and-s01--disputed-retrieval-and-exclusion-evidence).
Repeat independent review on the combined changes.

### EG-01 · Extended native profiles

Independent review of `a8ca331..8935b72` requested changes. The reviewer
ran 375 checks, additional bilingual and CLI probes, desktop and narrow
Chromium and PostgreSQL HTTP trials. Legacy E01/E19 digests matched.
Removing dedicated signal diagnostics broke 15 of 28 targeted controls.
Locations below refer to that candidate. All six are confirmed.

| ID | Trigger and demonstrated impact | Correction and check |
| --- | --- | --- |
| R1 P1 | `orders/interpreter.py:114–147`, `orders/mica_v2.py:167–174,222–255` allowed reserved properties in descriptions to bypass the native rules. Hardwired plus CAN fields on the same or linked row, zero positions, a 1000 state and placeholder strings passed matching synthetic operands. | Apply typed checks in parsing and replay. Exercise conflicting or partial CAN definitions, typed limits and a valid linked control through independent validation. |
| R2 P1 | `domain/order_demands.py:156–187` lost fact-only rows naming an unknown function in an otherwise complete order. All three roles signed over HTTP. An explicit positive demand was retained. | Preserve one unresolved row mapping with native evidence and no invented positive demand. Check the queue, failed signature, explicit demand and clean case. |
| R3 P2 | `orders/mica_v2.py:181–183`, `domain/order_linking.py:78–87` treated supplied false like missing Location and allowed signing. | Check supplied identifiers before linking. Test false, zero, placeholders, genuine absence, distinct locations and denial. |
| R4 P2 | `orders/native.py:54–64,143–163` and `orders/replay.py:49–99` accepted a generated v1 document ID on v2 via Python. Seven block IDs survived the reinterpretation. | Check the reserved namespace at admission, scope and replay. Test both v1 derivations, valid and opaque IDs. |
| R5 P2 | `orders/mica_v2.py:124–137`, `domain/order_linking.py:259–270` marked the same endpoint group in reverse order as conflicting. | Canonicalize whole endpoints, keep raw order and test a pin transposition plus an ordered state change. |
| R6 P1 | `domain/order_demands.py:25–63`, `validation/candidate.py:277–320,361–374` permitted two manual passes to sign opposing outputs under equivalent triggers expressed with double negation. Also reproduced on v1. | Compare conditions in device and output scope independently of manual checks. Test the real signature, complementary controls, input limits and old receipts. |

R2–R5 passed local reproduction and correction tests at `4d4a666`.
R1 passed the same-operand, mixed layout and linked controls at
`d483d3e`. For R6 the author reproduced three invalid signatures
plus one valid complementary case against that build. The new
whole-order source check passed the four live HTTP cases. The old
unsigned v1 and v2 drafts each refused a first signature. Both
existing signed receipts remained readable and replayable. All four
fresh runs reported the contradiction, superseding any prior current
approval. The cumulative recheck follows below. Two hardware revisions of
one endpoint were raised as a risk only. The supplied revision is part
of the binding identity. No precedence between revisions is inferred.

### EG-01 · Effective evidence on 760642d

Independent review of `a8ca331..760642d` confirmed R1–R6
FIXED_AND_VERIFIED for their original cases. 397 parser, linker,
candidate, planner and validator checks and 14 HTTP or browser checks
passed. Of 25 additional probes, 13 passed and 12 exposed the five
issues below. The reviewer separately confirmed 2,400 predicate
comparisons, a live narrow screen and historical receipts across
two versions. Verdict CHANGES_REQUESTED.

| ID | Confirmed cause and impact | Correction and regression |
| --- | --- | --- |
| C01 P1 | `domain/order_demands.py:332–348` recognized only the v1 connection fields. A reviewed alias joined the negative fitment to a live switch, yet CAN, hardwired, a mode in prose and a negative human answer each permitted a real signature. | Use current mode and signal evidence for exclusion and human answers on the resolved device. Require conflict or HTTP 409 and keep evidence on a positive answer. |
| C02 P2 | `retrieval/evidence.py:249–268` and `validation/candidate.py:47–57` lost the supported binding fields after real compilation. Matching and swapped endpoints both returned UNKNOWN. The earlier in-memory test supplied its own field declaration. | Project the four endpoint fields only for the native Mica group and the corresponding released definition. Test release reload, order invariance, swaps, missing details, other functions and the generic set control. |
| C03 P1 | `review/clarifications.py:80–107` checked the general type. `domain/order_linking.py:259–297` checked only original signal claims. With matching synthetic knowledge an invalid state of 1000 or a CAN mode without a switch became a signed decision. | Validate proposed and reconstructed values on the linked device. Preserve the original frame ID and endpoint group. Check mode, fields, frame width and sequence including typed bounds. Refuse invalid input without advancing the generation. |
| C04 P2 | `domain/order_demands.py:25–63` classified two equivalent reset expressions as conflicting when the triggers were identical. An equivalent rewrite of one trigger changed the result. Both Mica versions lost the manual checks. | Use one independent bounded reset comparison for all new ledgers. Test both trigger spellings, bilingual resets, typed differences and actual approval after two separate verifications. |
| C05 P2 | `validation/source_behavior.py:30–51` accepted a disputed block or assertion as the only basis to exclude simultaneous inputs. The original field conflict still blocked approval. | Remove contested and contradicted evidence from domain support. Check clean, corrected, historical, planned and unrelated observations. |

All five problems reproduced locally. The [repair record](../progress.md#eg-01-c0105--order-policies-and-effective-evidence)
tracks verification and disposition.

### EG-01 · Device evidence and input generations on 7259c16

The independent reviewer of `a8ca331..7259c16` confirmed R1–R6
and C01–05 as FIXED_AND_VERIFIED for the reported cases. They ran
419 parser, linker, planner and validator tests, 44 live HTTP checks
and two Chromium checks including inspection at two viewport sizes.
New synthetic inputs produced the following confirmed findings.
Verdict CHANGES_REQUESTED.

| ID | Trigger, location and observed impact | Correction and regression |
| --- | --- | --- |
| D01 P2 | `ui/assets/inputs.js:126–133` wrapped an integer count in a quantity with unit `1`. The control in `ui/templates/answers.html:16` produced HTTP 409 at `orders/mica_v2.py:190–193`. Posting the integer 2 directly succeeded. | Send a JSON integer for a dimensionless exact count. Test invalid answers, a valid browser correction and actual approval in `test_position_review.py`. |
| D02 P2 | `api/intake.py:251–262` used an optional working draft to infer an older generation's link policy. Before its first run, an unmarked v1 order with repeated resets or a connection mode retained roles in an HTTP 201 partial replacement. | Recheck the original retained generation outside the write transaction. Test replacement of the trigger itself, reviewed inputs, stale drafts, normal additions and whole replacements in `test_link_policy_intake.py`. |
| D03 P1 | `validation/candidate.py:355–391` used one front device citation to restrict both devices, unlike the source comparison in `validation/source_behavior.py:74–87`. The rear light should turn on with A alone. The candidate implemented B alone. Inferring A implies B removed the one failing combination. A live signature persisted. | Require support for every cited reference on the resolved device. Test both block and assertion citations, the complete four rows, a shared function slot and the real approval boundary. |
| D04 P1 | `orders/replay.py:147–177` and `validation/candidate.py:370–391` treated a superseded latching claim as support for a restriction after review corrected it to momentary. This enabled approval of the same incomplete behavior on a single device. | Exclude contradicted values and their blocks. Preserve an unchanged confirmation. `test_domain_evidence.py` covers D03 and D04, including a forged selection, bounded citations and version checks. |

The [repair and history checks](../progress.md#eg-01-d0104--device-evidence-and-input-generations)
record the integrating author's verification. The new version requires a
fresh review of the feature.

### EG-01 · Scope and corrected statements on ab862de

A fresh reviewer of `a8ca331..ab862de` reproduced closure of R1–R6,
C01–05 and D01–04. They ran 31 citation checks, 508 related cases,
42 HTTP and browser cases, 17 upgrade cases and three retained receipts.
They compared 3,500 pairs of conditions and exercised 256 checks at the
4,096-input bound. Their 32 further synthetic probes included 14 HTTP
cases. Twelve probes failed, six through HTTP. Verdict CHANGES_REQUESTED.

| ID | Trigger, location and observed impact | Correction and regression |
| --- | --- | --- |
| E01 P1 | `orders/interpreter.py:90–99,111–125,159` applied description scope only on v2 sheets. A v1 Tide step followed by an indented `SET ignore_asleep = TRUE` supplied an unconditional field. The pure v1 and mixed orders could both be signed. | Retain the clause and block an ambiguous continuation on all Mica descriptions. Replay the actual spans and original blockers. Cover newline forms, flat statements, signatures and old generations in `test_description_scope.py`. |
| E02 P2 | `domain/order_linking.py:260–298,379–382` reintroduced a retired `SET connection_mode = CAN` after a confirmed hardwired correction on the same device. Saving worked but a stale conflict still blocked signing. | Check confirmed values by covered assertion and require independent native CAN evidence. Test both same-row and linked descriptions, corrections, native fields and another switch in `test_effective_signal_review.py`. |
| E03 P2 | `domain/behavior_evidence.py:42–57` lost a separate mechanism statement when a reviewer corrected a binding in the same cell. A valid cited domain on the child decision remained unverified. | Disallow the cell, its primary claim and the corrected clause as support. Keep separate undisputed projections with their own spans. Exercise both validator paths and actual signatures in `test_domain_evidence.py`. |
| E04 P1 | `orders/mica.py:276–278` and `orders/mica_v2.py:180–184` let a current v1 connection labelled `UNKNOWN` match a literal configuration binding and pass approval even with extended inputs. | Reserve unknown markers on scalar Mica claims, controlled assignments and confirmed edits. Exercise real named products, blanks and a matching literal in `test_binding_placeholders.py`. |

The [correction and upgrade evidence](../progress.md#eg-01-e0104--scope-and-corrected-statements)
records the author checks. A fresh full review is required.

### EG-01 · Current facts and corrected frames on 6ecc33b

The independent review of `a8ca331..6ecc33b` confirmed the original
R1–6, C01–05, D01–04 and E01–04 controls. It passed 600 related
tests and 129 service and browser cases. Its own business examples
failed 11 of 18 checks. Its cross-version trials failed two of four.
Five inappropriate approvals persisted in isolated test databases.
Verdict CHANGES_REQUESTED.

| ID | Trigger, location and observed impact | Correction and regression |
| --- | --- | --- |
| F01 P1 | `domain/order_demands.py:157–193` left a label-only F-WATER device with current facts outside the reviewed catalog. A v1 order and a mixed order could both be signed. | Anchor one residual to each unassigned current fact row. Cover known and unknown labels, blanks, repeated rows and a property with a label's name. Do not use historical or planned connections. See `test_unassigned_rows.py`. |
| F02 P2 | `orders/mica_v2.py:383–394` and `orders/replay.py:103–113` retained an invalid-width finding after the user confirmed EXTENDED for 0x800. A valid correction could not be signed. | Recalculate the specific native finding with the confirmed frame and original ID. Test multiple devices and separate conflicts, incomplete references, replay and actual signatures in `test_frame_review.py`. |
| F03 P1 | `orders/mica_v2.py:186–205` and `validation/candidate.py:286–305` accepted UNKNOWN as an output, condition or reset value. A manual PASS allowed all three signatures. | Reserve unresolved markers inside supported statements and structured values. Preserve their clauses, keep them out of the accepted behavior and test the DARK control through approval in `test_action_placeholders.py`. |
| F04 P2 | `api/intake.py:251–267` and `workflow/stages.py:71–83` failed to detect a retired policy when only a human answer supplied UNKNOWN. Partial replacement returned 422 and a full resubmission returned 409. | Check the recorded review before interpreting the replacement. Keep the old receipts, require all originals and allow the next generation exactly once. Exercise approved, draft, ordinary and previously unbound imports in `test_retired_review.py`. |

See the [author's checks](../progress.md#eg-01-f0104--current-facts-and-corrected-frames).
Review the complete feature again before integration.

### EG-01 · Scoped claims and corrections on 3c92b41

The independent `a8ca331..3c92b41` review reproduced four defects
through the real service and one in predicate comparison. These are synthetic orders and isolated
database records. Verdict CHANGES_REQUESTED.

| ID | Trigger, location and impact | Correction and regression |
| --- | --- | --- |
| G01 P1 | `domain/order_sources.py:166–171` and `order_demands.py:358–377` omitted v1 network, format, signal and decoding declarations unless another trigger selected the newer policy. A signed exclusion and an untrue manual negative both reached signatures. Indenting the text changed the result. | Use current signal statements with or without a message ID, and test signed and manual negatives in `test_scoped_claims.py`. |
| G02 P1 | `domain/order_demands.py:162–164,235–257` used an explicit F-LEVEL demand on an excluded F-TAG row without its latching requirement. The service signed LEVEL-A.1 despite the incompatible association, with and without a v2 document. | Identify contradictions from the original label and assertion, then preserve the evidence for each owner. Check English and Chinese declarations, exclusions and a mixed-layout order. |
| G03 P2 | `orders/mica_v2.py:330–347` rejected a valid frame correction for 0x800 while another signal field was disputed. Correcting the other field first also returned 409. | Verify the message and corrected frame. Keep unrelated native disputes open. `test_signal_edits.py` checks both orders of HTTP answers, signatures and negative controls. |
| G04 P2 | `orders/mica_v2.py:382–392,431–436` retained a missing-field issue after the service recorded a valid hardwired or mechanism answer. The new decision could never be signed. | Resolve the issue by original cell and answer. Check both switches and current connections, another missing field, legacy replay and service approval in `test_missing_fields_review.py`. |
| G05 P3 | `domain/condition_overlap.py:108–111` and `validation/source_behavior.py:52` reported UNVERIFIED_BEHAVIOR for two differently written reset conditions that were both false on every Boolean input. | Compare the two explicit reset truth sets for equality. Keep non-overlapping triggers disjoint, and keep unsupported comparisons open. Exercise true differences, Boolean versus numeric zero and contrary actions in `test_source_behavior.py`. |

See [the verification record](../progress.md#eg-01-g0105--scoped-claims-and-corrections).
Require a new cumulative review before integration.

### EG-01 · Terminal evidence and scalar answers on 8605f25

Independent review of `a8ca331..8605f25` verified G01–05 and
requested four changes. Locations refer to the reviewed tree.

| ID | Trigger, location and impact | Correction and regression |
| --- | --- | --- |
| H01 P1 | `domain/order_demands.py:379–398` and `order_sources.py:160–178` omitted structured v1 bindings and partial terminal properties. Signed and manual exclusions of a connected F-TAG reached an approved workbook. | Include current endpoint facts in the applicability check on v6. Exercise both negative paths through the service in `test_scoped_claims.py`. |
| H02 P2 | `domain/order_linking.py:311–350` raised two conflicts for BLUE and SAND on the same CAN device. One had no usable answer. | Share a correction when every known native cell has an exact projection. Check network, signal, frame, decoding, mechanism and connection in `test_native_scalar_review.py`. |
| H03 P2 | `review/clarifications.py:44–57` and `orders/mica_v2.py:278–315` kept a blank mechanism or connection open even after the user confirmed the value found in prose. | Keep the blank assertion in the answer's scope and require confirmation. Test the before and after decisions, replay and approval. |
| H04 P2 | `domain/order_demands.py:41–74` treated identical unreachable triggers as overlapping when actions disagreed. Equivalent spelling gave a different result. | Check that a common trigger can fire and defer cited domains to validation. Test both spellings, reachable predicates and the service response in `test_source_behavior.py` and `test_source_behavior_http.py`. |

See [the verification record](../progress.md#eg-01-h0104--terminal-evidence-and-scalar-answers).
Repeat cumulative feature review before integration.

### EG-01 · Negative claims and native blank fields on 3c3d6cc

Independent review of `a8ca331..3c3d6cc` reproduced a signed conflict
and requested changes. The 1,400 predicate combinations agreed.

| ID | Trigger, location and impact | Correction and regression |
| --- | --- | --- |
| I01 P1 | `domain/order_demands.py:136–154`, `validation/constraints.py:148–205` and `validation/composition.py:92` allowed a negative claim to disappear when a rule or composition required the function. The service signed and reopened SEND.1 with PULSE.1 despite a current lamp absence in logic!E5. | Keep evidence through activation and trace checking. Exercise an incomplete schedule, a guarded dependency, hard demand, forced selection and the HTTP decision in `test_negative_activation.py`. |
| I02 P2 | `domain/order_demands.py:398–415` and `domain/reviews.py:135–145` retained a negative F-TAG and connector J7 without a source conflict. Neither answer could resolve it. | Check current wiring for a function-level absence, expose both sources and link to correction in `test_negative_activation_ui.py`. |
| I03 P2 | `orders/mica_v2.py:100–104,471–481` and `domain/order_linking.py:326–351` allowed a successful correction with the space-only field still unresolved. | Treat only those native v2 slots as missing for the correction. Retain original whitespace and test with and without corroborating prose in `test_native_scalar_review.py` and `test_missing_fields_review.py`. |
| I04 P2 | Review risk at `domain/order_sources.py:41–44` confirmed locally. A signed lamp exclusion could coexist with a current lamp input. | Count the registered lamp input, keep unrelated metadata separate and cover both supply and CALL-EDGE in `test_negative_activation.py`. |
| I05 P2 | Author follow-up during integration. In `retrieval/candidates.py:748`, a Route tag row declaring F-LEVEL lost the reviewed device family. The planner reported a missing context in addition to the two real source disputes. | Preserve the actual catalog instance for preparation without attributing the mixed row's ranking to either party. Exercise all three policies with both declaration directions in `test_scoped_claims.py`. |

See [the verification record](../progress.md#eg-01-i0104--negative-claims-and-native-blank-fields).
Repeat cumulative feature review before integration.

### EG-01 · Native ownership and exports on e0ace95

An independent review of `a8ca331..e0ace95` requested changes.
I02–04 held. I01 and I05 had further counterexamples. The reviewer
ran 136 existing checks and five further HTTP and PostgreSQL checks,
then observed four failures in eight independent probes and one
failure in two scope checks. The reviewer did not run the full suite,
browser or load tests, a live model or the evaluation splits.

| ID | Reproduced trigger and impact | Correction and regression |
| --- | --- | --- |
| J01 P2 | `orders/mica_v2.py:503–514` and `domain/order_demands.py:302–316`. A native F-TAG row declaring F-LEVEL exposed only a row-level dispute. A false clarification returned 200 and excluded F-TAG. The order remained blocked. | Require a source correction on both sides of the dispute. Check the attempted exclusion, generation and current decision. |
| J02 P1 | `export/report.py:103–112,359–360`. A missing or unassigned label next to a valid F-LEVEL declaration added a null owner. Sorting it with F-LEVEL failed even after approval. The worker returned EXPORT_ERROR. | Skip unassigned instance owners, retain the declaration and reopen draft and approved downloads in `test_declared_export.py`. |
| J03 P2 | `retrieval/evidence.py:189–229,302–314` and `api/views.py:192`. The F-TAG detail omitted the opposing declaration in B4 or E4, including on v1. | Show the counterevidence with its original locator. Keep the declaration with its actual owner. |
| J04 P2 | `retrieval/candidates.py:623,639–653,694–696`. Intersecting with the catalog made a mixed F-WATER and F-LEVEL row look exact in four hits. F-TAG with F-WATER produced three. | Check uniqueness before filtering and cover every ranking policy. |
| J05 P1 | `domain/order_sources.py:193–229` and `domain/order_demands.py:175–193`. A derived LAMP value masked a row labelled F-LAMP. A separate current absence disappeared during activation. The reviewer signed SEND.1 with PULSE.1 and a verified composition. | Recover the original label independently of derived attributes. Exercise activation, a real compiled knowledge release and approvals. |

The author verified J02 in `09c728c`. The remaining four have
passed local checks including `test_extended_demands.py`,
`test_native_owner_authority.py` and `test_negative_activation.py`.
An author regression (J06 P2) showed that the v8 candidate treated
UNKNOWN as a different explicit function in `domain/order_linking.py`.
Ignore an unknown token as an owner, preserve the incomplete identity
and test all original positive controls plus both casings in
`test_native_profiles.py`.
See [the upgrade record](../progress.md#eg-01-j01-and-j0305--original-row-ownership).
Repeat independent cumulative review before integration.

### EG-01 · Original claims and upgrade checks on 7de6d37

The independent application review closed J01–06. It passed 51
targeted cases, then used a separate ten-case matrix, live HTTP
requests, database retries and v7 upgrades. A second reviewer
checked the joint candidate. Both requested changes. The two
reviews used K03 for different cases, identified below by review.

| ID | Evidence and effect at the reviewed revision | Correction and regression |
| --- | --- | --- |
| K01 P2 | `domain/reviews.py:138` allowed a negative F-TAG answer, then rejected a missing Mechanism correction with HTTP 409. Reversing the order allowed approval. | Replay a matching prior negative answer after a signed exclusion becomes sufficient. Test mechanism, connection, connection mode and frame format with both kinds of evidence. |
| K02 P1, both reviews | `domain/order_linking.py:103–111` preferred a dedicated ID to a valid native label. F-TAG or F-WATER beside F-LEVEL could yield an approved LEVEL-A.1 order. The reviewer fetched the READY export as a viewer and reopened the original A4. | Compare all claims before filtering. Test conflicts with and without a declaration, unknown owners, ranking, both assessment packets and a refused signature in `test_function_labels.py`. |
| EG-01 K03 P2 | `workflow/stages.py:78–85` applied a prior answer under a changed interpretation. A valid catalog rebind returned 422 INVALID_DOCUMENT instead of the reader conflict. | Check the recorded policy first. Verify a 409, no new generation, a complete refresh and the original command receipts. |
| Joint K03 P1 | `api/intake.py:242–258` skipped the alias comparison on marked inputs. A partial pins update could mix a retained interpretation with a changed alias and then permit approval. | Require replay for all partial updates. Exercise both link contexts with a changed owner and changed reviewer. |
| Joint K03-R P2 | `api/intake.py:260–267` rejected an explicit complete refresh as unchanged after an alias change. Partial upload and rerun also failed. | Recompare the prior ledger on explicit refresh. Test same bytes, rename without drift, a prior approval and the browser recovery path. |

See [the replay checks](../progress.md#eg-01-k01k03-r--original-claims-and-upgrades).
Repeat independent review after the corrections.

### EG-06 · Preamble and alternate identity at a23f44b

**CHANGES_REQUESTED** on `8935b72..a23f44b`. The independent
reviewer passed 56 palette and identity checks, 106 historical
controls and five Chromium checks. Three actual versions
(`0ac772e`, `6a28fb2`, `a23f44b`) shared a private PostgreSQL
schema. Both changes of visibility, complete replacement,
partial rejection, cross-order reuse and old approvals worked.
Two approved exports reopened with LEVEL-A.1. The blocked draft
had 16 issues. The older knowledge release persisted and the
current compiler refused the marked Rules O2. A clean example
matched all three reference files. In a 512-cell Calc check, all
96 low-contrast cells were marked, with 80 conservative warnings.

| ID | Trigger and impact | Correction and check |
| --- | --- | --- |
| W40 (EG06-V15-01) P2 | `ingest/xlsx_native.py:683–692,792–811` and `ingest/xlsx_parser.py:602–614` disagreed over a black fill and indexed white ink on an unoccupied B1. A complete preview led to WORKBOOK_POLICY_CHANGED in VALIDATE. Direct white passed. Both Calc page images had SHA-256 `4244f8ac179b42b5180ca5f7ef175dc6c6b373b85986026a0422d8310d26bdb0`. | Use the native title positions for both checks. Cover five kinds of decoration, the actual title, merges, data, hyperlinks, a mapped blank and a fresh run with approval. |
| W41 (EG06-V15-02) P2 | `api/intake.py:177–186,284–312` and `persistence/history.py:43–66,182–205` did not compare the reparsed IDs at intake. The probe deliberately gave a published document the future ID of logic D4. Reimport returned 201, retired the current signature and failed during VALIDATE. Retry returned UNCHANGED_INPUT. | Reject conflicts on the final block and assertion IDs before changing generation. Test both, replay the old signature and repeat the two-version HTTP and database probe. The example used a chosen identifier, without a natural hash collision. |

### EG-06 · Indexed colors and source identity at 1ba5322

Independent review of `8935b72..1ba5322`, 2026-12-16.
**CHANGES_REQUESTED**. The reviewer passed 135 selected cases,
43 adjacent cases, five lifecycle cases, two browser cases and 12
original-file replays. The 97 prior originals agreed byte for byte.
A clean anchor compilation matched all three published example
files. Local rendering also checked 1,308 positions and the
previous Normal and conditional style fixes.

| ID and status | Evidence at the reviewed commit | Required change and verification |
| --- | --- | --- |
| W38 · EG06-V14-01 · P1 confirmed | `ingest/xlsx_styles.py:64,82–93,631–643` discarded the high byte. The independent 726-position sample missed 120 same-color positions. Three hidden orders passed signing, two knowledge bundles could be published and two selection roles were admitted. A reopened approved export had no issues. | Check palette fallback as well as saved contrast, including overlays. Compare direct RGB, unused entries and readable cases. Reopen clean exports and deny new signatures for obscured evidence. |
| W39 · EG06-V14-02 · P2 confirmed | `orders/mica.py:28–32`, `domain/invariants.py:54–64`, `persistence/history.py:56–92` and `ingest/xlsx_parser.py:647–652` reused an ID for a changed interpretation. In a shared schema, v13 to v14 replacement and a second order both failed at VALIDATE with `IDENTITY_CONFLICT`. A previously signed obscured file also failed to produce a blocked draft. | Prove the older interpretation before assigning a new document ID. Preserve all immutable registrations. Test both directions, the same bytes across orders, concurrent retries and unexplained conflicts. |
| EG06-V14-N1 · P3 risk | `api/review.py:215–219` and `workflow/stages.py:269–279` rechecked order originals. An existing release with obscured Rules!O2 still bound to a new order. New publication and reading the import contents both returned 409. The reviewer confirmed the dependency in the export, without establishing a wrong choice. | Keep historical publication authority. Explain the operator check in both association forms and in the API guide. Recheck older releases before use. |

Local repairs and reproducers are in the [progress log](../progress.md#eg-06-w3839--palette-and-document-identity).
Repeat independent review before integration.

### EG-06 · Default format and the first cell style at 0ac772e

Independent review of `8935b72..0ac772e`, 2026-12-16.
**CHANGES_REQUESTED**. All 82 selected package, named style,
dimension and inheritance checks passed. The reviewer also ran
17 prior original-file and control cases through the application.
All 1,434 fully obscured coordinates in the old 3,616-cell matrix
were marked. In a second 315-coordinate matrix, all 38 obscured
values were marked. Reopened the approved control and checked all
five sheets. This establishes the local fixes for EG06-V12-01–03.

Five further probe groups (9, 4, 4, 8 and 4 checks) reproduced
the cases below. Those probes asserted the failures of the
previous behavior. All files were synthetic. The reviewer used
Calc PDF output, the original XLSX bytes and an isolated HTTP
and PostgreSQL application.

| ID | Trigger, location and impact | Correction and regression |
| --- | --- | --- |
| EG06-V13-01 P1 | `ingest/xlsx_native.py:241–259,278–281` skipped ordinary rules without a differential format. Built-in Normal could hide a position, count, rule confirmation or zero, or display 2 as 21. Three orders received signatures. The downloaded approval included LEVEL-A.1. Both external choices were accepted. Hidden knowledge was released. | Check each rule with the default ink, fill, strike and number format. Keep explicit contrasting and graphic formats as controls. Check multiple rules and the original background in `test_conditional_ink.py`. |
| EG06-V13-02 P1 | `ingest/xlsx_native.py:375–409` and `ingest/xlsx_styles.py:672–676,707–721` missed the built-in style when neither the cell nor an active dimension specified one. Three signatures, two releases and both external selection imports succeeded on changed or obscured display values. | Follow built-in zero to the actual named base. Keep explicit zero and active row and column controls. Exercise a rename, changes to 0 and 2, added text, strike, ink and fill in `test_normal_style.py`. |
| EG06-V13-03 P2 | `ingest/xlsx_native.py:656–657` and `knowledge/authoring.py:211–212` assumed that a missing cell reference always used zero. An unused dark style blocked readable row or column overrides. Two releases returned 409, two submissions returned 422 and a current order became incomplete. | Check the active readings at the occupied position. Preserve independent dimension and reference checks. Exercise readable row and column overrides in `test_normal_style.py`. |

The [repair checks](../progress.md#eg-06-w3537--built-in-defaults)
cover blocked and readable cases, existing receipts, unfinished
work and corrected originals. Require independent review of the
combined changes before local integration.

### EG-06 · Row defaults and named styles at 9e9297b

The independent review of `8935b72..9e9297b` checked 121 focused
and 72 adjacent cases, two Chromium cases and five lifecycle cases.
It requested changes after 27 additional HTTP probes. All workbooks
were synthetic and the rendered bytes matched the uploaded originals.

| Confirmed ID | Evidence and impact | Required correction and verification |
| --- | --- | --- |
| EG06-V12-01 P1 | `xlsx_native.py:350–366,674–677,728–735` chose the wrong paper for a partly specified or inactive row. Three hidden logic locations received signatures. One downloaded approved workbook contained LEVEL-A.1. Three hidden review states were released and two hidden C2 selections were accepted. | Resolve the row flag and index separately. Check the actual defaults under the overlays. Exercise incomplete rows, overrides, old approvals and replacement. |
| EG06-V12-02 P2 | `knowledge/authoring.py:97–109,179–187` stopped at unused defaults. Two sheets displayed the full Rules row or column but release returned 409. | Defer contrast and number display checks until resolving the actual field. Test explicit zero and absent overrides. Keep independent checks on hidden or invalid dimensions. |
| EG06-V12-03 P1 | `xlsx_styles.py:119–145,263–284,663–692` and `xlsx_native.py:188–197` missed how a named base, its omitted fields and a clear fill can interact. Four hidden D4 cells received signatures. An ordinary named style hid a location, a count of two and a rule confirmation. Both signatures and the release succeeded. | Resolve the base binding and transparent fill per reading. Check saved and inherited indexes, the two selection sources, numeric zero and two, the rendered matrix and explicit white overrides. |

See [the repair evidence](../progress.md#eg-06-w34--row-defaults-and-named-styles).
Repeat the independent review on the combined changes.

### EG-06 · Style inheritance at 234bf45

The independent review of `8935b72..234bf45` passed the earlier
color and browser controls but requested changes. Of 14 additional
probes, several demonstrated an unsafe result on synthetic inputs.

| Confirmed ID | Evidence and impact | Required correction and verification |
| --- | --- | --- |
| EG06-V11-01 (W31) P1 | `xlsx_styles.py:261–274,637–663` used only inherited indexes. `xlsx_native.py:346–374,381–418` could then inspect the wrong background. Three signed orders hid logic!D4. Two hidden rule statuses and a changed attribute number were releasable. Submissions and historical choices were also accepted. | Verify each entire reading, including implicit zero and explicit values with disabled flags. Check overlays, format identity and row or column defaults. Exercise real signing, release and old receipts with a readable control. |

See [the local corrections and upgrade checks](../progress.md#eg-06-w31--saved-and-inherited-styles).
Repeat independent review on the integrated fix.

### EG-06 · Conflicting saved colors at 7de6d37

The independent joint review requested changes. It used real
PostgreSQL requests and reopened the generated synthetic workbooks
in LibreOffice Calc. The earlier display checks missed repeated
fields within a single style.

| ID | Evidence and effect | Correction and regression |
| --- | --- | --- |
| W30 P1 | `ingest/xlsx_styles.py:84–101,522,557` used the first color in a font or fill. A later competing declaration rendered text indistinguishable from the background. Both variants permitted a signature on the logic sheet and a release using Rules!O2. | Inspect all declarations before scalar normalization. Reject ambiguous sources and indexes. Recheck native orders, authoring tables, submitted and historical selections, rich runs and conditional colors. Include inactive static fields and readable controls. |

See [the tests and v10 migration](../progress.md#eg-06-w30--saved-color-sources).
Repeat independent and joint review on the final candidate.

### EG-06 · Literal titles and conditional backgrounds on 7bc2090

The independent `8935b72..7bc2090` review requested changes.
The first three findings all reached a persisted approval or knowledge
release with the reviewed application. Locations refer to `src/busconfig`.

| ID | Trigger and evidence | Correction and verification |
| --- | --- | --- |
| W23 P1 | `ingest/xlsx_native.py:117–165,256–275,441–454` retained escaped identifiers and blanks. Calc showed UNKNOWN in logic D4, mica in Rules D2 and a blank in P2. The service signed both order encodings and released both rules. | Reject ambiguous text at the native field. Exercise inline, shared, cached, split runs and unused strings in `test_native_strings.py`. Compare literal and escaped location controls through the API. |
| W24 P1 | `orders/native.py:147–165`, `ingest/xlsx_parser.py:437–462` used link text as a missing A1 revision. The synthetic order could be signed without a title. | Compare the original literal to the declared revision before the editable view. Test absent and empty titles, merged followers, link collisions, clipping, legitimate titles, ordinary blanks and service replay. |
| W25 P1 | `ingest/xlsx_styles.py:72–86,478–486` allowed white foreground and black background on a top-ranked cell. The rendered sheet hid positions 2 and delay 0, yet the service approved the order and released the knowledge. | Validate every saved differential fill alternative with all applicable ink. Check reversed colors, visible controls, partial rich text, physical counts and zero delays in `test_conditional_fill.py` and `test_native_order_policy.py`. |
| W26 P3 | `api/knowledge_issues.py:56–83` returned generic guidance for a correctly blocked hidden zero. | Name the sheet setting and the native cell. Verify the remedy on desktop and narrow layouts in `test_knowledge_diagnostics.py`. |

See [the workbook verification record](../progress.md#eg-06-w2326--verify-original-text-and-conditional-colors).
Require a fresh full reader review before integration.

### EG-06 · Native table and link visibility on 757c75e

The independent `8935b72..757c75e` review requested two changes.
Both reached real signing or knowledge publication on the reviewed
version. The reviewer used synthetic workbooks and a local viewer.

| ID | Observed condition and impact | Correction and regression |
| --- | --- | --- |
| W27 P1 | `ingest/xlsx_native.py:336–364,577–579` and `knowledge/authoring.py:72–74` missed a dark table behind F3 and F4 on switches, and G1 and G6 in ConfigAttributes. A conditional count and a zero delay disappeared from view. | Bind and validate native table parts and mark affected regions. Keep cell locations and raw values, reject a strict read, and show a remedy at the exact knowledge table. Check unstyled and unrelated ranges in `test_native_tables.py`. |
| W28 P1 | `ingest/xlsx_native.py:450–474,620–644` and `ingest/xlsx_styles.py:37–46,443–447` treated white text on navy as legible. A hyperlink replaced its color, hiding roof in logic D4 and CONFIRMED in Rules O2. | Check theme ink for both link states and the observed navy, including conditional overlays, redirected anchors and ranges. Exercise the service and preserved originals in `test_native_link_colors.py`. |

See [the author checks](../progress.md#eg-06-w2728--native-tables-and-link-colors).
Review the full change again before integration.

### EG-06 · Conditional text over an inherited fill on 9b6f53b

Independent review of `8935b72..9b6f53b` requested changes. The
reviewer compared native cells with an isolated Calc rendering.
The suspected rich suffix issue did not reproduce under magnification.

| ID | Trigger, location and impact | Correction and regression |
| --- | --- | --- |
| W29 P1 | `ingest/xlsx_styles.py:84–119,455–459,508–519` treated a conditional solid without saved colors or a bare foreground without a pattern as a definite fill. A white conditional font left logic!D4 unreadable while its roof value could still be signed. Counts, rule status, zero attributes and both selection scopes could pass too. | Check the original background for each affected cell. Keep explicit fill and ordinary static controls. Exercise parsing, strict readback, approval, release, the diagnostic interface and v9 migration. See `test_conditional_ink.py` and the [upgrade checks](../progress.md#eg-06-w29--conditional-text-on-the-original-background). |

Require independent cumulative re-review before integration.

### EG-06 · Package v10 at 2421d70

2026-12-16. The independent reviewer approved `8935b72..2421d70`,
including W01–29. No P0–P2 was reported. The review ran four groups
(61, 93, 2 and 1 checks). An additional 21 Calc conditions and two
160-row samples with 800 blocks each distinguished visible cells
(zero issues) from obscured cells (160). The HTTP and PostgreSQL
probe retained switches!F4 = 2 and blocked approval. The reviewer
reopened the draft and corrected approved downloads, checked all
five sheets, Chinese text, locations and hashes, and inspected
rendered pages. A hidden knowledge delay of zero at G6 blocked
publication. The corrected copy published once and reopened with
three matching inputs. The review included Chromium and Calc,
with no full CI, desktop Excel, live model or two-version deployment.
See the author's separate [two-version checks](../progress.md#eg-06-w29--conditional-text-on-the-original-background).

| ID | Evidence and impact | Disposition and regression |
| --- | --- | --- |
| V10-N1 P3 | `api/intake.py:255–265` and `workflow/stages.py:90–92` intentionally reject a partial upload when the original ledger cannot be reproduced. `docs/api.md:529` and `ui/assets/app.js:35` did not explain how to replace the full set after the HTTP 409. | Retain the rejection. Explain the complete upload, inspection and rerun. Exercise the failure, same-form recovery and immutable old receipt in `test_workbook_policy_ui.py`. |

### EG-06 · Visibility, worksheet inventory and native formulas

Independent inspection of `8935b72..02c58ab` found new defects before
interruption. No approval was recorded. Recovered the reviewer's 26
synthetic probes from the original test inputs. The integrating author
reproduced 16 failures and ten controls on the unchanged parser. In
the five negative HTTP trials below the preview was complete, the
run succeeded and the signature returned 200 with a committed approval.

| ID | Confirmed trigger and effect | Required correction and regression |
| --- | --- | --- |
| W1 P1 | `ingest/xlsx_native.py:135–161,359–365` accepted `;;;`, a literal replacement for the text or repeated strike flags ending in false. | Inspect the original number format, cell and base styles and every strike declaration. Keep a blocked draft, reject first signatures and retain existing receipts. |
| W2 P1 | `ingest/xlsx_native.py:183–216` read only the first Office 2010 conditional range. A later range covered the signed statement. | Include all target lists and both native differential style forms. Exercise the exact target and an unused range. |
| W3 P1 | `ingest/xlsx_parser.py:125–128` dropped a declared worksheet whose target part was missing, including a synthetic restriction. | Check declarations, relationship IDs, types, unique targets and presence before projection. Reject ambiguous uploads without advancing the generation. |
| W4 P2 | `ingest/xlsx_parser.py:165–192,426–451` accepted overwritten and unbound shared formulas, intersecting arrays and misplaced anchors. One malformed master raised a raw tokenizer error. The library accepted a date prefix with trailing text. | Validate formula membership, ownership and complete date forms on original bytes. Keep valid caches distinct. Reject unreadable sources with a typed error. |
| W5 P2 | `ingest/xlsx_parser.py:179` discarded the union of sparse hyperlink bounds. The dense grid exceeded a 100-cell budget unnoticed. | Charge the full rectangle. Test both grid modes at and beyond the inclusive limit. |
| W6 P2 | Follow-up on the proposed W1 fix accepted optional numeric zero sections and worksheet views that suppress zero. The W3 fix accepted competing sheet lists and duplicate main workbook declarations. | Require a visible zero position or flag the style. Preserve Boolean false and text zero. Inspect the raw inventory before the library picks a declaration. |

W1–6 locally verified on the patch following `760642d`. The recorded
HTTP controls, parser and knowledge checks, UI diagnostics and
upgrades from both former policies are in the [verification record](../progress.md#eg-06-w16--integrated-regression-on-760642d-plus-the-candidate).
Independent cumulative review pending.

### EG-06 · Workbook identity, authoring and display on dcc92d9

The independent follow-up repeated 115 focused tests and the original
26 probes, including real uploads. It ended before an approval.
The part and authoring observations led to the reproductions below.
The integrating author repeated the web cases and checked the rendered
synthetic samples. These are correctness checks on the local reader.

| ID | Confirmed on dcc92d9 | Correction and evidence |
| --- | --- | --- |
| W7 P1 | `ingest/xlsx_parser.py:70–90,134–177` let the workbook relationship select a different sheet, style or shared string table than the reader. An order showing DIAL-B could sign as DIAL-A. A mistaken chart role also returned 500. | Reconcile native parts for orders and knowledge before interpretation. Preserve normal charts and consistent string relocation. `test_xlsx_parts.py` and live 422/409 checks. |
| W8 P1 | `knowledge/authoring.py:63–101` read subordinate values beneath merges, including a rule action or review mark hidden in the authoring view. Publication returned 201. | Flag the original merged range and every active row it covers. Preserve unaffected rows. Test both attribute tables, rules, an unused decoration, publication and the mobile view. |
| W9 P1 | `knowledge/authoring.py:162–174` accepted trailing text on an effective date. `ingest/xlsx_parser.py:197–230` concatenated rows from different grids. The authoring path also lost repeated sheet names. | Require a complete date, a unique sheet inventory and one data grid. Check the date target, clean dates, duplicate row groups and a real database release attempt. |
| W10 P1 | `ingest/xlsx_styles.py:48–57` skipped bracket directives capable of changing or hiding a text token. Both the currency prefix and the white display led to persisted signatures. | Flag uncertain color and text decorations. Preserve the raw source in unresolved orders. Recheck review marks and order identifiers, including ordinary red text. |

W7–10 **FIXED_AND_VERIFIED** by the integrating author. See the
[reader and upgrade checks](../progress.md#eg-06-w710--workbook-identity-and-authoring).
A fresh independent review covers the full EG-06 range before integration.

### EG-06 · Displayed values and chart sheets on 0aefb36

Independent review of `8935b72..0aefb36` verified W1–10 on the
reported examples. 247 focused, 311 feature and 65 live database
and browser tests passed. Recompiled the reference and compared
all three files. On 300 synthetic rows, each parse retained 1,500
blocks. The conditional strike affected 300 cells. The unverified
formula retained its missing result. Nineteen of 31 additional
checks exposed the following issues. Verdict CHANGES_REQUESTED.

| ID | Confirmed on 0aefb36 | Remedy and regression |
| --- | --- | --- |
| W11 P1 | `ingest/xlsx_native.py:183–194,213–227` and `ingest/xlsx_styles.py:78–83` missed data bars and icon sets with hidden values. An effective date and a zero time in attributes could publish. The hidden count in `switches!F4` was current. | Check native and extension flags, all target lists, hidden zero and effective date, ordinary visible controls and release refusal. |
| W12 P1 | `ingest/xlsx_styles.py:86–121` and `ingest/xlsx_native.py:153–159` accepted white on a pale fill and matching ink and paper. Concealed `logic!B4` and review state values led to an actual signature or publication. | Check styles, runs and conditional changes in both readers. Reproduce with solid pairs, inherited styles, text partly hidden by a fill and visible controls. Test signature and publication separately. |
| W13 P2 | `knowledge/compiler.py:153–156`, `knowledge/authoring.py:44–54` and `orders/native.py:83–90,110–129` accepted the name of a chart as a worksheet. Requests for Rules, ConfigAttributes, Decision or Selections returned 500. | Require the ordinary data sheet before reading it. Test the CLI, blocked release, 422 without advancing the order and ordinary workbooks in `test_chart_roles.py`. |
| W14 P1 | `ingest/xlsx_styles.py:29–54` allowed display prefixes from formats such as `yy/mm/dd@`. An altered identifier or review state still permitted a signature or publication. | Check the native type before interpreting a mixed date and text section. Test retained identifiers, native dates, separate text sections, conditional ranges and browser diagnostics. |

See the [repair record](../progress.md#eg-06-w1114--displayed-values-and-chart-sheets)
for retained history, controls, comparison boundaries and the next review.

### EG-06 · Section formats, rich text and tints on 9702bbd

A fresh review of `8935b72..9702bbd` confirmed the earlier W1–14
reproductions, with 169 focused cases, 647 regressions and eight
browser cases (nine deselected). The three reference files matched.
A 200-row trial retained 1,000 blocks. Thirteen of 23 additional probes
failed. Verdict CHANGES_REQUESTED. The integrating author reproduced
the service behavior and added W18 using a separate rendered sample.

| ID | Trigger and effect | Correction and regression |
| --- | --- | --- |
| W15 P1 | `ingest/xlsx_styles.py:195–200,259–264,314–316` did not compare section-specific ink with the fill. Red text on red at `logic!B4` could be signed. The black review mark on black at `Rules!O2` could publish. | Select the effective text or numeric section and check its color on the saved and possible conditional backgrounds. Include inherited styles and negative and zero sections. |
| W16 P1 | `ingest/xlsx_styles.py:155–209,259–264,286–287`, `ingest/xlsx_native.py:197–205,479–491` and `knowledge/authoring.py:202–235` accepted a displayed 0 or 21 for a count of 2 at `switches!F4`. The zero time in `ConfigAttributes!G6` could display as 01. Both reached approval or publication. | Require a supported format that preserves the sign and significant digits. Check scaling, extra characters, rounding, inherited dates and normal decimal grouping through the reader and actual service. |
| W17 P1 | `ingest/xlsx_styles.py:217–241`, `ingest/xlsx_native.py:207–225,310–358` and `knowledge/authoring.py:36–47,134–135` skipped rich colors under a complete conditional pair. The suffix of CONFIRMED disappeared on the fill. The same problem hid the last digit of a submitted or parent choice. | Check every explicit run against each applicable fill within a shared work budget. Test both decision sources, knowledge release, visible rich text and overlapping conditional ranges. |
| W18 P1 | The W15–17 candidate still compared only untinted pairs for contrast. In `ingest/xlsx_styles.py`, the font marker missed black tinted to white and light ink tinted to black. Two approval requests returned 200 and two knowledge publications returned 201 despite invisible content. | Transform saved lightness before measuring contrast and flag indeterminate backgrounds. Test font, theme, rich runs, gradient, pattern and conditional changes through the native reader and web service. |

See the [integrated display checks](../progress.md#eg-06-w1518--formats-rich-text-and-tints).
These reproductions and their controls use synthetic workbooks only.

### EG-06 · Display and scalar agreement on dd8cc81

The independent reviewer checked `8935b72..dd8cc81`, including the
related knowledge paths. All 127 existing controls passed. Fourteen
of 28 new controls failed. A second author confirmed mixed-date
rendering in independent office documents. The original clean
reference files were unchanged. Verdict CHANGES_REQUESTED.

| ID | Trigger and impact | Correction and regression |
| --- | --- | --- |
| W19 P1 | `ingest/xlsx_styles.py:323–345` allowed a black color scale to obscure a switch count of 2 and a delay of 0. Both approval and knowledge publication succeeded. | Check all saved scale or bar colors against the effective text, including intermediate colors and extension rules. See `test_graphic_visibility.py` and the signature controls in `test_native_order_policy.py`. |
| W20 P1 | `ingest/xlsx_styles.py:194–210,305–315` accepted a rule date of 2025-07-08 displayed as 00:00. The service published the rule. | Check the calendar and every required time component at each effective style. Compare rendered mixed sections with separate text sections and retain both original types. See `test_date_visibility.py` and `test_authoring_cells.py`. |
| W21 P1 | `ingest/xlsx_parts.py:30–35,118–147` omitted the theme from the inventory. The renderer used a different accent from `ingest/xlsx_styles.py:49–58`. The invisible connection and approval state still allowed signing and publication. | Bind relationship, part declaration, root and reader together. Check competing and absent themes, ordinary literal colors and later generations in `test_xlsx_parts.py` and `test_native_order_policy.py`. |
| W22 P1 | `ingest/xlsx_native.py:438–442`, `ingest/xlsx_parser.py:299–305` and `knowledge/authoring.py:197–205` treated 0.10000000000000001 in the sheet as agreement with 0.1 in the body and published it. A clear 0.2 mismatch failed as expected. | Require exact decimal readback before accepting the native number. Exercise both discrepancy directions, caches, exponent notation, large integers and actual publication in `test_native_precision.py` and `test_knowledge_compiler.py`. |

See the [author's checks](../progress.md#eg-06-w1922--reconcile-rendered-fields-and-native-values).
A fresh review must cover the cumulative feature and the retained records.

### EG-05 · Local commands

P3 FIXED_AND_VERIFIED locally after `dcc92d9`. Reproduced the three
CLI failures in the original plan and corrected the destination
sequence, Python examples and dependency instructions. See the
[clean command rehearsal](../progress.md#eg-05--verify-local-guide-commands-in-a-new-checkout).
Cumulative integration review is still pending.

EG-05-R P3. A read-only check at `6643288` found that the
rehearsal described seven scripted proposals as seven orders eligible
for approval. Only one decision in each group was eligible. The
[recheck](../progress.md#eg-05--reconcile-decision-eligibility-and-advice-counts)
separates these counts and preserves the original observations.

EG-01 K03-D P3. The same audit found an unconditional promise that
identical bytes would keep approval current. The [service contract](../api.md)
allows an explicit full import when an alias upgrade prevents replay.
Align the design and the [recovery steps](../review-demo.md#check-recovery-and-historical-views)
with the tested new generation and retained signature history.

EG-05-M P3. The plan's earlier vLLM example used a name and server
outside the supported adapter. An offline constructor check rejected
the name before dispatch. The plan now points to the pinned local
service and explicitly defers other backends.

### Earlier gates · Integrated disposition at 58c4a89

Findings below use their original review namespaces. In particular,
the EG-01 K03 source claim and the joint K03 interpretation change
have separate verification paths. The earlier requests for changes
and their reproductions remain in this file. The final disposition
for every repair group in this table is `FIXED_AND_VERIFIED`.
For documentation findings the resolution describes the actual
limits of the supported workflow.

| Scope | Findings | Verification trail |
| --- | --- | --- |
| EG-01 | a, b, c and R1–6 | New native profiles, explicit scopes, device operands and behavior conflicts through `760642d`. |
| EG-01 | C01–05, D01–04, E01–04, F01–04 | Current and historical signals, effective requirements, corrected fields and review persistence through `3c92b41`. |
| EG-01 | G01–05, H01–04, I01–05 and J01–06 | Names, active claims, terminal identity, opposing evidence, assignments and export through `7de6d37`. |
| EG-01 and joint | K01–03, joint K03 and K03-R, K03-D, L01–02 | Linked evidence, replacement and authority on retained decisions, including the recovery instructions, through `d6463f2`. |
| EG-01 | M01–02 and N01 | Worker checks, baseline rows and validation citations at `fe8ef0e` and `6a28fb2`. |
| EG-01 and joint | O01, S01–03 and JOINT-O-S02 | Mixed family retrieval, signed exclusions and active or conditional rule citations at `a23f44b` and `c931f41`. |
| EG-01 | Q01, P01–02 and UI01 | Fixed-pool allocation guard at `4b0f022`. Separate rejected dependencies, actions, verified v1 readback and v2 export at `0d310e3`. Independent child demand and source block mapping with v1–v3 readback and scoped demand locators at `a73cd7b`. |
| EG-02 and EG-04 | Both originals, V1–9 including V1b and V6b | Native knowledge authoring and corrective diagnostics. Independent acceptance at `8385381`, followed by the integrated tests. |
| EG-03 | Original and R1–6, N1 | Private model evidence and refusal/timeout accounting. Independent acceptance at `a8ca331`, followed by the offline capture checks. |
| EG-05 | Original, R and M | Fresh local commands at `3aa5826`, updated interpretation of measurements and endpoint setup at `234bf45`. |
| EG-06 | W1–30 and V10-N1 | Package validity, hidden content, exact field display, choices, partial replacement and recovery through `a067c15`. |
| EG-06 | W31–37, including V11-01, V12-01–03 and V13-01–03 | Effective row, named and default styles at `9e9297b`, `0ac772e` and `1ba5322`. |
| EG-06 | W38–39, V14-N1 | Indexed colors, changed interpretations and operator advice about reusing an older publication at `adc76bc`. Retain historical releases. An operator still has to check older releases against current rules. |
| EG-06 | W40–41, EG06-V15-01 and EG06-V15-02 | Title decorations and reused identities at `8daaf89`. |
| EG-06 | W42–44 including EG06-V16-01 and W42-N1 | Actual title extent, display on blank positions, and styled table reach at `e245d59`. |
| EG-06 | W45–48 including EG06-V17-01 to 03 | Independent title, scope and data checks, link-only rows and exact scope locations at `40ef44c`. |
| EG-01 | P03–05 | At `a8bd753`, source-specific rejected choices, distinct role keys, missing-condition questions and v1–4 export readback. |
| EG-06 | W49–51 including EG06-V18-01 and EG06-V18-02 | At `9ae0dd3`, caption margins, effective link positions and XFD bounds. Previous file and signature retention through v19. |
| M0 | M0-01 | Number validation at `ce81929`. Check Python input types and the original decimal values before decision hashing. |
| M0 | M0-02–04 | At `8c67060`, reserved input annotations, two related order pairs, native rows, column aliases and source scope. |
| EG-01 | RK01–03 | Rule conditions, real issue operands and a stable changed-file diagnostic in 3567cbc. |
| EG-06 | W52–54 including EG06-V19-01 to 03 | At cf36c81, refuse split collections and preserve missing cache types during read and upgrade. |
| EG-06 | W55 | At cf36c81, distinguish a title-wide failure from a data cell obscured in isolation. Both inherited-style originals remain covered. |
| M0 | M0-02R1, M0-02R2 and M0-PERF-01 | At 35f31c7, path keys, reserved labels in headings, scope checks and sparse native allocation. |
| EG-01 | RK04 | At 53861b2, only include projected facts used by a cited condition or a direct reference. Preserve still-valid copies from earlier writers. |
| EG-06 | W56–58 including EG06-V20-01 and EG06-V20-02 | At 8e74525, distinguish an absent owned result from an invalid index and verify the complete native claims. |
| M0 | M0-02R3–6 and M0-TEST-01 | At d8eb549, recognize structural labels and evaluator paths and demonstrate isolation in the rendering child. |
| EG-01 | RK05–06 | At 8e207a7, use eligible scalar projections in both views, keep independent issue support and reopen partial historical reports. |
| EG-06 | W59–62 including EG06-V21-01 and EG06-V21-02 | At 76f0e33, count empty range outputs, protect merged followers and preserve the boundary before a later table at intake and first signature. |
| M0 | M0-02R7–8 | At 6ae5a3c, guard structured assignments and individual headings or name components. |
| EG-01 | RK07 | At 13d4856, preserve the file diagnostic when a historical writer cannot express a valid v5 issue citation. |
| EG-06 | W63 including EG06-V22-01 | At 9de7e5a, keep a wrapped scope out of the current table. Check the new and historical signature paths and two installed systems. |
| M0 | M0-02R9–10 | At cd41456, retain punctuation within quoted indexes and keep engineering units in the native files. |
| M0 | M0-02R11–13 | At 0a0fc04, preserve the assignment inside qualifiers and retain unqualified engineering units. |
| EG-06 | W64 including EG06-JW-01–02 | At e3d2c17, separate unverified outputs from literal boundaries and check absent versus empty Booleans. |
| M0 | M0-02R14–16 | At 2e9d68e, retain a half-open interval and reject a qualified expectation across horizontal spacing. |
| EG-06 | W65 including EG06-FC-01 | At a1e149e, keep structural scope and header checks aware of every range follower. |
| M0 | M0-02R17–18 | At 63415a7, keep decimals and reject reserved fields inside quoted assignment keys. |
| EG-06 | W66 including EG06-SC-01 | At 642b4a4, cite each formula heading once. Reopen v24 records under v25. |
| M0 | M0-02R19–21 | At b4a8d33, bind multiline keys, decode units once and preserve successive readings. |
| M0 and joint | EGJC-M0-N01 and M0-DOCX-CRLF-01 | At 58c4a89, preserve numeric types and values and logical Word breaks. Refuse unrepresentable inputs before publication. |

### EG-01 · RK07 approval at 13d4856

**APPROVED**. Independent `eg01_report_review` confirmed
RK07 (P3) in `export/workbook.py:89–138` and
`export/integrity.py:49–89,180–187`. With
`python -B -m pytest -p no:cacheprovider -q -s --tb=short`
on the candidate, the two repository cases and supplementary
probe passed in 75.60 s. All three v5 originals verified.
Altering A6 with an original or a fresh digest, or duplicating
the selected row, gave the three expected diagnostics.

The independent `rk07_signed.py` and `rk07_unsigned.py` checks
passed three in 156.97 s with real PostgreSQL, HTTP and jobs.
Four earlier modules matched a8bd753. Neither supplement
allowed approval. Without issue support the original v4
verified but v5 produced no new file. With support both had
356 evidence rows, five issues and 11 lamp links. Comparing
all five sheets with `python -B rk07_compare.py` found only
the version change. Superseded receipts remained readable.
Substituting reports and using a stale job failed.

After clearing the choice, both signed files still had 13
configurations, 354 evidence rows, no issues and only WAX.1.
The wrong creation scope and changed bytes were refused.
A fresh historical v5 matched the independent rendering.
Ruff, formatting and diff checks passed. This review did not
repeat v1–3, a complete older installation, browser, Excel or
capacity tests.

### EG-06 · W66 approval at 642b4a4

**APPROVED**. Independent `eg06_heading_check` confirmed
EG06-SC-01 is **FIXED_AND_VERIFIED** on 63415a7..642b4a4.
At `ingest/xlsx_parser.py:307–329,566–577,687–705` the
reader now records one unresolved block and issue per
affected title, without granting authority at 513–514
or 752–799. The two bounded heading rows are inspected once.

The reviewer used `python -B -m pytest -p no:cacheprovider
--tb=short -q` in an isolated archive. The prior failures,
adjacent controls, test_formula_boundaries and version test
passed 47 in 71.96 s. Nine new probes in test_independent.py
passed in 19.51 s. A2:D3 contained a Boolean false, numeric
zero, missing Boolean, missing number, formula-like text,
error, empty text and date. All eight issues in the preview,
stored order and downloaded workbook cited the correct
source once. The export contained no executable formulas.
Two earlier attempts had an incorrect expectation about
a workbook containing #N/A. First signature returned
409 WORKBOOK_POLICY_CHANGED. The detail view of an
already ineligible revision had no source_problem field
set. The reviewer confirmed refusal and no current approval.

The independent `upgrade/run25.py` verified two application
processes and one disposable schema, rejection of implicit
replacement, generation two with additional sources and
generation three signed after correction. The prior preview,
evidence, signed receipt and v5 bytes stayed intact.
`local/compare_v1.py` ran against both versions. All 16 v1
reports and two unaffected v2 reports matched byte for byte.
Fourteen affected v2 reports retained all prior blocks,
assertions and issues. Ruff, format and diff checks passed.
This review excluded the browser, full suite, model and
held-out business evaluation.

### M0 · Native approval at 58c4a89

**APPROVED** by `m0_key_check` for T02 and M0.
**M0-DOCX-CRLF-01** and **EGJC-M0-N01** are
**FIXED_AND_VERIFIED**. In `synthetic/inputs.py:42–50,359–371`
the decimal check is local to the fixture loader. At
`synthetic/renderers/fixtures.py:34–49,138–140,240–263`
the title and label produced identical Word files for
LF and CRLF, each with a single break. XLSX kept the
original characters in B4, D3 and C7.

The reviewer used `python -B -m pytest -p no:cacheprovider
-q --tb=short`. The focused 26, nine earlier probes, 125
related anchor checks and 197 related regressions passed.
Two database controls were outside this review. With
`scratch/native_numbers.py`, 16 B6 and 16 D6 values each
yielded 16 distinct file hashes, order IDs and linked order
hashes. The reviewer checked raw XML, typed reopening and
serialized reports at identical paths. Unusable numbers
at B6 raised UNPARSED_REQUIREMENT. D6 never replaced
DIAL-A. Twenty rejection probes preserved every prior
file and left fresh destinations unpublished.

The fixture command and the process without evals both
matched 29 files. The reviewer checked 54 cells, 13 titles,
M38 and M42. Ruff, formatting and diff checks passed. No
Office GUI, full suite, database, model or held-out business
evaluation was used by this reviewer.

**M0-YAML-NOTE-01 (P3 suggestion, FIXED_AND_VERIFIED)**.
The [authoring guide](../synthetic-data.md#inspecting-the-native-files)
now distinguishes numeric and text exponent forms. A separate
readback at 58c4a89 confirmed the suggested examples.

### Earlier gates · Joint approval at 58c4a89

**APPROVED** by `eg_joint_cache_check` for the local integration
of 452cc2a..58c4a89. The reviewer followed up b4a8d33 in a
fresh archive with local imports. **EGJC-M0-N01** (P2) and
**M0-DOCX-CRLF-01** (P3) are **FIXED_AND_VERIFIED**.

At `synthetic/inputs.py:42` and
`synthetic/renderers/fixtures.py:34,240`, 12 distinct D6
inputs retained separate world, XLSX, snapshot, assertion
and linked order identities. The historical assertions
never changed the current DIAL-A binding. Seven adverse
scalars failed at all three entry points. One oversized
integer failed on write. Bytes, inodes and modification
times of every existing file stayed intact. The reviewer
counted 1, 5, 1 and 5 physical Word breaks in the title,
body, label and value with the exact original characters
still present in the workbook.

With `python -B -m pytest -p no:cacheprovider -q --tb=short`,
54 tests passed including the nine numeric probes, six
qualifier checks, four anchor groups and related precision
tests. Two additional cases lacked a configured test database
at setup. Both passed on rerun with isolated PostgreSQL.
`python -Bu local/native_boundary.py`, fixture rendering,
comparison of all 29 files, Ruff, format and cumulative
diff checks passed. The reviewer retained the prior b4a8d33
HTTP, browser, five workbook versions and upgrade results
for the unchanged application. This review excluded the
full suite, desktop Office, inference and both unseen splits.

## T07 · Retrieval

Independent read-only review of `e9c0a3d..7e6fbbc` on 2026-12-15. The candidate
was already in local main at startup. Changes requested. The reviewer ran 13 retrieval
and 242 affected checks in isolation. All passed, yet separate synthetic probes
demonstrated the following failures. The original candidate needed repairs before
use by T08. File abbreviations below refer to `retrieval/candidates.py` (C),
`retrieval/evidence.py` (E) and `domain/contracts.py` (D) under `src/busconfig`.
Regression names omit the `test_` prefix in `tests/unit/test_retrieval.py`.

| Confirmed ID | Impact and trigger | Repair and regression |
| --- | --- | --- |
| R01 P1 C664 | A different order catalog silently lost required F-X and reported completion. | Check catalog identity in all policies. `catalog_mismatch_cannot_drop_required_demand`. |
| R02 P1 C726 | Dropping confirmed F-CALL from a trace made its frontier empty and complete. | Rebuild the trace at consumption and reject differences. `frontier_replays_public_trace_against_pinned_inputs`. |
| R03 P2 E228 C415 | Device B1's fields hid B2's missing observations. | Scope questions and open comparisons separately. `questions_and_open_comparisons_cover_each_instance`. |
| R04 P1 C189 D1270 | SEND and STORE omitted the shared no-retrigger paragraph. | Index and preserve the effective parent region. `parent_behavior_in_packet_and_lexical_index`. |
| R05 P2 E136 | Explicit demands in the same cell were each allocated to both owners. | Filter assigned clauses, retaining the source block. `different_explicit_demands_share_text_but_not_obligations`. |
| R06 P2 C785 | A row limit of one prevented completion even after the entire known family and dependencies were examined. | Separate raw truncation and unresolved truncation. `resolved_shortlist_limit_does_not_truncate_prepared_family`. |
| R07 P2 C533 | Historical columns multiplied scores and a foreign function's property contributed to rankings. | Restrict scoring to comparable current observations. `unresolved_copies_do_not_gain_score_from_historical_columns` and `row_score_is_scoped_to_the_observed_function`. |
| R08 P1 D1299 | Changed owner, false no-match status and stripped native sources survived packet construction. | Check outcome, ownership, material and the independently projected family. `known_family_packet_rejects_changed_owners_missing_sources_and_false_status` and `context_pins_released_family_even_if_candidate_digest_is_replaced`. |
| R09 P2 E77 | An applicability conflict tainted a neighboring behavior using the same native assertion. | Preserve demand conflicts while narrowing the contrary role to disputed clauses. `demand_conflict_does_not_taint_a_behavior_in_same_native_cell`. |
| R10 P2 C613 | Exact reviewed alias without token overlap produced empty matches and no review source. | Bind the exact mapping to native clauses and source references. `alias_hits_retain_native_scope_and_review_source`. |
| R11 P2 C646 | An explicit unknown F-X with SEND.1 never received lexical fallback in function mode. | Aggregate by unknown owner, retain both passes and tentative leads. `function_policy_explores_unknown_function_without_promoting_it`. |
| R12 P1 C375 E212 | 129 unresolved devices eliminated both configurations. A document-level parser issue also disappeared. | Keep affected fields open and propagate parse scope. `link_scope_limit_disables_unsafe_hard_filters` and `partial_document_blockers_reach_affected_context`. |

The separate integration observation on native Mica prose and field mapping is a
T08/T09 prerequisite. Existing ranks in development references are not runtime
measurements. Reuse the catalog index during T09 preparation.

Independent re-review `e9c0a3d..8d2f599` passed 30 focused checks and 390
unit/integration checks. All twelve original probes passed. R01–R12 at their
original entry points are FIXED_AND_VERIFIED. Re-review also confirmed two
additional cases that block integration.

| Confirmed ID | Impact and trigger | Repair and regression |
| --- | --- | --- |
| R13 P2 C559,732 | A linked copy under multiple owners supplied a zero that erased a comparable observation. Swapping two rows changed −1/+1 to 0/0. | Deduplicate by revision, observation and signed value. Replay in reverse and move the unambiguous copy through four positions in `out_of_scope_copy_cannot_erase_a_comparable_observation`. |
| R14 P1 C701 E239 | Old DTOs without a registry silently dropped required calls. The direct projection entry also accepted an inconsistent catalog. | Require a replayable T06 order and consistent catalog. Reject changed families at direct retrieval. See `legacy_order_needs_reinterpretation_before_retrieval`, `direct_order_projection_rejects_catalog_mismatch` and `direct_retrieval_rejects_changed_family_scope`. |

**Disposition at `eb5f3ed`** All R01–R14 FIXED_AND_VERIFIED. The independent
reviewer approved local integration of the cumulative feature from `e9c0a3d`.
In a fresh archive, 37 retrieval and 138 affected tests passed. Both fixed-byte
row permutations now scored −1/+1, even on repeated, reversed replay. Context,
catalog, family and old-trace bypasses were rejected. Valid three-policy closure
and packet JSON round trip passed. No outstanding T07 blockers.

## T08 · Engineering verification

Independent read-only review of `3afb549..8ef5fdf` on 2026-12-15. Changes
requested after 79 focused and 536 full tests passed in a separate archive.
Five independent synthetic probes identified the cases below. Locations
refer to `src/busconfig`, with C, B and J denoting `validation/candidate.py`,
`behavior.py` and `composition.py`. Regression names are searchable stems
in the corresponding unit tests. All sixteen were reproduced at the behavior
boundary. Confirmed fixes listed here require a second cumulative review.

| Confirmed ID | Trigger and impact | Required correction and regression |
| --- | --- | --- |
| R01 P1 C116–141,222–255 | Replacing the parsed ANY with ALL or changing a derived SET value converted a mismatch to a pass. | Replay the registered source, identity and operands before validation and pruning. `mutated_native_requirement`, `agreed_derived_value`, `modified_derived_value`. |
| R02 P1 C152–181 | A missing block certified a released attribute. | Require evidence from the candidate's own source blocks. `foreign_evidence`. |
| R03 P2 domain/serialization.py:11 | A JSON number with an excessive exponent aborted native interpretation. | Convert unsupported decimal precision to an unparsed residual. `excessive_decimal`. |
| R04 P1 domain/contracts.py:1539–1556 | Inapplicability alone, a model verdict or an evidence-free check could confer eligibility or preference. | Require at least one independently supported applicable hard pass and independent support for each count. `eligibility_requires`. |
| R05 P1 J211–246,333–369 | A withdrawn producer still passed a trace. | Reject withdrawn participants. `ineligible_or_inverted_source`. |
| R06 P1 J139–179 | Opposite actual output polarity passed matching port labels. | Compare formal levels, edge, width and reset with both declarations. `connected_candidate`. |
| R07 P1 J300–313 | A synchronized bypass hid a dead signal predicate. | Restrict joint witnesses to direct input edges on a connected graph. `dead_input`. |
| R08 P1 J58–123 | A request for an unrelated third owner passed. | Require native replay for a resolved, required participant. `request_must_be_allocated`. |
| R09 P1 B273–287 | Nominal delay agreement hid a wider tolerance. | Check interval containment and the exact trace assumption. `candidate_tolerance`, `connected_candidate`. |
| R10 P1 C225–244 | A historical block could restrict the domain to hide a mismatch. | Check both assertion and block references against current supporting evidence. `reference_only_block`. |
| R11 P2 C41–55,87–99 | Whitespace-only set and sequence members matched. | Preserve unknown status for blank entries. `blank_member`. |
| R12 P2 B38–61,116–136 | Empty domains and a hidden ill-typed ANY branch could pass. | Validate every predicate operand and finite domain before simulation. `empty_domains`, `bad_predicate_types`. |
| R13 P2 C22,66–86 | Integer zero from a DECIMAL workbook definition became unknown. | Accept integers and finite represented decimals for EQ and ranges and exclude Boolean values. `decimal_follows`. |
| R14 P1 knowledge/rules.py:282–288 | Model failure alone removed a choice and raised dependency conflict. | Only independently proven required failures prune. `only_independently_proven`. |
| R15 P1 C222–235,314–320 | A field match concealed an unassessed material output with no positive behavior clause. | Flag material outputs even in that case. `no_positive_clause`. |
| R16 P1 C222–256 | Two devices' rules masked one another's unassessed actions. | Group behavior by resolved device and keep one shared revision. `behavior_is_verified_per_resolved_instance`. |

Additional observations addressed in this repair include indexing bounded
signal sets, keeping unprojected bindings open (`declared_binding`) and
collecting unknown allocation reasons after joint failure. A native delay
without an initial state or complete reset metadata remains unknown by design.

### T08 · First cumulative re-review

At `80bd3b4` the same reviewer independently replayed the original five sets
of probes from a new archive and ran 112 T08, 151 T08/rules and 573 full
tests. R01–R16 are **FIXED_AND_VERIFIED**. New probes requested a second
repair before integration. The following locations refer to `80bd3b4`.

| Confirmed ID | Trigger and impact | Correction and regression |
| --- | --- | --- |
| R17 P1 orders/replay.py:30–104, C300–319 | A forged native or model Item or Component ID moved evidence between functions or combined two devices. | Replay identity before projecting trusted evidence. Block changed projections, exclusions and composition claims. `identity_replay`, `evidence_projection`, `changed_owner_does_not`. |
| R18 P1 orders/replay.py:44–51, C335–352 | Removing both a behavior requirement and its reference allowed the remaining fields to pass. | Rebuild every clause, derived assertion and required reference from the cell evidence. `omitted_native_behavior`. |
| R19 P1 J131–177,231–242 | Missing initial level, missing reset, unsupported formalization or unrelated evidence produced a proven port failure. | Verify definition, support and required metadata first. `incomplete_driver`. |
| R20 P2 orders/replay.py:74–77, C129–139, engineering-validation.md | A native assertion relabeled as a human confirmation was unreachable despite broader documentation. | Keep native claims immutable. Removed the unreachable branch and clarified the separate T12 review boundary. `human_origin`. |
| R21 P2 J156–200,330–365 | A simultaneous lamp delay blamed the correctly driven event. A sender port error was assigned to the receiver. | Compare individual endpoints and witness output differences. `simultaneous_witness`, `wrong_port_owner`. |

The allocation bound also suppresses per-obligation diagnostics over the
limit. `oversized_allocation` checks the unknown result without expanding
an oversized trace. R17–R21 are **FIXED_AND_VERIFIED**.

### T08 · Integration decision

Independent read-only cumulative review of `3afb549..7d0994c` approved local
integration. The reviewer used a third archive and replayed all seven probe
scripts. Results included 128 T08 and 288 affected tests, 162 independent
Boolean comparisons, 180 timing-window checks and a canonical round trip of
the native field and connected-trace positive controls. Eight unique port
checks and three allocation results passed. The 257-allocation probe stayed
unknown with no expansion. All 36 runtime modules were checked for evaluation
imports. No new blocking findings. The integrating run covered all 590 tests.
The caller still supplies the original sources, input domain and catalog.

## T09 and integrated M1 · First review

Two independent reviewers inspected `6df2fd4..58bacfb` on 2026-12-15 from
separate archives. Both requested changes. The T09 reviewer passed 91 focused
checks, independently enumerated 48 small problems (20 unique, 15 ties, 13
infeasible), and regenerated the E01 CLI example. The M1 reviewer passed the
580-test gate plus 109 other checks, examined 14 native orders and reproduced
both experiments. Both found failures outside those tests. Duplicate findings
are listed together. **I** numbers refer to T09 and **INT** numbers to
M1-INT. Locations refer to the original candidate. The tables record the
specific counterexample, impact, remediation and regression. Source paths
are under `src/busconfig` unless otherwise indicated.

### Order, planning and independent validation

| Confirmed ID and severity | Location and trigger | Repair and regression |
| --- | --- | --- |
| I01 / INT-06 P1 | orders/native.py 164–205, orders/replay.py 48–84. Attach M38's duplicate submission to a complete schedule, or strip the original issue on reload. Approval remained possible. | Reconstruct identity, role, scope and submission findings at replay and preparation. `metadata_replay`, `removed_submission`. |
| I02 / INT-05 P1 | validation/constraints.py 67–110. A forged earlier date disables FOLLOW.1, allowing SEND.1 with DC.1. | Pin the effective date to the reviewed Mica registry on first read, reload and decision. `metadata_replay`, `local_tie_resolved_globally`. |
| I03 / INT-04 P2 | validation/order.py 268–289,339–422. Changed methods, behaviors, unknowns and questions passed with old evidence. | Rebuild full coverage records and reject unresolved questions on closed assessments. `coverage_certification`, `unresolved_question`. |
| I04 / INT-01 P1 | domain/order_demands.py 69–105,166–225. A positive trim row without a reviewed mapping disappeared from a complete order. | Preserve its native assertion and cell in an open residual. `orphan_fit` covers blank, unknown and explicit labels. |
| I05 P1 | validation/constraints.py 236–318. A bare OUT port bypassed the other owner's exclusive claim on the same identity. | Reconcile claim and port direction and ownership together. `exclusive_claim` checks backtracking and forced validation. |
| I07 P2 | selection/planner.py 69–90,422–435. Rehashing a falsified candidate check could produce a complete draft with LEVEL-D.1, though validation failed. | Rebuild preparation from actual discovery before search. `rehashing_a_changed_preparation`. |
| I08 P2 | selection/planner.py 209–218,277–294,365–370. A cutoff after two ties dropped the witness and announced final ambiguity before the winning third option. | Keep a provisional best witness and block approval on exhaustion. `exhausted_tie` compares four and five nodes. |
| INT-08 P1 | ingest/xlsx_parser.py 473–530. Hidden B or grouped B:D columns supplied current assertions and false exclusions. | Bound column expansion, preserve hidden cells as unresolved and suppress current assertions. `hidden_column`, `hidden_demand`. |

The engineering owner also tested both **plausible risks**. I05's arbitration
example produced opposing simultaneous drives on one output. INT-R1's
connected beacon remained excluded by a signed negative line. Both now
require independent support. The named arbitration policy does not establish
compatible formal drives. The Mica profile has no signed rule for spare wiring.
`opposed_drive` and `current_connection_conflicts` cover these decisions.
The reviewer did not establish the worst-case memory hypothesis for rejection
traces. T15 resource measurement will report actual use and its scope.

The eight confirmed rows and the two additional safety checks are
**FIXED_AND_VERIFIED** in focused and affected tests. Cumulative independent
approval is still required.

### Draft, experiment and operating boundary

| Confirmed ID and severity | Location and trigger | Repair and regression |
| --- | --- | --- |
| I06 / INT-02 P2 | pipeline.py 31–38,90–118,160–201. Another plan could appear with the original decision's eligibility. | Check the validated plan digest and cross-file identities and data before rendering or writing. Regenerate the manifest and Markdown during file verification. `draft_splice`, `rewritten_example`. |
| I09 / INT-03 P2 | evals/runners/ablate_retrieval.py 36–46,225–278 and scripts/check_artifacts.py 65–92. Wrong choices, conflicts, incomplete search or fixed-arm model calls passed when the outer digest was refreshed. | Recompute reference and signed-score judgments and verify settings, candidate IDs and usage independently. `falsified_paired_result`. |
| I10 P3 / INT-07 P2 | cli.py 97–115. Disk exhaustion during write returned invalid-input code 2. | Treat storage failure as operational exit 3, retaining redaction and no partial output. `storage_failure`. |

These three rows are **FIXED_AND_VERIFIED** in the T09 suite. The M1
review's exit-code severity takes precedence because §5.5 specifies it.
The initial 10 and 8 findings represent 11 distinct confirmed problems.
No gold answer changed. Independent review of the repaired code follows.

### T09 and integrated M1 · Cumulative re-review at fc3e34b

Two new fixed-archive passes verified I01–10, INT-01–08 and the wiring
risk. T09 passed 48 targeted tests, three hidden-column tests, 48 enumerated
resource cases, output error probes and the exact CLI comparison. M1
verified six additional native CLI variants, simulated and real file size
failures with exit 3, the 14 normal orders and the four paired cases.
Both reviewers requested changes for three additional confirmed findings.

| Confirmed ID and severity | Location and trigger | Repair and regression |
| --- | --- | --- |
| I11 P1 | validation/constraints.py 126–133,278–285. Drive names differing from the physical output bypassed arbitration checks, allowing opposing commands. | Resolve the destination using OUT ports. Compare normalized transitions, defaults and interface parameters. Verify formal source membership. `test_shared_outputs.py` checks equal and opposite drives, aliases, fallback and encoding. **FIXED_AND_VERIFIED**. |
| I12 P2 | evals/runners/ablate_retrieval.py 249–279,316–357. Empty or foreign candidate IDs, empty checks and removed failure details could still be accepted. | Verify the raw and expanded inventories, independent hard checks and counts. Recompute score failure details and reproduce every case. `retains_candidate`. **FIXED_AND_VERIFIED**. |
| INT-09 P2 | scripts/check_artifacts.py 86–107. A changed split or strategy and a false summary with a fresh digest passed. | Verify split and default policy, reconstruct the summary and rerun the native example. `regenerated_manifests`. **FIXED_AND_VERIFIED**. |

### M1 and T09 · Reproduction at 7694a7b

The M1 reviewer approved this cumulative archive after 28 tests, independent
replay of E01 and the four-case comparison, 14 native controls and eight
drive combinations. The T09 reviewer verified the original I01–12 failures,
six altered candidate inventories and 48 enumeration controls. The complete
artifact verifier also detected a synchronized change to every comparison.
The reviewer requested one more repair and local integration remained blocked.

**I13 P1, confirmed.** In `validation/constraints.py:125–146,307–313` both
drivers could have the same internally inconsistent definitions, for example
assigning both true and false to one output under the same guard. The same
problem applied to differing defaults under an output's logical and physical
names. Moved normalization and individual verification into
`validation/drives.py`. Test each driver before comparing the two owners.
`matching_but_contradictory` covers eight negative cases and
`disjoint_or_constant` covers two positive controls. **FIXED_AND_VERIFIED**
in focused tests. Final cumulative review follows.

### T09 and M1 · Local integration decision at f5b50ef

Both independent reviewers **APPROVED** the cumulative candidate
`f5b50ef6c2f95bae2f3363379df607a69d19b02c`. No open blocking findings.
T09 re-ran I01–13, including four original driver failures and 13 new
controls, six port variants, six report mutations and a coordinated forgery.
All 48 small exhaustive comparisons agreed (20 unique, 15 tied and 13
unsatisfiable). The reviewer reproduced the E01 CLI bytes, exit 3 for
ENOSPC and 72 targeted passes. M1 independently exercised 32 truth table
cases including 12 contradictions, forced the conflicting selection through
the validator, passed 30 tests and replayed the artifacts. Both used the
fixed source archive. The integrator separately checked the entire suite,
M1 gate and packaged CLI. The sign-off applies to local M1 only.

### M2 · First development run

**M2-S01 P2, confirmed by integrator.** At `2fd23e9`,
`models/extract.py:_validate_links` checked complete input references
but admitted a preference on an unlocated two-device order. The real
service proposed the front unit with no supporting location clue.
Both links remained uncertain and there was no decision change.
`test_preference_needs_distinguishing_evidence_even_with_all_citations`
reproduced four invalid preferences including explicit negation. Added
independent corroboration and an all-alternatives control.
**FIXED_AND_VERIFIED** on the focused reproduction. The v1 output
remains in the case ledger, including the incorrect suggestion.

## T10 and integrated M2 · Initial review of 59b9115

Independent scope `fe5552a..59b9115`. The first feature reviewer reported
three confirmed P2s and 147 passing tests before the agent terminated
without a verdict. All three concern the validity of suggestions. None
changes a decision or grants approval. Require another full review.

- **T10-R1 P2, FIXED_AND_VERIFIED.** In `models/extract.py:_link_choices`
  a reviewed front alias disagreed with the native component ID, yet a
  location cue alone allowed a preferred link. Retain the resolver's
  conflicts and size limits, block preferences on affected evidence and
  allow complete unranked alternatives. Reproduced the reviewed alias,
  neutral response and a second key crossing a 129-row group.
- **T10-R2 P2, FIXED_AND_VERIFIED.** In `models/extract.py:_targets`
  and `_supported_pairs` a changed claim could disagree with the retained
  cell. Reproduced a changed function, rear to front edit and history
  promoted to current. Replaying the native ledger before either
  operation rejects all three with zero model calls. Positive controls
  still admit a current, explicitly supported preference and paraphrase.

- **T10-R3 P2, FIXED_AND_VERIFIED.** `models/packet.py:_active` verified
  retained candidates only. Reassigning LEVEL-B's failing comparison
  to the passing LEVEL-A in E01 and rehashing the packet silently removed
  the correct option before dispatch. Reproduce exact typed exclusions
  and require independent matching hard failures before any request.
  The swapped revision, a foreign citation, a changed operand, a different
  comparator and duplicate comparisons now stop before inference. The
  original complete family still passes. The domain contract already
  rejects dropping all excluded rows from the known-family inventory.

### M2 · Native source integration at 59b9115

- **M2-INT-03 P2, FIXED_AND_VERIFIED.** The independent reviewer
  reproduced R1 from the other table and found a second path.
  `models/extract.py:propose_links` could reconsider a REJECTED pair by
  supplying a different registry on a linked order. Reject this call
  before inference and replay the resolver from the original source
  issues only. Both same-location paths tested. Preserve the one
  original conflict without making a second copy.
- **M2-INT-04 P2, FIXED_AND_VERIFIED.** Independently reproduced R2
  on both linked and interpreted inputs. A changed assertion could supply
  a location or a function absent from its quoted native cell. The fix
  in `3c2e137` now has additional linked-input and planned-use regressions.

### M2 · Measurement integrity at 59b9115

- **M2-INT-01 P2, FIXED_AND_VERIFIED.** A paired eligibility regression
  was counted but discarded by `compare_models.py:run_cases` before
  writing the case rows. Separate structural validation from the strict
  decision gate. Save complete adverse observations first, then fail the
  CLI. Both simulated false eligibility and a changed report preserve all
  18 offline rows and return exit 3. No changes to the quality gate.
- **M2-INT-02 P2, FIXED_AND_VERIFIED.** `model_results.py:_telemetry`
  trusted impossible provider counts, missing or reused IDs, orphan
  retries and overlapping serial times in a rehashed new report.
  Enforce integer counts, provider bounds, budget and ordered request
  checks including splits, and reconcile measured intervals. Eighteen
  edited records fail after recomputing digests and totals. The client
  control with two transport retries separated by a schema repair
  passes. The original independently pinned HTTP captures were unaffected.

### M2 · Explicit identifiers and non-applicable values

The integration reviewer requested changes on six issues in
`fe5552a..59b9115`. Their 183 tests, M1-only replay against all 54 rows,
original code fingerprints and independent capture checks passed. This
verifies the history, without claiming an independent second live run.

- **M2-INT-05 P2, FIXED_AND_VERIFIED.** `models/extract.py:_targets`
  incorrectly applied label syntax to explicit `Function ID` cells.
  Native LAMP7, F-Lamp and lamp therefore allowed the wrong function
  suggestion. Use the same explicit identifier grammar as deterministic
  linking. Test exact matches and mismatches for all three and F-LAMP.
- **M2-INT-06 P2, FIXED_AND_VERIFIED.** The same projection erased
  blank, slash and inapplicable fields as JSON null. Keep state, raw text,
  cell identity and native applicability evidence for non-known values.
  Require the cited false flag on the same current row and scope.
  Five distinct input states now have five distinct packet hashes.
  Dropping, substituting or concealing the applicability evidence blocks
  the request. Known false and zero remain different.

### Cumulative review of 8e179c8 · Source restrictions

A fresh T10 reviewer ran 196 model tests and 174 regressions, checked
the historical measurement trees, then requested changes. The integration
reviewer independently confirmed INT-01–06 closed, ran 196 model tests,
replayed 54 decisions and requested two further fixes.

- **T10-C01 P2, FIXED_AND_VERIFIED.** In `models/extract.py:_targets`
  a projected SET Item could replace an actual F-LAMP cell with F-LATCH.
  Use only native columns for row metadata, device positions and
  observations. Covered Item, Component, Device and derived Location
  through both public interfaces.
- **T10-C04 P2, FIXED_AND_VERIFIED.** The link adapter could use a
  knowledge, attribute or experience document to support a preferred
  device. Both interpreted and linked inputs now require order roles
  before any request. Six wrong-role controls blocked.
- **T10-C05 P3, FIXED_AND_VERIFIED.** Changing a slash from not applicable
  to missing while removing its extra citation defeated the single-edit
  checks in `orders/replay.py`. Keep the controlling header on the parsed
  block and reconstruct applicability from the native row. Coordinated
  assertion edits now fail. The original parsed blocks and profile
  remain the trusted evidence boundary.
- **T10-C06 P2, FIXED_AND_VERIFIED.** A 257-clause cell copied its last
  exception 258 times in the preflight buffer. The observed growth was
  quadratic. Exhaustion was a risk, not a measured crash. Store one
  complete shared cell context, retaining individual spans and coverage.
  The 257, 513 and 1,025 clause controls show bounded growth and zero
  dispatches, preserving all source issues.

### Cumulative review of 8e179c8 · Candidate comparisons

- **T10-C02 P2, FIXED_AND_VERIFIED.** `models/compare.py:_finding`
  attributed a joint failure to every requirement. INK.2 satisfying A
  and missing B could be described as failing both. Recheck each cited
  member on the same input domain. Individual findings now distinguish
  a matching A from a failing B, with no change to the joint veto.
- **M2-INT-08 P2, FIXED_AND_VERIFIED.** At `8e179c8` exclusion replay
  mixed engineering conditions with dictionary fields. M41's F-LAMP
  packet, accepted at `59b9115`, incorrectly lost its DC.1 comparison.
  The shared retrieval predicate now omits local conditions. Independent
  validation still checks them. Native M41 passes, substituting the real
  engineering failure for the dictionary field is rejected, and all
  five falsified E01 exclusion tests still block dispatch.

### Cumulative review of 8e179c8 · Rehashed report controls

- **T10-C03 / M2-INT-07 P2, FIXED_AND_VERIFIED.** Both reviewers found
  `evals/runners/model_results.py` allowed an impossible first-call
  budget failure and contradictory status/error pairs. The integration
  reviewer also demonstrated a partial obligation list, an unknown
  candidate and an APPROVE label. Recompute available budget in order,
  validate allowed status by stage, distinguish preflight and dispatched
  errors and reconcile the initial inventory with the control. Nine
  rehashed report mutations now fail. The actual service texts cannot
  be recovered from redacted hashes. Independent capture pins still
  protect the original bytes.

### Cumulative review of e51dfd3

The M2 integration reviewer approved after 159 tests and independent
native, adverse outcome and replay probes, including the reversed
behavior cases. The T10 reviewer ran 223 tests, closed C01–C06 and
M2-INT-07–08, and requested a further change. Both confirmed the
previous fixes on isolated copies.

- **T10-C07 P2, FIXED_AND_VERIFIED.** In
  `models/compare.py:_finding`, a joint PASS check for material outputs
  L and J had been broken apart. Each member then lacked the other
  output. Recheck members only to explain a joint failure. Both the
  exact two-output case and the control without a material output list
  accept supported findings. Joint failures still veto support.
- **T10-C08 P3, FIXED_AND_VERIFIED.** The new report validator could
  admit invalid action vocabulary for source-side results. Restrict
  these frozen cases to possible source labels and known functions.
  Reject three impossible labels and retain three permitted but
  incorrect labels for scoring. The previous byte pins were unaffected.

### M2 · Final independent decisions on afbb4d5

Both reviewers independently approved the cumulative local integration
`fe5552a..afbb4d5` from separate clean archives. No blocking items remain.

- The T10 reviewer ran all five model files (232 passing), varied the
  order of answers/conditions, challenged the failure attribution and
  checked attribution to the measured code. Three impossible labels
  failed closed and four wrong but admissible labels counted as errors.
- The M1→M2 reviewer ran the comparison, report and behavior files
  (123 passing), `scripts.check_artifacts`, `compare_models --split dev --offline`
  and separate probes. Joint PASS and FAIL were preserved with either
  output order. Of 27 source-label probes, 12 illegal labels were rejected
  and nine admissible errors counted. Two injected wrong exclusions on
  native sources remained errors. Two unsupported location links failed
  closed. Eligibility and all decisions were unchanged.

Both also passed cumulative whitespace checks and verified the third
archive against `e51dfd3`. These were offline rechecks. Only the three
recorded runs in the [endpoint notes](../model-endpoint.md) used real
inference. Keep inference optional and disabled by default.

## T11 · First independent review of 896444f

A read-only reviewer used `ee40219..896444f` in an archive. They reported
44 live database checks, 84 T09 and knowledge checks, one separately
simulated diagnostic failure and four additional transactional probes.
The session ended before a verdict. A fresh cumulative review is required.
Locations below are in `persistence/` at that candidate. Confirmed with
separate regression cases locally, including an isolated archive.

| Finding | Trigger and consequence | Remedy and evidence |
| --- | --- | --- |
| T11-R01 P2 | `catalog.py:19–41` registered only version IDs and owners. Two valid releases changed the Boolean engineering claim on LEVEL-A.1 while retaining its version ID. Both could be installed, including simultaneously. | `002_persistent_identities.sql` registers the exact canonical configuration. A differing claim now conflicts and rolls back. Sequential and concurrent first-use tests plus the shared-subset case in `test_persistent_identity.py`. FIXED_AND_VERIFIED. |
| T11-R02 P2 | `transactions.py:125–130` allowed a retained document ID to point at other bytes on a later upload. The same lineage could then describe different inputs. | Bind document identity across snapshots, blocks and assertions. Test hash, role and business revision changes, same-content relocation, cross-kind reuse, valid backfill and contradictory history. FIXED_AND_VERIFIED. |
| T11-R03 P2 | `001_core.sql:42–55` did not bind a stable configuration to one owner across releases. A different revision of LEVEL-A was published for F-BEACON after F-LEVEL. | Bind the stable ID to its function and the pair of stable ID and revision to one version ID. Test changing the owner in two independently compiled releases and reassigning a version slot via SQL. FIXED_AND_VERIFIED. |
| T11-R04 P2 | `001_core.sql:7–9,73–76` projected the last duplicate object key with JSONB. Direct SQL could install two F keys and a matching last selection, then the strict reader refused that revision. | Validate unique keys on the original bytes of every JSON record. `test_duplicate_selection_key_rejected_before_jsonb_projection` uses a recomputed digest and direct SQL. FIXED_AND_VERIFIED. |

### T11 · Cumulative review on 54a3011

The new reviewer used a separate archive and confirmed the original
R01–04 regressions among 59 passing checks. They ran 131 affected
tests, four concurrent upload/replacement trials with both winner
orders and a deferred failure that left no partial writes. The
review requested changes. Locations refer to that revision.

| Finding | Trigger and consequence | Resolution |
| --- | --- | --- |
| C01 P2, migration 002 lines 31–59 | Rule and attribute row IDs could be reused as document IDs. A historical document could conflict with a current one. | Migration 003 includes all three sources. Test either import order, upgrade, conflict and same-byte reuse in `test_input_bindings.py`. FIXED_AND_VERIFIED. |
| C02 P1, `persistence/evidence.py:18–26,47–76` | A new generation changed the active rule scope. An eligible calculation from the old scope stamped with the new generation replaced the working pointer. No approval was recorded. The check copied the stored context instead of deriving it. | Pin the active context and linked source ledger. Rebuild both from evidence and require a proof for native data. Regress the unreviewed scope, changed baseline, divergent metadata and absent proof. Failed writes leave no event, validation job, decision, pointer or report. FIXED_AND_VERIFIED. |
| C03 P2, migration 001 lines 96–115 | Aggregation hid a repeated, identical configuration in the raw knowledge list. The retained snapshot could not reload. | Check cardinality against distinct non-null IDs before registration. A duplicate entry with recomputed hash and one set of membership rows fails directly in PostgreSQL. FIXED_AND_VERIFIED. |
| C04 P3, recommendation, migration 002 lines 44–59 | Different snapshots could reuse a rule or template revision ID with different business meaning. The snapshot still distinguished them. | Chose stable meanings for bare version IDs too. Independently change a rule condition or template obligation in native source, recompile, and verify a conflict on the unchanged version identifier. FIXED_AND_VERIFIED. |
| C05 P3, `docs/database.md:114–119` | The complete test command omitted new identity checks. | Included every database file and exercised the updated commands. FIXED_AND_VERIFIED. |

### T11 · Reassessment of c114dc0

All five database files passed (74) plus 131 cross-module cases.
A separate reviewer exercised all six decision writes with missing
evidence, report only or stale context. All 18 failed cleanly. Both
upgrade paths registered 31/31 authoring sources. Contradictory authoring
IDs, baselines and duplicated configurations rolled back with SQLSTATE
23505, 23505 and 23514. No remaining R01–04 or C01–05 failures.

**T11-C06 · P2 · FIXED_AND_VERIFIED**. At migration 003 lines 30–36 and
63–65, `json_array_elements` interpreted a free-form `baselines` key as
a list. For example, `false` in a valid 002 snapshot prevented the
upgrade and raised SQLSTATE 22023 on new inserts too. Reproduced both
cases. Recognize the native context, check each array and require the
document structure. The regression in `test_input_bindings.py` retains
scalar and nested metadata, distinguishes false, zero, null and blank,
and checks typed backfill and rollback. A later migration alone would
never run on the affected installations. The earlier trial checksum was
confined to an isolated, unpublished feature database.

### T11 · Cumulative verdict on 2573b00

Independent reviewer **approved local integration** of
`ee40219..2573b00`. R01–04 and C01–06 are closed. A fresh archive passed
the 78 database checks and both Ruff commands. Additional probes round
tripped 48 old and new metadata payloads byte-for-byte. None registered
spurious document identities. Both valid upgrades, all three conflict
rollbacks and 18 rejected evidence mutations were repeated. The prior
131 cross-module checks apply to the unchanged Python runtime. Scope is
the persistence layer. The T12 approval service has a separate gate.

## T12 · Independent review of 2c7043f

The first reviewer reported 50 passing review tests on an archive of
`245046b..2c7043f`. They reproduced R01–04 with synthetic native orders
and real database writes. Their session ended without a verdict. An
additional check on the knowledge pin reproduced R05. All locations
refer to the initial candidate. The ten cases in
`tests/integration/test_review_preconditions.py` failed in a separate
archive, then passed against the changes below. A fresh cumulative
review is required.

| Finding | Trigger and consequence | Remedy and regression |
| --- | --- | --- |
| T12-R01 P1, `review/clarifications.py:77–90`, `domain/reviews.py:59–89` | An unsettled root could have an active connection or an explicit ABSENT clause. An opposite answer made either eligible, even for another row naming the function. | Rebuild demand with active claims and current Mica connections across all instances. Test all three combinations, unchanged state on rejection, consistent answers and a later reversal. FIXED_AND_VERIFIED. |
| T12-R02 P2, `review/service.py:29–38,55,149–155` | A worker stored evidence with validation pending. Clarification advanced the generation and only then reported NOT_FOUND. | Fetch the source report before any write. Verify VALIDATION_REQUIRED on clarification, preview, replace and clear, unchanged events and successful retries after attachment. FIXED_AND_VERIFIED. |
| T12-R03 P2, `review/service.py:29–38,53` | An unrecorded choice in a blocked run became an apparently approvable preview and child through an ordinary replacement. Final approval still rejected it. | Reconstruct review authority before changes. Preview, replace and clarification fail without events on that parent. FIXED_AND_VERIFIED. |
| T12-R04 P1, `review/lineage.py:65–70,107–129` | A lower-level writer stored the same answer on a different native order under CLARIFY. Approval accepted unrelated evidence without an upload. | Reproduce the complete expected next snapshot from the recorded parent. Regress equal answers with different native order IDs and assert no approval. FIXED_AND_VERIFIED. |
| T12-R05 P1, same replay path, additional local finding | A clarification reused the correct answer on the same order but recomputed with a second compiled release. The earlier checks approved this unrecorded knowledge switch. | Require the parent's knowledge pin throughout the active review. Exercise a second valid rule release, a passing engineering result and rejection at approval. FIXED_AND_VERIFIED. |

### T12 · Cumulative review of a1b3802

**T12-C01 · P1 · FIXED_AND_VERIFIED**. At
`domain/order_demands.py:281–295` a signed Shelf light exclusion
conflicted only with a current pin column. The same current binding
declared by a logic clause (`SET binding = DIAL-A`) still produced
EXCLUDED and the reviewer obtained a real approval. Without a signed
exclusion the new R01 check correctly refused a contrary manual answer.
A separate reproduction also found that a pin conflict lacked its
projected assertion reference. Use the same current connection set
for both checks and retain all contributing assertion IDs. In
`test_current_binding_and_signed_exclusion_have_one_rule` the two
active forms now produce a blocking conflict. No signature requires
clarification. Blank, prior and planned-only pins preserve the supported
exclusion and can be approved. No historical claim becomes current.

**T12-C02 · P2 · FIXED_AND_VERIFIED**. At `review/impact.py:33–37,66–67`
only dependencies supplied rule IDs. Correcting socket from chalk to
slate activated LIGHT.1, a REQUIRE_FUNCTION rule without a dependency
edge. Validation reported the conflict while the impact lost its cause.
Re-evaluate the effective actions for both selection maps using their
own native inputs and checked families. Include composition edges and
changed target functions. `test_impact_includes_non_dependency_rules_in_both_directions`
exercises activation, conflict and removal with the derived requirement.

**T12-C03 · P2 · FIXED_AND_VERIFIED**. At `review/clarifications.py:158–172`
and `domain/reviews.py:111–135`, an unrecognized worksheet in a second
workbook left the tag's local packet and search apparently complete.
The service recorded a confirmed gap despite PARSE_INCOMPLETE. Approval
still failed. Both the service and planner now require a clean source
inventory before evaluating a local gap. `test_order_wide_parse_loss_cannot_confirm_a_local_gap`
checks refusal, unchanged state and event count, and re-evaluation of a
previously stored confirmation. The resolved gap remains a positive
control.

The reviewer requested changes after all 60 review and 330 related
checks passed in isolation. Five other database probes passed, including
repeated answers and approval after a fresh upload. R01–05 did not recur.
The additional timing concern involves reading earlier actions for
each edit. See the [progress measurements](../progress.md).

**T12-C04 · Plausible performance risk · DEFERRED_WITH_REASON**.
`review/lineage.py:41–136` reads each parent again. In a 16-edit
measurement, reuse of a single connection reduced history verification
time. No correctness problem or timeout was observed. T13.1 owns
read-only connection reuse with a bound on connection count and the
same event validation. This item concerns speed, outside the T12
correctness gate.

### T12 · Cumulative verdict on 00a196a

**Approved for local integration** after independent verification of the
five commits and 33 changed files in `245046b..00a196a`. The reviewer
passed the five review files (68), 19 additional live database checks,
three separate rule controls, 330 related cases, both Ruff checks and
cumulative diff whitespace verification. Ten wiring combinations
distinguished actual bindings from blank, slash, prior and planned
fields. The independent rule trial activated and withdrew LIGHT.1.
An unparsed worksheet prevented gap confirmation without any event.
After a restart, an ordinary gap could be retried exactly once and
cleared by correction before approval. R01–05 and C01–03 are closed.
The C04 timing follow-up remains assigned to T13.1. The ledger now
reflects all three cumulative corrections.

### T12-C04 · T13.1 follow-up · FIXED_AND_VERIFIED

Replaced independent parent reads with one read-only repeatable-read
transaction in `persistence/history.py` and `review/lineage.py`.
`test_review_reads.py` measured 13 connections before the change and one
after it for the same five actions. The reader closes on both success
and rejection. A concurrent edit succeeds and stays outside the existing
reader's snapshot. The CPU work to replay all earlier events still grows
with history depth. This closes the earlier deferral.

## T13 · Independent worker and HTTP review of 213afbf

Range `fac20a2..213afbf`, before UI integration. The independent
reviewer ran 65 passing cases on the archived worker, real HTTP,
PostgreSQL and review reads, then 23 additional probes. Six controls
passed and 17 negative assertions exposed the conditions below.
Initial verdict **CHANGES_REQUESTED**. The first locations in the table
are relative to `src/busconfig` in that candidate. R06, R08 and R10
were recorded as risks with reproduced behavior. They are accepted
for repair, with the limits below. No ordinary caller was shown to be
able to supply a forged checkpoint. No corrupted file was shown to
alter an already persisted decision.

| Finding | Trigger and consequence | Remedy and regression |
| --- | --- | --- |
| T13-R01 P2 confirmed, `workflow/jobs.py:287–312` | Two runs of one order accepted a single cancel key. Concurrent HTTP replies were both 200. | Serialize cancellation at the order, preserve lock order and bind actor, run and key. Check one 200 and one 409, exact replay and independent orders. |
| T13-R02 P2 confirmed, `api/runs.py:68–81`, `workflow/jobs.py:57–70` | An HTTP retry failed after server defaults changed. | Reuse the first budgets on HTTP retries. Check the pinned job, changed policy, stale generation and strict direct runner calls. |
| T13-R03 P2 confirmed, `api/knowledge.py:164–167` | Two uploads of the same snapshot showed the reviewer on both imports after only one release. | Bind reviewer to the exact import. Link the approved import separately and reject a second release. Check both HTTP and browser history. |
| T13-R04 P2 confirmed, `workflow/jobs.py:159–177`, `workflow/worker.py:23–28` | After three expired claims or a version change the database recorded failure but the worker returned zero and printed IDLE. | Report termination without creating a lease. Check status, error, exit code in both one-shot and drain modes and subsequent healthy work. |
| T13-R05 P1 confirmed, `api/intake.py:137–179` | An editor rebound the same knowledge. A corrected False became True and eligible. An interrupted clarification could no longer resume. | Reject no-op rebinding after the replay lookup and expected state checks. Verify denial, unchanged generation, retained answer on rerun and successful resumption. |
| T13-R06 P2 reproduced risk, `api/intake.py:69–106,137–179` | Full, partial and renamed uploads with identical effective sources opened a new generation, losing reviewed answers. | Compare the entire merged inventory ignoring filenames in the HTTP adapter. Test full, single and renamed retransmissions. Retain explicit version changes and repository path migration. |
| T13-R07 P2 confirmed, `api/views.py:78–83`, `review/clarifications.py:158–171` | A complete family with global search exhaustion displayed a possible gap action that the service rejected. | Share the read and write predicate and require current state for the view. Check local completeness with a timed-out whole-order search and the positive full search flow. |
| T13-R08 P2 reproduced risk, `workflow/runner.py:95–121`, `workflow/stages.py:95–128` | A misconfigured stage could attach a 10,000-node result to a zero-node job. | Compare actual policy, limits, inherited checkpoint data and input binding. Run alternate legitimate computations under the same envelope and verify no attachment, then the correct bounded result. |
| T13-R09 P2 confirmed, `api/boundary.py:11–12`, `api/review.py:23,55,132–145`, `api/views.py:135–137` | Published `WAX+1` could not be selected and `F-TAG+1` could not be opened. | Use domain scalar IDs in the body and reversible function paths. Check native imports, releases, choice previews and writes, plus and slash routes, invalid segments, arrays and comma strings. |
| T13-R10 P2 reproduced risk, `workflow/stages.py:44–68`, `api/review.py:164–173` | Truncating a workbook after ingestion or before first approval did not prevent a new successful outcome. | Re-read order files outside the locks at both publication boundaries. Test refusal, unchanged state, recovery with original bytes, then missing bytes on replay of the committed approval. |

The first group is exercised by
`tests/integration/test_workflow_consistency.py` and the second by
`tests/integration/test_workflow_evidence.py`. Additional checks are in
`tests/unit/test_function_routes.py` and `tests/browser/test_review_flow.py`.
Focused results are recorded in the [ledger](../progress.md).

**R01–10 · FIXED_AND_VERIFIED** in the local worker and HTTP correction.
The independent reviewer **APPROVED** R01–10 on `d0d2337`.
From a fresh archive, 47 consistency, evidence and function-route
checks, 24 affected persistence, workflow and HTTP cases, the 23
original probes with corrected expectations and seven additional
probes passed. These 101 checks included real CLI subprocesses for
both terminal failure paths (exit 3), equivalent uploads after
approval, opaque IDs with Unicode and reserved characters, corrupted
historical parent data and pending clarification recovery. A probe
initially assumed that renaming F-TAG would keep its fixture-specific
association. The reviewer separated path reachability from valid
configuration selection and verified each on its own inputs.
The documented interval between file verification and database
commit remains. The UI changes and cumulative gate have separate
reviews.

## T13 · Independent UI inspection of b13835a

Range `213afbf..b13835a`. The reviewer ran 13 passing browser,
presentation and demo cases from an archive, then additional Chrome
interactions over loopback HTTP and a real disposable PostgreSQL schema.
The initial verdict was **CHANGES_REQUESTED**. Four controls passed and
nine additional assertions failed, including separate UI and API
results for the same decimal sequence. All eight findings below were
confirmed on that original implementation. Locations refer to
`src/busconfig`. Tests for the behavior are in
`tests/browser/test_recovery.py` and `tests/browser/test_typed_answers.py`.

| Finding | Reproduction and impact | Correction and verification |
| --- | --- | --- |
| T13-U01 P2, `ui/assets/app.js:212–229`, `ui/templates/run.html:8–10` | A single dropped poll stopped refresh permanently. Chrome still showed a cancellable queued run after completion. | Time out slow reads, retry transient failures with capped backoff, show the last read status and a manual link. Interrupt one read, drain the worker and reach the actual result. Separately expire a session, verify a visible pause and resume after login. |
| T13-U02 P2, `ui/assets/app.js:7,44–52,97–99` | A new login left the previous form with an invalid CSRF value. Reload discarded the change reason and choice. | Explicitly recover the session only for the original local identity. Verify preserved input, key, expected decision and new preview. A different identity cannot resume and restoring a session never submits the form. |
| T13-U03 P2, `ui/templates/base.html:45–48`, `run.html:40–48` | After upload, the previous run displayed the current generation above the older result. | Use the run generation and label historical runs and links. Exercise a new upload and a choice replacement at the same generation. |
| T13-U04 P1, `api/views.py:75–77,119–122` | The excluded F-LEVEL on review-tag displayed all 23 order blocks, 18 facts and an F-TAG requirement. | Reuse the scoped evidence projection when no comparison was prepared. Verify the correct trim cells and signed denial, no unrelated requirement, and an undetermined function with no evidence. No candidates or additional authority are created. |
| T13-U05 P2, `ui/assets/app.js:126–131,164–170,188–201` | A committed selection lost its response. One busy retry removed the recovery action and a fresh preview was stale. | Keep the original command and key after transient errors. After a lost reply and 503 the third submission recovers the sole committed choice or approval. |
| T13-U06 P1, `ui/assets/inputs.js:87–99`, `app.js:101` | Chrome changed 2.0 into 2 in a sequence and produced an approved LEVEL-A.1. Direct API submission blocked approval. A large integer also lost a unit. | Preserve validated JSON tokens. Check the transmitted bytes as typed values, stored answers, eligibility and an actual approval attempt for floating-point, large-integer and matching integer sequences. |
| T13-U07 P2, `ui/templates/answers.html:10–17`, `ui/assets/inputs.js:72–99` | ONE_OF allowed a list over HTTP. Chrome sent a string and lost the ability to record both permissible modes. | Pass the comparison operator. Verify both scalar and array answers on review-counter. A separate browser serializer test covers a synthetic numeric interval with its unit and nested values. Mica has no native interval field. |
| T13-U08 P2, `ui/assets/app.js:14–52,164–178` | Two tabs tried to approve the same decision. The second still displayed approval readiness and a submit button after server rejection. | Show the recorded approval, disable the now-invalid action, preserve the unsent reason, and provide a link to the current order. Verify exactly one approval event. |

**U01–08 · FIXED_AND_VERIFIED** locally. Independent re-review is pending.

## T13 · UI re-review and cumulative inspection of aee30a0

The original UI reviewer replayed U01–08 from a separate archive
of `aee30a0`. All eight repairs were confirmed. There were 17 passing
repository cases, 13 successful independent probes and one further
successful sequence combining a timeout, busy response and recovery.
Three new combinations produced the failures below. The separate
cumulative review covered 112 changed files in `fac20a2..aee30a0`.
The reviewer passed 30 repository cases and ran nine behavioral probes
with real PostgreSQL, HTTP and Chrome where applicable. Independent
verdicts were **CHANGES_REQUESTED**. Locations below refer to
`aee30a0` under `src/busconfig` unless indicated otherwise.

| Finding | Trigger and consequence | Disposition and regression |
| --- | --- | --- |
| T13-U09 P2, `ui/assets/app.js:15–18,80–97,207–216` | The approval committed, the reply was lost, then the user signed in as editor. The recovery error incorrectly claimed no change had been submitted. | Report only the identity change and direct the user to version history. Exercise the lost response, role change, restoration and exact retry. |
| T13-U10 P3, `ui/assets/app.js:16,54–59`, `ui/templates/run.html:15–17` | Login rotation invalidated CSRF on cancellation. The notice recommended a form recovery button hidden on active runs. | Guide the user through a manual refresh and disable invalid cancellation. Check that the next page can cancel the still-active run. |
| T13-U11 P3, `ui/assets/app.js:60–68,170,194–195,209–215` | The first approval request was dropped. After another tab approved, confirming again left an enabled retry button that did nothing. | On terminal rejection match the form and original key across confirmation arrays. Check the old retry action disappears and only one approval exists. |
| T13-C01 P1, `review/service.py:146–165`, `workflow/jobs.py:101–105`, `api/runs.py:27–72`, `ui/templates/sources.html:48–68` | The first transaction recorded a correction, then recomputation stopped. Losing the tab also lost the original key. Ordinary runs correctly returned CLARIFICATION_PENDING but the workbench could not recover. | Expose the pending event digest and an explicit original-reviewer resume command. Recover fact, false demand and manual records from the server. Race two retries, repeat via the original key, reject extra values and superseded pending generations. Check a fresh browser tab and separate server instances. |
| T13-C02 P2, `persistence/exports.py:121–152`, `ui/templates/history.html:14–16` | A later report on the same decision left an old export looking current in history even though the single-job view correctly reported otherwise. | Apply the same generation, revision and latest report test in one history snapshot. Verify history, status and visible label in Chrome. |
| T13-C03 P2, `api/review.py:77–83`, `domain/serialization.py:12–20` | In a sequence, 2.0000000000000001 rounded to 2.0 and 1e-500 underflowed to 0.0. A different numeric command could replay the first receipt. No incorrect approval was demonstrated. | Enforce duplicate rejection and the domain's decimal round-trip rule before strict tagged validation. Test raw JSON, unchanged event count and an exact control. |
| T13-C04 P3, `tests/integration/test_http_boundary.py:18–28`, `api/boundary.py:61–73` | The negative cases lacked JSON Content-Type. The request was rejected before the intended checks. | Submit valid JSON headers for duplicate keys, actor, role, version and ID. Verify the order list remains empty and that a valid control succeeds. |
| T13-C05 P2, `ui/presentation.py:149–175`, `ui/templates/answers.html:6–21`, `review/clarifications.py:47–59` | An unmapped worksheet blocked corrections in the service while the browser offered an unusable field. | Share source resolution and mapping checks. Verify a real extra sheet blocks edits with a direct explanation. Check current, reviewed and historical field IDs separately. |
| T13-C06 P2, `api/views.py:17–38`, `ui/templates/decision.html:4,47–72` | A later passing report for an approved decision made the browser show approval readiness even though another approval was prohibited. | Preserve independent report eligibility. Show a draft and the historical approval, with a path to generate a fresh decision. Exercise the actual link and available controls. |
| T13-C07 P2, `workflow/records.py:24–44`, `workflow/jobs.py:138–149`, `workflow/stages.py:116–142` | Plausible worker compatibility risk. A trusted test worker changed the row limit from 20 to 1 and changed a successful selection into five issues. An older report version passed attachment but failed approval replay. No external submit route was found. | Reproduced in isolation. Pin execution versions and search limits. Inspect every pass, preparation, plan and final report. Reject relabeled and rehashed truncated searches. Reject incompatible workers before claim or at a live lease, and retain completed receipts. Legacy and current workers have separate tests. |
| T13-S01 P2, `api/views.py:53–68`, `ui/templates/checks.html` | Additional maintainer check. Issues cited three checks on review-gap and six on M35-r1 that could not be opened in the function view. | Resolve these against the pinned preparation. Display the original checks separately on hard exclusions, without a manual action. Verify ID, scope, complete payload and actual browser disclosure on both fixtures. |

U09–11 have browser regressions in `test_recovery.py`. See also
`test_exclusion_trace.py`, `test_pending_review.py`, `test_review_eligibility.py`,
`test_resume_clarification.py`, `test_http_boundary.py`, `test_review_http.py`
and `test_worker_versions.py`. **U09–11, C01–07 and S01 · FIXED_AND_VERIFIED** locally. See the
[verification record](../progress.md#t13--cumulative-corrections-and-execution-compatibility).
The previously recorded limits on identity, transport and trusted local
execution remain. Independent re-review is pending.

## T13 · Review of 707b96b

Three independent reviewers inspected the final patch or cumulative
range from `fac20a2`. The C reviewer repeated 28 repository checks
and 11 isolated probes, including real v1/v2 processes with an
interrupted run and recovery after losing the original tab and cookie.
C01–07 passed their original checks. The UI reviewer repeated 22
checks plus independent probes. U09–11 and S01 passed, including all
18 checks on six exclusions on a 320 px viewport. C01 and C05 also
needed the U14 follow-up on receipts with issues. The other cumulative
reviewer ran seven repository checks and seven targeted HTTP, lifecycle
and browser probes. The candidate required changes. The following
findings were independently reproduced by the maintainer.

| ID, priority, original location | Trigger and impact | Action and regression |
| --- | --- | --- |
| T13-F01 P2, `ingest/xlsx_parser.py:65–67`, `api/uploads.py:33–51` | A renamed DOCX or a wrong workbook type returned storage error 503. A synthetic macro type declaration was accepted. | Check native part types before reading. Assert 422 with unchanged generation, plus a genuine staging failure returning 503. |
| T13-F02 P2, `api/views.py:21–43`, `ui/templates/decision.html:55–69`, `ui/assets/app.js:41–43` | A changed whole-order validator left a current draft marked ready. Replay stopped submission with 409 but the control remained active. | Preserve the original report verdict and existing approvals. Check current eligibility and close a stale tab's submission path after a failed replay. Test restoration of the original version and a valid approval too. |
| T13-F03 P2, `api/auth.py:80–116`, `api/app.py:74–78` | Bearer precedence on mixed logout returned 200 with the original browser session still active. No cross-role access was observed. | Require cookie authentication and its CSRF proof. Test bearer alone, mixed credentials, a real successful logout and old-cookie replay. |
| T13-F04 P3 improvement, `ui/routes.py:87–104` | A corrupt original replaced the import receipt view with a JSON conflict. | Show the recorded inventory and warning. Test released and unreleased receipts, corruption, missing file, restoration and blocked publication. |
| T13-U12 P3, `ui/assets/app.js:55–62,228–231,280–284` | A cancellation returning 401 after an unauthorized poll re-enabled the paused control. The job stayed queued. | Close the form on a terminal poll or failed session proof. Delay a real 401, release it after polling pauses, reauthenticate and cancel successfully. |
| T13-U13 P3, `ui/templates/decision.html:51–54` | Viewers saw a rerun link to a page with no authorized action. | Give read-only users a contact instruction. Follow the rerun action as editor and reviewer. |
| T13-U14 P2, `api/intake.py:270`, `ui/presentation.py:92–93`, `ui/templates/sources.html:41` | JSON receipts with issues caused an attribute error. Review, file correction and the resume link could fail with 500 even for complete imports. | Handle typed and JSON issues. Exercise E19, M38-r1 and missing manual signals. Follow the incomplete-mapping link, replace the workbook and run again. |

**F01–04 and U12–14 · FIXED_AND_VERIFIED** in local targeted tests.
See `test_http_api.py`, `test_auth.py`, `test_review_eligibility.py`,
`test_recovery.py`, `test_knowledge_history.py` and `test_receipt_issues.py`.
Independent re-review and the complete revised gate follow separately.

## T13 · Review of cbedaa5

Read-only reviewers inspected the cumulative feature from `fac20a2`.
The UI reviewer approved the U12–14 repair after 16 repository checks
and 20 further probes, including all 20 order receipts in one sweep.
These covered both cancellation response orders, saved answers with
incomplete input, historical views and the corrected generation 3
selection. The cumulative reviewer verified F01–04 with two groups
of 14 and 8 checks and seven additional probes. Two further problems
were reproduced on an upgrade between two real code archives. The
cumulative recommendation remained **CHANGES_REQUESTED**.

| Finding and location on cbedaa5 | Trigger, evidence and effect | Repair and regression |
| --- | --- | --- |
| T13-F05 P2, `ingest/xlsx_parser.py:62–75`, `workflow/jobs.py:22–38`, `workflow/stages.py:84–87`, `api/review.py:215–219` | An earlier worker accepted a template named .xlsx. With the same execution version a later worker resumed after INGEST and first approval succeeded. New intake rejected it and a fresh run failed. | Pin package policy and value parser. Block old unfinished jobs on both sides of INGEST. Verify originals at publication and first approval. Exercise old and new keys, ordinary and retired sources, replacement, and signed replay. |
| T13-F06 P2, `api/knowledge.py:177–186`, `ui/routes.py:90–102` | A prior knowledge release used a template for attributes. New rules made both contents and the receipt page return 422. The audit API and replay retained the reason. | Return a conflict for changed content checks and keep the recorded receipt, reviewer and warning visible. Test released and unapproved imports. |
| T13-S02 P2, self-check after F05, `api/views.py:22–46`, `ui/templates/decision.html:55–60` | Fresh reads still allowed approval although the POST rejected damaged or retired originals. Two failing checks observed `can_approve=true`. | Preflight the same bounded native objects for an otherwise approvable draft. Exercise a fresh read, an already open tab, a missing object, restoration and a signed receipt. Give a viewer read-only access to the mapping and direct them to an editor or reviewer for changes. |

**F05, F06 and S02 · FIXED_AND_VERIFIED** in targeted tests against
real PostgreSQL and Chrome. See `test_workbook_policy.py`,
`test_workbook_policy_ui.py` and `test_workflow_evidence.py`.
The independent recheck of the new candidate is recorded separately.

## T13 · Review of 0879499

Two independent readers checked the cumulative range from `fac20a2`
and the patch from `cbedaa5`. The cumulative reviewer repeated 31
repository checks and 11 independent probes. Three processes against
two code versions reproduced the migration path. Five interrupted
jobs (including two expired leases) stopped with `VERSION_MISMATCH`.
Old keys replayed. A new key processed regular workbooks, rejected
templates, and published the replacement once. Signed knowledge and
order history remained readable. The first probe had allowed an
earlier job to finish. The repeat used controlled leases and fresh
schemas. F05, F06 and S02 passed. The reviewer flagged concurrent
preflight latency as a plausible risk. The subsequent local check with
nearly full-size sources is recorded in the implementation progress.

The UI reviewer repeated 18 checks and exercised the upgrade in
Chrome. Both cancel response orders, saved incomplete answers,
corrected workbooks, legacy approvals and receipt recovery passed.
Old forms exposed three remaining feedback problems. The server
declined the invalid submissions in every probe. **CHANGES_REQUESTED**.

| ID, priority and original location | Trigger and user impact | Change and regression |
| --- | --- | --- |
| T13-U15 P2, `ui/assets/app.js:42–49,78–94,231–248` | Policy change or reusing a signed identity for changed bytes returned 409. A generic error left the stale release form actionable. | Close the invalid request with version guidance. Test both conflicts, retained reason, and recovery from a temporary storage error. |
| T13-U16 P3, `ui/routes.py:94–105`, `ui/templates/knowledge_detail.html:8`, `run.html:36–38` | Viewers were asked to reimport files. Failed historical jobs still recommended replacing a corrected workbook. | Identify a permitted role for viewers and link historical runs to the current order. Test both roles and a corrected generation. |
| T13-U17 P3, `ui/assets/app.js:61–94`, `ui/templates/decision.html:4,11` | Missing or damaged bytes left a positive approval badge after a 503 or 409 refusal. | Distinguish recorded verdict from current readiness. Restore the bytes, replay the unchanged key and assert one approval. |
| T13-F07 P3, `ui/assets/app.js:191`, `ui/templates/function.html:77` | A preview with missing originals projected a passing report as permission to approve. Saving returned a draft with `STORAGE_UNAVAILABLE`. | Describe the anticipated verdict and source check. Follow preview, commit and blocked approval in Chrome. Refresh the example image. |
| T13-S03 P2, migration check, `api/intake.py:56–66`, `ui/routes.py:136–145` | A pre-web input update produced a link to nonexistent `IN-1` and a 404 instead of the sources page. | Require a mapping reference. Check native inventory, changed upload, rebind, run and preservation of the historical signature. |
| T13-S04 P2, restoration check, `ui/routes.py:138`, `ui/templates/sources.html:7–24,43,67` | A damaged mapping object made the whole sources page unusable. | Preserve document inventory with an explicit warning. Test both failed reads, recovery and unchanged history. The JSON endpoint retains the original error. |

**U15–17, F07 and S03–04 · FIXED_AND_VERIFIED** in the local
upgrade replay and ten tests in `test_receipt_recovery.py` and
`test_receipt_guidance.py`. The next review covers the resulting patch.

## T13 · Review of df14b70 and polling reproduction

Two independent reviewers requested changes. The UI reviewer verified
U15–17 and S03–04 in 19 browser and 12 integration tests plus 11 of
12 independent Chrome checks. Recovery of the same publication request
after 409 and 503, old signatures, native files and narrow previews
worked. The cumulative reviewer verified F07 with 23 repository tests,
three additional probes and separate old/new PostgreSQL processes.
Both confirmed that the 004–006 upgrade preserves a historical approval
and a native inventory without inventing a receipt. The UI suggestion
on S03 now distinguishes a viewer from an operator with existing files.

- **U18 · P3 · confirmed**. `ui/templates/run.html:4,36-42` suggested
  another run on a failed execution after a successful retry on the
  same input and approval. The browser test now requires a link to the
  current order for both roles and unchanged events and approval hashes.
- **S05 · P2 · confirmed locally**. `workflow/jobs.py:62-81` took a
  shared row lock across two reads. A concurrent poll can hide the
  only queued job from a worker using SKIP LOCKED, terminating a drain.
  Hold a reader open on a real connection and claim from another.
  Read the run and its attempts together under one statement snapshot.

**U18 and S05 · FIXED_AND_VERIFIED** in the focused regressions. The
full review also found F08–10 in native order context handling. These
block integration pending repair and independent re-review.

## T13 · Active source context after upgrade

The following issues were confirmed in the cumulative review of
`df14b70`. The independent two-process reproduction created native
inputs under 001–003 and served them under 004–006. A separate local
probe extended the scope check to the reviewed registry.

| Finding and affected location | Reproduction and effect | Change and regression |
|---|---|---|
| F08 · P2 · `api/intake.py:56,186`, `api/runs.py:77` | Add BUTTON and LAMP after creation. Reading or rebinding reverted to an empty inventory, losing a requirement. Removing the signals had the reverse effect. | Read and rebuild from the active snapshot. Test both directions, receipt counts, linked requirements, replacement and a control. |
| F09 · P1 · `api/intake.py:186`, `orders/native.py:185` | Change scope or date, then associate knowledge. Mica defaults replaced the active values, removed UNVERIFIED_ORDER_SCOPE and allowed an actual first signature. | Retain typed scope, effective date, profile, domain and baselines through intake and worker replay. Exercise both variants and an unspecified pair through HTTP approval refusal. |
| F10 · P2 · `api/intake.py:168`, `ui/templates/sources.html:83` | A native decision without a web receipt offered its current release as a change. An editor could invalidate a signature or strand a saved answer. | Resolve the pin from the current decision or the exact pending parent. Test 409, unchanged audit, successful resume, deliberate rerun and stale-parent isolation. |
| S06 · P2 · `workflow/stages.py` and `orders/native.py` | An order with a different alias reviewer was blocked by the original validator. The first scope repair still accepted a release-only change and rebuilt links with the installed registry. | Verify the previous ledger before writing. Test an altered registry, missing ledger pin and incomplete scope. Require 409 with no new generation or event. |

**F08–10 and S06 · FIXED_AND_VERIFIED** in the local HTTP, real database
and Chrome checks. Re-review the fixes and the cumulative feature before
integration.

## T13 · Independent integration approvals of b7d9080

Both reviewers approved `fac20a2..b7d9080`. They ran the fixed checkout
from new Git archives with isolated PostgreSQL schemas. The backend
reviewer verified 207 and 309 exported blobs against their respective
commits. The browser reviewer checked all 20 changed files since
`df14b70` and 129 since `fac20a2`, compiled 14 templates and checked
both JavaScript modules.

- **Cumulative application review**. 27 targeted pytest cases, two
  independent probes and 17 old-to-new upgrade scenarios passed. The
  two processes used 001–003, then 004–006 and a second knowledge
  version. Six fresh signatures were refused for unverified scope.
  Under concurrent claim, expiry and completion the status query
  retained a coherent snapshot. One late response and five attempts
  led to just one committed decision.
- **UI and integration review**. 12 integration, four repository
  browser and ten independent browser cases passed. A first test input
  with inconsistent knowledge authoring scope was correctly refused.
  Corrected that fixture before replaying the intended switch. Verified
  historical failures, role guidance, original recovery, both signal
  directions, exact same-version refusal, pending answer recovery,
  loss of alias identity and a deliberate release switch. Chrome polled
  three jobs with a separate open reader. All four stages completed.
- **Commands**. Each used the repository interpreter with
  `-B -m pytest -p no:cacheprovider -q --tb=short -s` on its own
  archive. The cumulative reviewer also ran `"$py" -B ../paired.py`
  against separate version roots. The probe published a second
  synthetic snapshot via HTTP, then verified approval authority.

U18, F08–10 and S05–06 are independently **FIXED_AND_VERIFIED**. The
cumulative reviewer also suggested improving the explanation of an
intentional knowledge version change. See S07 below.

### S07 · P3 · Explain original evidence and saved corrections

An independent improvement suggestion concerned normal release
switches at `ui/templates/sources.html:90–93`. The reviewer corrected
a synthetic Boolean from true to false, verified refusal to rebind the
same version, then published a second snapshot changing only release
membership provenance. A deliberate switch reinstated the original
true value while preserving false in the prior decision. The new
decision required a separate reviewer. This matches the review
contract. The form did not tell the operator to recheck facts.

On the same candidate the local narrow-screen inspection found that
a native order with a pending answer still suggested rerunning once
originals were present (`sources.html:49–52`). The run button was
correctly disabled. Show the pending review instruction instead. Before
upload and rebind, state that corrections stay in history. Verify an
approved order, both editors and reviewers on a pending order, the two
forms and the new-version path through fresh approval.

**S07 · FIXED_AND_VERIFIED** in the focused screen and HTTP tests.
No workflow, authority, stored version or validation behavior changed.

## T13 · Final integration decision for f8cdad1

The cumulative backend and UI reviews approved `b7d9080`. Rechecked
the remaining `b7d9080..f8cdad1` delta separately.

**Independent UI delta review · APPROVED.** A fresh archive of
`f8cdad1` passed template compilation, the diff check and eight
isolated tests. Four independent Chrome probes and four repository
browser and HTTP checks exercised the actual source changes and
recovery. On desktop and at 320 px, both knowledge and workbook
changes disclosed the loss of the current correction before submit.
The new decision used the original true, the earlier one retained
the corrected false. The editor received 403. The reviewer received
200 and there was exactly one approval event per scenario. In a
native pending review without a receipt, only the original reviewer
could resume. A signed native decision could still be rerun and its
approval survived in history.

**Final disposition · FIXED_AND_VERIFIED** for R01–10, U01–18,
C01–07, S01–07 and F01–10. The T12-C04 follow-up was verified
in T13.1. No blocking finding remains in this scope. Local integration
is approved for workflow and review, including the export request,
status and download boundary. File creation, publication and workbook
acceptance remain T14 work.

## T13 · S08 · Clean checkout verification

**P3 confirmed · FIXED_AND_VERIFIED.** On main at `288816f` and a
separate Git archive, `ruff check --no-cache .` raised I001 at
`tests/unit/test_local_access.py:3`. Local import classification
differed from the earlier cached feature check. A fresh verification
could stop before running tests. Moved the setup helper import beside
the other local package, rechecked the single test, both cached
and uncached lint, formatting and script syntax. Use uncached Ruff
in `scripts/verify.sh`. No change to setup or application behavior.

## T14 and M3 · Independent review of 147cc23

Both reviews requested changes. T14 covered `48211ad..147cc23`,
including all three export commits. M3 covered `ee40219..147cc23`
across persistence, review, workflow, application and export. Both
used isolated archives, independent probes, marked disposable
PostgreSQL schemas, real loopback HTTP and Chrome. Reviewer regressions
were 56 export cases plus four recovery/API cases, and 68 integration
cases respectively. The additional probes below found gaps even
though those existing suites passed. Positions refer to that candidate.

| ID and priority | Location and independent observation | Required verification or disposition |
| --- | --- | --- |
| M3-I01 P2, also T14-R08 P3 | `workflow/worker.py:21–34,60–68`, `workflow/runner.py:156–187`. An expired first INGEST logged RUNNING and drain returned zero after another attempt recovered. A later claimant's status could be attributed to this process. | Read the committed record for the exact attempt. Exercise expiry, recovery, late failure, cancellation and a concurrent next step in both one-shot and drain usage. |
| M3-I02 P2 | `api/intake.py:129–137`, `orders/native.py:119–125,276–283`, migration 002. A simulated older reader changed its registered identity but kept the same ID. The same bytes then failed import with IDENTITY_CONFLICT even for a second order. | Exercise same-order, new-order and idempotent upload after upgrade. Preserve prior receipts and history. |
| M3-I03 P2 | `ui/templates/history.html:7–18`, `ui/assets/app.js:286–305`. Chrome cancelled downloads after correct server 409/503 but the page retained a positive label without guidance. | Test failures, session expiry, wrong response content and recovery of the same receipt and name. |
| T14-R01 P2 | `export/report.py:40–58,209–258`. M41 omitted the rejected DC.1 + SEND.1 dependency conflict. A display-only unknown appeared critical. | Trace the rejected combination separately from current issues and distinguish required comparisons. |
| T14-R02 P2 | `export/evidence.py:75–101,157–181`. Additional reports could cite a ghost requirement or instance, or use a check as its own evidence. | Bind each report check to a known owner and proof. Test cycles, wrong owner and failed direct and queued writes. |
| T14-R03 P2 | `export/report.py:209–225,273–306`. A new eligible report with no checks retained COMPLETE_SUPPORTED even with UNKNOWN coverage. | Derive support from present required checks. Remove all, one local or a participant connection check. |
| T14-R04 P1 | `export/evidence.py:133–160`, `export/report.py:305`. With the same check ID an attached report replaced true by 1. Ordinary equality retained the old Boolean value and labeled it as validation. | Require type-sensitive identity for repeated IDs. Keep prior output on disagreement. Test nested values and counterexamples. |
| T14-R05 P2 | `export/report.py:89–108,349–364`. review-manual retained the unparsed clause, but both related issues lost the known F-TAG owner. No coverage issue keys. | Relate residual, issue and function in both directions, including a clause with unknown owner. |
| T14-R06 P2 | `export/report.py:40–47,204–258`. M40 selected rows pointed to four of nine whole-order checks per participant and omitted the event trace method. | Check both selected owners, connections and shared coverage. |
| T14-R07 P2 | `export/report.py:452–470`. The source ID survived upload but the Chinese file label was absent in every sheet. | Preserve the base name in the manifest and exclude local directories. |

R02–04 used independently attached draft reports in PostgreSQL. The
reviewers found no bypass of the independent approval replay and no
late worker publication. Additional observations were the cost of
repeated continuations (T14-P1), a possible stale eligibility hint
after a component-only validator change (M3-I04) and growing evidence
reads with history length (M3-I05). The last three are P3 risks or
suggestions. Dispositions and verification follow below.

### M3-I01 and T14-R08 · FIXED_AND_VERIFIED

The worker now resolves the exact immutable attempt in the audit
stream. It reports an uncommitted late return as EXPIRED even if another
worker has since claimed a stage or finished successfully. A successful
intermediate step reports QUEUED. Explicit cancellation remains a normal
terminal event. Six new PostgreSQL cases covered both worker modes and
a forced race. Five exposed incorrect logs or exit status on 147cc23.
The repaired six and the wider 63-case regression passed.

### M3-I03 · FIXED_AND_VERIFIED

Verified in Chrome with a real viewer session and the approved object.
A 409, 503, 401 or an intercepted HTTP 200 with substituted bytes leaves
no download and no positive availability badge. The page offers recovery
without losing the original job. After sign-in and restoration that link
produced one byte-identical file with the pinned ID and label. Browser
disk writes after handoff are outside the page's control.

### T14-R02, R03, R04 and R06 · FIXED_AND_VERIFIED

Canonical comparison checks typed values across candidate and validation
records. A reference to an unrelated instance or requirement, owner drift,
a new unsupported check or a cycle fails before publishing either kind of
file. Missing validation cannot confer full support or verified coverage.
Results now link every recorded validation row, with the validated methods
and requirement-specific links, including the joint trace. See
`test_workbook_proof.py` for 13 passing counterexamples and controls.

### T14-R01, R05, R07 and P1 · FIXED_AND_VERIFIED

Each rejected combination is explicit and linked to its participants,
including alternatives that did win in another branch. Empty choices
remain visible. Display-only unknowns stay out of critical differences.
Issue keys follow a residual clause even when ownership is unknown.
Document names retain Unicode without exposing directories. Identical
continuations within a sheet and field share one copy. The workbook
regression and the refreshed downloads passed, including independent
XML and visual inspection. See the T14 progress entry for measurements.

### M3-I06 · P2 · FIXED_AND_VERIFIED

The first full run on 147cc23 reported the INGEST attempt last while
the worker was in ASSESS. `workflow/jobs.py:62–74` used wall-clock
order with a lexical stage tie break. An isolated regression with
nonmonotonic and identical timestamps put ASSESS first and an expired
INGEST last. The original clock readings were not captured. Recovery
and status now follow the executable stage sequence and attempt number,
retaining all observed times. The original model outage test and new
database regression passed with the rest of the 55-case worker suite.

### M3-I02 · FIXED_AND_VERIFIED

A prior reader marker reproduced 409 on same-byte upload, unchanged
native document IDs, a stale approval hint and a missing browser warning.
Keep released v2 identities stable. Require a specific retained document
before disambiguating an older registration. Native parsing and HTTP
now version new profiles, and new approvals or runs reject stale input.
Validated legacy and reader-aware imports into the original and a second
order, exact retries, mixed replacement failure, unrelated identity
conflicts, old signatures and a new decision in real PostgreSQL. A
separate layout test covered all four reader/layout combinations.
The prior reader was simulated, with no assumption of a field upgrade.

### M3-I04 · FIXED_AND_VERIFIED

A candidate-only version change previously left a stale approval
action open. All three single-component probes reproduced an outdated
eligibility hint. The report and checkpoint now bind the complete
validator tuple. PostgreSQL-backed HTTP tests for each component
verified a blocked older page, current report regeneration and exact
signed receipt replay. The earlier application and model artifacts
still reproduce.

### T14-P1 · Reopened as P2 · FIXED_AND_VERIFIED

On e1486c7 the independent reviewer confirmed that removing repeated
values within one column still left 42,017 TEXT rows for six distinct
legal notes. Each input was below 64 KiB. The default 180 s lease expired
during normal generation in `export/text.py` and `export/worker.py`.
After 202.29 s the worker correctly refused late publication. The user
saw no file, a missing manifest and HTTP 409. The next claim was possible.

Dense line breaks now use the existing reversible JSON text encoding.
The unchanged six-note probe on 86131a8 with the text repair produced
1,565 continuation rows. The first attempt finished in 31.38 s, with a
200 response, the original 20 notes across four fields, exact selections
and a verified pinned receipt. The regression suite checks row growth,
field isolation, the default worker, literal strings and full recovery.
These local measurements cannot bound time for arbitrary sized orders.

### T14-R09 · P2 · FIXED_AND_VERIFIED

At e1486c7 `export/report.py:130–140` compared every field of
two issues with a common ID. The planner and validator independently
explain SEARCH_LIMIT_REACHED. Different wording caused ISSUE_MISMATCH,
then EXPORT_REJECTED and HTTP 409 on an otherwise valid review draft.
On the original direct and queued paths a node limit of zero or one and
a timeout of zero reproduced the problem.

Count one issue and display both producers' descriptions. The seven
cases in `test_export_limits.py` include four controls that still reject
changed code, scope, evidence or target and preserve the original file.
An additional native HTTP run confirmed both exports retain the empty
selection and the two explanations without approval.

### M3-I05 · P3 · FIXED_AND_VERIFIED

At 147cc23, `review/lineage.py` decoded the complete immutable evidence
for every prior choice each time a reviewer saved. With eight saves
there were 36 full parent reads, then eight more on a standalone replay.
A repository now retains bounded proof and review digest pairs.
`persistence/history.py` checks the bytes in PostgreSQL each time,
including when a validated review digest is already available. The
same eight saves require eight full reads. A warm replay needs no more
full reads, a cold repository needs eight. Missing proof, differing
bytes, a missing action and a mismatched final proof all failed closed.
Recurring event reads, decision checks and database hashing still scale
with history length. This measurement counts full proof loads only.

## T14 and M3 · Independent reconsideration of 5211f00

Two independent reviewers used fresh archives. Both requested changes.
The export reviewer confirmed R01–R09 and P1 (14 selected regressions
in 179.37 s, plus synthetic text, reader, history and budget probes).
Six dense notes produced 1,565 continuation rows and one 234,908-byte
download in 16.32 s under the default lease. The integration reviewer
confirmed I01–I06 (24 tests in 316.38 s, plus concurrent reimport,
two real browser approvals and downloads, and a manual recheck).
Both reproduced R10. The integration reviewer also reported I07.

### T14-R10 · P2 · FIXED_AND_VERIFIED

At 5211f00, `export/proof.py:_connected` used the live component in
`validation/composition.py` to reconstruct the M40-r1 joint and port
checks. A version change invalidated legitimate signed reprints and
allowed an attached draft report to retarget all ten comparators.
Use the original plan's shared trace, require a matching versioned
local check for each participant and run the supported pinned verifier.
`test_export_versions.py` covers both retargeting variants, cold draft,
current and historical signed bytes, worker downloads, and two incomplete
searches. `test_composition.py` checks active, v1 and unknown versions.

### M3-I07 · P1 · FIXED_AND_VERIFIED

At 5211f00, `validation/candidate.py:_scope_check` included the live
comparator version in the key used by `review/clarifications.py:_manual`
to replace a scoped result. PASS at one version, FAIL after an upgrade
and a rollback on the same generation restored the earlier PASS. A new
approval succeeded after a cold restart. The signed export contained
both results and zero open issues. Require a stable manual subject,
an exact version-sensitive digest, immutable historical evidence and
negative controls for previously competing records and disjoint subjects.

The manual key now retains the v1 subject identity while every comparator
change invalidates the check hash. A stale negative cannot be overridden.
An unaddressable legacy answer blocks that configuration. The original
probe now finds a waiting order, no choice and HTTP 409. Authenticated
replay, the approval pointer read, the decision screen and the workbook
proof all account for manual answers on selected revisions. Legacy
signatures remain readable but conflicting reports cannot be used as a
current approval. Check the signed and displayed reports separately so
a defective later attachment cannot hide a legitimate historical export.

Regression evidence in `test_manual_versions.py` includes two restarts,
both verdicts, synthetic legacy history with and without a signature,
stale requests, approval receipts and reopened workbooks. Unit coverage
separates four scopes on two devices. Two browser cases verify disabled
approval and the surviving valid historical export. Independent
reconsideration of the combined repairs remains a gate.

### T14 · Recheck after R10 and I07

Independent export review on `48211ad..b4eeece` requested changes. The
reviewer compared all 73 changed files to the fixed tree, ran 15 selected
tests and exercised the worker and browser independently. R01–R09, the
continuation performance finding, R10 and I07 passed reconsideration.
The original linkage proof survived three component upgrades, while
ten changed comparators still blocked printing. A separate integration
review alerted us to the historical file problem before its session was
interrupted. That session issued no approval.

**T14-R11 / M3-I08 · P2 · confirmed.** In `persistence/exports.py`
(lines 26–33, 158–165, 198–210), a job could match the latest report
even after a legacy approval ceased to be effective. The reviewer and
integrator separately seeded actual approved files with `5211f00` and
read them from `b4eeece`. The signed file was downloadable as intended,
but its two API projections still indicated current status. The
decision on the same history page showed a historical approval. The
changed read predicate requires the matching effective approval for
APPROVED only. The listing reuses the existing snapshot once. Scope
checks on new requests are unchanged. Regression cases cover the normal
signature, conflicting signature, history label and original download.

**T14-R12 · P3 · confirmed.** In `domain/reviews.py` (lines 19–41)
and `api/views.py` (lines 43–57), a later report could change an
instance, requirement or comparator while retaining the manual check ID,
request hash and scope. Chromium still offered approval and draft export.
The approval service rejected the report on replay. Rendering failed its
proof check. There was no incorrect signature or workbook in this probe.
Recheck the exact manual subject on read, including the typed operands,
and keep legitimate earlier print controls separate.

R12 repair validates the original comparison digest, keeping every
untouched typed field and source ID, and rejects extra or unmatched
manual passes. The read-only decision projection and the preflight,
approval read and workbook proof share that check. Regressions in
`test_manual_report.py` and `test_review_eligibility.py` cover
changed references and subjects, applicability, reason, scope,
typed operands and counterexample, an extra PASS, three attached
reports, a disabled approval form and the link to re-evaluate.
Separate signed and displayed reports still preserve valid reprints.
The next review considered R11 and R12 on the same tree.

### T14 and M3 · Fixed candidate 802126a

Both reviews requested changes. The T14 reviewer examined the 76-file
cumulative change from `48211ad`, ran 10 focused tests and repeated
the real legacy-service and Chromium cases. R01–R11 and the original
R12 examples passed, including a valid `5211f00` approval, original
downloads, later valid historical reprints and four manual comparisons
spanning two instances. The independent M3 reviewer verified the
204-file change from `ee40219`, 21 PostgreSQL integration and four
browser cases. Their independent walkthrough recreated the HTTP service,
repository and worker, using a separate Chromium process. The integrator
also exercised a separate installed API and CLI worker and read old
production-format receipts across builds. For the joint M40
selection the reviewer checked all four business sheets and 18 validation
rows independently. The reviewers confirmed the following remaining
read-side defects. No incorrect signature or new file was issued.

- **R12b · P3 · confirmed**, `domain/reviews.py` lines 57–61. Adding a
  second manual PASS with no method and the legacy comparator
  `MANUAL_REVIEW` left the screen ready to approve. The equivalent
  explicit method was blocked. Approval and rendering still refused
  the legacy variant. Use one effective method in the checks, report
  contract and workbook explanation.
- **M3-I09 / R12c · P3 · confirmed**, same file lines 55–56. A failing
  report with an altered instance on a claimed PASS skipped all manual
  checks on read. The page offered export and the worker failed with
  `EXPORT_REJECTED`. An intact ineligible control printed successfully.
  Validate each claimed result regardless of report status. Require
  complete one-to-one coverage only before treating a report as passing.
- **R12d · P3 · confirmed by the integrator** during repair. An extra
  row described as an exact field reused the manual request reference
  under another ID. The intermediate read predicate missed this claim.
  Treat any check citing a verification request as a claim on that
  record. This also blocks a second use under a different method.

Regressions in `test_manual_report.py` and `test_review_eligibility.py`
cover both formats, changed subjects in passing and failing reports,
and reused evidence. Partial drafts with no claimed manual result can
still be opened with incomplete evidence. Both reviewers rechecked these
repairs on the candidate below.

### T14 and M3 · Acceptance of ec9092b

Both independent reviewers approved `ec9092b035de134e7fadcdcf4c4259992073452b`
on 2026-12-15. Each used a new archive, checked the Git bytes and reviewed
all eleven paths changed since `802126a`. The cumulative decisions include
their earlier direct tests and rechecks. No open finding remains in either
review.

| Independent review | Evidence on the fixed tree | Disposition |
| --- | --- | --- |
| T14 export, `48211ad..ec9092b`, 77 changed paths | The reviewer ran two scoped comparison tests, a separate unsigned browser matrix and eight contract, candidate and workbook checks. Eight incorrect variants, three legitimate incomplete controls and four distinct comparisons on two instances were exercised. The worker, browser and direct export agreed on the printable partial draft. | APPROVE. R01–R12, R12b–d and the continuation performance finding are FIXED_AND_VERIFIED. |
| M3 application, `ee40219..ec9092b`, 204 changed paths | The independent PG, HTTP and Chromium walkthrough in `python -B -u independent_probe.py` passed after the 21 integration and four browser cases on the preceding tree. Nine mismatched reports did not allow another signature or produce a file. Changing the knowledge version retained the original documents and signal inventory. The upgraded FAIL survived a comparator rollback. | APPROVE. I01–I09 are FIXED_AND_VERIFIED. I01/R08, I08/R11 and I09/R12c describe shared causes. |

The M3 reviewer recreated the server, repository and worker inside a
single Python process. Chrome ran separately. That reviewer switched
comparator versions within the test, imported a second knowledge release
and checked five-sheet original and historical downloads. Both contained
13 configuration rows, 359 evidence rows, zero issues, two coverage rows
and 74 manifest entries. The T14 reviewer tested unsigned controls.
Neither reviewer claimed to restart the database or run a complete suite.
The integrator's full regression, two-build upgrade, installed processes
and independent downloads are recorded in [progress](../progress.md).

### T14 · M3 verification after approval

The [two approvals](#t14-and-m3--acceptance-of-ec9092b) cover
the source at `ec9092b`. Both complete archive regressions have since
finished. The final candidate passed 1315 unit/integration, 67 browser
and 93 acceptance tests, followed by artifact reproduction. The delta
at `af21a36` contains only progress and review evidence. No open
blocking finding remains for T14 or M3. The plan and this gate receipt
do not change the tested application.

### T15.1 · Independent review before the validation experiment

Scope `452cc2a..25b069c`. A separate reviewer checked the fixed archive,
reconstructed the original T02 references and checked 127 distinct
test nodes, 381 phases and ten disjoint order families. The reviewer's
102 local nodes passed in 29.42 s and 21 release and interlock checks
passed in 7.17 s with overlap. The reviewer did not rerun the 25
infrastructure nodes. The integrating run includes them. Development
probes in `development_controls.py` led to CHANGES_REQUESTED. No
validation or test matching was used.

| Finding | Source at 25b069c, observed consequence | Response and control in test_release_gates.py |
| --- | --- | --- |
| A01 P1 confirmed | `judge.py:123–150` credited a human-confirmed gap in place of ambiguity or conflict. A timeout alone explained all unrelated unknowns. | Check owner, demand, targeted reason and resolution. Unreviewed gaps fail. Parameterized `addressed_reason` and `missed_required_demand`. |
| A02 P1 confirmed | `judge.py:128–150,175–181` accepted an eligible report with SOURCE_CONFLICT and UNCOVERED_REQUIREMENT. | Inspect severity, supported method, evidence and pass for every selected revision. `blocker_cannot_coexist` and `ready_checks` also allow genuine metadata. |
| A03 P2 confirmed | `judge.py:107–113` reported two edits or one when only a duplicate row order changed. | Compute minimum across all rows and acceptable whole plans. `duplicate_correction_cost` and `correlated_alternatives`. |
| A04 P2 confirmed | `judge.py:81–91,172–174` let a map, repeated ID or out-of-pool check admit an orphan selection. | Only distinct known IDs, checked membership and independent discovery or proven dependency. `checked_membership` and `active_reviewed_dependencies`. |
| A05 P2 confirmed | `judge.py:8–33,63–91` credited a bridge through an invented native endpoint. | Require observed current endpoints before transitive closure. `nonexistent_subject` and `noncurrent_entity`. |
| A06 P2 integration risk | `judge.py:219–232` could summarize just one successful record without a declared inventory. | Explicit inventory required for every summary. `partial_population`. Check paired files separately at T15.2. |
| A07 P2 measurement risk | `judge.py:153–156,200` credited cell coverage even if links disappeared. | Score component, origin, assembly and noncurrent claims separately. `scoped_observation_recall` and `unknown_joins`. |
| A08 P3 suggestion | `test_release_gates.py:217–233` only reached the stale file digest. | Recompute the inventory after deleting line 450. Assert independent native content failure as well as digest failure. |

The fixes have focused regressions. Independent recheck of the updated
grader is pending before freezing the experimental controls.

### T15.1 · Grader recheck at 4073477

The independent reviewer reran 41 focused and 102 overlapping local
nodes. All original counterexamples were closed. Fourteen hand-constructed
positive records passed. These are evaluator controls only. A03
(121 row sequences), A06 (inventory) and A08 (two tail controls) are
FIXED_AND_VERIFIED. The broader probes found four further problems.

| Finding | New probe and evidence at 4073477 | Correction and regression |
| --- | --- | --- |
| A01b P2 | `judge.py:155–197` lent a required diagnostic from another function to M34, M35 or E19. | Resolve the owner from the pinned T02 outcome or the single open required function. Move each mandatory code away and back. |
| A02b P2 | `judge.py:200–219` accepted numeric or string applicability and empty or repeated evidence in a mandatory pass. | Check strict Boolean or null and distinct identifiers without commas or space. Explicit null control remains legal. |
| A04b P2 | `judge.py:316–326` missed absent FOLLOW.1 for M40 with PULSE already retrieved and stale edges after M42 replacement. | Verify active edges independently of raw coverage. Include STORE, complete exclusion and an already retrieved receiver. |
| A05b/A07b P1 | `judge.py:63–99,125–126,327–335` let a relabelled historical or planned source join two current subjects or justify a current fact. A removed or invented source could supply a fact. | Require observed current addresses and compare known paper scopes. Preserve unmatched genuine endpoints. Exercise both scopes, missing IDs, a transitive bridge and a noncurrent separation. |

Await recheck on the fixed commit. The unchanged T02 reference used for
diagnostic ownership is separately pinned. No changes to native files
or expected outcomes.

### T15.1 · Reference boundary approved at 862dde0

The same independent reviewer returned **APPROVED** on
`862dde032d124c40eab7eda8832c117cbe368318`. A01–A08, including A01b,
A02b, A04b and A05b/A07b, are FIXED_AND_VERIFIED at that scope.
The fresh archive matched 407 tracked files and retained the gold
bytes. Reassigning a blocking diagnostic lost credit. Invalid evidence
and mistyped applicability failed with valid null preserved. Missing
or stale rule edges failed. A noncurrent address or bridge could
no longer justify a current fact. Duplicate order, partial inventory
and tail regressions passed. All 14 handmade development positives,
56 focused tests and 102 offline matrix nodes passed (overlapping).
The reviewer excluded the 25 infrastructure nodes, which the integrating
author ran in the full 127-node receipt comparison above.

T15.2 integration found a separate adapter issue on the joint development
order M40. A composition port and an active rule had been projected into
the same list. The revised projection retains both origins and checks
them separately against the paper cases. Include it in the next independent
review. The earlier approval covers the reviewed commit only.

### T15.2 · Preflight review at d5f5d73

Independent review of `862dde0..d5f5d73` requested changes. The reviewer
ran 84 offline tests, separately acquired six development orders with
all eight arms and obtained identical non-clock fields. The original
14-order trial with manifest SHA-256
`c539822df6f69f26099849dd3ebc7f2554b20270ab3e2d31f0e5c2fcee56a35a`
passed independent readback. The adverse probes below changed copies
before sealing, or simulated interruption and invalid metadata.
The reviewer did not run validation, test, a model or infrastructure.

| ID | Severity and evidence on the reviewed source | Remediation and regression |
| --- | --- | --- |
| B01 | P1. `comparison.py:289–369` allowed missing or contradictory checks, missing families and incomplete preparation. A changed hybrid result still earned full credit after rewriting its summary. | Preserve the actual order, snapshot, preparation, plan, decision and independent report. Verify their hashes and projections without calling the solver. Check all selected mandatory passes and any additional joint checks, issue owners and shared assessments. Test missing evidence, failed members and M40. |
| B02 | P1. `comparison.py:47–82,187–225` allowed deleting an entire reset cell from both traces or inverting the signs on switch fields. A wrong winner could replace GLINT.1. | Verify the entire row, all query passes, inventory, typed order and knowledge values, scope, direction and lineage. Test whole-block loss, inconsistent zero hits and polarity. |
| B03 | P2. `capture_evaluation.py:391–400` and `comparison.py:151–165` counted completed families for a replay that was deliberately restricted to fewer IDs. | Show the effective pool, contacted union and assessed subset separately. Report original query count and replay input count separately. M32 replays three candidates. |
| B04 | P2. `comparison.py:372–426` accepted impossible normalization counts, invented planner outcomes, missing raw issue targets and changed order obligations in controls. | Recompute from original interpretations and plan fields. Check the coverage-removal report, controls and the fact-target projection. Exercise E19 and complete. |
| B05 | P2. `advisory.py:78–109` accepted simulated wrong-target support, unrelated request coverage and negative times. | Verify the first packet and target, coverage hashes, eligibility and timing, including no-packet and rejected-response cases. |
| B06 | P2. `study.py:264–319,406–437` and `run_suite.py:15–25` did not preserve interrupted work or require complete prior bindings. An entry-point stub could reopen an absent directory despite an existing test receipt. | Write the inventory and start record before acquisition. Sync each arm to a private partial file before replacement. Reconcile the journal, committed protocol, build, validation seal and full decision. Never reopen an existing test seal. |
| B07 | P3. `comparison.py:59–63` rejected a legitimate widened hybrid query after a one-hit first pass. | Validate the lexical and broad passes independently. Supplemental unknown Shelf order reproduced one row hit and seven hybrid hits. |

The independent recheck on `724a81f` confirmed B03, B05, B06 and
B07 as **FIXED_AND_VERIFIED**. Partial corrections for B01, B02 and
B04 still allowed incorrect observations before the first seal.
Verdict CHANGES_REQUESTED. These findings concern the measurement
pipeline. The copies used no live service or reserved execution.

### T15.2 · Development receipt audit on 724a81f

| ID | Confirmed failure in `evals/runners/observations.py` | Correction and durable evidence |
| --- | --- | --- |
| B01b P1 | Lines 91–229 accepted missing plan coverage, an ambiguous search, missing delegated assessments, or ten absent connected checks. Both M40 participant traces could state FAIL while the projected hybrid record earned full credit. | Bind the order and plan to the decision payload and report identity. Reconstruct packet membership, search witnesses, exact local coverage, port checks and all joint trace participants. Require matching evidence, scope, outcomes and proof methods. |
| B02b P1 | Lines 254–314 and 383–453 checked the queries present. Dropping a whole switch row on M36 across the arms changed the diagnostic winner from GLINT.1 to SHADE.1. Removing all match witnesses also passed. | Recover substantive and residual rows independently, including zero hits. Derive each lexical witness from the original clause, lineage, revision and field. Compare the recorded discovery passes separately. |
| B04b P2 | Lines 476–505 allowed the coverage-removal report for M32 to stand in for E01 with unchanged control credit. | Derive the damaged payload from exactly the same order. Verify revision, report, checks, original issues and the single coverage mismatch with the right scope and requirement IDs. |

The integrating author reproduced the failures on a 14-order
development capture and verified all three repairs on new captures.
The durable regression is `tests/acceptance/test_observed_integrity.py`.
See the [T15.2 repair evidence](../progress.md#t152--reconcile-reported-and-original-evidence).
The fresh review on `929fe50` confirmed B01b, B02b and B04b as
**FIXED_AND_VERIFIED** for the reported examples and rechecked B01–07.
It also identified the following pre-seal discrepancies.

### T15.2 · Measurement witnesses on 929fe50

Independent review covered `862dde0..929fe50`, with 122 evaluator
tests, 39 affected tests, one additional check and seven deselected
tests. The reviewer reconciled 98 captured pipeline arms, 120 packets
and 14 controls. A valid development capture and a second capture with
modified observations each passed when verified against their own
digest. The latter failed verification with the original external pin.
These findings concern what could be credited **before** the first
seal. Verdict CHANGES_REQUESTED.

| ID | Confirmed trigger and impact | Required proof and regression |
| --- | --- | --- |
| W01 P1 | `observations.py:129–165,181–193,216–275` accepted M38 hybrid as complete by changing the completion flags and node count while its mandatory region was missing. Correct orders rose from 13 to 14. A zero limit or pending work could also pass. | Bind preparation settings, sections, unsupported work and report. Reject false completion and missing visits. |
| W02 P1 | `observations.py:247–275,493–509` accepted a selected LEVEL-A.1 moved into exclusions with its delegated assessment removed. A wrong owner or changed awake operand survived a new digest. | Reconcile released members, definitions, original citations and the retained assessment of every selection. |
| W03 P1 | `observations.py:46–58,394–458` credited a PASS for binding in place of awake step or for an altered operand, comparator or device. | Establish the measured field inventory and compare each exact check with its scoped inputs and cited release. |
| W04 P1 | `observations.py:495,700–745,843–848` counted a later dependency on F-LAMP as direct discovery on M40. The incoming family count rose from 1/2 to 2/2 and expanded recall from 7/8 to 8/8. | Separate direct confirmation from later reachable families. Reconstruct the raw and expanded sets. |
| W05 P2 | `observations.py:632–668,787–808` and `row_evidence.py:57–84` accepted real but lower-ranked M32 hits with the same overall pool. A tie became a wrong D.1 choice and the error count rose from 2/5 to 3/6. | For every returned position count better competitors, including candidates beyond the cutoff. Verify identity evidence and the signed totals. |
| W06 P2 | `observations.py:846–848` counted every visited revision as a match for an unknown function. On a fresh synthetic F-X request with SEND.1 or no clue, all 13 revisions were visited but only one or zero matched. Valid receipts failed verification. | Verify named explorations separately from hits, with zero-hit, compound term and multiple owner controls. |
| W07 P2 | `observations.py:897–919` and `comparison.py:393–407` counted the same E01 requirement five times. The total rose from 16 to 20. Dropped or dangling clauses also passed. | Bind both normalization controls to the parse ledger and unique, scoped evidence. Reconcile each unresolved clause and blocking issue. |

The regressions in `test_observed_integrity.py` and
`test_row_proofs.py` cover these findings. See the
[author verification](../progress.md#t152--check-measurement-witnesses).
The updated implementation requires independent review.

## T15.2 · Contradictory observations before the first seal

Independent review of `862dde0..e5efc13` returned CHANGES_REQUESTED.
The reviewer ran 185 checks with 7 exclusions and 142 regressions,
then captured 14 development orders, 98 application runs, 14 score
replays and 225 journal entries. An independent recount matched
the original results. The earlier B01–07 and W01–07 probes passed on
their original paths. Six changed orders still passed the first
archive gate after the reviewer recomputed the internal records.
The original external digest correctly rejected the modified copy.

| ID | Trigger and observed effect on the reviewed candidate | Correction and permanent check |
| --- | --- | --- |
| IR01 P1 | `observations.py:187–197` accepted an empty or foreign candidate list and a preference for LEVEL-B.1 alongside the actual LEVEL-A.1 selection. The complete order retained approval eligibility. | Compare all assessment fields to the owner, actual reviewed alternatives and the selection. Test the initial revision and both copies of the assessment in `test_decision_inventory.py`. |
| IR02 P1 | `measurement.py:25–45` and `observations.py:111–148,499–506` permitted a search after duplicate rows had blocked M38-r1. M36-r1 retained a rejection whose supporting issue had moved to a different order. | Recover the rejection from the raw rows. Verify prerequisite state, node count, issue identity, propagation, family citations and eligibility. Change the coupled flags and digests together in `test_observed_integrity.py`. |
| IR03 P1 | `measurement.py:495–538` and `observations.py:377–416` lost four local checks on M40-r1 while preserving port and joint results. Sixteen checks became twelve. Nonexistent requirement IDs were accepted too. | Reconcile assigned clauses and fields, device scope, requirement IDs and every local verdict including the unselected candidates. Test removed, replaced, repeated and misdirected checks in `test_observed_integrity.py`. |
| IR04 P2 | `observations.py:542–619` accepted invented or missing assembly links. A separate synthetic reference moved M40-r1 evidence recall between 4/5 and 5/5. The original label set was unchanged. | Derive each directed pair from the participant's interface and logic excerpts. Reject reversed and repeated endpoints in `test_capture_origin.py`. |
| IR05 P2 | `measurement.py:406–413,449–463` rejected authentic unknowns for numeric zero in a Boolean, false in a string and an empty sequence. False failures reduced incomplete comparisons from 20 to 16 or 12. | Check the frozen types and domains before comparison. Preserve unknowns and distinguish explicit units. Exercise native values, empty and repeated options and invalid members in `test_observed_integrity.py`. |
| IR06 P1 | `observations.py:466–484` and `comparison.py:287–297,324–330` lost the entire unselected F-LAMP packet on M42-r2. Twelve checks became six and all four incomplete comparisons vanished. | Follow guards and composition templates through all reachable families. Separate branch activation from preparation. Test passive and active dependencies in `test_decision_inventory.py`. |
| IR07 P2 | `study.py:104–112`, `observations.py:151–190,562–568` and `measurement.py:139–149` allowed a historical parent to become a submission with a different hash and parser. An automatic decision could acquire a parent and a negative generation. | Verify every workbook, role, generation, source identity and packet document. Cover parent and submission drift, empty documents and decision fields in both inventory and origin tests. |
| IR08 P2 | `measurement.py:281–315,347–356` accepted five E01 language projections in the raw parse and the disabled control. Three literal claims became eight. | Check each original cell's primary identity, address, scope, value and document. Test substitutions, additions, cross-document claims and the disabled vocabulary in `test_capture_origin.py`. |
| IR09 P2 risk | `advisory.py:194–225` saved the optional observations only after all calls. Interrupting an offline substitute at order two left the directory empty. The deterministic acquisition journal already worked. | Reuse the synced writer and keep a separate attempt journal. Verify success, failure, interrupted execution and directory reuse in `test_advisory_journal.py`. |

The [integrating author's replay](../progress.md#t152--reconcile-source-and-decision-inventories)
records the original counts, the contradictory copy and the new result.
The corrections require a fresh review of the cumulative feature.

## T15.2 · Cross-check the source and search at 1635ad2

A new reviewer checked the entire range `862dde0..1635ad2`.
They ran 318 distinct development acceptance tests and 39 retrieval
regressions. Their first checkout had omitted layout and template files.
They restored those files from the same commit and repeated the affected
tests. The earlier B, W and IR controls passed. A separate recount
agreed with the genuine results. The following variants still passed
the first seal. Verdict CHANGES_REQUESTED.

| ID | Confirmed observation and impact | Change and permanent control |
| --- | --- | --- |
| IRR01 P1 | `disposition.py:116–133` and `measurement.py:37–48` allowed a successful decision on complete with eight real checks and four truncated row queries whose owners were unconfirmed. The only row regression disappeared. | Compare observed ownership and search limits with the exact stop at every layer. Check named exploration, confirmed owners, missing families and the replay pool separately in `test_decision_inventory.py`. |
| IRR02 P1 | `native_evidence.py:72–80,231–248` and `study.py:104–112` accepted an awake_step assertion of false with a fact of true. They accepted a string substituted for an Excel Boolean with the same display. Both retained eligibility. | Read typed cells independently, reconstruct literal projections for both vocabularies and check exact agreement or conflict on current inputs. Exercise synchronized changes to the controls, packets and facts in `test_native_values.py`. |
| IRR03 P2 | `study.py:104–112` skipped decision tables. `native_evidence.py:100–138` accepted an order rebuilt after the reader dropped the second M38 submission. Correct abstentions fell from 1/1 to 0/1. Altered M42 history retained full credit. | Bind the titles, revisions, ordered rows, parent order, knowledge, demand and rule list to the workbooks. Use a faulty reader and real application pipeline in `test_decision_sources.py`. |
| IRR04 P2 | `observations.py:112–142` and `decision_inventory.py:296–307` accepted three optima from two eligible M39 alternatives or 9,999 visits to the two-node E01 tree. | Bound distinct leaves and visits by the finite eligible families, rejected prefixes, completion and budgets. Check impossible counts in `test_decision_inventory.py`. |
| IRR05 P2 | `disposition.py:69–115` and `decision_inventory.py:290–293` let M39 lose the candidates supporting ambiguity, M40 lose the connection's template reference or E19 lose its unresolved inventory without losing credit. | Verify the precise evidence of the ambiguous alternatives and active directed template edge. Reconcile each source issue with its clarification. Test omissions, substitutions and repetitions in `test_decision_inventory.py`. |
| IRR06 P2 | `comparison.py:241–256` and `native_evidence.py:100–138` accepted an effective M42 context of elsewhere on 2031-02-13 with the reported catalog date 2026-01-01. | Check the complete Mica context and the reviewed identity registry. Change the rule date, scope, actors and identity authorities in `test_decision_inventory.py`. |

The [author's checks](../progress.md#t152--verify-the-original-workbooks-and-search-limits)
include a complete, deliberately inconsistent archive. Request full
independent re-review before registration.

## T15.2 · Reconcile the first capture at e71800c

The fresh independent review of `862dde0..e71800c` passed 402 tests
with seven deselected and another 40 regressions. It confirmed the
previous fixes and reproduced seven further contradictions. A
development-only archive with six changed orders passed initial
registration and readback under its own new digest. The original
digest still rejected it. A separate fictitious transport record
passed the advice usage gate. Verdict CHANGES_REQUESTED.

| ID | Confirmed trigger, location and impact | Correction and permanent test |
| --- | --- | --- |
| IRRR01 P1 | `native_evidence.py:385–395` checked the projection but let trim cells become irrelevant. `observations.py:683–728` accepted the resulting query inventory. The real altered pipeline processed one instead of five row queries for complete and the only whole-order loss disappeared. | Reconstruct every clause and its visibility from the primary cell, including the two vocabulary controls. Use a faulty acquisition worker and compare both ordinary and controlled readings in `test_native_clauses.py`. |
| IRRR02 P2 | `native_evidence.py:547–550` and `observations.py:527–534,604–612` allowed rejected, unrelated or unsupported same-entity links. M32 still received 3/3 precision and 2/2 recall even with empty citations. | Bind pair membership and scope, direction, disposition, relationship, review state, exact method and evidence to both rows. Exercise substituted labels, foreign or missing citations, and inconsistent states in `test_search_evidence.py`. |
| IRRR03 P2 | `disposition.py:63–70,155–169` and `observations.py:435–441` accepted the M37 failure with zero or foreign supporting items instead of 20. Unresolved correctness still scored 1/1. Dropping the issue changed that score to 0/1 without invalidating the observation. | Verify each missing requirement's own assertions and each failed family's requirements and checks. A rejected prefix must have its corresponding disposition when there is no winner. Remove or exchange reasons and citations in `test_search_evidence.py`. |
| IRRR04 P2 | `decision_inventory.py:377–386` and `observations.py:138` accepted M41's winning pair as a rejected pair. Replacing four visited nodes by three reduced the hybrid total from 24 to 23. | Reconcile the union of the finite assignment prefixes, all terminal choices, causes and affected functions, tied optima and consensus. Change direction, selection, reason, evidence and counts in `test_search_evidence.py`. |
| IRRR05 P2 | `advisory.py:37–78,158–161,198–199` and `model_results.py:186–208` let seven endpoint rejections with invented token counts satisfy the real-inference condition in a 14-order offline journal. | Require a metered reply with a non-transport outcome. Retain separately observable costs on failure. Exercise pre-reply failures, late replies, impossible counts, truncation and failed validation in `test_advisory_status.py`. |
| IRRR06 P2 | `observations.py:247–265` and `advisory.py:88–99` accepted reversed M42 candidates after the audit packet was reversed too. A simulated endorsement switched from ineligible SEND.1 to eligible STORE.1. | Require the packet's unique ascending revision order before measuring or selecting the first advisory alternative. Reverse the alternatives, refresh every digest and check both boundaries in `test_search_evidence.py`. |
| IRRR07 P2 | `native_evidence.py:396–405`, `local_evidence.py:244–266` and `observations.py:268–284,402–434` accepted a real altered requirement saying the opposite of the source. Coverage stayed PASS and complete remained eligible. | Reconstruct the requirement identity, action, condition, timing, origin, scope and assertions from the registered language before crediting coverage. Change single fields and the producer itself in `test_native_clauses.py`. |

The integrating author also confirmed that adding an unregistered
`link_policy` could change the context before the first seal.
The initial profile now allows only its registered keys. Require
the version witness when integrating newer readers. See the
[combined checks](../progress.md#t152--verify-clauses-links-and-search-prefixes).
Obtain a fresh review before registering a release measurement.

## T15.2 · Check native ownership and candidate evidence at 295797c

The independent review of `862dde0..295797c` returned CHANGES_REQUESTED.
It compared the synthetic development records with acquisitions from
deliberately altered workers. The 92 focused and 33 related passes
did not exercise these contradictions. Locations refer to
`evals/runners/` at the reviewed revision.

| ID | Trigger and observed impact | Repair and regression |
| --- | --- | --- |
| IR4-01 P1 | `link_evidence.py:17–51,70–100` and `native_evidence.py:528–531` accepted swapped Route tag and Call lamp identities when no pair needed a link. The wrong F-TAG and F-LAMP exclusions received full credit in complete. | Check every instance against its own label, alias, layout and scope. Require both cited schedule fields on the same original row. Exercise real altered singleton and exchanged mappings, and foreign signatures or fitment cells. |
| IR4-02 P2 | `disposition.py:127–180` credited unresolved correctness 1/1 when a missing determination for F-BEACON cited F-CALL in E01. A missing selection could also report the wrong owner. | Reconcile the exact obligations of all unsettled assessments and the complete ordered citations. Remove, redirect and add blockers for E01 and M37-r1. |
| IR4-03 P2 | `measurement.py:120–141`, `comparison.py:325–336` and `advisory.py:99–111` accepted an engineering ONE_OF failure as an exact workbook exclusion in M42-r2. Removing SEND.1 made STORE.1 the first model alternative even with the same packet inputs. | Independently reconstruct the retained candidates, exclusions and open comparisons. Recheck shared packets across each pair of discovery and fixed arms. Test the changed first alternative, duplicates, omissions, invalid comparisons and outcomes. |
| IR4-04 P3 | `study.py:66–81,361–378` and `acquire.py:74–78` hashed the source dispatcher but did not compare its staged copy with the registered bytes. A different script could run under the original receipt. | Check the staged file before launching each acquisition. Intercept the process boundary in ordinary and controlled captures and check the advisory arguments too. |

See [the reproduction and verification record](../progress.md#t152--bind-the-measurement-to-its-original-rows).
Require independent re-review of the whole measurement boundary.

## T15.2 · Verify each demand and packet at 80f84ef

Independent review of `862dde0..80f84ef` requested changes.
IR4-01–04 passed the reviewer's probes. The following development
observations exposed three defects and a fourth risk. I confirmed
all four. Records and references for validation and test were untouched.
Paths below are relative to `evals/runners`.

| ID | Observed condition and impact | Correction and regression |
| --- | --- | --- |
| IR5-01 P2 | `decision_inventory.py:99–120` and `native_evidence.py:533–547` credited exchanged F-CALL and F-LAMP support in M41-r1. E01 could cite one clause in place of seven references and keep full credit. | Derive exact support, votes, policy, coverage and conflict state for each catalog function. Check swaps, omissions and additions in `test_demand_evidence.py`. |
| IR5-02 P2 | `native_evidence.py:490–517`, `candidate_evidence.py:119–136` and `measurement.py:596–606` accepted a packet-only conflict on M36-r1. GLINT.1 and SHADE.1 became candidates and the model gained a comparison. E19 also lost its outstanding questions without detection. | Bind issues, unanswered questions, signal scope and outstanding items to the verified source. Exercise both affected beacon orders, the missing questions and additional context. |
| IR5-03 P2 | `comparison.py:239–260,309,389–404` and `study.py:323–333` accepted E01's longer audit capture as an ordinary function run. Its extra work distorted timing. | Require the full separate audit only on its named arm and reject each audit-only field elsewhere. Check ordinary observations, paired advice and the controls. |
| IR5-04 P3 | `advisory.py:121–141` accepted a preflight failure with no attempt on a usable comparison. This could understate eligible work. | Reconstruct the exact comparison frame locally. A packet with no attempt must reproduce the same failure. Exercise both usable E01 and allocated M40-r1 in `test_advisory_status.py`. |

See [author verification](../progress.md#t152--verify-the-basis-for-each-demand-and-comparison).
Recheck the cumulative evaluation feature before registration.

## T15.2 · Verify native disputes and measured controls at 06c35c8

Independent review of `862dde0..06c35c8` confirmed IR5-01–04,
inspected 46 changed files and ran 30 tests. Changes requested.
Only development orders, control fixtures and local replays were used.

| ID | Observed condition and impact | Correction and regression |
| --- | --- | --- |
| IR6-01 P2 | `evals/runners/native_evidence.py:446–453,562–578` checked disputed facts but accepted a fabricated identity conflict using a real alias and two blocks. M36-r1 gained GLINT.1, SHADE.1 and a comparison for advice despite its reviewed joins. All eight arms still received full credit. | Derive the complete set of disputes from native facts, joins and applicability claims. Compare the exact targets and evidence at each stage. Check injected and missing conflicts and real abstentions in `test_source_conflicts.py`. |
| IR6-02 P3 | `observations.py:917–940`, `comparison.py:416–432` and `experiment_report.py:123–130` accepted an E01 interpretation time of 920,226,053,900 ns inside a 9,202,260,539 ns process. | Require positive integer times and bound both sequential controls plus input and execution by the observed process. Check single and combined overruns during capture review and aggregation. |
| IR6-03 P3 | `tests/acceptance/test_evaluation_capture.py:169–225` and `test_release_gates.py:801–812,927–937` stopped at an unrelated invalid audit or seal. Five negative tests passed without reaching the claimed guard. | Start with a valid comparison, check the exact rejection and verify which archive checks ran. Refuse relaunch for a missing sealed archive and a present directory without a seal. |

See [verification](../progress.md#t152--check-native-disputes-and-sequential-controls).
Require fresh independent review before experiment registration.

## T15.2 · Check the entire source inventory and stored advice at 263c330

Independent review of `862dde0..263c330` confirmed IR6-01–03. The
reviewer examined 47 files, passed two groups of 32 and 10 tests
in 69.21 and 57.54 seconds and requested the following changes.

| ID | Observed condition and impact | Correction and regression |
| --- | --- | --- |
| IR7-01 P2 | `demand_evidence.py:77–95` and `native_evidence.py:449–468` did not cover later unparsed questions. E19 gained a third F-LEVEL question on a parsed requirement. All eight records were accepted and the three discovery results retained full credit. The advisory packet changed. M37-r1 also reproduced. | Rebuild the complete issue inventory, messages and residuals from the original clauses. Check each target, question and evidence set across stages. Use both real and invented issues in `test_unparsed_evidence.py`. |
| IR7-02 P2 | `native_evidence.py:314–330` and `measurement.py:274–334` accepted a second, incomplete native receipt with the original cells. Both interpretations had PARSE_INCOMPLETE but the original decision remained ready. | Check the full registered layout and parse receipt, then bind the enabled vocabulary problems to the original interpretation. Exercise shifted headers, an incomplete common receipt and changed questions in `test_parse_inventory.py`. |
| IR7-03 P3 | `advisory.py:315–320` checked only the in-memory record after the last write. In a simulated two-order run a valid but stale compressed file held one order and the report counted two. No real disk failure was observed. | Reopen the complete snapshot, verify the canonical bytes and journal and aggregate the persisted records only. Check interruption and partial, changed and unreadable files in `test_advisory_journal.py`. |

Paths above are relative to `evals/runners`. See [the verification record](../progress.md#t152--check-interpretation-evidence-and-reopen-the-advice-run).
Re-review the cumulative feature before registration.

## T15.2 · Scope coordinates and report publication at 47d63c8

2026-12-16. Independent cumulative review of `862dde0..47d63c8`
across 50 files requested changes. The reviewer ran 33 source,
parse and advice regressions, 21 targeted gate cases and two
interruption cases. IR7-01–03 passed independently. Development
controls included a full E01 and ordinary captures of M34-r1 and
complete. No validation, held-out, database or model execution.

| Finding | Confirmed evidence at the reviewed revision | Disposition and regression |
| --- | --- | --- |
| IR8-01 P2 | `native_evidence.py:160–188,315–346` and `study.py:111–114` accepted a reader that exchanged the scope addresses of current B6 and historical D6 in M32-r1. Original bytes were identical. Three discovery arms received 10/10 evidence and 1/1 complete. The order and advice packet digests changed. No such error was observed in normal acquisition. | Read the header, scope anchor and merge independently from each original. Check every column, including blank entries. See `test_scope_inventory.py`. |
| IR8-02 P3 | `study.py:336–359,376–380` wrote positive summaries and a passing ledger before rejecting an incomplete persisted observation. A synthetic interrupted replacement of the eighth E01 arm left seven in a valid gzip file. The process failed as intended. | Require exact observation readback, a matching journal and all saved case grades before publishing. Exercise drift, truncation and an unchanged run in `test_result_publication.py`. |

Paths refer to `evals/runners` and `tests/acceptance`. See
[local checks](../progress.md#t152--verify-header-locations-and-saved-grades).
Obtain independent acceptance before registering the experiment.

## T15.2 · Independent validation and bounded readback at f94a70f

2026-12-16. The independent reviewer requested changes on
`862dde0..f94a70f` (53 files). IR8-01 and IR8-02 were verified,
including 12 checks in 95.04 seconds, 30 gate and paired cases in
46.70 seconds and 23 journal, preflight and isolation checks in
27.53 seconds. The review used the development population and
local stubs only. No ordinary capture was found to have a false
validator finding.

| ID | Evidence at the reviewed revision | Correction and regression |
| --- | --- | --- |
| IR9-01 P2 | `evals/runners/disposition.py:148–184`, `observations.py:444–471` and `judge.py:275–296,310–318,360–365`. In an E01 fault trial the validator alone received an empty candidate packet map. It flagged the selected LEVEL-A.1 as ineligible. All original input, plan and decision hashes matched the control. All eight arms, the persisted grade, manifest and summary still passed. A misread snapshot, missing assessments and a missed coverage claim produced the same false credit for a refusal. | Derive the ordinary report additions after verifying the selection, search and coverage. Retain contradictory records as failed measurements. Check dependency replay too. Preserve the separate removal control, proper refusals and an unfilled assembly. See `test_validation_disposition.py` and `test_result_publication.py`. |
| IR9-02 P3 | `evals/runners/study.py:233–242,341–353,418–425`. Verification read the compressed file for hashing before checking the 64 MiB limit. A 67,108,865-byte sparse entry reached the read probe. Excess memory use was a risk, with no observed exhaustion. | Check the size before opening any study artifact, then bound readback and confirm length. Include the manifest, journal, summary and compressed evidence. See `test_experiment_size.py` and `test_result_publication.py`. |

See [the author's checks](../progress.md#t152--verify-validation-issues-before-crediting-a-refusal).
Independent review of the next revision verified both corrections.

## T15.2 · Independent verification limits at bb4d8c5

2026-12-16. A separate reviewer checked the 55 changed files in
`862dde0..bb4d8c5`. IR9-01 and IR9-02 are FIXED_AND_VERIFIED.
All 18 related cases and 42 selected paired, journal and entry
checks passed. The reviewer also disabled those fixes in an isolated
copy and observed all five expected failures. Exactly 64 MiB passed
the read boundary. Changes in length during reading failed.

The review requested two more changes. The ordinary captures did
not exhibit the timeout. An isolated delay showed the problem.

| ID | Evidence at the reviewed revision | Correction and regression |
| --- | --- | --- |
| IR10-01 P2 | `observations.py:894–904` required the coverage-removal experiment to retain a verification timeout. On development case complete a 30.05 s delay in the challenge yielded that single timeout. `validation/order.py:470–475` never entered the challenge after coverage removal. The evaluator rejected a genuine adverse result. | Compare all other issues exactly. Test matched ordinary and audit failures and reject a fabricated timeout in the damaged report in `test_validation_disposition.py`. |
| IR10-02 P3 | `run_suite.py:13` opened a 67,108,865 byte synthetic decision before checking its size. The probe stopped at open and prohibited all acquisition. | Use the bounded study reader for both seals. Test with sparse files and an open trap in `test_experiment_size.py`. Reuse bounded reads for advice baselines even after preflight. |

See the [local results](../progress.md#t152--account-for-independent-search-timeouts).
Repeat independent review before registration.

### T15.2 · Planner timeout at 28066b3

The cumulative read-only review of `862dde0..28066b3` found
IR10-01 and IR10-02 FIXED_AND_VERIFIED. The reviewer passed 23
focused and 37 related checks and confirmed the first-read bound
on six input types. The expanded advice baseline was accepted at
64 MiB and rejected one byte over. Changes requested for IR11-01.

| ID | Reproduction and consequence | Correction and regression |
| --- | --- | --- |
| IR11-01 P2 | `disposition.py:149–152,210–218` compared the original and verified selection timeout word for word. `planner.py:278–292,515–523` can stop before visiting the first node or after a feasible leaf. `validation/order.py:38–41,215–216` replaces that message. On a genuine 30.05 s delay the measured order and summaries were lost at `study.py:398–414`. | Accept only the two specified messages for an exhausted selection with matching identity and evidence. Test 0, 1 and 2 visits and preserve the timeout in the damaged control. Check both written summaries and reject changed evidence. |

See [the local results](../progress.md#t152--count-planner-timeouts-in-the-denominator).
Obtain independent acceptance before registration.

### T15.2 · Rule conflict before the first witness at d7c090b

The independent cumulative review of `862dde0..d7c090b` accepted
IR11-01. Six focused tests passed. The reviewer checked the durable
complete case and nine counterexamples. A separate development case
confirmed a P2 defect and the review requested changes.

| ID | Reproduction and consequence | Correction and regression |
| --- | --- | --- |
| IR12-01 P2 | `disposition.py:165–176` treated every blocker as an order issue. `search_evidence.py:146–161` compared only the code and target. After three visits to M41-r1, `planner.py:531–532` keeps a failure from `knowledge/rules.py:257–318`. Real evidence stopped publication, yet an order ID with zero references passed. | Reconstruct each visited conflict, including the scope, rule row, fact, failed checks and evidence. Only carry those failures when no witness was found. Test both identities, lost or added proof, visits before and after the rejection and written denominators. |

See [the local checks](../progress.md#t152--preserve-rule-conflicts-on-timeout).
Repeat independent review on the corrected evaluator.

### T15.2 · Unproven inherited blockers at 3bdeaa4

The independent cumulative review of `862dde0..3bdeaa4`
recovered all eleven references for IR12-01. Five publication
and search cases plus sixteen short checks passed. A new
development counterexample led to CHANGES_REQUESTED.

| ID | Reproduction and consequence | Correction and regression |
| --- | --- | --- |
| IR13-01 P2 | `disposition.py:251–258` trusted all inherited IDs. `search_evidence.py:220–240` checked selected families only. On M41-r1 the planner could inject a verification timeout or an unrelated resource conflict. Verification never ran, yet hybrid received 1/1. On expiry a nonempty selection reference and a second canonical timeout were accepted together. | Compare complete new findings at each stage. Check timeouts against their originating phase and all other additions against the independently recovered search and inputs. Reject the first invalid measurement while retaining the eight captures and 17 events. |

See [local evidence](../progress.md#t152--verify-where-a-blocker-originated).
Repeat independent review on the corrected branch.

### T15.2 · Incorrect reason for coverage rejection at dc7fd0d

The independent review of `862dde0..dc7fd0d` confirmed the fixes
for IR11–13. Nine targeted checks and 23 adjacent checks passed.
The reviewer recovered the eleven rule references, rejected five
substitutions and retained a genuine four-visit timeout. A faulty
coverage control on a first acquisition required another correction.

| ID | Reproduction and consequence | Correction and regression |
| --- | --- | --- |
| IR14-01 P2 | `observations.py:914–923` compared only five fields after removing coverage. In the M41-r1 audit the worker substituted a verification timeout message. The unchanged source was already blocked and verification did not run. The archive still verified and hybrid earned 1/1. | Reconstruct the entire mismatch issue. Reject an untrue reason or an unrecognized field even when the report has the right digest. Exercise the real worker, first measurement and replay. |

See [local evidence](../progress.md#t152--check-the-reason-for-a-coverage-refusal).
The independent outcome follows.

### T15.2 · Evaluator approval at 40dc452

Independent verdict **APPROVED** for the evaluator implementation
in `862dde0..40dc452`. The [test record](../progress.md#t152--independent-evaluator-approval-before-application-integration)
covers the last two targeted runs and the first-measurement replay.
The earlier requests for another review are retained chronologically.

| Findings | Verified disposition before the application upgrade |
| --- | --- |
| B01–07 and follow-ups, W01–07, IR01–09, IRR01–06 and IRRR01–07 | FIXED_AND_VERIFIED for the recorded controls and reviewed implementation. The successive checks above cover original input identity, native evidence, packet, journal and scoring integrity. |
| IR4-01–04, IR5-01–04, IR6-01–03, IR7-01–03, IR8-01–02, IR9-01–02 and IR10-01–02 | FIXED_AND_VERIFIED. See the successive independent reviews through `28066b3` above. |
| IR11-01 and IR12-01 | FIXED_AND_VERIFIED. Four planning timeouts and the independent verification control kept the correct measurements. With three visits the failed rule retained eleven references. At four visits the feasible witness displaced that failure. |
| IR13-01 and IR14-01 | FIXED_AND_VERIFIED. The reviewer rejected five spurious planner findings, an extra preparation finding, the worker's false explanation and an extra field. The genuine audit retained its original three unresolved demands. |

This approval does not cover the subsequent application upgrade
or any registered results. Recheck both on the integrated candidate.
