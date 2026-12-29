# Reading a configuration workbook

One file describes one stored decision and one validation report. Read the
banner on **every** sheet before acting. `DRAFT — UNRESOLVED` is always a
review copy, including when a report says it would permit approval.
`APPROVED` requires a signature for these exact decision and validation
hashes. `CURRENT` or `HISTORICAL` describes the scope at creation. A saved
file cannot know if another revision has since replaced it. Check the
current order in the [application](../guides/review-demo.md) before reuse.

The first three rows identify the copy, revision and navigation. Chinese
headings are on row 4. Filter the stable field names on row 5. The five
header rows and first two columns stay in view. No data rows indicates an
empty table. No placeholder is a requirement or a selected configuration.

## Configuration Results

One row represents one released configuration revision, including
alternatives outside this order. Required functions appear first, then
functions awaiting a demand decision, then exclusions. Filter by
`function_id`, then read the following groups.

| Fields | Interpretation |
| --- | --- |
| `config_revision_id`, `configuration_id`, `revision`, `function_heading` | Stable revision, configuration identity, version and original function library heading. The heading supplies the grouping. |
| `demand_state`, `demand_basis`, `demand_keys` | Required, not required or undetermined. Follow the policy, dependency or original assertion to learn why. |
| `selected`, `selection_state`, `candidate_status`, `symbol` | Boolean selection and authoritative text. ● selected, × unselected, ? no choice for an unresolved function. Never count the symbols. A function has at most one selected row. |
| `decision_summary`, `resolution`, `critical_differences`, `evidence_grade` | Decision basis, function conclusion, failed or unknown required conditions and quality of support. Compare all siblings in Match Evidence. |
| `missing_conflicts`, `issue_keys`, `issue_ids` | Blocking findings linked to the function, compact and full references. Always inspect Open Issues for order-wide questions. |
| `review_state`, `reviewer`, `review_reason` | Active human inputs on this function. The signature, if present, is separate in Run Manifest. |
| `document_id`, `source_locator`, `evidence_keys` | Configuration heading in the pinned library, definition and comparison references. |

`SELECTED` is the exact recorded choice. `FAILED_CHECK` means a hard
exclusion or a proven mandatory failure. `NOT_CHOSEN` passed local
eligibility but has no selection. Whole-order compatibility still matters.
`INCONCLUSIVE` retains an assessment without sufficient support.
`NOT_ASSESSED` has no completed assessment in the recorded preparation.
`OUT_OF_SCOPE` records a not-required function.

A hard exclusion may coexist with an unresolved joint field. The
`FAILED_CHECK` status preserves the exclusion. If the revision
has a check cited by `ALLOCATION_FIELD_CONFLICT` and no proven
mandatory failure, its summary reads “预筛排除，联合条件待核对”.
Check the `HARD_PREFILTER` row and the `UNKNOWN` field checks in
Match Evidence. Follow the issue to the order value, allocated
value and current interface before making any correction.

Grades describe support for this disposition. `COMPLETE_SUPPORTED` can
describe a supported exclusion from demand as well as a supported choice.
`REVIEW_REQUIRED` keeps interpretation or alternatives open.
`INSUFFICIENT_OR_CONFLICTING` flags a failed comparison, insufficient
evidence or a conflict. No grade is a probability or approval.

Display-only unknowns remain visible in Match Evidence. A selected row
links the independently recorded checks, including connection and
event-trace checks, alongside its candidate evidence. The absence of
a required report row prevents complete support, even if the recorded
eligibility flag is true. Reprinting a connected order uses the supported
trace version pinned by the original plan and its participant checks.
A later report cannot substitute a different verifier. An incomplete
search with an unfilled participant still has an inspectable draft.

## Match Evidence

Search `evidence_key` for a workbook-local reference such as `E-012`.
`record_id` preserves its original identifier. `evidence_keys` can cite
several records. Follow keys instead of row numbers when sorting.
A rule revision and a function may both be called F-LAMP. Look
at `entry_kind` and the workbook key. The RULE row points to its
own RULE_SOURCE row. A signed exclusion may cite both the FUNCTION
and the RULE. Count the links even when the two original IDs match.
In `workbook-v5`, the same applies to the rule and a condition's
ASSERTION or RULE_FACT. For example, ten original IDs can yield
eleven keys. Follow each key to see which role it plays.
A rule named after an unused fact has a RULE entry alone. The
underlying order evidence is still available in its own right.
For example, four devices can have a Fitted value. A condition
that needs one scalar Fitted value cannot use all four. Another
condition can still activate the rule. An exclusion on one device
retains the original assertion for that exclusion.
For a missing condition, the resolution target can also be a
rule revision. Follow its RULE_SOURCE key. The functions shown
come from the rule effect. For example, an unresolved socket
condition on a lamp rule can refer to F-CALL as the rule's name.
The affected family in that case is F-LAMP.

