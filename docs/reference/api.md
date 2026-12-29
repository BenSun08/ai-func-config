# Local application and worker

Synthetic Mica orders only. Follow [database setup](../operations/database.md) to
prepare PostgreSQL and supply `BUSCONFIG_DATABASE_URL` in the process
environment. Run `uv run --frozen busconfig db migrate` before starting
any process from a newer build. Set `BUSCONFIG_DATA_DIR` to the same
private directory for every process serving one database.

## Durable order execution

An enqueue request pins the order, input generation, expected working
decision, released knowledge, search policy and budgets. An exact retry
finds the original run even when the working pointer has changed.
A different payload with the same order and key conflicts. The queue
is bounded. Cancellation names a run and records its actor and key.
A cancel key belongs to that operation on the order. Using it on a
different run of the same order or changing actor returns HTTP 409.
A different order can reuse the key. A retried HTTP run keeps the
budgets used at first admission even after the operator adjusts the
server defaults. Explicit policy, expected input or actor changes
still conflict.

| Checkpoint | Work outside the write transaction |
| --- | --- |
| INGEST | Read only the pinned workbook bytes. Check hashes, roles and revisions. Rebuild the linked ledger with the reviewed context and compare the complete snapshot. |
| ASSESS | Discover candidates, gather all evidence and check each alternative, including reachable children. |
| PLAN | Compute one proposal from the prepared evidence under the pinned search budget. |
| VALIDATE | Reproduce decision content and independently validate every selection, exclusion and outstanding obligation. |

PostgreSQL commits a stage attempt and its database-clock lease before
work starts. A worker can claim a queued stage or recover an expired
one. The system records expiry and allows up to three attempts per
stage. A recovered attempt uses the same input digest and a new token.
A late worker cannot attach an output or failure to that token.
Concurrent workers skip locked jobs. When recovery exhausts the
attempt limit or finds a version mismatch, the worker reports the
failed run and stage with a null attempt number. No new attempt was
created. Both one-shot and drain modes return 3 after any such failure.
Drain still processes other work.

The version on a new run starts with `workflow-v5`. An older worker
may lack a participant's field conflict and its correction question.
Do not resume an old checkpoint with this worker. The version includes the
row and broad search limits (20 and 100), index and scoring versions,
comparator, validator versions including the source-action check,
both link policies (`order-link-v9` and `order-link-v11`),
cited input domain policy (`domain-evidence-v2`),
the canonical SHA-256 of the reviewed Mica registry,
workbook package policy and value parser (`xlsx-package-v26/xlsx-values-v2`).
The worker checks compatibility on claim and on attachment. A change during an active
lease fails that attempt. Completed earlier runs and idempotent receipts
remain readable. If an unfinished earlier run fails with
`VERSION_MISMATCH`, check the input generation and working decision
before starting a new run with a fresh key. In particular, the
package policy applies even when an older worker already finished
INGEST. Stop all older workers and API processes before restarting
the service. A fresh run of a formerly accepted template fails with
`INVALID_DOCUMENT`. Replace it with a standard workbook under the
same role and run the new generation.

Package v26 checks that the workbook, sheets, styles, theme, tables and shared strings
used by the reader agree with the file's declarations and relationships.
Each worksheet has one grid. A disagreement returns 422 on order intake
and leaves the generation unchanged. The same applies when a title
comes only from link metadata or a native text escape makes a source
ambiguous. An ordinary literal UNKNOWN location still enters review.
For hidden zero values, enable the worksheet's zero display, check the
identified cell and import a corrected copy. For escaped text, verify
that the displayed value matches the stored literal. The policy checks formula
ownership and possible changes to the displayed value. A number
that cannot survive scalar conversion blocks intake, including
a cached number. In an array or data table the formula anchor may
be in another cell. A Boolean output with an empty cached result
can now enter the order preview. It still requires review and
blocks signing. Do not substitute false or the text of a link. A merge
that would discard an output returns HTTP 422 `INVALID_DOCUMENT`.
An empty row of outputs remains visible in the review.
Since v24 an expression or unverified result cannot connect
two tables. A cached caption may put the second table into
review. The order draft retains the original cells, including
the unresolved context of any historical signer. A Boolean
position with no value element is blank. Outside a formula,
an explicit empty Boolean value element is invalid.

In v25 an output in the first scope or field row has its own
unresolved source. The import issue and draft identify the
cell, formula anchor and unverified stored result. Inspect
the original workbook before correcting it. A repeated key
returns the original receipt. To see the additional sources
on an affected old draft, use a new key and explicitly
replace all documents together. This starts a new generation
and still blocks signature. To resolve the issue, supply a
corrected workbook with verified literal headings.

Keep a single table per order worksheet. Since v26, even a caption
touching the previous record can mark a second table. A later
multi-column record after a scope caption requires review, including
when a note accompanies the caption or the new field names are
unfamiliar. The preview retains the cells from that caption onward
as unresolved. A new draft can be reviewed. An attempted signature
returns HTTP 409 `WORKBOOK_POLICY_CHANGED` when the original fails
this check. An empty link between
tables or beside a caption cannot attach a later table to the
first. Extra spaces, wrapping and changed case do not make the
second set of headers safe to use. This includes line breaks
within a word or beside an underscore. A later signatory remains unresolved and
cannot supply current evidence. The first approval of an affected
old draft returns HTTP 409 `WORKBOOK_POLICY_CHANGED`. A previously
signed receipt can still be replayed. Check any such approval
against the source before reuse. Correct the original layout and
submit all roles with `replace_all=true` and a new key. Submitting
the unchanged old layout can return HTTP 409 `IDENTITY_CONFLICT`
when the previous evidence belongs to a different table.

