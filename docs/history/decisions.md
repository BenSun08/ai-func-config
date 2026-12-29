# Implementation decisions

## T16-PICKER · Reuse only a display result

Showing eligibility for a full release page repeated 50 knowledge
checks on each visit. A snapshot ID alone cannot detect a change in
storage, and retaining whole catalogs would keep potentially large
native evidence in memory. Use the database digest of the exact bytes
and the ID together. Invalidate that page when the v2 checks change,
even if the caller and database are unchanged. A browser left open
across an upgrade showed why the ID and bytes alone were insufficient.
The program compares the active checks within a single application.
This is a display optimization. Restart processes on deployment and
keep new interpretation rules in `installed_knowledge_checks`.
When deriving the ID, pass the same typed contents as the compiler
to the canonical encoder. This avoids a second traversal.

Each application retains at most one page of status values and fills
it under a lock. Other visitors can wait for that first read. A restart
discards all entries. The next read always gets fresh reviewer metadata
and any new or changed records must pass verification before the page
is served. If the checks change while it is being assembled, reject the
whole page. All commands, order projections and recovery still verify
their own inputs. See the [observed costs](progress.md#t16-picker--display-installed-releases-across-pages).

## T16-FR01/02 · Retain installed knowledge and require a new association for use

Two compilers emitted knowledge v2. The earlier one compared active
spelling without trimming spaces, read each DOCX label run separately
and did not compare every engineering claim with the attribute index.
Applying the latest rules to every read blocked backup of unrelated
orders. Trusting an ID alone would hide a broken receipt. Recompiling
in place could silently change a signed decision.

Check the exact installed record against one complete interpretation.
Require today's rules for publication, new associations, validation
and signatures. Keep history, existing approval currency, export scope
and exact command retries independent of that policy change.
An empty order cannot take a release-only change without source files.
Allow an editor to provide an eligible replacement, reason and all
workbooks in one upload. Use the same operation when the original
workbook policy has also changed. Advance once and preserve the old
generation. See [contracts](../reference/contracts.md#installed-knowledge-across-upgrades)
and the [review findings](findings.md#t16-cumulative-review).

## T06-LINK-07 · Development receipts

Two different private builds, `1b9f3a4` and `b05c754`, called
their custom reader v10. Their physical scope and signed fitment
rules differed. The earlier main and all retained release,
study, fixture and example receipts precede that token. There
was no merge, tag or deployment of either custom reader.

Reserve v10 for inspection at its exact producer commit. Retain
both commits. On an isolated checkout of that commit, pass the
original bytes and reviewed registry to `replay_linked_order`.
A v10 file alone cannot identify which semantics produced it.
Choosing a reader by whichever result matches would let the
submitted data pick a policy. The integrated application rejects
that token even for otherwise compatible receipts. For current
use, re-import the native inputs and obtain fresh validation.
Use v11 for the corrected custom orders. Keep v9 and earlier
supported receipts readable, including the unversioned cases.
The Mica profile and fixed historical measurements keep their
original versions.

## T06-LINK-01 and T06-LINK-02 · Custom profile identities

The generic reader discarded nontext identities before alias lookup.
It could also lose a second label or a demand outside the catalog.
Keeping only the first owner made the result depend on column order.
Retain all native claims and diagnose conflicts before considering
available configurations. On an ambiguous link preserve the devices,
current evidence and alternatives for the reviewer. The validator
still needs evidence for each instance under the single function slot.

Use [v11](../reference/contracts.md#custom-order-ownership) for affected custom
orders. Pin this interpretation in new reports. Reuse the historical
policy for old receipts and keep the existing Mica policies. A global
version change would invalidate unrelated reports and obscure the
difference between replay and a fresh interpretation.

## M4-T03-R1 · A scope caption can touch the prior record

An unfamiliar set of column names under an adjacent historical
caption allowed a signed absence to count as current. Withhold the
ambiguous section when a later row contains multiple fields. Keep
a single pending position during the existing bounded scan. Allow
an adjoining one-column literal where the surrounding rows give
no evidence of a second table. Notes beside the caption and
unverified formula output cannot cancel the warning.

Advance the workbook policy to v26. The scalar reader, document ID
rules and existing signatures stay intact. New development acquisitions
and their readbacks pin v26 in the runner. Archive verification uses
the v25 controls only after a manifest digest check. The registered M4 study
still uses its original code, component vector and measurements.
See the [study boundary](../evaluation-protocol.md).

## T16.3 · Verify delivery to an interrupted worker

The stale-response counter covers successful and failed attempts
discarded after cancellation or expiry. A relay can finish a write
after the client times out. Neither event proves that the worker
processed the reply. For the isolated interruption drill, require
an attempt-bound client sample with a verdict, elapsed time and
matching provider usage. Observe it on the disposable worker or
its unattached checkpoint. Avoid adding a write path for cancelled
work. A missing sample makes this drill inconclusive. Keep the
existing workflow version, schema and committed evidence intact.
The additional diagnostic belongs only to the worker log and
the [drill receipt](../reference/contracts.md#optional-worker-interruption-exercise).

## T16.3 · Identify the tested source separately from the integration record

Keep the clean Git commit that generated the private kit. A final
review record necessarily follows that commit. Compare packaged
runtime and operator bytes and demo inputs with the actual main
checkout. If those change, rebuild and repeat the affected
deployment evidence. Keep reports, test logs and local credentials
out of the package. Use one source for the application version
and a separate identifier for the sealed v0.1 study. Rechecking
the study verifies the archived measurements. It cannot estimate
new performance after operational changes.

## T16.3 · Preserve deterministic wheel records

A stable source tree, application wheel and filesystem times
were insufficient. The installer also wrote a timestamp into each
dependency's metadata. The wheel inventory then correctly recorded
different hashes for that metadata. Use the installer already in
the pinned Python image for both the locked binary dependencies
and the built application wheel. Disable bytecode compilation
during installation. This keeps each RECORD intact. Do not remove
metadata, rewrite hashes or relax the cold build comparison.

Keep uv for the frozen export, environment, offline synchronization,
wheel build and installed dependency checks. Use only the approved
wheel directory. Require a matching hash for every dependency and
verify that directory before and after building.

## T16.2 · Bind a full PostgreSQL dump and the object volume

Use one short maintenance window for the dedicated project.
Stop API admission, finish pending work, stop the worker and
acquire SHARE locks on every application table. Export the
transaction snapshot to PostgreSQL 16's `pg_dump`. Hold the
locks through file and manifest readback. Keep a separate
inventory of the logical evidence, all table rows, sequence
state, schema and physical objects. A digest-named object can
be a valid, unattached result after interruption. Retain its
bytes without treating it as a published result.

The trust boundary is a backup made by the operator and an
independently retained digest. A PostgreSQL dump contains
executable DDL. Do not restore an arbitrary submitted archive,
even one accompanied by its own checksum. Require the exact
application and fresh database role from a different, empty
installation. Restore the bytes first and then load SQL in one
transaction. The two stores have no shared commit operation.
Keep a partially recovered installation offline and never
delete existing data to make room. Verify the full inventories
before serving requests. Retain the original instance.

## T16.1 · Separate build and instance identities

Compose adds the project name to the final image labels. Two cold
builds with identical layers produced different IDs when we used a
random project name. Derive a stable build name from the installed
source inventory. Keep temporary tags unique and compare full image
IDs, layers and installed file hashes twice. Pin the tested engine,
Compose, base images, platform and wheel inventory in the evidence.
A different engine or Compose version may produce a different ID.

Use a separate, random name for each running installation. Each
private state directory fixes the database marker, three file
credentials, image, port and purpose. A host operator runs commands
under an exclusive instance lock. Application containers never
receive the Docker socket. The external smoke client shares only
the API network namespace. Check the published port on the host
as well. This accommodates local Linux Docker with a regular
operator account and no shared users.

## T16.1 · A pinned single-user installation

Use the same local image ID for schema migration, API, worker and
maintenance. Build separately. Each runtime service refuses implicit
builds and pulls. Inside Docker, listen on port 8000. Bind exactly one
API port on the host loopback. Only that process joins a second bridge.
The initial internal-only Compose experiment reported healthy services
while the host port remained unbound. Require both the Docker mapping
and a real authenticated round trip. The database and worker remain
on the internal network. Never expose this profile to a shared network.

Prefer a short maintenance window and a separately initialized recovery
project over in-place downgrade. A database-specific identity marker,
a dedicated PostgreSQL role and per-instance file credentials keep
development and operator paths separate. The bootstrap account
initializes the database and owns the instance marker. The application
role can install its own schema objects. It has no cluster administration
rights. Keep the administrator credential away from all app processes
and the login token away from migration and the worker. Neither the
model nor an external repository is required to read earlier decisions.

This installation follows the measured v0.1 comparison. Version 0.1.1
identifies the operational package. It keeps the chosen function policy
and disables automatic advice. The study remains bound to the recorded
runtime and dependency lock. Regenerating its control vector from a
later package would turn an archival check into a different experiment.
Use the original registration when exercising the report reader.
The test families have been seen. This version makes no new claim
of accuracy on those orders.

## T15.3 · Keep function discovery and disable automatic advice

On 2026-12-20 UTC, before any held-out execution, we chose
[function discovery with cutoff 20](../../evals/reports/v0.1/decision.json)
in `252822fffe319cd0d80c763bcac67564b460221d`. The
[registered conditions](../evaluation-protocol.md#frozen-quality-and-resource-limits)
govern this comparison. In [validation](../../evals/reports/release-v0.1.md#validation)
all three approaches completed 3/9 orders. None of the six orders
that required a block could be approved. The two alternatives had
no gain and we had no human measurements. Counting map differences
cannot establish time savings. We have no basis for switching policies.

The two fixed-pool replays ask a different question. With identical
validation hits the signed scores missed five required refusals in
eight opportunities. The checked branch missed none. Keep candidate
checks, planning and independent validation. The optional model
suggested no usable changes in 23 pairs. The service timed out on
seven requests. Keep the deterministic path independent of inference.

### Where the selected policy still fails

On [alder-32](../../evals/reports/v0.1/validation/alder-32.json)
the operator can now see both conflicting values. The search stops
before finding a plan. The recorded need for evidence falls short
of the paper's conflict disposition. On
[alder-84](../../evals/reports/v0.1/validation/alder-84.json)
two expected assembly relationships were missing. Four other
validation orders lost a separate positive choice alongside a
legitimate refusal. The [single held-out execution](../../evals/reports/v0.1/test/summary.md)
showed the same limitation on [kite-62](../../evals/reports/v0.1/test/kite-62.json).
F-LEVEL could not combine two alternatives. The draft left it open
but also omitted SHADE.1 on F-BEACON. All nine proposed choices
were permitted. Only five of six orders were fully correct.

Keep all misses in the [evaluation report](../../evals/reports/release-v0.1.md).
A future proposal to retain independent choices on an infeasible
order must establish that shared resources, obligations and active
dependencies cannot change those choices. It would require a new
version and new families for any claim of unseen performance. These
data have been used. The current gate supports a local synthetic
demonstration only.

## T15.2 · Separate the two application versions — 2026-12-20

VB-01 supersedes the earlier intention to keep the application
binary identical across both registrations. Retaining the missing
question would leave the reviewer without an actionable explanation.
Changing the rule for a credited refusal would instead obscure
an existing quality loss.

Keep every source order, reference, cutoff and scoring rule.
Record both digests. For the first runtime only, read the original
explanation. For current evidence, derive the expected finding
from the verified field checks and obligation independently of
the question itself. Keep the single test run behind a separately
recorded policy decision. Compare both sets of raw observations,
including every earlier failure and the two distinct cost records.

## T15.2 · Bind the standalone report to the recorded experiment — 2026-12-20

A stale threshold can leave a polished but incorrect account of a
measurement. A check elsewhere in the CLI cannot establish which
bytes the report used. Check each bounded input against its immediate
parent, parse those bytes and reuse that value in the text and tables.
Compare the lock and all controls with the first registration. An
application correction must remain visible alongside the original
runtime. Keep the aggregate receipt check and offline replay as a
separate gate for the whole archive.

## T15.2 · Preserve the failed registration and both comparisons — 2026-12-20

The first validation captured every arm but failed before aggregation.
An optional diagnostic list was read unconditionally. One order
also exposed a difference between a field as written and its value
after allocating a joint requirement. Calling that observation corrupt
would discard a genuine blocked order. Treating any unknown as proof
of an exclusion could conceal an unsupported comparison.

Keep the original protocol, development and failed validation together.
Pin the first inventory in a new measurement version. Carry the
direct mismatch's subject through the observer, check the allocated
comparison independently and derive any preparation stop from the
actual checked pool. Keep a refusal with the wrong explanation as a
miss. Preserve the application, answers, resource bounds and adoption
criteria. The repeated development and validation cases are known.
The decision still precedes the single held-out run.

## T15.2 · Measure competing identities and branch failures — 2026-12-20

A supported native order can leave the endpoints, a scalar condition
or permission to share a signal unresolved. Pairwise matching alone
misses a competitor. A rule naming an output does not establish a
joint interface. Treating these records as malformed would lose the
reason for the refusal and any later feasible choice.

Reconstruct membership and require every pair in a positive component
to agree. Check the hard condition and signal permission separately at
each prefix, including one with two failures. Use the verified packet,
original rule and port references and current allocations, without
calling the application linker, rule engine or planner. An unexplained
or misdirected claim still fails measurement. These changes precede
registration. The runtime, paper orders, reference plans, thresholds,
mandatory checks and policy selection criteria stay fixed.

## T15.2 · Bind results to the interpretation of the order — 2026-12-20

The same source cells can produce different claims after a reader or
link policy change. Register the package and policy versions even
when a particular order uses only the original checks. Derive the
applicable report suffix again from the actual clauses, properties,
scope and behavior evidence. A correctly hashed report can still
describe the wrong interpretation.

Keep the application capture and the grader separate. Capture records
the installed versions and the service's results. The grader checks
the registered versions and reconstructs the expected report key,
the owners of disputed evidence and the unresolved row inventory.
It cannot establish field performance or measure human review time.
An archived measurement is verified against its original software
record and seals. A run under a new reader is a separate measurement.

A failed preparation has a specific cause. Verify native disputes
and retrieval witnesses before classifying new blockers. Check
each joint request independently of the prepared obligations.
An unresolved negative can stop the search before a single node
is visited. A rule conflict, in contrast, requires a witnessed
active branch. The order citation and the constraint on admissible
revisions have different scopes and different evidence.

## T15.2 · Verification precedes credit for refusal — 2026-12-16

An order can need clarification even when the verifier reads the
wrong evidence. Its blocked status alone cannot distinguish those
two conditions. Derive the ordinary report inventory from the
verified decision before scoring. A contradictory observation keeps
its raw evidence and fails the measurement. A genuine conservative
answer remains a measured outcome. Deliberate removal of coverage
has its own report and check.

A limit applied only during decompression leaves earlier archive
hashing unbounded. Check the size before opening a study artifact
and read at most one byte beyond the expected length.

## T15.2 · Distinguish two search limits — 2026-12-16

The planner and the independent challenge can each exhaust a
budget. The damaged order fails the coverage check before it
can reach the challenge. Expect no challenge timeout there.
Keep the planner verdict, the actual independent timeout and the
resulting loss of eligibility in the ordinary observation.
A different result on the paired audit still fails comparability.

## T15.2 · Count failed planning attempts — 2026-12-16

A recorded planner timeout is an outcome, even when the clock
expired before the first visit. The independent validator uses
a different fixed message for that same problem. Require the
canonical selection target, ID, evidence and message at each
stage. Preserve any visited prefix and witness. A selected
revision is still ineligible when the budget ran out. Record
the affected order, count the resource breach and fail the gate.

## T15.2 · Keep the cause of a branch rejection — 2026-12-16

A rejected alternative can be the last observation before expiry.
Reconstruct its allowed revisions from the active reviewed rules,
chosen revisions and proven check failures. A missing observation
cannot remove a revision from a rule's domain. Keep the rule scope
and the complete evidence for an empty domain. A conflict with a
root exclusion has its own order identity. Neither issue survives
as a branch failure when a feasible witness has been found.

## T15.2 · Verify the origin of each blocker — 2026-12-16

A correctly hashed issue can have the wrong author. In particular
the validator cannot challenge a proposal blocked by its planner.
Derive each stage's additions independently and compare every field,
including the message. For this registered study the only ambiguous
choices are differences across equally preferred feasible leaves.
There are no manual selections or resource claims. Revisit these
conditions before registering a different catalog.

## T15.2 · Check the reason given by the coverage control — 2026-12-16

An order can be scored correctly and still need human review. Removing
coverage must add the expected reason even in this case. Compare the
entire new finding against the independent expectation. Preserve the
original issues and evidence. A valid hash records what the worker
observed but cannot establish the cause.

## T15.2 · Column identity and durable grades — 2026-12-16

Two columns can have identical scope text and different locations.
Record their original coordinates once per worksheet column,
including an explicit null when there was no merge. Use these
column records even when a row's value is blank.

A measurement can be internally consistent while the last saved
observation is incomplete. Grade the reopened copy, compare it to
the acquisition and bind each completed journal entry before
writing either summary. An incomplete run keeps its directory
and cannot be reused for another attempt.

## T15.2 · Source questions and persisted measurements — 2026-12-16

A real clause can be cited by an unrelated question. Treat the
message, issue code, subject, citations and residual owner as one
claim. Check the closed set of original questions against the
registered layouts before accepting the comparison. A source issue
cannot first appear at a later stage. The vocabulary controls
share an independently checked parse receipt. In particular, an
incomplete parse must never explain a complete decision on the
same inputs.

Check the stored advice record before producing a summary. A valid
compressed prefix can be a faithful record of an interrupted run.
It cannot stand in for a later complete run. Preserve it and the
attempt journal for inspection.

## T15.2 · Disputes and elapsed time — 2026-12-16

The list of source conflicts changes which comparisons exist. Checking
that its citations are real cannot establish the conflict. Reconstruct
fact disagreements, disputed coverage and uncertain links from
verified native rows. Compare the resulting exact set at every stage.
Keep timing evidence separate. Each sequential interpretation consumes
part of the audit process duration, so check their sum along with
the input and application work before reporting it.

## T15.2 · Demand support and comparison scope — 2026-12-16

A complete plan can cite the wrong current instruction. Start from
each verified row and reconstruct the votes and citations for its
function. Verify the whole set, including singleton identities and
signed fits, before interpreting a candidate packet. A conflict
invented inside a packet can change eligibility for advice even
when the final decision is unchanged.

Keep ordinary retrieval observations separate from the capture
that audits normalization and native receipts. They have different
timing costs. Count a preflight failure without an attempt only
when the same sealed packet reproduces that failure locally. This
last check verifies eligibility to send. It does not determine the
reference answer, grades or model response.

## T15.2 · Verify the original row and the reason for exclusion — 2026-12-16

Counting correct selections can conceal two swapped negative decisions.
Check the owner even when no other row was considered for a join. A
reviewed signature is meaningful only with the fitted value and label
on its own original row.

An engineering rejection can be valid while an exclusion at retrieval
is unsupported. The latter changes candidate recall and which alternative
is offered first to the optional advisor. Reconstruct each stage from the
workbook evidence before comparing the arms. Requiring agreement across
arms alone would leave identical mistakes in all arms undetected.

Compare the staged dispatcher with the receipt before starting the
child. This detects a changed copy at launch. The local execution
environment and the supervisor remain part of the trusted boundary.

## T15.2 · Check the evidence before establishing an archive digest — 2026-12-16

An intact journal can still describe a wrong measurement. A changed
clause can remove a search. A reordered packet can substitute a more
favorable advisory target. Check both before computing metrics.

Use the controlled four-layout grammar to reconstruct each ordinary
and Mica clause, resulting request and allowed row relationship. For
search, project the finite assignments onto prefixes. Counting their
union avoids trusting either the planner counter or a second copy of
its search stack. Reconcile terminal failures, supporting fields,
ties and the shared choices. The registered catalog has at most
96 combinations. This check has no claim to completeness for other
catalogs, manual choices, resource policies or rule exceptions.
Require a new protocol review for those changes.

Distinguish an attempted request, observable token counts, a metered
inference and a usable suggestion. A recorded failure may cost tokens.
A population of transport failures cannot establish that the intended
advisory experiment ran. The historical M2 measurements remain pinned.

## T15.2 · Bind the first measurement to native values — 2026-12-16

A hash of an application result can authenticate a mistaken reading.
Keep the offline workbook readback separate. Derive the typed cells,
ordered decision rows, controlled projections and source obligations
before accepting comparison results. Version this small interpreter
with the frozen measurement code and the registered input profile.

For the finite search, the widest eligible families first give a
conservative upper bound on visited prefixes. This avoids rerunning
the production search or duplicating its ranking decisions. Distinct
optima and rejected leaves must fit inside that bound. The actual
quality judgment still comes from the independent references.

## T15.2 · Reconcile related observations before grading — 2026-12-16

A complete-looking record can lose an entire family and still agree with
its own totals. Derive the required inventory from the released catalog,
original rows and scoped obligations. Verify each local contribution
before using a successful joint check. Count incomplete comparisons
against all assessed candidates. A blocker present in the source cannot
vanish when the proposed decision becomes a report.

Keep these checks in offline modules. They inspect the measured inputs
and results independently of the production engine. They do not decide
whether an ambiguous order should pass. That judgment remains with the
separate references. Seal the archive only after these checks.

Use the existing durable writer for optional model observations. Keep
a start record even if the process stops before a response. Never infer
a zero-cost successful call from a missing observation.

## T15.2 · Check the observation before sealing it — 2026-12-16

A digest detects a changed archive after it has been pinned. The first
measurement also needs enough evidence to reject a false report. Check
the frozen catalog's actual priority order by counting competitors
at each recorded position. This guards the cutoff even if a different
row returns the omitted revision and the union stays unchanged.

Verify the measured inputs and field comparisons with plain data in
the evaluator. Keep the rules bounded to this catalog and reject new
operators or scopes that lack an independent check. Preserve both
normalization interpretations with their original native receipts.
A later dependency, a catalog visit or a repeated requirement cannot
raise a discovery or coverage count. The existing external reference
and release gate still decide correctness.

## T15.2 · Compare discovery separately from decision quality — 2026-12-15

Use the [paired protocol](../evaluation-protocol.md) and independent
native readback. Row hits can reveal the correct family while omitting
the only acceptable revision. A second comparison freezes those hits
including duplicates and empty queries. Rescoring stays in the evaluator.
A checked replay can expose a failed reset or incomplete pool without
creating an approvable revision. Record a match against the whole choice
map separately from full-order correctness, which also requires demand,
scope, reasons, completeness and readiness.

Disable the model during acquisition. Compare the optional single-packet
worker profile separately on development and validation only. A wall-clock
measurement of that client cannot stand in for human effort. Missing
human measurements prevent adoption of a different discovery default.
Keep the release policy separate from the blind case runner and preserve
all original captures. Subsequent requests verify sealed measurements.
No test pair is available for tuning.

## T15.1 · Freeze the unit appropriate to each question — 2026-12-15

A database race, an export overwrite and a Boolean counterexample cannot
be counted as three retrieved orders. Keep the 42 mandatory scenarios,
five operational checks and five evaluator controls as a pinned matrix
of executable tests. Separately compare full orders under the
[evaluation protocol](../evaluation-protocol.md). Keep the historical T02
manifest unchanged. Freeze answer-independent native files by family
and preserve the independent paper decisions even if the system errs.

A system may reject every proposal and avoid incorrect approvals. Require
useful completion alongside the error measures. Report label coverage
and unknown links instead of inferring negative relationships from absent
labels. A minimum edit count is observable from a reference and proposed
selection. It does not measure human activity or authorize a change to
the operational default.

## Earlier gate audit · Native fixture values — 2026-12-20

The fixture writer passes each string to python-docx, which
inserts separate breaks for CR and LF. Treat CRLF as one line
ending at this boundary, including in table labels. Do not
trim text, collapse blank lines, change stored input strings
or normalize line endings in spreadsheet cells.

Check YAML float nodes with the domain decimal parser. Once
a scalar has underflowed, a later check sees an ordinary
zero. Keep YAML resolution local to this fixture loader.
Use a numeric cell with an explicit round-trip payload to
avoid the spreadsheet writer's 16 digit conversion. This
preserves large integers, the sign and type of a floating
zero and the difference between an integer and a Boolean.
Existing originals, application readers, answers and the
independent correct outcomes are unchanged.

## VB-01 · Explain an allocation conflict at preparation — 2026-12-20

A known current input can contradict a field allocated by a joint
requirement. A direct retrieval exclusion can then lack a provable
failure under the combined evidence. The search correctly stops
if its inventory cannot be justified. Asking for missing library
material alone does not tell an engineer what to reconcile.

Use the checked field operands, the source fact and the reviewed
allocation to produce one question per affected instance and field.
Share the question among unresolved participants. Preserve the literal
value type, current source spans, review references and the original
exclusion. Issue the finding during preparation so a planner or a
copied selection cannot suppress it during independent validation.

Do not turn an unknown into a failed engineering condition or
attribute a guard to an unvisited choice. Keep search, eligibility,
coverage and the resolution policy unchanged. Advance the durable
worker version because reusing earlier checkpoints could omit
the explanation. Preserve historical reports and measure the new
application against the original papers and scoring criteria.

## Earlier gate audit · Consistent field checks — 2026-12-20

M0-02R19–21. Read whitespace before the assignment marker
as part of the quoted key boundary. An ordinary title still
has distinct lines. Check the decoded key and replace it
with a neutral field for the rest of the inspection. This
prevents treating an escaped unit as a second field path.
The surrounding path is still checked. Use the same text
inspection in notes, authored keys, headings and names.
Retain the exact authored text for loading and rendering.

A comma can separate two decimal readings, and a bracketed
number can occupy the entire value. A new sentence may
begin after either. Keep the numeric member of a named
path with its parent field. No unit or expression evaluation
is involved. No fixture or reference changed.

## Earlier gate audit · Evidence for formula headings — 2026-12-20

EG-06 W66. Rejecting a field mapping prevented a claim but
left no way to identify a stale formula result from the
report. In the value reader, record each owned heading once,
in worksheet order, without expanding the header across data
rows. Use the same unresolved source representation as for
a later table. Retain typed cache details in the source and
identify the anchor and unverified result in the issue. The
existing draft writer can then cite the exact source.

Advance the package version to v25 because the source ledger
can grow. Retain xlsx-values-v2, the structural report and the
workbook writer. Keep existing signed receipts, draft bytes
and their source inventories. Upgrading the same affected
input requires an explicit full re-import and produces a new
generation. An additional source cannot make a formula fresh.

## Earlier gate audit · Quoted fields and measured decimals — 2026-12-20

M0-02R17–18. Apply the existing key rules to an entire quoted
field before interpreting periods as sentence endings. Decode
a well-formed double-quoted JSON string for this comparison only.
Keep literal content on invalid JSON and for other paired quotes.
Do not evaluate expressions or construct objects from the text.

Recognize a decimal reading, with optional sign, exponent and
unit, before a sentence beginning with an engineering expectation.
Treat a complete reading in square brackets like one in parentheses.
An explicit title assignment gets the same sentence check. An
indexed or dotted field still needs its full path inspected.
Preserve the original text and leave ambiguous prose for author
review. No fixture, gold, partition or runtime data changed.

## Earlier gate audit · Structural range ownership — 2026-12-20

EG-06 W65. Separate the map of owned cells from the details
each report exposes. Keep all owners for scope, header and data
checks. Withhold cache metadata from xlsx-structure-v1 and
keep its existing PARSE_INCOMPLETE issue convention. Affected
data remains visible for review. Retain unaffected cells.

Keep xlsx-package-v24. The change corrects only the legacy
structure preview within this pending repair. HTTP ingestion
pins xlsx-values-v2, as do current-reader checks and the
workflow fingerprint (orders/native.py and workflow/jobs.py).
The value reader uses the same ownership and metadata as W64.
No published record, policy pin or stored report is rewritten.

## Earlier gate audit · Quoted member boundaries — 2026-12-20

M0-02R14–16. Locate complete quoted members first. For
boundary checks only, replace the interior with equal-length
spaces. Use the offsets to inspect the original text, including
any inner assignments. Preserve all output values verbatim.
Allow horizontal spacing on a single measurement line,
including before its unit and reading. A measurement after
a complete sentence can stand alone. An indexed path keeps
its following member even when spaces surround the dot.
This is a structural check, with prose still subject to
independent review.

## Earlier gate audit · Formula outputs at a separator — 2026-12-20

EG-06 W64. Separate literal continuity from clues that can stop
extraction. Treat both a formula anchor and any owned position
as unverified. Counting the expression could promote a historical
signer. Counting a stale nonempty result could do the same.
A cached label may support a stop, never a field assignment.
Literal zero and false remain distinct content. Keep every
cache and unresolved source span for review.

Use the same bounded data-only view for both structural and
value reads, and on strict checks of profiled originals. Load
it only when formula ownership exists. Advance the package
policy to v24. Retain the scalar and workbook versions, old
records and receipts. Conflicting identities still require
corrected sources. An absent Boolean payload and an invalid
explicit value element have different source representations.
Clarify the docs and cover both without changing that behavior.

## Earlier gate audit · Enclosed assignments — 2026-12-20

M0-02R11–13. Use the same qualifier and assignment rules for
the outer field and each enclosed assignment. Keep a work list
of disjoint bodies with assignment marks. Complete quoted
members take precedence over surrounding delimiters, so a
leading bracket cannot make an indexed path look like prose.
No expression is executed. A unit exception applies only to a
standalone expectation. Require a complete measurement label
and keep the original path context when examining its parts.
Accept common temperature symbols and signed superscript powers
in place, without rewriting identifiers or converting units.

## Earlier gate audit · Delimiters in fixture fields — 2026-12-16

M0-02R9 and R10. Use one definition of a quoted subscript
or a single parenthesized qualifier when splitting assignments
and when walking the adjacent path. An assignment mark within
that member belongs to it. Check inner assignments in their
own scope as well. This keeps the work bounded by the text
being checked and does not interpret a path as code.

Treat an ordinary expectation with a unit as prose. Recognize
letters, unit symbols, products, quotients and powers. This
checks syntax only. Qualified field names and order identifiers
remain separate. Keep a numeric suffix with its preceding
identifier when deciding whether the next word begins a new
sentence. Human authors still review intent and ambiguous
punctuation. No order, label, split or knowledge file changed.

## Earlier gate audit · Wrapped captions — 2026-12-16

EG-06 W63. A manual line break can occur anywhere in a token.
In the later-table check, compare the whole caption or header
without whitespace or case distinctions. Preserve punctuation,
including the underscore. A field spelled with different spacing
could now stop a table. Leave that ambiguity for review. Partial
matches in body text do not count. Neither mapping nor evidence
storage may use the comparison key.

Advance the package check to v23 so a worker cannot complete
a v22 lease under the new interpretation. Retain the scalar,
link and export versions. A conflicting reading still requires
replacement. The original bytes and signed history remain available.

## Earlier gate audit · Mismatch after an incomplete summary — 2026-12-16

EG-01 RK07. Once a writer has constructed the canonical file
and its bytes differ, report the file problem even if an older
projection cannot build its evidence index. Store a comparison
flag so the verifier can release the previous projection. Use
the same bounded selection check as for a direct file mismatch.
Preserve the manifest check and exact canonical matching at
every accepted version. Keep the writer and receipt unchanged.

## Earlier gate audit · Reserved name components — 2026-12-16

M0-02R7 and R8. A heading and an assignment can name the same
field in different ways. Check components of structured names
and follow the adjacent path backward from each assignment.
Start a fresh fragment after each assignment delimiter. This
keeps long lists bounded and avoids treating quoted words in
an earlier instruction as the next key. Reserve the mixed-case
GoldStandard field and preserve the existing uppercase business
identifier. Treat a single-word parenthesis after an engineering
expectation as a possible unit. Authors still review semantics,
unusual syntax and ambiguous punctuation.

## Earlier gate audit · Outputs and scope boundaries — 2026-12-16

EG-06 W59–62. Use validated formula ownership in the native
grid check and in extraction. Keep cache presence separate so
blank styling and link restoration still work. Reject a merge
that erases a follower. Do not recover a type from a different
coordinate. This preserves the registration rules for old readings.

A position on a worksheet can require evidence without carrying
business content. Use content for table continuity, including
a literal false or zero. Use the visible words of subsequent
captions to stop at a possible second table. Only exact native
labels can give a column authority. Recheck the original against its layout
on the strict publication and approval paths. The extra editable
read costs one bounded pass on a profiled workbook. It runs
outside the database write transaction. Fixed selection tables
have their own layouts. Keep signed receipts immutable and
require a corrected file when the new reading crosses an existing
identity. The package policy advances to v22. The scalar parser,
link policy, schema and workbook writer are unchanged.

## Earlier gate audit · Eligibility and partial reports — 2026-12-16

EG-01 RK05. Independent links can supply all the strings in
a purported condition without the condition ever receiving the
value. Use the validation projection on the saved order and
knowledge. Cache eligible groups and the rule source index for
this one view. This recovers evidence without evaluating branch
choices again. The projection constraints and recorded rule
results are unchanged.

EG-01 RK06. The immutable issue, a check row and the report
summary can each carry their own references. Keep a complete
citation even when a supplementary summary omits a source. Keep
new exports strict when that independent evidence is missing.
When a saved workbook cannot be represented by v5, still try
a canonical earlier reconstruction on UNKNOWN_EVIDENCE.
This exception applies only to readback. A version in the
uploaded bytes cannot select the verifier. These repairs are
confined to the unreleased v5 interpretation and its readback
of earlier receipts. They introduce no new queued version.

## Earlier gate audit · Authored annotation boundaries — 2026-12-16

M0-02R3–6. Validate evaluator paths on the authored text and
compare complete names at word boundaries. A separate line or
a qualified field in a catalog can be an answer label. Prose
needs a recognizable assignment. Keep the original bytes for
display. A fully general semantic classifier would also have
to interpret ordinary facts and instructions. Continue to
review authored content before repinning the bundle.

M0-TEST-01. The render test copies the renderer, runtime and
required files. Its child interpreter ignores inherited Python
paths, site hooks and editable installs. It checks its own
module origins and the absence of the evaluator before executing
the CLI entry point.

## Earlier gate audit · Formula ownership and stored readings — 2026-12-16

EG-06 W56. A scalar reader can see an empty Boolean in a cell
with no expression even when the worksheet assigns the cell to
a formula. Pass the existing checked ownership map to the native
order reader. Keep ownership local to the worksheet and coordinate.
Package v21 admits a previously rejected order into blocked review.
The scalar parser remains at v2. No formula is evaluated.
In W58 the shared-string check takes precedence even for an
owned cell. An empty index cannot identify text in the table.

W57. The identity registry reports collisions. It cannot report
an omitted claim or a new ID. For any cache type repair, compare
the affected native assertions in both directions before considering
display differences. This also covers mixed changes. Compare
canonical bytes to retain value types and source lists. Exclude
only projected assertions on the historical order. New receipts
contain the parser's original assertions.

## Earlier gate audit · Index only cited rule facts — 2026-12-16

EG-01 RK04. A report-wide ID has no type. Using it directly to
populate the RULE_FACT inventory can imply use of an unrelated
order fact, even when an individual issue links correctly. Apply
the same predicate and support check here. Keep the separate
row references, including those from earlier steps. This changes
the unreleased v5 candidate only. Read earlier files with their
own interpretation.

## Earlier gate audit · Input roles and sparse order sheets — 2026-12-16

M0-02R1, R2. An input key can become a displayed property.
Treat paths in keys and values alike. Validate worksheet scopes
against the domain vocabulary before accepting an order. Reserve
explicit answer labels in headings and explicit field assignments
in prose. Names such as GOLDSTANDARD and Gold contact dial are
legitimate engineering text. Review free text separately for
implicit hints, including phrasing the automated checks cannot
classify.

M0-PERF-01. A width calculation should not create values or cell
objects for the empty area between a title and a remote cell.
Track maximum width when writing each column. Keep the bounded
Mica title spacers and the existing merged title. The merge
continues to need one cell per title column.

## Earlier gate audit · Merge and link collections — 2026-12-16

EG-06 W52–54. Reading every range in the native pass and only
the last collection in the editable view gave incompatible
coordinates. A link target could then supply a missing sign-off.
Enforce one collection of each kind per order sheet before either
pass. Reject inconsistent counts, misplaced or duplicate members
and nonlocal references. Compare the effective set of linked
positions after merge handling in the scalar and saved-result
views. Continue to use the limits on the original ranges.

The v20 package retains the v2 scalar reader. Clearing an inserted
link value can reset its type. Restore the original type of a
missing cache, even for a follower in an array or data table.
This observation never supplies a value. An earlier registration
can be reconciled through the existing alternate reading mechanism
only when the old block proves a linked, unresolved and uncached
formula output and this is the sole difference on that block.
A change in an assertion still requires its own display evidence.

W55. A default affecting B6 can also obscure a merged member of
the revision title at B1. Verify both situations. When only the
data and scope are affected, independent columns still supply
assertions. When the revision is obscured, keep all five blocks
and withhold the whole row from interpretation.

## Earlier gate audit · Cite a rule separately from its operands — 2026-12-16

EG-01 RK01–03. The immutable issue stores a set of business IDs.
Looking up a rule by name alone loses its operand in one direction
and adds an unrelated row in the other. The saved order conflict
identifies the required function, the negative evidence and the
source of each active rule. A projected condition fact and all
its supporting assertions occur together. Use these records to
recover the separate links in review and workbook v5. Keep
questions and empty configuration domains distinct. No model or
planner rerun is needed.

Leave the 1.0 receipt unchanged. The v4 writer already separated
rules from other entries. A file that needs both keys cannot
have come from v1 through v3. Stop testing those older writers
for that revision so that a rejected mutation retains its
diagnostic. Preserve earlier projections for genuine receipts.

## Earlier gate audit · Synthetic source identity — 2026-12-16

M0-02–04. A digest establishes which bytes the author chose.
It cannot tell whether a field contains a reference result.
Keep the loader's ordinary engineering fields. Recognize the
reserved names before constructing either a single order or
the full native pack. Review free text separately.

The two Mica comparison pairs have different order IDs. Bind
each pair in the offline suite check so that editing the family
name and the split manifest together cannot separate the two.
This is a small author-maintained inventory of known equivalents.
No runtime code needs the answers or this relationship.

Use one validated physical column map to emit scopes, titles
and values. Reject invalid or lowercase cell names. A worksheet
library can resolve B and b to the same position, allowing a
later historical entry to replace a current value. Preserve
the existing physical layout of all valid fixture files.

## Earlier gate audit · Numeric identity — 2026-12-16

M0-01. A typed float cannot reveal that its input used to be
a nonzero number below the supported range. The payload hash
also cannot distinguish those two inputs after conversion.
Validate the original decimal token during the existing JSON
key check, before Pydantic reads the bytes. Use the native
numeric precision check. Keep integer tokens as integers.
Validate the accepted Python types at each fact value, including
copies. This preserves the original canonical encoding and
requires no rehashing of valid decisions.

A decimal object or fraction needs an explicit producer decision
before it can represent a schema 1.0 fact. A previously rounded
float alone does not preserve the lost precision. Consult the
original document when that distinction matters.

## Earlier gate audit · Caption anchors and linked blanks — 2026-12-16

EG-06 W49–51. The first coordinate of a merged caption can sit
over an unused margin. Exclude that coordinate from the field
grid only when a header inherits the caption. A field or link
below it keeps its own position. Keep the caption in the checks
on its own row. Do not hide an orphaned label.

An editable worksheet can bind a link on a merged member to its
anchor. Recovering blank values by streaming the rectangle between
the adjusted addresses can exceed the preflight allowance. The
native pass already knows each original value, formula and link.
Use its coordinates to restore missing values in both views.
Keep the original range and projected grid limits. Apply the
order cell column limit to the entire merge or link reference.

Package v19 keeps the value reader at v2. Removing a spurious
blank does not alter the remaining registered cells. In that
case a new input generation and changed linked ledger preserve
both interpretations of the same inventory. A conflict on an
existing registered cell still requires its historical proof.

## Earlier gate audit · Preserve both meanings of a shared ID — 2026-12-16

EG-01 P03–05. The knowledge format admits a rule revision
named after a function, a configuration or a mapping policy.
Rejecting it on snapshot load would prevent review of decisions
already made. Keep the business IDs and immutable receipts.
Match a discarded guard using its saved source row. The same
row also distinguishes the two triggers when both alternatives
fail for an excluded child.

Use a separate rule key inside the v4 workbook index. Each
edge records whether it came from a rule or a composition.
An issue contains a union of strings. If it cites the rule row
and a negative demand, restore each role the stored records
establish. A signed exclusion names its function as well as
any policy references. A pending negative uses only its own
recorded references. The number of links can exceed the number
of different strings. Preserve v1 through v3 for exact readback.
The selection and validation rules do not change.

Two producers use UNKNOWN_REQUIRED_FIELD. The planner asks
about applicability and identifies a function. The rule evaluator
identifies the rule revision and cites its knowledge row. For
the latter, show the affected functions from the effect, leaving
the resolution target and cited row unchanged. A missing evaluation
context concerns the order. Never infer the family from the
spelling of a rule ID.

## Earlier gate audit · Native worksheet boundaries — 2026-12-16

The title and the header groups can extend in either direction
relative to the data. Projecting their union onto all rows can make
a harmless decoration prevent approval. Using only columns with
payloads can hide a real part of a caption or an entire linked row.
For native Mica titles, check the title, table and additional scope
positions separately. Keep the original merge and exact marked
positions. A field without a valid scope remains unresolved.

A link can identify a location after its automatic display text
has been removed. Count those locations in the table and check
the actual product of row and column counts before expanding it.
The existing preflight also bounds input metadata and link areas.
One limit cannot substitute for the other.

Advance the package check to v18 without changing the scalar
reader. Require a fresh worker execution on a version mismatch.
A previous signature remains bound to its own immutable evidence.
Do not sign an older draft through a now obscured source. Preserve
the prior reading on explicit replacement.

## Earlier gate audit · Independent child demand — 2026-12-16

EG-01 P02. Search can reject an extra constraint on a child that the
order already requires. A final inventory alone cannot distinguish
these two facts. The evaluation of an empty allowed domain cites
the rule's source block. The signed exclusion check cites the
rule ID too. Resolve both using the original packet and saved
guard. Require the rejected parent and keep any current activation
separate. This is a display decision. Re-running the planner at
read time could wrongly substitute a later result.

Since the added explanation changes canonical bytes, emit
`workbook-v3`. Preserve exact v2 and v1 verification even when
new text would exceed the size budget. Reject unfinished earlier
jobs before new rendering. See [export requests](../reference/api.md#export-requests).

EG-01 UI01. Keep every order finding and row link accessible from
a function page. For uncovered demand only, compare the saved
target with the function ID and its actual requirement IDs. In
another function show an order-level label in place of an inline
address. This preserves direct evidence for other conflicts that
can span several participants. No API or decision payload changes.

## Earlier gate audit · The complete title range — 2026-12-16

A merged title can extend past all occupied data columns. Build
the actual title positions before projecting visibility markers
and table regions. Reuse that set at approval. Splitting row one
from the data grid keeps the additional work within the original
worksheet preflight limit. Only authored title members contribute.
The preflight already counts merge and link areas.

Blank followers and fields under mapped headers still need the
saved or inherited style and conditional contrast tests. A missing
value cannot supply digits, a text run or a link label. Retain the
explicit cell style, including index zero, when checking its paper.
Identify a marked scope follower separately so the reviewer can
find the style even when its caption belongs to a different cell.

Advance the workbook policy to v17. Keep scalar reader and source
identity contracts stable. Previously eligible drafts require a
new source check before their first signature. Retain the original
decisions, completed signatures and receipts.

## Earlier gate audit · Rejected dependency explanations — 2026-12-16

EG-01 P01 exposed a difference between a visited failure and the
conditions on the final proposal. Suppressing failures would lose
the record of a bounded search. Treating every failure as current
can force a reviewer to replace evidence unnecessarily. Derive the
display context once from the saved plan and preparation. Retain
the original report, including blocking severity and source links.
Keep the HTTP decision and clarification contracts unchanged. The
server still checks every requested change against the order.

The additional text changes canonical export bytes. Advance queued
exports to `workbook-v2`. Do not migrate stored files or regenerate a
READY attachment in place. The reader can reproduce the two known
formats. Only an exact match reaches the spreadsheet reader. A
canonical v1 copy can be smaller than its v2 equivalent, so apply
size limits to the two projections independently.

## Earlier gate audit · Composition before replay — 2026-12-16

EG-01 Q01 distinguishes two reasons for incomplete preparation.
Missing alternatives are what the diagnostic experiment measures.
A disputed allocation means there is no justified problem to search.
Check the independently reconstructed allocation result instead of
maintaining another list of possible allocation error codes.
A blanket ban on dependency conflicts would conflate preparation
with a constraint that applies only under one choice. The normal
application already requires complete preparation and excludes
replay pools from workflow decisions. This change needs no new
workflow or persisted decision version.

## Earlier gate audit · Rechecking the original workbook — 2026-12-16

The native title row carries a literal A1 revision and role.
Workbook dimensions alone cannot tell whether a second position
carries evidence. In the stored check, intersect the title row's
visibility markers with the original occupied, linked or merged
positions. The preview uses the same set to include merged
followers. Retain all markers so that mapped blanks elsewhere
still receive their normal checks. The value representation and
locator IDs stay stable. The package policy becomes v16.

A prior decision can justify one different reading of an
original. That proof says nothing about unrelated documents
which may already use the resulting identifiers. Check the final
blocks and assertions against the existing registry with the
same SQL fingerprint function before admitting a new generation.
No new namespace, migration or recursive renaming is needed.

## Earlier gate audit · Active rule evidence — 2026-12-16

A signed negative and an unresolved negative have different
meanings. When an active rule contradicts either, the reviewer
needs both sources. Keep the existing issue code and function
target. Preserve the owner reference on an explicit exclusion.
Use the effects of the current branch so that exploring a
different choice cannot leave stale links in the final report.

The added references change issue IDs and report hashes. Advance
the durable runner to `workflow-v4`. The connected event trace and
its replay format are unchanged. A request with an excluded
participant cannot allocate that template. A direct diagnostic
call can still ask why the combination is unknown. It now receives
the demand evidence on each affected result. Retain existing
receipts and original decisions without rewriting them.

## Earlier gate audit · Independent label claims and exclusions — 2026-12-16

The linker can leave the device unassigned because a dedicated
identifier is unknown. An independent label claim can still be
in conflict with an explicit declaration in the control text.
The missing assignment had left a single apparent owner in the
retrieval index. Treat a cited native label on such a row as
evidence of a dispute. The label's block ID resolves the row.
Searching by function name could suppress a valid claim on a
different row. Keep the existing scoring weights and family
search limits. Never transfer requirements between owners.

When the validator finds a required participant that is already
excluded, carry that participant's recorded evidence along with
the composition request. The exclusion and failure reason remain
unchanged. These two changes affect assessment, preparation and
the resulting report. Advance the durable worker to `workflow-v3`.
Keep stored records intact and require a fresh job for uncompleted
work at an earlier version.

## Earlier gate audit · Indexed paint and reused order originals — 2026-12-16

The local Calc rendering of a white indexed font on black depends
on the high byte of its palette entry. An identical direct color
does not show this threshold. For package v15, check the literal
color and the applicable fallback for each referenced entry. Keep
ordinary dark ink on a light sheet when both readings pass. Require
review when a tint or graphic prevents a reliable comparison. Some
viewers choose a contrasting color for rich runs on dark paper.
The extra reviews are deliberate until there is evidence that every
supported reading preserves the text.

A package change need not change `xlsx-values-v2`. Reusing all
existing evidence IDs can then give the same cell two meanings.
The global registry correctly refused to attach a second decision
but left a newly imported generation unusable. Merely updating the
unreadable blocks would miss a return to legibility, a changed
header and dependent assertions. Versioning every document at each
package update would invalidate unrelated evidence.

The web importer now checks recorded bindings against incoming
native receipts. An incompatible, proven display reading gets a
content-derived document ID and a fresh parse of the whole role.
Compare the reading again on restore. Use the registry to reject
unrelated collisions. An explicit same-inventory replacement still
needs all roles. A label change cannot reset review. The original
transactional registration rules remain authoritative. Concurrent
new requests for the same reading derive the same IDs.

Publication approves a compiled knowledge snapshot. A current
compiler failure blocks a new publication, and does not revoke a
prior one. Show the operator a reminder at both orders and changes
of knowledge. The next operator must recheck older source files
before choosing a release. We did not add automatic revocation,
change the authority of prior approvals or claim compatibility
with every spreadsheet viewer.

## Earlier gate audit · Check the built-in style at the point of use — 2026-12-16

Calc can display a saved 2 as 21 under a built-in format. A condition
without a differential style can apply that format even when the
cell has its own style. It can also use the default font on the original
background. A check of the first cell style misses both cases.

Resolve Normal using its built-in identifier. Check the alternatives
at the affected value, including rich runs and hyperlink colors.
Keep the direct, row and column readings distinct. A missing cell
reference alone cannot apply an unused zero over another active
style. Retain the restrictions on unresolved colors and conflicting
effects. This policy can require a simpler source even if one viewer
shows a readable field. Version the package policy separately from
scalar identity. Use the ordinary full replacement and new approval
path for a corrected order.

## Earlier gate audit · Bind recovery to the original reviewer and source — 2026-12-16

Approval is attached to a decision and its evidence. A resumed run
can cross an upgrade even with unchanged workbook and link versions.
Bind the registry to the existing execution check so that a change
also rolls back an in-flight publication. The operator must import a
fresh interpretation before continuing under the new authority.

A missing baseline identifies a source problem without necessarily
asking for a function. Group its citations by original subject and
carry issue IDs separately from the unresolved demand inventory.
This keeps two identical references independently navigable.

## Earlier gate audit · Locate validation evidence — 2026-12-16

Build the issue index from the same combined set the reviewer sees.
A valid parse can produce two contradictory commands or an activation
with a signed absence. The validator can be the first component to
raise the issue. Resolve direct references against that decision's
ledger. Keep unreferenced planning issues separate. Show each span
once in reading order. This read-only projection leaves clause IDs,
source scopes, decisions and validation hashes unchanged.

## Earlier gate audit · Verify the actual default and named background — 2026-12-16

An absent row index can select style zero. A saved row index can
also be inactive. Resolve the applicable defaults once for both input
paths. On named styles, clearing a fill can expose a dark background
even with a saved black font. Check the additional complete reading.
A solid white override on the same source stays readable. Compare
whole readings to avoid inventing combinations. Preserve old receipts
and move the package policy to v13 without changing scalar identity.

## Earlier gate audit · Recheck review authority and locate unanswered rows — 2026-12-16

A new alias owner or reviewer can change an order interpretation
without changing the reader version. Compare the registry on read
and before each new review action. Do not revoke an existing
approval for an obsolete interpretation. A new generation needs a
complete replacement and review. Show residuals by original subject
so a reviewer can find a row even when its owner is unknown. Share
the source blocks across questions with distinct spans.

## Earlier gate audit · Keep both readings of a workbook style — 2026-12-16

Calc can use saved style indexes despite a disabled application
flag. The saved and inherited color pairs may each be readable.
Check each complete reading under the actual overlays. Combining
parts across readings could reject both black on white and white
on black. Advance the package policy to v12. Keep the existing
value identity and immutable historical receipts. A fresh approval
or release still requires the stored sources to pass the current
policy.

## Earlier gate audit · Saved workbook colors — 2026-12-16

Two color declarations can be individually valid while the native
reader, scalar reader and viewer disagree about the result. Reject
the ambiguity at the original cell. Preserve readable static fills
that include a single unused system color. Requiring the viewer to
resolve it would reject ordinary inputs without changing the visible
cell. Apply package v11 to new reads and resumed work. Keep the v2
value parser and the original receipts. Recheck the stored bytes
before a new signature or knowledge release.

## Earlier gate audit · Owner claims and source replay — 2026-12-16

Compare every native owner claim before resolving an instance.
A dedicated identifier may use more names than a label. It has no
priority over a second valid identifier. Preserve old readings under
their original link version. Use v9 for new extended or affected
interpretations. See [source contracts](../reference/contracts.md).

Keep admission of a new answer separate from replay of an accepted
answer. A matching application exclusion can survive restoration of
a signed absence. Keep the original answer hash and signed sources.

Compare the previous ledger on every partial upload and catalog
change. The same link version can use a different alias registry.
For an explicit replacement with unchanged content reconstruct
the original names and derived snapshot ID before comparing the
ledger. A filename change cannot discard answers. For a genuine
change of interpretation the operator can resubmit unchanged bytes
and start a new review. Preserve the old inputs and signed receipt.

## Earlier gate audit · Original row ownership — 2026-12-16

Resolving against the released catalog too early can turn two
different owners into one apparent match. Check the current row
before filtering. Retain both sides in the evidence for each
affected function. Only the declared owner gets the requirement.
A missing label still allows a direct declaration, but an unassigned
instance contributes no export owner.

A description can set an attribute whose name matches a column
on another sheet. Restrict schedule coverage to original labels
and layout-scoped aliases. Changing the interpretation of a saved
row in place would invalidate prior reports. Record link policy v8
on affected generations and require a fresh import. Keep historical
signatures and idempotent replies bound to the original evidence.

## Earlier gate audit · Conditional text on the original fill — 2026-12-16

A conditional style with no saved paint can change the text while
leaving the original cell background intact. Test that combination
at each affected cell under package v10. Check the other possible
backgrounds too. A static solid omitted by the same writer still
uses its normal default. Preserve earlier receipts. An incomplete
attempt cannot resume across this policy change. A current signature
requires readable originals.

## Earlier gate audit · Partial negative claims — 2026-12-16

A negative claim can contradict a later demand even when it cannot
establish complete coverage. Retain the negative evidence in the
undetermined assessment. Test applicability at the point of activation
and repeat the check during independent validation. A rule guarded by
a different configuration has no effect on the current branch.
The v7 receipt keeps the original v6 interpretation available for
history. On extended sheets, interpret blank business fields
consistently across intake and review while retaining literal text.

## Earlier gate audit · Excel tables and link colors — 2026-12-16

Bind the v9 workbook check to intake, work in progress and new
signatures. A dark Excel table can supply the background behind a
number or a header that otherwise looks readable. Stop using affected
fields until the table's display is resolved. Named styles block
the table conservatively even if a particular viewer renders it
legibly. Keep the original part, range and scalar. A table without
an applied style can still have local overrides.

A link can also supply the ink. Test the saved ordinary and visited
colors plus the offline viewer's navy against the actual backgrounds.
This catches the observed ambiguity without opening a link or assuming
all spreadsheet applications render alike. Unaffected originals retain
their scalar identities. Preserve prior receipts on upgrade.

## Earlier gate audit · Terminal evidence and actionable corrections — 2026-12-16

Version `order-link-v6` binds current terminal details, explicit
interface statements and structured bindings to the same exclusion
check as a pin connection. A review cannot make the current wiring
disappear. Signed negatives and human exclusions need this check.

For a disputed scalar, group the same device's original statements
at their typed property only if their values and cell references
match its projections. A blank mechanism or connection can join the
same question with no vote. Preserve the original assertions for
replay. The answer still needs the missing slot as evidence.

For conflicting actions on one output, first establish a reachable
trigger. A shared spelling alone cannot prove one. Use the bounded
condition comparison and leave cited domains to the whole-order
validator, which has the complete source ledger. Preserve earlier
answers and signatures with their original version.

## Earlier gate audit · Original text and conditional colors — 2026-12-16

Use `xlsx-package-v8` at intake and before new approvals. A viewer
can decode an escape that the scalar reader retains. An editable
reader can display a link target in an empty title. Reject ambiguous
literal sources and compare A1 with the raw value before binding the
revision. This also rejects some strings a particular viewer displays
literally. Neither a guessed decode nor a view generated by the reader
can prove which value the author intended.

A conditional solid fill has two independently saved colors. One
reader can draw the second even where a normal solid fill would use
only the first. Check both against all applicable ink. Keep an
obscured ordinary value in the blocked draft. Do not infer a missing
number or replace a zero. Earlier signed receipts remain readable
and old unfinished runs require a fresh worker attempt under the new
package policy. The scalar parser remains `xlsx-values-v2`.

## Earlier gate audit · Current statements and scoped answers — 2026-12-16

Use `order-link-v5` for [affected interpretations](../reference/contracts.md).
The previous v4 reader could credit a statement to the function named
in the text while assigning its associated facts to another device.
It could also treat an incomplete signal as no connection evidence at
all. Compare the two identities on the original row. Preserve both
statements for the reviewer. Treat a signal property as evidence of
a connection even when it cannot define a usable signal.

Require the original message ID and a compatible frame. A dispute
with an actual native value and a blocking problem can remain open
while a related field is corrected. This permits sequential answers
without inventing defaults or shortening the approval checklist.
A confirmed missing scalar supersedes only its own native issue.
Earlier versions keep their original interpretation and signature
receipts. Reimport all required documents for a current decision.

Two different explicit reset expressions can both be false for all
inputs. Compare their truth sets directly within the existing bounds.
For action triggers the same empty sets establish disjointness.
The report already includes the new link policy whenever two resets
are present, including a change to this comparison.

## Earlier gate audit · Visible and representable workbook inputs — 2026-12-16

Keep the scalar reader ID `xlsx-values-v2` and change the package
policy to `xlsx-package-v7`. Run the same extra checks before both
order and authoring imports. Earlier approval receipts stay readable
and unchanged. A pending worker must restart on matching versions.

The saved spreadsheet can hide digits through color interpolation,
select a different theme, display a date serial or round two unequal
numbers to a single scalar. Checking only the decoded type and
visible endpoints missed all four cases. Verify the package parts,
bound the intermediate colors, check the actual temporal components
and require the decimal value to survive conversion. This is a
conservative test with bounded work. It can flag visible decoration
or unusual local formats. Ask the author to simplify formatting
without editing evidence on their behalf. Use a headless office
renderer only for synthetic verification outside the application.

## Earlier gate audit · Unassigned Mica rows and corrections — 2026-12-16

An explicit Function ID and a controlled label can both identify an
owner. Neither creates a new catalog entry. Classify current claims
after linking. Preserve a separate question for each source row
without a catalog owner. Keep a row's existing demand question when
it already identifies the same problem.

Use `order-link-v4` on the [affected receipts](../reference/contracts.md).
Preserve previous ledgers on historical readback. An old answer can
itself require migration even when the underlying sources are still
valid. Recheck a release-only change against the original catalog
first. Require a complete upload when the reading has changed.

Reconcile a frame correction only with the exact assertions that
support the reviewed fact. Resolve the original row's width finding
by its issue ID. Do not discard other findings with the same code
or target. A source action containing an unknown value still needs
clarification before a separate bench finding can apply.

## Earlier gate audit · Workbook display policy v6 — 2026-12-16

Inspect the value that an author or reviewer could read. A format
can scale a number, insert a digit or hide only the end of a word.
A stored approval mark is insufficient when the last characters are
invisible. Reconcile the relevant section, inherited formatting, rich
text, possible conditional backgrounds and saved tint at the original
cell. A formula, conditional predicate or display color cannot supply
a new engineering value.

Use a bounded set of display checks. The project does not promise a
pixel-exact spreadsheet renderer. A complex background or unsupported
numeric section can require a new workbook. Preserve the original
source, signed decision and historical response. Recheck unsigned
work and require a new generation when the old reading no longer
qualifies. The workbook policy is `xlsx-package-v6`. The stable
identity of a literal cell stays on `xlsx-values-v2`.

## Earlier gate audit · Scope and corrected statements — 2026-12-16

A person can correct a mistaken binding without retracting another
statement on a different line. Record that distinction at the finest
supported span. Restrict input combinations only on an undisputed
clause with an independent projection. A correction keeps the entire
original ledger, including contrary and superseded assertions.

Use the effective connection mode in description checks. The precise
assertion IDs covered by the answer bound its effect. An answer about
a mode cannot invent the dedicated switch signal or change a neighbour.
Apply the same unknown markers and scope rules to the first Mica
layout and to mixed orders. A dictionary entry named UNKNOWN does
not turn an unknown source value into a part.

Use `order-link-v3` for the affected link policies and
`domain-evidence-v2` for explicit domain citations. Preserve old
decisions and exact receipts. Reinterpret an affected order only
through a new complete upload. Leave the unversioned path intact
for inputs with unchanged semantics.

## Earlier gate audit · Visible workbook values — 2026-12-16

A reviewer must be able to read the evidence behind a decision.
Synthetic Calc renders showed a numeric field replaced by a graphic,
an identifier with a date prefix, and a review state invisible against
its background. The original XML still contained the authoritative
value. Apply the same work and visibility limits to authoring,
intake and approval. Preserve an obscured observation in a blocked
order draft. A chart with the expected name cannot supply a data table.

Use the stored palette, literal theme colors and saved system colors.
For solid pairs use a conservative local review threshold of 3:1.
This catches near-white ink on pale gray as well as exact matches.
A style with no ink specification uses black in this profile.
Resolve single-sided conditional colors on the actual target cell.
The work bound applies to visited positions, including overlaps.
Do not execute a rule to infer whether it currently applies. Prefer
review of an uncertain combination. These checks can require a
visible workbook to be resubmitted with simpler formatting.

Package v5 affects treatment of existing workbooks. Keep value
parser identity and original source receipts. Stop unfinished
runs across versions and require a new source generation where a
previously current cell can no longer support the decision. A signed
historical decision stays signed. Only its exact receipt can replay.

## Earlier gate audit · Device evidence and generation upgrades — 2026-12-15

A restriction on a truth table can remove the only counterexample.
For a lamp driven by B, a requirement to light on A fails at
A=true, B=false. If a source confirms that A implies B for one lamp,
it does not establish that condition for another. Use one citation
check over the original ledger in the independent source comparison
and over the verified function projection for candidate assessment.
The latter also requires native replay of the cited blocks or
assertions. Inspect each resolved device separately. Preserve the
domain-free manual workflow. An explicitly unsupported restriction
requires fresh evidence. Version that check on affected reports and
pin it in every new job. Preserve previous reports and signatures.

The switch profile represents physical positions as a count. Send a
bare JSON integer for a dimensionless integer field. Keep the existing
unit checks on measured quantities, including ranges. A Boolean, zero
or an out-of-range integer cannot establish the position count.

Link policy belongs to an input generation. On a partial upload of an
unmarked v1 generation, recheck the retained original set before
recording new evidence. This costs another bounded read outside the
database write lock. The incoming source alone could have removed the
very statement requiring an upgrade. An explicit complete replacement
needs no implicit carry-forward or second read.

## Earlier gate audit · Workbook parts and authority — 2026-12-15

The same synthetic cell appeared as `DIAL-B` in a spreadsheet viewer
and as `DIAL-A` in the previous importer. An OOXML relationship and the
library's hard-coded style path selected different tables. A competing
shared string declaration produced the same result. Bind both import
paths to one inventory that agrees with the reader. The package policy
advances to v4, so pending work cannot straddle that change. Retain the
typed value version, old previews and approval receipts. Compatible
documents keep the same values and source identities.

A merge in a normalized rule or attribute row can remove a review mark
from view. Mark the affected rows using the original range and keep the
other rows available for inspection. Order profiles have separate rules
for meaningful merged headings. A date prefix does not substantiate an
effective date. Check the entire native form. Apply the display checks
to custom formats that may hide or change a token. This is a bounded
authoring profile. It does not attempt to reproduce every spreadsheet
renderer or evaluate conditional expressions.

## Earlier gate audit · Versioned order links and reviewed fields — 2026-12-15

An accepted connection on a switch and a signed negative fitment
can describe the same device. Use the resolved instance once. Give
both the exclusion check and a human demand answer the current
connection evidence, including mode and the associated CAN claims.
A positive answer still has to meet the remaining engineering checks.

Retain the original linked ledger and the public document identity.
`order-link-v2` identifies contexts using the extended Mica fields,
an explicit Mica connection mode or communication ID, or multiple
explicit resets. Recompute historical records with their original
rules when reading them. Refuse to generate a new signature from a
retired interpretation. An explicit fresh upload of the full set
can establish a new generation even if every byte is unchanged.
Silently replaying different conclusions inside the original
generation would break its provenance. Changing the workbook value
reader for this purpose would also retire unrelated M1 inputs.

Check proposed values against the knowledge type and the order
profile. Review cannot supply groups of native endpoints or message IDs.
For signals, check the final values on the linked device, including
the width of its own frame. Reapply the same restrictions when
rebuilding a reviewed order. Keep old review and approval receipts.

The Mica endpoint group has one supported schema. Project it only
for the corresponding current native evidence and reviewed binding
list definition. Guessing fields from whichever candidate is present
could hide a missing pin or revision. A generic list without an
explicit field contract remains unresolved. This interpretation
does not change the knowledge snapshot format.

A syntactic comparison of reset trees treated two equivalent
expressions differently depending on trigger spelling. Leave the
comparison of explicit resets to the bounded independent checker
for new orders. `source-actions-v2` also excludes disputed sources
and superseded values from domain restrictions. It retains a review
question when the available evidence cannot establish overlap.

## Earlier gate audit · Native workbook policy v3 — 2026-12-15

Two different representations need separate treatment. If a source can
be located and read but its display is ambiguous, retain the observation
and its native address in an unresolved draft. If the package has
competing worksheets, formula owners or cell payloads, the reader cannot
provide a faithful source ledger. Fail intake with a typed error.
Inspect styles and ranges without evaluating formulas, applying a
conditional expression or following a hyperlink. A display warning is
a conservative review requirement. It does not predict a particular
spreadsheet application's rendering.

Advance the package admission policy while keeping the value parser
stable for unchanged, unambiguous documents. Worker versions include
both. Existing approvals and their idempotency keys retain their original
meaning. Stale work cannot commit, and a first signature must satisfy the
current policy against the original bytes. Use a corrected file to
start a replacement generation. For authoring workbooks apply the same
native style checks before creating a new knowledge release.

## Earlier gate audit · Whole-order source actions — 2026-12-15

Separate manual results can each describe a valid bench observation and
still contradict one another on a shared device. Preserve the immutable
T06 link ledger and the individual review records. At whole-order
validation compare explicit current actions from the native clauses per
accepted device and output, before treating any manual result as sufficient.
This makes the check independent of the candidate set and planner.

A bounded Boolean comparison can establish logical equivalence or exclusion
for typed equalities. Only an applicable finite input domain can establish
a more specific partial overlap. Unknown overlap, cost limits and uncertain
reset differences require clarification. Do not infer rule priority,
temporal traces or a missing delay. Keep the original validator identity
for orders with at most one typed action. Pin the additional component
for multi-action reports. An old signature remains part of history. A new
signature on an outdated draft needs a new validation.

## M3 review · Manual verification after a version change — 2026-12-15

Active manual verification used a versioned comparator ID as its key.
Changing versions then returning to a previous version could revive a
superseded PASS and hide a later FAIL. A signed order could list both.

For a verifiable behavior check, keep the original v1 ID namespace
stable across software versions. The key includes the exact configuration
revision, requirement and instance. Its context fixes the function and
knowledge snapshot. The check digest still includes the comparator
version and all operands and evidence. Neither reviewer prose nor event
timestamps determine which active conclusion applies. A new answer
replaces the same subject as part of an ordered, authenticated action.
Its predecessor remains immutable in the parent and event history.
The existing ID namespace keeps prior v1 digests and receipts readable
without rewriting any records. A new schema field would have required
reconstructing every earlier review from its source revision.

An out-of-date PASS requires fresh verification. A stale FAIL cannot
supply positive evidence or be cleared by a generic manual command.
An older record with no addressable subject blocks that configuration.
A passing report with unmatched manual evidence on any selection cannot
support a new signature or a regenerated workbook. Keep original records
available to investigate. No signature is deleted or silently moved.
The current-approval query compares the frozen manual inputs and exact
signed report in one database snapshot. An already issued conflicting
approval is historical only. The read path leaves the recorded event,
original approval pointer and any completed file untouched.

A report can fail for an unrelated reason and still claim a verified
comparison. Check every such claim even in an incomplete draft. The
read path uses the existing method fallback for older rows, recognizes
reviewer request references and checks each original comparison digest.
Only an eligible report must also cover every active answer on selected
configurations. This preserves partial drafts for investigation without
presenting an altered conclusion as a reviewer's evidence.

## EG-02 · Inspect authoring visibility before accepting scalar values

A streaming cell value can look reviewed after its entire row has been
hidden or only part of a rich-text value has been struck through. Keep
the existing guarded read and inspect native metadata against the same
pinned bytes before accepting a row. The profile has no revision
precedence for these marks. Require a reviewer to resolve them. A new
version of the compiled record is unnecessary because valid clean
records have the same projection. Checks of the original formatting
require the original sources. A previously compiled digest alone cannot
certify source visibility. Recheck the pinned openpyxl reader's style,
shared string and sheet interfaces on dependency upgrades.

Use the pinned read-only parser's scalar decoder after checking native
row and cell coordinates. The higher-level iterator can skip a duplicate
row and discard extension formats. Bound the scan by the existing
worksheet limits. For conditional formats, walk the sorted affected
ranges against populated row numbers, without expanding a full column.
A conflict can affect two rules. Carry the responsible row locators and
curated code through the typed validation error. Never classify a
failure by looking for a code in text that can include a cell value.

## EG-03 · Keep request evidence in the committed assessment

A development comparison report cannot explain an application run.
Capture the bounded client's typed report at ASSESS. Keep it private
and pin generation as well as the model and text. Protect a new
attachment with an HMAC over the immutable inputs and output using
the worker's existing lease. Checking only the outer attempt ID also
accepted a different worker attempt's suggestion copied into that
envelope. The worker holding the current lease remains trusted. This
does not authenticate an inference server.

Keep the existing workflow version and omit absent private fields.
Thus the reader can resume a committed old checkpoint. An upgraded
worker with an older queued pin will decline the optional comparison
and continue the deterministic order. Do not manufacture missing
usage for historical attempts. The totals cover committed checkpoints.
Costs for computations lost before commit remain unknown.

## EG-01 · Per-workbook Mica versions — 2026-12-15

The original example headers cannot supply the engineering evidence
in design §§6.2–6.4. Extending them in place would change stored
receipts and break earlier replay. Inferring a version from observed
columns would also give an uncertain mapping authority over the facts.
Add v2 for pins, logic and switches. Select it explicitly in the
inventory, upload metadata or UI. A replacement binds only the new
files. Trim and auxiliary sources keep v1. Keep raw observations and
derive typed values with stable source references, including grouped
endpoints, mode uncertainty and separate sequence and position count.

The Pebble example demonstrates that a complete mapping can still need
engineering review. It uses the existing knowledge unchanged. Expanding
the reviewed catalog requires a new knowledge version.

## EG-06 · Order evidence across workbook policy changes — 2026-12-15

An editable workbook can collapse duplicate coordinates and ignore
visibility metadata. The knowledge and order readers now share checks
of the original XML before accepting decoded observations. Reject
unrepresentable content. Retain a uniquely identified obscured value
in an ordinary draft with its location and blocker. Selection tables
have no partial row contract, so they require full visibility.

Bump the run's package policy to v2. Clean examples keep their
value identities and byte-for-byte replays. A blanket reader change
would require replacing even those documents. An unfinished stage under
the old policy cannot attach under the new one. Never overwrite the
input ledger when a fresh interpretation changes it. The operator
must supply corrected sources. A prior signature still binds the
same historical evidence. A first web signature uses the new checks.

## M3 review · Rechecking choice history — 2026-12-15

A sequence of replacements used to reload and parse each full parent
evidence document for every subsequent save. A service with a long
history spent progressively more time moving and decoding the same bytes.

Keep the latest 128 validated evidence digests and the digest of each
corresponding review state per repository. Use this hint for replacement
and clear actions only. Each replay checks every parent digest against
its current stored bytes, loads the recorded decision and replays the
events in a read-only repeatable-read transaction. Any miss, eviction or
restart simply requires full decoding again. Clarifications and gaps
continue to require the complete evidence. This leaves the audit chain
intact. It saves transfer and decoding, while the database still hashes
the history on each verification and the application still reads the
events. A cache of eligibility or previous authorization would skip
checks that depend on the current action sequence.

## M3 review · Native reader identity and re-import — 2026-12-15

A digest names the workbook bytes. The reader and layout determine
what those bytes mean. The database already pins all three, so changing
the reader while reusing a document ID can block a legitimate import
in every order. Give new reader and layout combinations distinct IDs in
both the directory importer and the web application.

Keep the historical Mica v1 / xlsx-values-v2 identity for frozen inputs
and existing documents. Do not rewrite the global ledger or silently
re-parse a generation under a new interpretation. If an older writer
already occupied a compatibility ID, require a retained older document
with the same digest, role, revision and schema before choosing the fully
versioned ID at upload. A conflicting digest still aborts the request.
The directory reader has no database and cannot resolve a pre-existing
registration conflict. Re-import such a legacy order through the web
application. This preserves previous generations, labels and receipts.

## T14 · Publication at the pinned order and lease — 2026-12-15

A committed queue instruction can outlive the worker or the order's
working revision. Process it outside any order lock. A second projection
at attachment costs CPU but checks that the output is exactly what the
immutable request specified. Pin ZIP metadata and decision time so the
same locked writer can do this byte for byte. Verify the private copy
and acquire the order lock before the lease check. Re-evaluate the
lease after waiting for the job lock. Late completions cannot resurrect
an expired attempt. An unreferenced content object is recoverable
without exposing an unverified file or mutating the signature.

The two queues keep their existing schemas. Compare oldest eligible
timestamps on each worker step, including across separate one-shot
commands. A fixed order could indefinitely postpone exports while
new orders keep arriving. A competing claim can change the order of
execution. If the first queue is empty or locked, try the other one.

## T14 · Explain a single persisted decision offline — 2026-12-15

A decision and its validation hashes do not contain the entire catalog
or establish a signature. Resolve both against the configured repository,
including its native evidence, audit event and immutable release. Compare
the normalized selection rows to the payload before rendering. Use
explicit kind and scope so an eligible draft never acquires a signature
implicitly. Only a matching approval supplies the approval event.

Preserve one row per catalog alternative. Put verbose definitions,
assertions, human reviews and literal continuations in Match Evidence.
A full native ID accompanies each short key. This costs additional rows
but preserves lookup after filtering or sorting. Cell type is explicit.
Excel can truncate long inputs at assignment and interpret a text value
as a formula or error if only a number format is set.

Coverage is conservative. A connected result records PASS without a
separate applicability flag. Match the corresponding whole-order trace
by configuration, requirement, evidence, scope and verifier. If one
of two contributions is missing the report shows partial coverage.
Never infer full coverage from the presence of two selected owners.

## T13 review · Keep active inputs across a knowledge change — 2026-12-15

An order's initial label is useful across generations. Its initial
signals can be wrong after an explicit addition or removal. Read
material facts from the current snapshot, including absent values.
A new empty order uses the supplied signal inventory and the native
Mica defaults. A retained order keeps the active scope, date, profile,
baselines, behavior domain and signals. Replacement workbooks determine
document and selection identities. A changed release determines the
catalog. A genuine change starts a new review lineage.

Before changing only the release, reconstruct the old ledger from the
same parse receipts with its prior catalog and review. Compare the
complete input snapshot. The digest includes the alias registry, so a
different interpretation cannot silently certify earlier inputs. An
unsupported context requires explicit investigation. Do not invent a
new input generation to repair missing provenance.

The presence of a web mapping and the identity of a bound release are
separate facts. A generation-matched decision identifies its release
even without a mapping. A pending answer inherits that identity only
from its exact parent in the immediately preceding generation. An older
decision after upload has no such authority. Use one projection for the
mutation guard and order display. Rebinding the same release preserves
the current signature or resumable answer.

## T13 review · Read without competing for the next lease — 2026-12-15

A short shared lock is enough for a worker using SKIP LOCKED to miss
the last runnable job. Return the run and all attempts from a single
left join. PostgreSQL gives them a common statement snapshot, including
the case of a queued run without attempts. Admission, cancellation and
lease transitions retain their write locks. A continuously running
worker may need another pass when another writer owns a job.

## T13 review · Preserve native inventory without a mapping — 2026-12-15

Only a stored mapping reference justifies a link to an import.
A pre-web upload advanced the input generation without creating that
reference. The sources page can still show its registered document
digests and offer the ordinary generation-checked updates. A broken
mapping object retains the recorded link and requires restoration.
Neither case licenses an inference about coverage or approval.

A preview projects the whole-order check. It cannot promise the
availability of originals at signature time. Distinguish recoverable
storage errors from obsolete versions in an open tab. Retain a reason
and key across storage recovery, and close submissions that require a
new version or decision. The server repeats the authoritative checks.

## T13 review · Pin workbook policy across restarts — 2026-12-15

The parser value version alone did not describe accepted OOXML
packages. An older checkpoint could resume past the point where a
new import would fail. Include both reader versions in the execution
contract and require a fresh run for outstanding work without them.
This applies even to ordinary sheets. For a new signature, check the
type on the bounded, digest-verified native bytes before the user
confirms and again at submission. The advisory read costs one pass over
the originals only for a current, otherwise approvable draft. It takes
place outside database locks.

Keep historical approvals, knowledge receipts and release replays
readable across changes to reader policy. Recompilation under a new
policy can fail even when the stored bytes have the right digest.
Return a conflict on a new operation, keep the recorded reviewer and
reason, and show the need for a corrected import.

## T13 review · Read a receipt independently of a new operation — 2026-12-15

Keep the recorded report verdict, receipt and approval available to
reviewers. A new approval needs a replay using the running validator.
Expose known version differences before submission and keep the server
replay authoritative for stale pages. Use the same distinction for
knowledge imports. A digest or read failure blocks a fresh publication
while preserving the recorded inventory and reviewer history.

A successful browser logout must revoke the specific session that
proved its origin and CSRF token. A bearer identity cannot identify
that session. Reject mixed credentials at logout so every successful
response refers to an actual session revocation.

## T13 review · Reopen an accepted clarification and pin execution — 2026-12-15

Keep the two transactions for a material answer. The accepted source
evidence survives a crash during recomputation. Requiring the browser
to persist the request would couple recovery to a device and copy
sensitive local data. Instead return the digest of the single accepted
event at this generation. Only its authenticated reviewer can explicitly
resume it. The digest is a public request identifier, never a bearer
credential. Replay the stored command with its original key. An old
tab cannot activate an obsolete generation or replace a later decision.

Separate caller identity from the implementation of a run. A new
`workflow-v2` execution includes the retrieval limits, retrieval
versions, comparator and validators in the database and checkpoint
identities. Check the result metadata and search passes too. An
incompatible pending job fails visibly. The caller can still retrieve
its receipt. Start a new run with a fresh key to use the current
implementation. This is a compatibility check for local workers,
not an isolation mechanism for untrusted worker processes.

Use the latest validation when computing currency, even if the decision
ID did not change. Each decision can have only one approval. A later
passing report can demonstrate eligibility while the original approval
and its export remain historical. A fresh decision is required to approve
again. Keep evaluation of field applicability with the review service,
and expose the original failed checks behind hard exclusions as read-only
evidence.

## T13 review · Recover forms without changing evidence — 2026-12-15

Each provisioned local role maps to one server identity. Keep unsent
input in the current tab. After sign-in elsewhere, fetch a new session
proof only for that same identity and wait for an explicit retry. A
changed identity or stale revision cannot inherit a submission. If a
future deployment adds several users per role, compare the principal
ID instead. Avoid persistent browser storage of the evidence or tokens.

A confirmed write with an uncertain reply retains its request and key
through transient retries. Polling a run uses capped backoff and shows
the run's own generation. An approval race ends the obsolete action.
Always scope displayed claim and review evidence by function, even if
no candidate packet was prepared.

Browser numbers cannot represent every server integer and converting
a parsed number back to JSON can erase a decimal point. Validate a
single JSON value for input guidance, then carry its original tokens
inside the request. Keep server-side type and engineering checks
authoritative. A sequence containing 2.0 can have a different
eligibility outcome from one containing 2.

## T13 review · Protect completed work on replay — 2026-12-15

Distinguish the caller's command from limits assigned by the server.
An exact HTTP retry returns the original job. An editor repeating an
unchanged knowledge pin or an equivalent upload under a fresh key
cannot discard a review. Inventory identity includes the whole
merged set and reader metadata. A display name alone carries no
engineering change. Deliberate replacements and new knowledge still
begin a new generation. Lower-level archival path migration remains
available to repository code.

Choose a conservative integrity check at the two publication boundaries
in the local application. Independently re-read and hash the pinned
originals before attaching the final run and on first web approval.
Keep existing receipts retrievable and historical decisions readable
during a storage incident. This protects against loss since ingest.
Concurrent disk damage after the check still requires integrity
inspection and recovery. The domain replay API remains independent
of any particular disk layout.

Route external function IDs through a reversible segment encoder.
Keep service-generated IDs and idempotency keys constrained. Do not
rewrite identifiers in stored evidence or scalar choices.

## T13.3 · Review the displayed revision — 2026-12-15

Render escaped HTML from the local read services. Use native forms,
radio groups, a modal comparison and same-origin requests through the
existing HTTP boundary for changes. The browser keeps a retry key in
memory for the same operation and payload when a reply is lost. Edits
change that key. Session cookies require CSRF validation on writes.
Keep the immutable revision, validation hash and expected generation
on the displayed page even if a second tab advances the order.
The order entrance distinguishes a current revision from the last
working pointer. The latter can refer to an older input after upload,
and remains useful in history and for the next run's concurrency check.
Use Chinese labels for operators and preserve original evidence values,
identifiers, source locators and machine-readable status codes.

## T13.2 · Read and export exactly one decision — 2026-12-15

Read the decision and its review evidence, report, historical approval,
effective approval, source inventory and order root on one snapshot.
Compute display state separately from report eligibility. The server
resolves a decision's actual order from the immutable revision table.
An edit uses only the verified actor and the supplied exact base.

Keep workbook admission separate from rendering. Each request binds a
label, scope, generation and pair of hashes. A historical export needs
an explicit historical request. A current request must match current
pointers at admission and again before publication. Repeated admission
returns the original job. Rendering and reload verification are T14.

## T13.2 · Preserve intake receipts — 2026-12-15

An operator can inspect roles and parser completeness before a catalog
exists. An unbound mapping is labelled with a null knowledge pin.
Require an explicit context command to bind and reinterpret the
inventory before the first execution. The worker rechecks that pin.
Keep immutable mapping receipts by digest on the upload or context
event. A later correction leaves the previous preview available.
A partial upload may replace named roles from the same business
revision. Require all affected roles or explicit full replacement
before mixing would occur.

A knowledge import stores a draft inventory and a compiler result.
Verify the original object digests and reproduce the release again
at approval. Install the snapshot, relationships and review receipt
in the same PostgreSQL transaction. No reviewer authority is inferred
from an uploaded document or metadata declaration.

## T13.2 · Local identities and request bounds — 2026-12-15

Use explicit operator-provisioned role tokens for personal use.
The application derives the actor at the boundary and ignores
forwarded identity headers. A browser exchanges its token for a
random, revocable session handle. A short-lived session table in
one server process avoids persisting login secrets or needing a
shared signing key. The trade-off is a fresh login after a restart.
Cookie writes require the actual origin and a separate CSRF value.

Authenticate before buffering a capped request. Limit concurrent
bodies, parsing time, field counts and expanded archive work. Run
blocking handlers outside the event loop. FastAPI and server-rendered
HTML keep browser and API on one origin. Uvicorn uses an explicit
factory so imports never open a database or read application credentials.

## T13.1 · Durable stages and review reads — 2026-12-15

Use PostgreSQL for the queue, lease clock, attempt record and transaction
that publishes each decision. Reuse ordinary functions for the four
stages. The application needs one database for order locks and attempt
ownership, so it needs no additional orchestration dependency. External
work can repeat. Only the current live attempt can publish. Content
digests identify the immutable input, preceding checkpoint, executable
stage version and private output file. Retry a crash after the last
acknowledged checkpoint. Treat an invalid input or a storage error as a
typed terminal result. A fresh command can explicitly repeat that run.

Reconstruct active human evidence before an order rerun. Retain
material inputs, selections and reviewer attestations on the same
generation. A new upload or deliberate context switch starts a new
lineage. Require an interrupted clarification to resume with its
original key before normal reruns, so an execution cannot bypass
the second review commit.

Keep the function-led deterministic pipeline as the operating default
after the M2 measurement. The operator may enable a bounded semantic
comparison as an advisory. A timeout, invalid response or unavailable
service cannot change a choice, a blocking finding or access to
previously recorded results.

## T13.1 prerequisite · Review history read session — 2026-12-15

A five-action replay opened 13 connections. The earlier 16-action
experiment also measured a benefit from connection reuse. Read the
event list and all referenced immutable objects in one read-only
repeatable-read transaction. This keeps the sequence consistent and
bounds connection setup without caching authorization decisions across
commands. Validate the complete chain every time. The separate writer
retains its order lock and stale revision checks. Recheck CPU cost on
longer production-like histories before setting a latency target.

## T12 review · Evidence needed before a change — 2026-12-15

Use the same history checks before a preview, a review write and
approval. Require the source report before advancing a generation so
a pending validation cannot partially accept an answer. Once accepted,
the two-transaction crash recovery rule still applies. Check each
clarification's reconstructed input against the next recorded snapshot,
including the native ledger, and retain the knowledge revision during
the review. Answer identity alone cannot distinguish two source files
that pose the same demand question.

Compare reviewed demand against the original claims and current Mica
connections while rebuilding demand. A partial negative claim can
contradict a positive answer without sufficient evidence for automatic
exclusion. Keep the ordinary unresolved state until an answer agrees
with the retained sources.

## T12.3 · Reproduce the signed result before locking — 2026-12-15

A structurally well-formed, hash-bound report can still assert an incorrect
eligibility result. Rebuild review authority from the recorded commands
and rerun the independent validator before requesting the order lock.
Content is immutable. Only pointers, generation and the latest report
can change while validation runs, so recheck all of them inside the
transaction. Retain the exact approval even if a later generation,
revision or report supersedes it. Read current status in one statement.
The cost of replay grows with review history. Measure it before considering
a cache keyed by verified input and history digests.

## T12.2 · Record accepted answers before recomputation — 2026-12-15

An interrupted recalculation must leave the previous decision visibly
stale. Commit a new input with its typed reviewer overlay and event,
then rederive a child from the pinned native ledger. A second event
with the same key records the result. A single transaction spanning
all computation would leave a stale approval appearing current and
block unrelated readers of the order. Source claims remain immutable.
Updates can settle a named fact conflict. Signed exclusions, incomplete
source interpretation and known failures retain independent checks.
Full recomputation trades latency for conservative invalidation.

## T12.1 · Distinguish a choice from a source change — 2026-12-15

A selection is a constraint on a decision. It does not change the
native input generation. Editing the source facts in place would
destroy the ability to explain an old result. Appending a second
selected row would violate the function boundary. Keep the reviewed
choice on the child and include its digest in the decision, with an
event carrying actor, reason and time. The native context still owns
the independent input pin. Preserve the full alternative set so both
the planner and the independent verifier can reconstruct admissible
choices. Recompute the whole order for now. The impact record uses
both dependency graphs to explain changes without assuming that
unchanged checks can safely be reused.

## T11.1 · Preserve opaque identities and the exact document — 2026-12-15

The UUIDs in the design fragment illustrate relations. Existing source
keys and knowledge hashes are opaque strings. Use PostgreSQL text keys,
preserve the composite constraints and store the canonical UTF-8 bytes
alongside normalized ownership and selection tables. Database byte
digests can then bind revisions and reports without relying on JSONB
number formatting. On commit, check the relational selections and catalog
membership against the pinned documents. The typed Python boundary
validates the rest. Two orders may share the same native file identity.
Distinguish submissions by order and generation and use unique revision
IDs. A UUID-only schema or a single mutable JSON per order would lose
these guarantees.

Apply packaged checksummed SQL in a transaction under an advisory lock
per schema. Tests use private schemas in a separately marked database
with its own owner. The application database never participates in test
cleanup. The DDL guards ordinary writes. Database administrators, schema
owners who deliberately disable constraints and modification of release
files remain outside the local trust boundary.

## T10.1 · Keep inference local and optional — 2026-12-15

No existing private inference service was available. A pinned, small Qwen
GGUF on the development CPU can exercise a real structured-output protocol
without acquiring a GPU, uploading orders or changing the Python dependency
lock. A generic chat URL alone cannot establish the token count. Use the
same isolated llama.cpp process for rendering, tokenization and inference.
Verify template, build, served revision name and the context before sending
an inference request. Use the launcher to check the weight digest itself.
A new backend requires its own tested tokenizer, framing and usage adapter.
Charge the entire reservation to protect the order budget when usage is
unknown. A dataclass trace contains content hashes and counters only.

## T09 review · Recheck inputs at decision boundaries — 2026-12-15

A self-supplied digest can be recomputed after a change. Rebuild preparation
before public planning and independently before validation. This costs a
second preparation pass at planning time but keeps callers with serialized
data on the same path as native inputs. Reject altered Mica dates and
unreconciled submission tables. Record an uncovered positive fitment for
review even if it names no known function. Current connections and signed
exclusions may represent spare wiring. This profile has no declaration of
spares, so ask for clarification. Treat policy names as permission to share
a resource, with separate evidence required for divergent formal drives.


## T09.3 M1 validation and comparison — 2026-12-15

Validate a proposed revision against the original order and knowledge, including
a separate bounded search for competing solutions. Keep the limits on both
searches explicit. A timeout or incomplete context prevents a uniqueness claim.
Use human-readable drafts and hash-bound JSON with a separate local compilation
receipt. Report candidate loss before family expansion and decision errors on
a fixed row pool. The three-table control demonstrated a cutoff loss and the
positive beacon case demonstrated a score-only false selection. Keep function
discovery as the application default pending the frozen T15 comparison.


## T09.1 assessment preparation — 2026-12-15

A full-family pass with only proven incompatibilities is a complete
assessment of that family. Keep the exclusion evidence and all typed
checks. A missing, unexamined or truncated family blocks completeness.
Replaying order and knowledge content protects the boundary between
retrieval and planning. Store local checks under the complete context
hash including template allocation.

Explicitly allocate the connected lamp's signal input and non-steady
mode in the reviewed template. Omitting a required field cannot be
treated as an implicit pass, even if the trace itself is compatible.
The current demo release therefore has a new digest. Its fixed synthetic
rule scope and date allow reproducible branch-dependent evaluation.

## T09.1 native prerequisites — 2026-12-15

- Keep the original demonstration release readable and reproducible. Its
  reviewed workbook covers only a subset of native fields. A separate
  demo generates a new workbook and a review bound to the exact library.
  This preserves the original release hash and prevents implicit promotion
  of arbitrary unreviewed prose.
- Give prose interpretations and formal driver rules their own cited
  source blocks. A parent definition may govern multiple configurations.
  Retain its evidence separately to avoid changing native body boundaries.
- An order may permit several declared enum values. ONE_OF compares that
  permission with one offered value. This lets dependency constraints
  resolve local ambiguity without introducing candidate preferences.

## T08 review — 2026-12-15

- Repeat native ledger projection before comparison. Validating only
  supplied claims misses removed requirements and changed device identities.
  A mismatch leaves the source record available for diagnosis and blocks
  using it as proof. The projection digest is a change detector. Original
  documents and knowledge version pins remain necessary.
- Keep each connection endpoint's check separate. A failed joint trace
  gives a counterexample for its mismatched output at the witness time.
  Other allocation results stay open pending a successful joint verification.
- Human confirmation requires a separate, versioned record. Changing the
  origin of the original assertion invalidates the native replay. T12 owns
  reviewed additions and generation invalidation.

## T08.2–3 — 2026-12-15

- Separate exhaustive finite predicates from event schedules. Missing event
  priority, delays or resets keep verification open. Record typed witnesses
  and boundary measurements so a draft can explain why a condition failed.
- Limit composition to a reviewed, acyclic trace with named contribution
  witnesses. Drive downstream inputs from actual upstream outputs. Replaying
  expected inputs at both ends independently could hide a broken connection.
  Preserve text-only template records for review. Add typed trace data to a
  separately reviewed profile before using those records for automated passes.

## T08.1 — 2026-12-15

- Project the released field dictionary into order evidence and bind it to
  per-revision hashes. Rewriting T05 configuration bodies would invalidate
  archived release IDs. The two-step projection retains those bytes and
  allows comparison of a single candidate against every assigned device.
- Keep named binding objects intact and reuse the decimal precision contract
  for structured order values and knowledge rows. Treat undefined units and
  unsupported comparisons as unknown. A permissive conversion could erase a
  factor-of-ten error or convert a missing condition into a false pass.

## T04.2 — 2026-11-30

- Version effective-content extraction separately from the pinned structural parser.
  The source profile explicitly opts into the Word final-text view. Catalog
  lifecycle and knowledge approval remain separate decisions.
- Keep one ordered raw body per catalog revision and derive its effective view
  from the same source blocks. A blocking issue uses the configuration heading
  ID when the ambiguous formatting is local. Uncertain boundaries and shared
  styles use document scope. See the [policy and feature list](../reference/docx-profile.md#effective-content-in-v2).

## T04.1 — 2026-11-30

- Use a DOCX-specific layout profile because the existing XLSX contract requires
  a worksheet and scoped headers. Exact catalog labels under each function
  identify the configuration and its revision. Read the catalog as strict JSON
  so a repeated label cannot overwrite an earlier revision during loading.
- Keep the ordered configuration body as references to native source blocks in
  the shared parse result. Emit table markers so empty text, a structural table,
  and text following a nested table remain distinguishable. Leave effective
  status unresolved through structural extraction. See the [DOCX profile](../reference/docx-profile.md).

## T03.2 — 2026-11-30

- Version typed XLSX extraction as `xlsx-values-v2`. Keep native block IDs
  stable across parser versions and replay the two pinned T03.1 reports with
  their original version. Scope a subject to its document revision, sheet and
  row until T06 links entities. The assertion ID includes the parser version,
  layout ID and observed block ID.
- Recognize not-applicability through a field-specific Boolean predicate in
  the layout. Preserve both source cells in the assertion. A blank, numeric
  zero, text label or unverified formula result cannot satisfy that predicate.
- Retain available formula caches as review evidence. These files carry no
  verified recalculation record. Read the separate value view from the same
  pinned bytes, including outputs covered by array and data-table formulas.
  Leave the asserted result unresolved until supplied or reviewed.

## T03.1 — 2026-11-24

- Each Mica order profile names one sheet and the required pairs of scope and
  field headings. After the declared preamble and any blank spacer rows, the
  scope band sits immediately above the field names. Physical column order can
  vary. Only a native horizontal merge in that band extends a scope label.
- Emit one structural block per table cell in each populated data row. The
  document, sheet and native row identify the enclosing row. The block's
  locator covers its own cell and Unicode text span. Its formatting metadata
  identifies the field heading, the observed scope heading, their source cells,
  and the merged range. A validated pair supplies `statement_scope`.
  `effective_status` describes whether the text is effective in this workbook.
  A current workbook can contain an effective historical reference.
- Read the bytes identified by the document hash. Use the local formula view
  and record link targets as metadata. Where openpyxl can substitute a link
  target for an empty cell, consult the streaming view of those same bytes.
  Parsed values and formula-cache policy belong to T03.2.

## T02.2 — 2026-11-19

- Store an input manifest alongside the authored world. Its digest pins the
  file bytes. A fixture consumer supplies an order ID and receives the shared
  catalog plus that order, including its own evidence and historical state.
- Assign whole families to partitions in the offline split manifest. Keep the
  twelve previously published anchors in development. Validation and test
  require new independent families before either can support a measurement.

## T02.1 — 2026-11-18

- Keep the authored catalog and versioned orders in `synthetic/worlds/core.yaml`.
  Identify an input cell by order revision, row ID and column. This gives the
  renderer stable source addresses before native artifacts and their hashes exist.
- Keep the public development answers, evidence links, rank lists and signed
  scores in `evals/gold/anchors.json`. The offline loader uses T01 scalar ID
  and JSON contracts. Each outcome has an explicit kind so an empty draft,
  resolved exclusion and invalid submission can be assessed separately.

## T01.3 — 2026-11-17

- Schema 1.0 uses strict opaque IDs, native XLSX/DOCX locators, explicit source
  business/hash/parser versions, typed issues and the §20.2 result containers.
  Result containers are data contracts, not implementations of the future
  parsers, planner, independent validator, model adapter or persistence layer.
- Decision content is a `DecisionPayload` inside a `DecisionRevision` envelope.
  Its SHA-256 hash covers versioned canonical UTF-8 JSON, sorted object keys and
  ID-indexed records/references. Semantic sequences remain ordered. Lifecycle,
  reports, export time and the hash itself are excluded from decision content.
  A report binds the decision ID/payload hash and has an independent report hash.
- Use `FrozenMap` and tuples for nested validated values. This is the minimum
  prerequisite repair to T01.2's shallow frozen models: nested dictionaries/lists
  could otherwise change after a decision was hashed. JSON representation remains
  objects/arrays; the existing test caller now expects tuple values in Python.
  Public copy updates are revalidated, and duplicate JSON object keys are rejected.
- Source block IDs derive from schema version, document identity/content hash,
  business revision and native locator. Collisions among documents, blocks and
  assertions are rejected before lookup construction, including identical repeats.
  Cross-import detection requires the caller to supply existing records; durable
  identity registration remains a persistence responsibility.
- Keep source/model text inert. Config attributes have explicit value states and
  evidence/review metadata; evidence packets retain full rules and exceptions.
  Raw model responses, advisory comparisons, unreviewed proposals and validated
  candidate checks are separate types. Proposal records cannot claim human review.
- Initial issue severity is conservative and fixed: `METADATA_NOTE` is INFO; all
  other codes are BLOCKING. Future nonblocking policy additions require deliberate
  schema/policy changes and tests; individual callers cannot downgrade blockers.
- Canonical encoding is project-specific, not RFC 8785. It preserves exact strings
  and finite JSON numeric types; no automatic Unicode, decimal or unit guessing is
  performed during hashing. Producer-specific normalization and restricted rule/
  behavior representations are completed in their owning tasks before use.
- No interpreter/dependency, doctor, database, model client or deployment changes
  were needed. Work remains on a local branch based on T01.2, with self-review as
  requested (no delegation).

## T01.2 — 2026-11-17

- Use the design's `SelectionInput`, `Selection`, `SelectionMap`,
  `FunctionInstance` and `SourceAssertion` contracts. `SelectionRequest` implements
  the body in design §16.2, with a required nullable configuration field; this
  defines request validation only, not an HTTP endpoint or revision mutation.
- `validate_selection_rows` processes one decision revision at a time. It accepts
  a list of typed inputs or external row dictionaries, validates every row, checks
  duplicate function IDs with a set, and constructs the map only after that check.
  Pre-collapsed mappings are rejected because duplicate evidence is already lost.
  Identical repeated configurations and different revisions are still duplicates.
- IDs are strict, nonempty opaque strings without whitespace or comma-separated
  lists. They are never split, trimmed or derived from instance scope. These are
  basic scalar contracts; ID generation, source collisions and pinned-library
  ownership checks are not implemented in this subtask.
- Instances carry evidence scope and an optional catalog function reference.
  Neither input nor persisted selected-row contracts accept an instance key.
  A draft with no selection is an empty map; persisted rows require a non-null ID.
- Keep the design's four value states. `KNOWN` requires a non-null typed value;
  unresolved/inapplicable states carry no resolved value. Recursive typed values
  preserve booleans, integers, strings and structured bindings, with finite numbers.
  Raw text distinguishes absent text, observed empty text and a slash marker.
  Domain contracts do not interpret raw slash text; T03 owns that parsing rule.
- `SourceAssertion` retains source block IDs and current/historical/planned scope.
  Missing-information questions are not manufactured as evidence; a `MISSING`
  assertion can represent an observed source cell without a usable value. Source
  locators, document versions and canonical identity are completed in T01.3.
  No `DecisionRevision` or `ValidationReport` payload is introduced here; their
  separation and immutable serialization remain T01.3 work.
- Keep the verified Python baseline and dependencies unchanged. Use this progress
  record as the execution ledger and self-review locally because delegation was
  explicitly prohibited. No additional service or environment repair was needed.

## T01.1 — 2026-11-17

- Keep the existing `ai-func-config` distribution name, explicitly package
  `src/busconfig`, and register `busconfig = busconfig.cli:main`. This satisfies
  design §20 without discarding the pre-existing untracked `src/ai_func_config`
  scaffold. That scaffold is excluded from the built package and this commit.
- Restore the plan's Python 3.12 baseline from the initial 3.15 scaffold. The
  existing 3.12.1 interpreter resolved the supplied dependencies successfully;
  no dependency incompatibility or baseline exception was required.
- Read process environment only; `.env.example` is documentation, not executable
  configuration. Doctor uses an output allowlist and safe field-only errors.
  It never loads credentials into its settings object or contacts an endpoint.
- Use `disabled`, `fake`, and `http` as diagnostic model-mode values; `http` is
  the enabled endpoint mode and requires explicit URL/name settings. This names
  the modes anticipated by T10, without implementing either client now. The
  environment values are `development`, `test`, and `production`.
- Check directory writability by creating the directory if needed, writing and
  removing a temporary file. Exit `3` for operational failure, `2` for invalid
  settings, and `0` for successful local checks, following plan §5.5.
- T01.2 owns selection/value types and duplicate external-row checks; T01.3 owns
  source identity, canonical hashing and validation-report separation. T01.1
  defines no replacement domain schema and makes no domain-correctness claim.