| Fields | Interpretation |
| --- | --- |
| `entry_kind`, `function_id`, `config_revision_id`, `subject_id`, `requirement_id` | Comparison, source or review record and its owner, revision, instance or requirement. |
| `target`, `order_value`, `candidate_value`, `order_state`, `candidate_state`, `order_unit`, `candidate_unit` | Typed JSON operands with separate states and units. Literal `false`, `0`, `""`, `null` and `"0"` stay distinct. Blank metadata makes no claim about absence. |
| `outcome`, `method`, `comparator`, `role`, `applicable`, `reason`, `verification_scope` | Recorded test and result. Only an explicit false establishes non-applicability. A connected trace supplies its own verification scope. |
| `document_id`, `source_locator`, `excerpt`, `scope` | Pinned ID, workbook sheet and cells or Word XML location and block/table path, text, authority or statement scope. Character spans are zero-based and end-exclusive. |
| `review_state`, `actor`, `version`, `detail` | Human basis, business or source version, counterexample, exact reference or extra typed detail. |
| `part`, `parts` | One-based position and total for a continuation. |

Start with `CHECK` for an assessment and `EXCLUSION` for a prefilter
mismatch. `CANDIDATE_ISSUE` and `OPEN_COMPARISON` remain local.
`SOURCE`, `CLAUSE`, `ASSERTION`, `FACT`, `LINK` and `DEMAND` explain
the order. An ASSERTION keeps its original subject even when two
rows refer to one device. A blank function on this row does not
rule out a link. Look up the subject in the LINK row's `subject_id`
or `detail`. For an ACCEPTED SAME_ORDER_ENTITY link, check both
SUBJECT records for the function on the shared instance.

`DEFINITION`, `LIBRARY_SOURCE` and `ATTRIBUTE` explain a
candidate. `DEPENDENCY`, `OBLIGATION`, `COMPOSITION`, `RULE` and
`COVERAGE` connect participants. `HUMAN` identifies an active review
with its original request hash. `INPUT_SELECTION` keeps every submitted
or prior choice, including duplicate submissions. Neither historical
nor planned values become current selections.

For a rejected search branch, look up `REJECTED_BRANCH` using the
participating rows' `evidence_keys`. The branch key identifies that
occurrence in the recorded search. Read `candidate_value` for the exact
JSON choices, `target` for affected functions and `reason` for rejection
codes. A choice can be valid in a different combination. A branch with
no choices uses an empty array and links from the affected family.
These rows explain search history and do not add a current issue.

## Open Issues

`issue_key` links to one full `issue_id` from the decision, validation,
or both (`origin`). Filter `severity` and `code`. Use `message` and
`resolution_target` to investigate. `scope`, `function_id`,
`config_revision_ids` and `requirement_id` show the order and affected
family where attributable. `link_count` counts the `evidence_keys`.
A family listing is not a determination that every candidate failed.
When the planner and validator describe the same finding differently,
read the two lines marked `DECISION` and `VALIDATION`. A search limit
counts once and leaves the draft unresolved.

Since `workbook-v4`, 已拒绝的搜索分支 identifies a failure under a
discarded choice. Its original message follows. For example, a
lamp may be required independently. Only an ink tag would impose
the extra DC driver restriction. The note can identify INK.2
from the cited source row of its saved rule together with the rejected
choices. It says 该功能仍为必需项 when the demand remains. Check
the same text in `missing_conflicts`. Use the issue ID, severity
and links to review all evidence. Only an approval grants authority.

For older copies inspect Match Evidence for rejected branches.
In `workbook-v4`, a rule and one of its conditions may share
an ID but have just the rule link. Request a new file if needed.
`workbook-v3` accepted either the rule ID or its source row as
a match. Recheck the row before relying on an old explanation.
`workbook-v2` could name parents from literal guard IDs and left
the original message unchanged for a required child.
`workbook-v1`, including the supplied M3 examples, had no
additional note.

## Coverage

`entry_kind` distinguishes original requirements, active derived
requirements and residual clauses. `action`, `condition`, `timing`,
`extraction_status`, `requirement_id` and `scope` retain their source
meaning. Compare `function_id`, `config_revision_ids` (linked choices)
and `covered_revisions` (independently supported contributions).
`coverage_state` is VERIFIED, PARTIAL or UNKNOWN. A selected participant
alone is insufficient. A rule can create a demand with no separate
behavioral coverage claim. Its coverage remains UNKNOWN. Inspect
`method`, `source_locator`, `evidence_keys` and `issue_keys`. A residual
clause links its exact issues even when no function can be attributed.
A known owner also links those issues from its configuration rows.
An instance with no assigned function contributes no owner. A separate
explicit declaration on the row still identifies its own function,
configuration and source. An unnamed instance never supplies an extra
configuration slot.

## Run Manifest