A supported ordinary order can retain a value
obscured by a color scale, data bar or partial date format in a
blocked draft. For a linked field, check the ordinary and visited
link colors against the background. For a styled Excel table, remove
the table style or convert it to an ordinary range. Verify the original
headers and values, then import the corrected workbook. An affected
knowledge table cannot be released. See the [native workbook rules](contracts.md).
For a blocked knowledge field use the reported location to inspect
the original and the stated display or precision problem. Correct
the source and its declared digest before importing it again.
Flag hidden data bar and icon values, low contrast between text
and its fill, and date codes that modify text. Check saved tints,
rich text and conditional fills. A conditional font can retain the
original background if its fill is incomplete. A workbook can contain
two competing colors in a single font or fill. Inspect the named
cell, including rich text, and save it with one unambiguous style.
Software can use the saved font, fill or number format even when
the workbook directs it to use an inherited style. Remove the
conflict in the cell or its row or column default. Verify that
both the text and the displayed number agree with the intended
source. Clearing the fill on a named style can expose the old
background. Use an explicit contrasting solid if needed. Check
the whole row or column when a cell lacks its own style. A saved
row style with no active flag can display differently from a row
whose flag is set but whose style is missing. Also check the built-in
Normal style. It can change unstyled fields and ordinary conditions
with no assigned format. A displayed count of 21 can come from a
stored 2 with a literal suffix. Correct the format, verify the actual
value and upload the complete set again. Do not edit the number
to compensate for a display problem.

Some spreadsheet readers replace indexed ink with black or a
fill with white. Check the original palette, including its first
byte. For blocked content, save explicit contrasting colors where
possible. Include conditional formats and each rich text run.
Check the rendering and the underlying values before re-import.
A previously accepted import remains available for audit. A new
signature or release requires a readable original. Check the saved colors
or remove the uncertain formatting, then inspect the values before
resubmitting. Flag formats that round, scale or
add digits to a physical count or time. Keep the source locator. A chart in place of a required table gives an invalid
document on order intake or an `INVALID_SHEET` issue on a knowledge
draft. Correct the original workbook and submit a new import.
Missing worksheet targets, duplicate cell values or coordinates,
ambiguous formula groups and obscured selection sheets fail intake.
An ordinary sheet with hidden, obscured or potentially struck fields can produce
an incomplete preview and a draft waiting for review. Restore the
intended source in a new workbook and upload the corrected file.
If an older run treated the content as visible, the new worker refuses
to replace its evidence in place. A fresh run can then report
`WORKBOOK_POLICY_CHANGED`. A new approval on such a draft returns 409.
An exact replay of an earlier committed approval still returns its receipt.

Check the entire title merge even when it extends past the last
data column. For example, on a sheet with fields A through G,
a hidden K can affect the title A1:K1. Check the original widths,
inherited styles, conditions and named tables at the reported
address. For a scope band, inspect both the original caption and
the affected column of the merge. Keep a missing field blank when
correcting its style. A decoration beside the title can remain if
it is empty and outside all links and merges.

Data columns can start to the right of A1. For example, a style in
an unused A4 can remain when the fields start in B. If the scope
in B2 extends to K2, check the whole caption even when the last
field is H. An extra merged position does not create a new field.
A link in an otherwise empty row can create missing fields under
all the headers. Check the cited cell and its row and column
styles. Keep the link inert. Correct the source and replace the
order explicitly when a previous interpretation is already saved.

A caption from A2 to H2 also works with fields in B through H.
Check A2 and the seven field headers. Only the caption uses A
unless a value, field or link occurs below it. Keep order link
and merge references within the worksheet through XFD. When
replacing the same files, use the returned input generation.
The source inventory ID can stay the same even if the interpretation
and its recorded hash change.

An order sheet with multiple merge or hyperlink collections
returns HTTP 422 `INVALID_DOCUMENT`. On a previously accepted
copy a first approval returns HTTP 409 `WORKBOOK_POLICY_CHANGED`.
Rebuild a single set of ranges from the source, verify the
sign-off cells against their actual values and submit a complete
replacement. Preserve earlier receipts. Review existing approvals
that used affected workbooks before using their results again.

Before attaching a checkpoint the worker verifies that inherited
content matches the previous successful output and that the actual
retrieval policy and limits match admission. Before publishing the
decision and before the first web approval, the application rereads
every order source and verifies its content digest and native
workbook type outside the database write lock. Damaged bytes or a
retired workbook type block new publication or approval.
A committed approval receipt remains replayable. The persisted decision
and its evidence remain readable independently of the original files.
These checks do not make filesystem writes and database transactions
atomic. Preserve both when backing up.

Each checkpoint is a content-addressed private file. A worker flushes
a temporary file and renames it in the destination directory before
attaching the digest. A rollback can leave an unreferenced object.
Retain such objects until an operator has a verified inventory and can
rule out a concurrent writer. No reader locates an artifact from a
filename supplied by a browser.

Final publication takes the order lock, checks the current generation
and parent, then writes the decision, evidence, report, working pointer
and audit event in the same transaction as completion. A final token
and expiry check rolls back the entire operation on a lost lease. A
completed job with unresolved obligations enters WAITING_REVIEW.
SUCCEEDED means that the proposed decision passed validation. Approval
remains a separate action.

```bash
uv run --frozen busconfig worker --once
uv run --frozen busconfig worker --drain
uv run --frozen busconfig worker
```

The first form processes at most one stage. The second stops when no
stage can be claimed. The last polls until shutdown. Restart a worker
against the same database and artifact directory to resume. A crash
may repeat computation or inference. Durable business effects are
committed once.

One worker process handles one stage at a time. Defaults are 64
admitted runs, a 180-second lease, 500 prepared assessments, at most
10,000 search nodes and 30 seconds of search. The queue uses the
database clock. A worker restart can claim a previously running stage
after that lease expires. A stopped process cannot renew its right to
publish by resending the old response. A worker logs IDs, stage,
attempt number, status and a short error code. A one-shot or draining
worker exits 3 after observing a failed stage or an operational
failure, 2 for invalid settings and 0 for normal completion including
an empty queue. A successful unresolved draft is normal completion.
A step reports its own committed transition. QUEUED means this attempt
advanced to a later stage. Another worker may have started that stage
by the time the log appears. An expired attempt reports EXPIRED with
`STALE_ATTEMPT` and exit code 3 even if the drain later recovers the run.
An explicit cancellation reports CANCELLED and does not count as a failure.

A discarded ASSESS result can append `model_sample` to the worker's
JSON line. It contains the workflow `attempt_id`, `model_pin`,
client verdict `status`, `provider_input`, `provider_output`,
`elapsed_ms` and `timeout_seconds`. Usage can be unknown even after
dispatch. A timeout can have usage. The diagnostic is separate from
the run API and any committed advice. Its absence says nothing about
whether an interrupted process sent a request.

### Reproduce restart and cancellation

Use the [dedicated test database](../operations/database.md) in a synced checkout.
The following creates isolated schemas and fresh temporary storage.

```bash
uv run --frozen pytest tests/integration/test_workflow_api.py -q \
  -k 'worker_cli_resumes or crash_after_stage or cancel_prevents_commit'
uv run --frozen pytest tests/integration/test_worker_advice.py -q
```

The restart test queues a complete native synthetic order and launches
the worker CLI in three fresh Python processes, substituting only the
isolated connection factory. With `--once` the next stage is ASSESS.
With `--drain` the remaining three stages finish and the decision selects
`LEVEL-A.1`. A second `--once` returns IDLE. The order audit contains
one creation and one decision event. The crash test also resends a
completed stage and checks the resulting selection directly.

### Optional comparison

Keep `BUSCONFIG_MODEL_MODE=disabled` by default. For the [M2 local
endpoint](model-endpoint.md) use the same HTTP settings for the application
and worker. The application pins the effective profile, prompt,
schema and weights before enqueue returns. ASSESS can compare the
first active candidate of one function with requirements, in stable
ID order. The cap is one model call per attempt and at most 30 seconds
with no transport retry, repair or follow-up. Preflight requests to
check the model and tokenizer are separate from inference. An outage
is recorded on the run, even when preflight fails before inference.
A changed profile produces `MODEL_PROFILE_MISMATCH` without contacting
a changed endpoint. A valid comparison is retained with the checkpoint
as advice. The planner and independent validator only consume their
deterministic input. Cancelling the job can discard a late response
while the HTTP request itself is still in progress.