Use `section` plus `key` to read a `value`. `description` gives the
document role or context. Match the stored revision, input generation,
order snapshot, knowledge pin, content hashes, rule context, report,
approval and counts. Times use UTC. The model profile, where recorded,
is a digest over the model, execution settings, service, prompt and schema.
A review operation without its own queued workflow has no run record.
No model score enters the decision. Each Document section includes
`original_filename` (the source name without local directories), ID,
byte digest, business revision, parser version and layout profile.
Match files by ID and hash. Two files can have the same name.

## Literal text and continuations

All strings are written as text, even formula prefixes, error lookalikes
and leading zeros. For a value ending in `… [T-0001]`, filter Match
Evidence by `entry_kind=TEXT` and the given `record_id`. Concatenate
`excerpt` in ascending numeric `part` order with no separator, checking
the count against `parts`. Identical text in one field of the same
sheet shares a continuation. The short preview is outside that sequence.
Then, if the value begins with `~J~`, remove those three characters and
decode the remaining JSON string once. This reversible representation
preserves empty strings, XML controls, Excel escapes and literal markers.
It also preserves dense multiline text. When there are at least 15 line
breaks and at least one per eight characters, JSON escapes keep blank
lines from consuming thousands of worksheet rows. Read a `\n` in that
JSON string as a line break only when decoding the complete value.

## Compare two saved examples

Open the [approved copy](../../tests/fixtures/exports/approved.xlsx)
and its [later draft](../../tests/fixtures/exports/draft.xlsx). Both use
the synthetic TRIAL order. Filter the first column for `F-TAG`.
The historical copy records a reviewed `INK.2` selection and VERIFIED
coverage. Its signature is visible in Run Manifest. A reviewer then
cleared the choice. The current draft has no selected configuration,
three open issues, UNKNOWN coverage and a link to the signed parent.
Neither file changes the other. The [reload report](../../tests/fixtures/exports/reload.json)
includes the two receipts, the selected maps and the actual reopened
counts. The workbook document IDs and the report hashes permit inspection without a running
database.

With the locked development dependencies, check the saved bytes
directly. To generate a fresh pair also configure the
[disposable PostgreSQL test database](../operations/database.md) and use an absent
output directory. The sample script opens a loopback application,
submits two export jobs, drains a separate worker, downloads each
file as a viewer and verifies it against its persisted revision before
the temporary schema is removed.

```sh
uv run pytest tests/acceptance/test_workbook_examples.py -q
uv run python -m scripts.export_examples runtime/trial-exports
```

New orders receive fresh revision IDs, timestamps and approvals.
Compare their meaning and internal hashes. Byte identity applies to
repeated exports of the same records, scope and locked writer on
the same platform. Editing and saving a copy invalidates its file
receipt. Retain the original download.

## Screen and print inspection

For the two supplied files, the first five rows and columns A–B
stay visible during scrolling. Row 5 contains the filters. Long
identifiers wrap. The draft has 339 rows in Match Evidence, the
approved copy has 340. The `INK.1` row leads to a mismatching
socket. The `INK.2` row leads to the passing socket check and
the original cells. In the draft, filter Open Issues for
`SELECTION_CLEARED` to trace the cleared selection.

The A3 landscape print preset is a summary. It includes the
first ten columns of Results and the comparison part of Match
Evidence, the first nine of Open Issues, the first eight of
Coverage and the entire Run Manifest. Headers repeat. A footer
directs readers to the full electronic evidence, including source
records and continuations. In LibreOfficeDev Calc 26.8 alpha on
the local test host, both summaries produced nine pages. Each
retained the label and notice. Both Chinese upload names appeared
in print. The compact Run Manifest retains full values and wrapping.
Pagination and glyphs depend on
the viewer and fonts. The check used the Calc PDF output and an
independent spreadsheet renderer. Excel desktop was not tested.

The separate long-text test reconstructed the change reason and
approval including Chinese text, combining marks, line breaks,
formula prefixes, emoji and literal escape markers. Some viewers
substitute glyphs. Copy the decoded text for comparison, using
the unmodified workbook.

### Interactive Calc check

I opened read-only copies of the TRIAL pair in LibreOffice Calc
7.4.7.2 on a private Linux display. In row 5 choose `TRUE` under
`selected`. The [filtered result](../examples/operations/calc-selected.png)
has just row 7, `F-TAG / INK.2`, with a green dot and the historical
approval banner. Calc also offered `0` in the menu. The XLSX holds
one true and twelve false Boolean cells in that column. Use the
row count and `selection_state` as a cross-check.
The [later draft](../examples/operations/calc-draft.png) showed question
marks, the unresolved banner, three issues and no selection.
The legends and wrapped bilingual headings were visible.

I also opened the long-text test output. At Results R7 the
review preview ends with `[T-0001]`. In Match Evidence the
[first continuation](../examples/operations/calc-continuation.png)
wraps in K346, the last one ends with `末尾` in K484. The
two identity columns and five heading rows remained visible
during horizontal and vertical scrolling. Calc displayed a
combining accent separately at one part boundary. Concatenate
all 139 parts before decoding. The test compared the reconstructed
value with the exact input.