The [private worker record](contracts.md#private-worker-comparison-evidence)
retains usage and validation details on a committed assessment. No prompt,
raw reply or attempt telemetry is sent with the run response. The run
page shows the public diagnostic category alongside a schema or evidence
rejection. See the [local worker check](model-endpoint.md#verify-a-real-worker-checkpoint).

## Local HTTP service

Run a single application process on loopback. With the database
migrated and the data directory set as above, create a random reviewer
token once from the repository root. The generator refuses to
overwrite an existing file. Keep the file in the owner-only local
environment. Supply just the intended variables to each process.

```bash
uv run --frozen python -m scripts.local_access
export BUSCONFIG_REVIEWER_TOKEN="$(sed -n 's/^BUSCONFIG_REVIEWER_TOKEN=//p' .env.access.local)"
uv run --frozen uvicorn busconfig.api.app:app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers --ws none
```

A second terminal uses the same application database and data
directory for `busconfig worker`. The worker needs no HTTP access token.
The uncredentialed `GET /health/live` checks service availability.
`GET /health/ready` checks schema compatibility and temporary storage.
Neither requires a model endpoint. Use `127.0.0.1` or `localhost`
consistently in the browser. This configuration supports a single
personal environment. Shared access requires a separate TLS and
identity deployment review.

| Service role | Allowed work |
| --- | --- |
| viewer | Read local orders, evidence, knowledge, jobs and authorized reports |
| editor | Viewer access plus order creation, source and context changes, run and cancel, and importing draft knowledge |
| reviewer | Editor access plus reviewed changes, knowledge release, approval and export requests |

`BUSCONFIG_REVIEWER_TOKEN` is required. Optional `BUSCONFIG_EDITOR_TOKEN`
and `BUSCONFIG_VIEWER_TOKEN` must be distinct. Generate random values
of the same quality for each. The server owns the role and actor name.
Requests cannot assign them. Command-line clients use a single
`Authorization` header with the Bearer scheme. Keep tokens out of
URLs, the source tree, shell history, exported artifacts and logs.

The browser sends a JSON token to `POST /session` from the same origin.
The server returns the role and CSRF value, setting a random HttpOnly,
SameSite Strict session cookie. The one-hour sessions live in the
application process. Restarting it signs everyone out. `GET /session`
returns the current identity. Supply the current `X-CSRF-Token` and
matching Origin for cookie-authorized writes including `DELETE /session`.
Logout immediately revokes the server session. Send only the cookie,
Origin and CSRF proof to log out. A valid Bearer header on this route
returns HTTP 403 `COOKIE_SESSION_REQUIRED`, even with a cookie. This
leaves the session intact. `GET /session` also accepts a bearer token.

Business writes require one `Idempotency-Key` of up to 160 characters
using ASCII letters, digits, dot, underscore, colon, tilde or hyphen.
Reuse the same key for a retry of one action. A changed request with
the same key conflicts. JSON bodies use `application/json` with unique
keys, strict types and no additional fields. The service caps JSON
at 64 KiB and multipart requests at 32 MiB, including framing. It
checks both advertised size and bytes received. Error responses carry
a short `code`. HTTP 401 denotes missing or invalid identity, 403
denotes denied access, 404 denotes missing records, 409 denotes
conflict, 413 denotes excessive size and 422 denotes invalid input.

```json
{"schema_version":"1.0","order_id":"TRIAL","context":{"label":"合成条件核查","signal_ids":[]}}
```

Send this body to `POST /orders`. Optionally supply a published
`knowledge_snapshot_id`. A successful creation returns HTTP 201
and generation zero. Retrying an earlier CREATE with its original
actor, order, key and inputs returns the same generation-zero receipt
even if the release is now restricted. Changing the actor or inputs
under that key returns HTTP 409 `IDEMPOTENCY_CONFLICT`. Read the order
detail for its current state. `GET /orders?offset=0` returns up to 50 orders
and the next offset if another page exists.

## Native knowledge and order data

For knowledge, send multipart `POST /knowledge/imports` with exactly
six `files` parts, each with its original basename. The Mica set is
`knowledge-inputs.json`, `library-layout.json` and the four files
declared by the manifest. The server checks names, byte digests,
archive bounds and file types before compiling. Each part is at most
16 MiB. The same six files in another part order are the same request.
The result is a draft receipt with source records, eligible revisions,
issue codes and `releasable`.

New issue entries contain the original `code`, a
[stable category](contracts.md#diagnostic-categories-and-detailed-reasons)
in `public_code`, `severity`, `scope`, `evidence_ids`, a native
`resolution_target`, a curated `message` and a `document_id` when
one source can be identified. A null document ID can indicate a
cross-document collision. A target such as `ConfigAttributes!3`
identifies row 3. `Rules!G2` identifies one cell. The original uploaded
basenames and source IDs stay in the receipt. The message contains no
compiler exception text, raw cells or local working paths.
Older receipts can carry just code, severity and evidence IDs.
Reading one or replaying the exact POST never fills in missing fields.
Review a corrected file with a refreshed manifest under a new key.

`GET /knowledge/imports` lists recent drafts. Only the approved import
carries the reviewer. Another upload with the same snapshot may show
`released_import_id` linking the original receipt. Publishing it
under a new key returns HTTP 409 `KNOWLEDGE_ALREADY_RELEASED`.
`GET /knowledge/imports/{import_id}` reads a receipt.
Append `/contents` to examine the verified native evidence, attributes,
rules, template definitions and compiled configurations of a releasable
draft. A reviewer sends `import_id`, `knowledge_snapshot_id` and
a nonblank `reason` as JSON to `POST /knowledge/releases`.
The service reads and compiles the same private objects again and
requires the same digest. Release membership and reviewer receipt
commit together. `GET /knowledge/releases` also lists releases
installed directly by a local operator, without a web reviewer.
The list covers up to 50 installations. Web releases come first,
newest first, with the snapshot ID as a tie breaker. Other installations
follow in ID order. The application checks the stored bytes on each
visit. The first page after a restart can take longer to load.
A change to the active knowledge checks invalidates previously
displayed statuses. If this happens during the read, reload after
HTTP 409 `KNOWLEDGE_CONTENT_CONFLICT`. The same response on a
consistent read can indicate damaged stored content. Have the operator
check the installation against its inventory and backup before reuse.
For deployment always stop
earlier processes before starting the new application.
The web receipt remains readable if a source object fails its digest
check or cannot be read. The page shows a warning and withholds the
definitions and publish action. Reading `/contents` or attempting a new
release still requires valid originals. A receipt records the
original `releasable` value. If the same objects no longer compile,
fail current checks or yield a different snapshot, these two actions
return HTTP 409 `KNOWLEDGE_CONTENT_CONFLICT`. Import the corrected
files separately. If a changed definition reuses an immutable identity,
HTTP 409 `IDENTITY_CONFLICT` requires checking the published content and
versioning the change. A stale publication form closes on these conflicts.
The entered reason remains visible. An exact replay of a committed release
still returns its original result.

**Using an earlier published snapshot**

An association uses the verified compiled record. After an upgrade,
inspect the web import and its `/contents` before selecting it.
For an operator installation, check the original bundle with the
current compiler. The compiled record alone cannot reveal every issue
in the original files. Use a separately reviewed release if the
originals are unavailable or fail the check.

Each entry in `GET /knowledge/releases`, the order detail, decision
and function views report `knowledge_problem` for the corresponding
snapshot. A null value alone does not establish that an order has a
binding. If the installed record passes only the previous v2 checks,
the value is `KNOWLEDGE_REVIEW_REQUIRED`. The application omits this
release from pickers. A new association, run, decision edit or
signature on it is blocked. An otherwise valid request receives HTTP
409 with that code. A queued job can fail with it or with a version
mismatch. Retrying a recorded request with the same actor, key and
inputs still returns its recorded result.

Check `can_approve` before offering a new signature. A historical
report can retain `approval_eligible=true`. The restriction alone does
not revoke a valid signature. Existing downloads and reprints remain
subject to the original report, generation and export scope. See
[how to recover](#recover-an-order-after-a-knowledge-change).

**Upload workbooks**

`POST /orders/{order_id}/documents` takes multipart form data. Supply
one `metadata` JSON field plus .xlsx workbooks named by role. The
reader checks the OOXML workbook content type as well as the filename.
An unrelated package or a macro or template declaration returns HTTP
422 `INVALID_DOCUMENT`. A storage failure remains retryable. Each role can
appear once. Supported roles are `logic`, `trim`, `pins`, `switches`,
`submission` and `parent-decision`. Use the exact revision printed
in each workbook or listed in the synthetic manifest. For example,
the two workbooks in the review-tag example use

```json
{
  "expected_generation": 0,
  "expected_decision_revision_id": null,
  "revisions": {"logic":"Mica-review-tag-R1","trim":"Mica-review-tag-R1"}
}
```

To import the [extended Mica worksheets](source-language-templates.md#extended-mica-workbooks),
include `layout_profiles` in `metadata`. For example, to upload the three Pebble files use

```json
{
  "expected_generation": 0,
  "expected_decision_revision_id": null,
  "order_revision": "Pebble-R2",
  "revisions": {"pins":"Pebble-R2","logic":"Pebble-R2","switches":"Pebble-R2"},
  "layout_profiles": {"pins":"mica-pins-v2","logic":"mica-logic-v2","switches":"mica-switches-v2"}
}
```

List only roles in this request. Each incoming role omitted from the map
defaults to its corresponding v1 layout. Retained files keep their pinned
profiles. Unknown or incompatible layouts, or a map mentioning extra
roles, return HTTP 422 `INVALID_DOCUMENT`. A known layout with the wrong
columns can still create an incomplete receipt. Check the mapping before
running. Omit the map or send `{}` for the original request fingerprint.
A different layout under a used request key conflicts.

Set `order_revision` to the current source business revision when
including a submission or historical parent. Those have their own
revision IDs and scope. Other roles carry forward by default. Set
`replace_all` to true to discard unmentioned roles when replacing
the full inventory. A new generation invalidates currency of any
earlier working decision. Existing reports and approvals remain
historical. A real change starts a new review lineage. Repeating a
recorded request with the original key and body returns the receipt.
Rebinding the same knowledge or using a new key to upload an equivalent
inventory without changing policy or knowledge returns HTTP 409
`UNCHANGED_INPUT`. A label-only change
counts as equivalent. Comparison covers the final set of roles,
document IDs, byte digests, business revisions, parser versions and
layout profiles, including retained documents. This preserves earlier
corrections and allows an interrupted clarification to resume.

A changed workbook reader, link policy or layout requires a new import key and all
affected workbooks, even if the bytes are unchanged. Upload the complete
set for the new generation, including any submission or historical
parent. Mixing retired roles into the set returns HTTP 409
`WORKBOOK_READER_CHANGED`. A run on the old inputs records the same
error. Historical mappings and signed receipts remain readable.
Rerun the order and review the new interpretation before approving.
For a retired link policy, an old unsigned draft shows
`source_problem=WORKBOOK_READER_CHANGED`. A stale signature request
on an eligible report returns `REPORT_REPLAY_MISMATCH`. An ineligible
report still returns `APPROVAL_BLOCKED`. Re-uploading all original
roles for an upgrade can therefore advance the generation. A
[replacement release](#recover-an-order-after-a-knowledge-change) can also
change the generation with identical files. Replaying the original
upload key still returns the old receipt.

A changed alias registry can make the saved interpretation
unreproducible even on the same link version. A partial upload or
catalog change returns HTTP 409. Use a new key and explicitly set
`replace_all=true` with the complete inventory to accept the new
interpretation. Identical bytes are then allowed. The service
rechecks the old names, snapshot identity, catalog and answers.
If that ledger still matches, even an explicit replacement with
just new filenames returns `UNCHANGED_INPUT`.

When the same value parser reads a cell differently under a new
display rule or restores the type of a linked missing formula
cache, use the same explicit full replacement procedure.
A proven change to registered evidence can give the affected role
a `DOC-READ1-` identifier. Only its interpretation changes. Use
the new receipt for all row references. The original file hash,
business revision and layout remain available. Repeating the new
reading under a different request key returns `UNCHANGED_INPUT`.
If a previously pinned alternate reading cannot be reproduced,
a partial update can return `WORKBOOK_READER_CHANGED`.
A supported custom order can keep its v11 interpretation across a
partial upload or a knowledge change. Replay first has to reproduce
the complete prior input with its own catalog and policy.

If the new reading's block or assertion identifiers are already
bound to unrelated records, the upload returns HTTP 409
`IDENTITY_CONFLICT`. The previous generation and current approval
remain unchanged. Check the conflicting source registrations
before retrying. A different request key cannot resolve the conflict.

An old correction can be the only reason an interpretation is
obsolete. For example, the original value was `DIAL-A` and the
reviewer supplied `UNKNOWN`. Keep that decision and the answer in
history. Submit the original files together under a new key and
review the new generation. A current, valid correction still
survives an equivalent upload attempt. When assigning a catalog for
the first time the service replays the original inventory against its
previous catalog before applying the new ownership checks.
A dedicated Function ID and a contradictory F-prefixed native
label or function declaration block
applicability edits on both catalog owners. Each function's detail
includes the contrary source block. Correct the original workbook
and review the new generation. An order with a previously unmarked
shared fitment may also need re-import if an attribute in a control
description had the same name as a native label column.

The check for an implicitly retained role uses the previous input
generation even before its first run, while a clarification is pending
or after its working decision has become historical. A v1 source can
require a new link policy because of a current connection, an explicit
demand, a signal or terminal property, an explicit input, repeated
ownership on a negative schedule, competing native fields,
repeated outputs or repeated resets. Sending only a replacement for
that source still mixes the other retired files into the new
generation. Resubmit the required files together. An explicit `replace_all=true` supplies an entire new
inventory and discards omitted roles. An ordinary v1 generation can
still add a role or introduce a supported extended layout.

`GET /orders/{order_id}/imports/{import_id}` returns the immutable
mapping preview, native completeness by role, issues and selection
sources. Parsing completeness concerns submitted regions. Review
unresolved demands and decision eligibility separately.
`GET /orders/{order_id}` lists the current generation, working and
approved pointers, effective approval, recent runs and decision history.
Its `import_id` identifies a recorded mapping receipt. Earlier native
inputs without one keep `import_id=null` even if the generation is
positive. Inspect their recorded documents on the sources page. That
inventory is also available if a mapping object is missing or damaged.
Restore the object before trusting the mapping. The import endpoint
continues to report HTTP 503 or 409 in those cases.

The label comes from creation. Signals, including an empty inventory,
come from the active generation. A native decision on that generation
supplies its knowledge ID even if it predates the web application. An
interrupted correction uses the exact working parent of that change.
An unrelated historical decision cannot supply a new generation's ID.
Rebinding the current version returns the same `UNCHANGED_INPUT`
conflict for native and web orders.

An upload or library association retains the current rule scope and
date, profile, baseline snapshots, signal inventory and behavior
domain. A release-only change also reproduces the old ledger before
writing. An unsupported prior context or a non-reproducible ledger
returns HTTP 409 `UNSUPPORTED_ORDER_CONTEXT`. Check the original
reader version, order inputs and reviewed aliases. Every partial upload
replays the original generation, including orders already on
the current link policy. If that replay
fails after an upgrade, correct the affected workbooks and submit
the complete set, including unchanged roles, under a new command key
with `replace_all=true`. In the browser choose “以本次上传的文件替换全部资料”.
Recheck the imported roles, versions and any prior manual corrections
before running. Prior reviews remain in the history. If the complete
upload fails too, ask the operator to check the original context.
Never discard a missing or damaged original to force replay.

### Recover an order after a knowledge change

Check the order detail and original approvals. Choose another reviewed
release with no `knowledge_problem`. If the existing documents can be
read again, send the ordinary `POST /orders/{order_id}/context` with
that release and a reason. Inspect the new mapping before starting a run.

An order without documents cannot take a context-only change. If
the current association reports `KNOWLEDGE_REVIEW_REQUIRED`, send
`POST /orders/{order_id}/documents` with **all** desired files and add
three fields to the ordinary `metadata` object. This also works when
the old workbook reader and the old knowledge both need replacement.

| Field | Required value for this operation |
| --- | --- |
| `replacement_knowledge_snapshot_id` | Full digest of the eligible release from the list |
| `replace_all` | JSON `true` |
| `reason` | Explicit nonblank explanation of the change |

Include the expected generation, working parent and file revisions.
Submit a fresh key. In the browser select **替代知识库** and enter
**换库原因**. Only the selected files enter the new generation.
Include unchanged roles that should remain. The one upload records
the new association and reason. Earlier decisions and approvals stay
in history. Verify the mapping, review past corrections and run the
new generation. An exact retry returns the original upload receipt.

Omit the replacement field for ordinary uploads. A replacement with
no explicit reason or without full replacement returns HTTP 422.
An unbound order or an eligible current association returns HTTP 409
`CONTEXT_CHANGE_REQUIRED` for this special request. Use the ordinary
context route after uploading documents in those cases.

### Bind an unassigned order and run

A user can inspect an import before choosing knowledge. In that case
`POST /orders/{order_id}/context` with the expected generation and
working decision, desired `knowledge_snapshot_id` and `reason` is
required before the first run. The server reinterprets the files and
returns the new generation. The same route supports deliberate knowledge
changes. An unbound submission cannot be processed by guessing a release.

Send the following JSON to `POST /orders/{order_id}/runs` after
substituting the current generation, working decision and full
published knowledge ID.

```json
{
  "knowledge_snapshot_id": "sha256:<64 hex characters>",
  "expected_decision_revision_id": null,
  "expected_generation": 1,
  "policy": "function"
}
```

HTTP 202 acknowledges queue admission. Read `GET /runs/{run_id}`
for status, version, generation, stage, public attempt IDs, digests,
timings, errors, counters and result revision. Attempts are listed in
INGEST, ASSESS, PLAN, VALIDATE order, then by attempt number within a
stage. Stored times remain unchanged if clocks tie or regress.
POST an empty JSON
object to `/runs/{run_id}/cancel` to stop an active run. Retrying
a run request with its original key returns that run's current status.

## Decision and review routes

Candidate check views keep their original `reason`. `public_code` is its
stable category or null for a check without a reason. Submit the original
`check_hash` for manual review. The presentation fields do not enter that hash.

Function and configuration references are opaque domain identifiers.
Use the original value in JSON, including a literal plus sign. In a
function path segment, percent-encode the identifier as UTF-8. For
the special segments `.`, `..`, any ID beginning with `~` or any ID
containing slash, backslash, percent, question mark or hash, use
`~` followed by the unpadded URL-safe Base64 of the UTF-8 identifier.
The browser constructs the same canonical path. This encoding applies
only to routes. Order names, login sessions and service-generated
request identifiers retain their narrower syntax.

`can_confirm_gap` requires a current decision, required unselected
function, complete whole-order search and a supported, fully examined
family. The server checks the search digest again on submission.

`GET /decisions/{revision_id}` returns assessments, a scalar selection
map, typed facts, open issues and impact,
source metadata, validation checks and hashes, recorded actor, any
historical approval and current state. The validation flag describes
that revision's report. `current` and `can_approve` also consider the
working pointer, generation, existing approval and report freshness.
A superseded approval remains evidence for its own decision and report.
When a new report replaces the approved one on the same current revision,
`approval_superseded` is true and the state is DRAFT. Even if the new
report passes, another approval requires a new decision.

`residual_demands` retains each outstanding clause. To locate it
without a catalog owner, use `residual_evidence`. Each entry groups
the original row's `blocks` and `clauses`. Each clause entry has
a `clause` with its exact source span and `issue_ids` for the
findings addressed to that clause. Join the blocks by document ID
to `documents` for the file and revision. Use the sheet and cells
on the locator. Equal labels on different rows stay separate.
Multiple questions about one cell share its original text.

A row can also need review when `residual_demands` is empty.
Each entry in `residual_evidence` includes a native `subject_id`
(null for a block without one unambiguous subject) and an array
of `source_issues`. Each item has `issue_id`, the cited `block_ids`
on that row, and the original `clauses` cited directly. An empty
inner `clauses` array means there is no clause citation, even
when cells are cited. The row's own `clauses` array continues to
describe only outstanding demands. Use the issue ID for the join.
A baseline name can recur in more than one cell. In the source
ledger spans start at zero and exclude the end. The screen displays
one-based, inclusive character positions.

Resolve the issue IDs against the decision's combined `issues` array,
including validation findings. A cited source assertion contributes
its own recorded blocks. Only an explicit clause citation identifies
a particular span. Within a cell, spans appear in text order. A
conflict that cites more than one row appears on each relevant row
with only that row's references. An issue with no ledger references
does not acquire a row from its function ID or label.

The function page also includes order-wide findings. When an
`UNCOVERED_REQUIREMENT` targets neither this function nor a
requirement in its list, the page identifies the link as 全单需求.
Follow 查看原始行 for the original cell. This link does not add
a block to the function's `evidence`. The decision page still
shows all cited addresses.

A required composition that reaches the excluded-participant check
also cites the recorded exclusion. Follow each row to compare the
composition request with the signed source and any explicit
negative clause. The result remains `UNSUPPORTED_COMPOSITION`.
A missing template has no established participant list.

`validation_outdated` compares the recorded validator with the running
whole-order, candidate, behavior and connected trace versions. A change
to any component requires a new report. The original `approval_eligible`
remains visible.
A current unapproved decision with an outdated report stays in DRAFT.
An approved revision retains its bound approval across a version change.
Approval always rechecks the evidence. If the replay differs, HTTP 409
`REPORT_REPLAY_MISMATCH` closes the approval form even in an older tab.
Refresh the order and generate another decision before submitting again.

The separate `manual_mismatch` flag identifies inconsistent manual
results on a report. Even a draft must justify every manual result
it claims. A partial draft may omit checks and remain printable with
incomplete evidence. Eligibility additionally requires a matching PASS
for every active verification on selected configurations.
For each claimed result the API checks the digest of the original comparison,
including its instance, requirement, operands, references and comparator.
It also checks the reviewer request, applicability, result and tested scope.
A supplement that changes the subject but retains the check ID fails this
test, as can an old record after a version rollback. The UI shows the
mismatch, withholds approval and omits reprint controls for that report.
The separate `signed_manual_mismatch` is computed against the original
approved report, so a defective later attachment does not hide the
legitimate historical reprint. A fresh signature
returns HTTP 409 `REPORT_REPLAY_MISMATCH`. The stored report, historical
actions and original approval receipts remain readable. A conflicting
legacy approval is historical only, with `current_approval=null` and
`approval_superseded=true` on the current decision. Re-evaluate the
order, investigate the conflicting evidence and correct the underlying
inputs as needed.

For every current revision, compare the recorded Mica link policy,
readers and reviewed alias registry before enabling review. This
includes Mica workbooks retained under a custom order context. The
absence of a Mica language setting does not waive these checks. A retired
version gives `WORKBOOK_READER_CHANGED`. A changed registry on the
same version gives `UNSUPPORTED_ORDER_CONTEXT`. Check `source_problem`
on the decision and `review_problem` on its function details. The
function check uses the saved interpretation and installed registry.
A current signed revision can report this problem and remain APPROVED.
Exact retries of completed actions return their receipts. New review
actions including previews return HTTP 409 on an incompatible reading.
Re-import all roles as above before reviewing a new generation.
An otherwise eligible stale signature with a changed registry returns
`REPORT_REPLAY_MISMATCH`. An ineligible one returns `APPROVAL_BLOCKED`.

For an otherwise approvable draft the read also checks native sources.
A non-null `source_problem` keeps the decision in DRAFT, with
`can_approve=false`. A null value means no problem detected or no new
approval to check. An old tab can also receive any of these responses
when submitting for the first time.

| Code | HTTP on submission | Recovery |
| --- | --- | --- |
| WORKBOOK_READER_CHANGED | 409 | Re-upload all workbooks with a new key and run again. |
| WORKBOOK_POLICY_CHANGED | 409 | Check workbook type, sheet inventory, cell coordinates and values, visibility, strike and number formats, and formula ranges. Correct affected workbooks and run the new generation. If partial replay fails, resubmit all roles as described under `UNSUPPORTED_ORDER_CONTEXT`. |
| ARTIFACT_MISMATCH | 409 | Restore the exact recorded bytes from verified backup. |
| STORAGE_UNAVAILABLE | 503 | Recover the private store and retry. |

The read remains available with the original verdict and provenance.
A historical decision or committed approval needs no file preflight.
An open form that encounters a storage or digest error retains its
reason and original key for an unchanged retry after repair. The page
shows the recorded report verdict separately from current readiness.

`GET /decisions/{revision_id}/functions/{function_id}` returns the
pinned packet when prepared, instances, excerpts, typed facts,
definitions, excluded configurations and checks. Use the single
function owner in the URL for edits. A check includes `check_hash`
and `manual_available`. The search hash and gap eligibility relate
only to the recorded complete family. An absent packet gives no
authority to choose an alternative. Even without a packet, the read
projects relevant original evidence for that function. Review facts,
choices, manual checks, gaps and demands have the same owner filter.
`excluded_checks` maps excluded revisions to their original detailed
checks. These are read-only. `correctable_facts` maps fact IDs to
condition targets for current fields only. `fact_corrections_blocked`
signals mapping, linking or source integrity issues. Actual values,
identity and freshness are checked again on submission. An extended
order requires original cells for endpoint groups and message
identifiers. These two targets are absent from the correction list.
An invalid field, incomplete CAN definition or out-of-range corrected
frame returns HTTP 409 `INVALID_FACT` without advancing the generation.
A negative applicability answer with a current connection returns
HTTP 409 `DEMAND_CONFLICT`.
A previously accepted exclusion remains part of the evidence
when correcting an unrelated field restores a matching signed
exclusion. A resolved function still rejects a new answer.

For example, after generating review-tag send the following JSON to
`POST /orders/TRIAL/functions/F-TAG/selection/preview`, substituting
the ID of the current working decision.

```json
{
  "expected_decision_revision_id": "REV-EXAMPLE",
  "expected_generation": 1,
  "config_revision_id": "INK.2",
  "reason": "Reviewed the fitting and driver options"
}
```

The preview computes the before and after maps, affected functions,
requirements, checks, rules and validation eligibility. Its
`approval_eligible` predicts the report verdict only. Check the saved
decision for `can_approve` and `source_problem`. Submission repeats
the source and version checks. Commit with
`PUT /orders/TRIAL/functions/F-TAG/selection` and the same content.
Set the configuration ID to null to clear. If generation is omitted,
the service uses the expected decision's own generation. An explicit
null generation, array, joined IDs or wrong type is invalid. Stale
decisions and semantic conflicts return 409. The result names the new
decision, input generation, selections and impact. Refresh the current
order after a conflict. A successful retry returns the original child.

`POST /orders/{order_id}/clarifications` accepts one tagged request.
All types need the exact expected decision and generation above and
a nonblank reason. Additional fields are

| kind | Required fields |
| --- | --- |
| fact | `fact_id`, typed `value`, `basis` |
| demand | `function_id`, Boolean `required`, `basis` |
| manual | `config_revision_id`, `check_id`, `expected_check_hash`, `tested_scope`, `basis`, `conclusion` of PASS or FAIL |
| gap | `function_id`, `expected_search_hash` |

A material answer first records a new input generation. If processing
is interrupted, retry the same command, actor and key. A confirmed gap
does not authorize a configuration or an approval. Unknown fields,
duplicate keys and decimal values that would silently round or
underflow in the domain contract return 422 without advancing inputs.

If the original tab was lost after accepting a material answer, read
`pending_clarification` on `GET /orders/{order_id}`. It is null when
there is no pending answer. Otherwise inspect `actor`, `reason` and
`inputs`. Use its `resume_key` digest as the **Idempotency-Key** for
`POST /orders/{order_id}/clarifications/resume`. Supply only
`expected_generation` (the advanced generation) and
`expected_decision_revision_id` (the working parent). Only the same
reviewer can submit it. The server retrieves the recorded answer and
returns the normal decision and impact receipt. A different key, stale
parent or obsolete pending generation returns 409. A completed receipt
remains replayable without changing current state. An ordinary run while
the answer is pending returns 409 `CLARIFICATION_PENDING`.

`POST /decisions/{revision_id}/approvals` requires `expected_generation`,
`payload_hash`, `validation_hash` and `reason`. Only a reviewer can
approve. A current passing report is revalidated against the retained
sources and knowledge. The browser cannot supply its own report.

## Export requests

`POST /decisions/{revision_id}/exports` accepts `kind` of DRAFT or
APPROVED, `scope` of CURRENT or HISTORICAL, the decision's
`expected_generation`, `payload_hash` and `validation_hash`.
For a historical approval use the hashes from that approval. The
queue rejects an unapproved revision under an approved label, even
when its validation passed. The default scope is CURRENT.

Use `GET /exports/{export_id}` for the pinned job and
`GET /exports/{export_id}?download=true` for an authenticated download.
HTTP 202 means queued. An unfinished job returns 409 on download.
A successful download checks the private file digest. The order
history lists the latest requests. Both reads compute `current` against
the working revision, input generation and latest report. An APPROVED
file also needs the effective approval for that revision and report.
An original `scope=CURRENT` file can therefore have `current=false`
today. This remains true even if only the validity of a legacy manual
signature changed. History marks the file as historical and retains
its creation scope, hash, receipt and original download.

Run `busconfig worker` to process both queues. The worker uses the
older ready queue first and takes one stage or one export per step.
Use `--once` for a single step or `--drain` until no task is currently
claimable. Neither mode waits for another worker's unexpired lease.
A drain continues after a failed task and exits with code 3 if a step
failed or lost its lease. Inspect the actual job status after a crash.

A file progresses from QUEUED to RUNNING to READY or FAILED. With
the default 180-second lease, an abandoned job can be reclaimed up
to three attempts in total. Unsupported request versions fail before
rendering. A changed selection, input generation or report prevents
publication under CURRENT. For an old signed copy, explicitly request
HISTORICAL with the original report hash. Retrying an idempotency key
returns the same instruction, including a terminal failure. After
correcting a failure, submit a new key and check the version again.

Current exports use `workbook-v5`. When the current worker claims
a queued or expired v1, v2, v3 or v4 request, it fails the request with
`VERSION_MISMATCH`.
Keep the original receipt for any READY file. Its original key and
download still refer to those bytes. To obtain the newer explanations,
submit a separate request with a fresh key and the appropriate scope.
Use the same procedure for an earlier EXPORT_REJECTED caused by
a rule and a function with the same identifier. Preserve the
original decision and approval. Request a fresh copy to see both
links if an earlier rule's name was also a condition fact or
assertion ID. The original issue ID and hashes remain unchanged.
The review pages and export both use the scalar inputs eligible
at that revision. The name of a rule cannot associate a source
row with an issue by itself.

On READY the response includes the [workbook receipt](contracts.md#reload-publish-and-replay),
`file_hash` and `manifest_hash`. Verify the downloaded SHA-256 against
the file hash. Its HTTP filename includes the export ID and kind, and
the ETag contains the digest. On a successful attachment response,
`X-Export-Current` is `true` or `false` at the download read snapshot.
Use this value even if the bytes and ETag match a previous copy.
The workbook retains its original approval label and scope when a
later decision, input generation or report makes it historical.
The manifest names the private content
object and contains no host path. See the
[workbook guide](export-columns.md) to interpret and trace the result.

In the review interface, use loopback or HTTPS with Web Crypto enabled.
Download buttons stay disabled until the history page can verify the
response. Each click makes one authenticated request. A missing or
invalid status header prevents download. If the status has changed,
the page withdraws its old approval and download controls. Choose
**刷新状态**, check **历史版本** and select the intended file again.
The page checks the ETag and the SHA-256 of the response against the receipt
before handing a file to the browser. The 60-second download deadline
covers the response body. A failed transfer marks just that attempt
**下载未完成**. It does not revoke the stored receipt or the approval.
After signing in again or restoring the exact object, use the same
button. Check the browser's download list for cancellation or disk errors
after handoff.

### Review interface contract

A Chinese-language workbench for one local engineer. The first screen
identifies the current order, its input generation and what prevents
approval. The engineer can inspect a cited source, compare alternatives
for one function, preview a change and verify the resulting revision
without losing the previous one.

- Use a narrow ink sidebar, a quiet warm-white work surface, dark teal
  for actions, amber for missing evidence and red for blocking findings.
  Every status has a text label. Display IDs in a system monospace font.
  Avoid decorative images and remote fonts.
- Keep the inventory and change controls visible beside the evidence on
  wide screens. Give each comparison table an accessible name and its
  own horizontal scroll area. On small screens stack the same controls
  in reading order with a compact navigation bar.
- Use native headings, anchors, radio groups and labeled inputs. A visible
  keyboard focus ring, skip link and live action status accompany each
  step. Explain disabled buttons. Empty, busy, denied, stale and offline
  states retain a next action and preserve unsent input.
- Exercise 320, 768, 1024 and 1440 CSS pixels, long Chinese labels,
  keyboard-only selection and a second tab superseding the first.
  Keep one radio group per function. Instances add evidence only.
  Approval and download must identify both decision and label.

The [interactive walkthrough](../guides/review-demo.md) includes setup, original
files, run and review steps, an old-tab conflict and automated replay.
`GET /` offers sign-in. The protected pages live below `/app`. Expired
page visits return to sign-in. API calls return a typed 401. The
browser needs JavaScript for mutations. All frontend assets ship in
the wheel and use only same-origin requests.

`GET /orders` and `GET /orders/{order_id}` expose the last
`working_revision_id` and a generation-matched `current_revision_id`.
After an upload, the latter can be null. The browser opens the new
source mapping in this case and keeps the old result accessible.
Use the **working** pointer when submitting a new run. History shows
up to 50 recent runs and 100 recent revisions and export requests per
order. The complete immutable store remains accessible by exact ID.

Keep a pending tab open on an uncertain network response. A retry
of the unchanged form uses the same request key. For a confirmed
selection or approval with a lost reply use **重试已确认的操作**.
It resends the original request and key without a new preview.
Editing the form invalidates that recovery action. Navigating away
loses the in-memory key. Check the order history before issuing a
fresh command. Status notifications are transient. The verified
order and approval records are authoritative.

### Session and evidence recovery

An active run displays its own input generation. When a different
decision or newer inputs supersede the result, the page identifies
the historical run and links to the current order. An earlier terminal
failure is also historical after a retry on the same inputs. Polling
reads the run and attempts together without blocking a claim. A failed read of
active progress leaves the last known status visible. The browser
retries transient failures with delays up to ten seconds. A rejected
session pauses polling and offers a manual refresh. A late response
cannot reopen the cancel control before a new read.

If an editable form loses its session, sign in with the same identity in a
new tab. Return to the original tab and choose **恢复当前表单**.
This only renews the session proof. Review the preserved inputs
and submit explicitly. The old version checks still apply. The
operation is unavailable after switching to another role. For an
uncertain result, transient busy or timeout replies preserve the
original confirmed command and its key. After an expired cancellation
request, refresh the run page to check its status before trying again.
To resume accepted evidence from a fresh tab, open the order and
choose **继续校验已保存的更正** after inspecting the recorded answer.

For `ONE_OF` enter one enum value or a JSON array of permitted strings.
A range is a two-number JSON array in the indicated unit. In ordered
sequences `[0,2.0,5,0]` differs from `[0,2,5,0]`. The browser checks
the shape and sends the original numeric tokens. Only the service
decides whether the answer is admissible.
