# Evaluation protocol

## M1 development comparison

Use a new output directory. This is a local model-free comparison of two
scenario families with two orders each. References and source addresses
are authored in [the independent anchors](../evals/gold/anchors.json).
The original native order bytes are unchanged. The demonstration knowledge
release adds reviewed field definitions, interpretations and a connected
trace. No gold values enter the installed application or the native bundle.

```sh
uv run python -m evals.runners.ablate_retrieval --split dev --output runtime/paired-demo
uv run python -m scripts.check_artifacts
```

The [recorded summary](../evals/reports/m1/summary.md) links to the
[case files and manifest](../evals/reports/m1/). The checks cover the
reference scope and required issue codes. Approval eligibility also requires
a complete inventory. The two measurements have different denominators.

1. Run row, function and hybrid discovery against the same order and
   knowledge. Use cutoff one for both shelf orders and two for both beacon
   orders. Every checked policy completes known families before comparison.
   Keep the full native row hits, including duplicates and zero-hit queries.
   Counts before expansion denote row hits. Function-only discovery has no
   row queries. The expanded IDs are the candidates located by the policy.
2. Serialize the raw row discovery once. Give each replay an independent
   copy of the same bytes. The diagnostic score policy deduplicates
   observation lineages and selects only a unique positive leader. A
   supported equality contributes one, a disagreement subtracts one and
   unsupported comparisons contribute zero. The checked branch uses
   typed checks, active-demand search and independent validation with
   exactly the raw pool. Log omitted candidates, missing dependencies,
   conflicting requirements, raw repeated hits and multi-alternative
   proposals. Neither branch may fill a shortlist hole. Compare missed
   abstentions and wrong choices before any correction.

Each case pins parser, index, comparator, scoring, validator, planner,
budgets, family, split, input and release hashes. A case file carries
both experiments. The outer manifest hashes the case files and summary.
Elapsed time varies between reruns and is excluded from business identity.
Measured time covers discovery through validation per checked policy,
without native authoring or order parsing. The replay times start after
serialization. No model cost was incurred. Active human review seconds
and corrections are unknown. Keep function discovery as the baseline.
T15 owns the separately frozen adoption experiment and untouched test set.

A smoke success is recomputed from the independent choices and issue codes.
A full checked run must complete its search. Only the declared unrelated
applicability questions and expected abstention diagnostics are permitted.
The frozen branch may carry missing-pool diagnostics and still match an
individual choice. It remains ineligible for approval. File verification
checks the policy inventory, order pins, reference and budget, checked
candidate set, signed scores and zero model usage. The native acceptance
rerun compares every field other than measured elapsed milliseconds.

The standalone artifact check renders the native sources into a temporary
directory and recompiles the release. It compares the resulting example
byte for byte and repeats the full paired comparison. Only the five
measured durations per case can vary. The checked-in summary must reproduce
from those recorded durations and outcomes, with the development split and
function default. Matching the outer file digest alone cannot establish the
reported outcome.

## M2 side-by-side development comparison

With a clean checkout, provision the [pinned loopback endpoint](model-endpoint.md)
and execute its positive and negative probes first. In another shell with
the same three model variables and a fresh output directory run

```sh
uv run --frozen python -m evals.runners.compare_models --split dev --output runtime/model-study
```

A live comparison requires evidence of actual inference for each stage.
A failure on one order stays in the ledger. Exit 3 means setup or
verification failed. Review the per-order output and the process status.
For disabled and scripted controls only, use a different directory.

```sh
uv run --frozen python -m evals.runners.compare_models --split dev --offline --output runtime/model-controls
uv run --frozen python -m scripts.check_artifacts
```

The offline check keeps the three earlier measurements and their
byte digests intact. It verifies the two original v2 control sets
against one another, then checks the [current capture](model-endpoint.md#current-custom-order-comparison)
against a new disabled and scripted run. The comparison between
generations allows exactly the documented additional ownership
questions and their dependent hashes on two orders. The full
current replay still compares all stable fields. No inference
or reconstruction of measured times occurs during this check.
See the [original report](../evals/reports/m2-comparison.md)
for coverage, retained failures and limits. Stop the server afterward.

## M4 synthetic 0.1 review

The [engineering definitions](Bus_Config_AI_Detailed_Design_EN_v3.md#184-metrics)
and [adoption rule](Bus_Config_AI_Detailed_Design_EN_v3.md#185-gates-and-experiments)
govern this evaluation. Results concern invented orders only. A family
is the unit of separation. Related orders are not independent samples.

### What is frozen

| Population | Orders or scenarios | Purpose |
| --- | --- | --- |
| [Mandatory](../evals/gold/release-v1/mandatory.json) | E01–E42, O01–O05 and C01–C05 | Application, database and workbook invariants, operational faults, evaluation controls |
| [Development](../evals/gold/release-v1/development.json) | 14 in four Mica families | Original 12 references, the complete signed schedule and the contradictory binding. Includes the M32 cutoff and M36 misleading positive. |
| [Validation](../synthetic/scenarios/release-v1/validation.json) | 9 in three families | Repeated negative evidence, joint and standalone lamp demands, a 450-line controlled description with a decisive last line |
| [Test](../synthetic/scenarios/release-v1/test.json) | 6 in three other families | Reserved for a single first execution under the policy declared after validation |

The [frozen inventory](../evals/gold/release-v1/freeze.json) binds each case
to native document hashes, split, family, knowledge files, scoped evidence,
reference and manifest hashes. It is itself pinned in
[freeze.py](../evals/runners/freeze.py). All use the ordinary MICA-K1 catalog
with MICA-ENGINEERING-R1, RELAY.1 and FOLLOW.1. The optional alternate
indicator knowledge trial in the paper notes is excluded from every arm.

The original [T02 anchors](../evals/gold/anchors.json) and split are preserved.
Development adds full-catalog coverage, manually specified entity pairs and
the two previously demonstrated M1 orders. Independent paper authors used
the published synthetic vocabulary, tables, constraints and source grammar
to specify the new orders, evidence, acceptable plans, exclusions and open
questions. They did not run the parser or matcher to derive an answer.
The [validation](../evals/gold/release-v1/validation.json) and
[test](../evals/gold/release-v1/test.json) references record the paper hashes.
The static checks open both as data, including review of the hand-written
answers. “Untouched” means no execution against the test families and no
selection or calibration of policy from their performance. These are new
scenario families in the same fictional world, not unseen product lines.

The renderer supplies only named native tables to the input builder.
Readback checks the actual sheet, coordinates and merged scope row, full
text including newlines, Boolean and numeric types and the source inventory.
The release bundle contains the knowledge inputs, order files and their
inventory. The runtime receives no answers, expected IDs, scoring code or
split metadata. Do not pass an evaluation directory to the application.

### Reproduce the mandatory matrix

Use the locked developer environment, [disposable PostgreSQL setup](database.md)
and local Chromium as in the [application walkthrough](review-demo.md).
From the root use a new path on every invocation.

```sh
uv run --frozen pytest tests/acceptance/test_release_gates.py -q
uv run --frozen python -m evals.runners.mandatory --output runtime/matrix-01.json
```

The [recorded receipt](../evals/reports/v0.1/mandatory.json) gives every
scenario and the 127 distinct pytest node outcomes. One case can require
several node IDs and one node can discharge several checks. The pinned IDs
include parametrizations. The runner checks setup, call, teardown and the
exit code. A missing, added, skipped, repeated, failed or expected-failure
node cannot pass. Missing infrastructure is a failure. Verify the receipt
by recomputing each outcome from its three phases. Invariant probes are
not additional orders in any retrieval denominator.

E04 also covers an independent [gallery display](../synthetic/renderers/interlock.py).
It has one function and two alternatives in its own typed catalog, a real
DOCX, three native orders and a reviewed local alias. The two Boolean
inputs give four combinations. A-only selects I1.1, B-only selects I2.1,
both must remain open. The two forced singletons miss 01 and 10.
An unregistered subject remains unresolved. The catalog is an isolated
test projection, not a deployable knowledge release. This developmental
control stays out of Mica discovery.

### Independent scoring

[The judge](../evals/runners/judge.py) uses only offline references and
observed records. It counts rows before building a map, checks the pinned
revision owner, classifies each function, checks residuals, compares against
whole acceptable plans and keeps all alternatives coupled. Unknown,
excluded and unmet requirements remain distinct. A case with no planned
approval can still have a correct selection. The references require
independent selections to survive a separate conflict where justified.
A conservative empty result on such an order loses completion credit.

| Measure | Numerator and denominator |
| --- | --- |
| Scoped cells | Exact role, sheet, cell and scope recovered / required locators |
| Evidence recall | Recovered scoped cells and positive same-subject, copied-origin and assembly relationships / all those obligations |
| Separation | Verified distinct components or isolated noncurrent facts / explicit nonmerge claims with both endpoints required |
| Direct join precision | Correct accepted component edges / accepted component edges classified by the hand labels, including their transitive implications. Show labelled / all accepted edges and list unknown pairs separately. |
| Pair recall and precision | Recovered requested same-component pairs / requested same-component pairs and / predicted merges on the labelled pairs. Transitive recovery is allowed. Copy lineage, assembly participation and noncurrent facts do not assert device identity. |
| Candidate recall | Resolvable functions with some allowed revision present / resolvable functions, shown separately for raw retrieval and family completion |
| Demand and exclusion | Required owners identified and required owners wrongly excluded, each / required owners |
| Selected precision | Permitted proposed revisions / proposed rows. A mixture of individually allowed choices may still fail whole-order correctness. |
| Open cases | Cases retaining required abstentions, reason and residuals / cases requiring abstention. A remaining independent omission still costs whole-order credit. |
| Wrong acceptance | Approval-eligible when disqualified / disqualified orders. The critical subset is separate. |
| Whole orders | Correct plan, complete search, demand states, open obligations, reasons and eligibility / evaluated orders |
| Useful completion | Exact acceptable selection maps / orders with a nonempty reference selection |
| Review effort | Human active seconds and human corrections are UNKNOWN without observation. Report minimum selection edits to an acceptable map separately, counting each addition, removal or replacement once. |

Only a function-specific explanation counts. A required conflict, a
human choice between valid alternatives and an unanswered applicability
question have separate states. The original E06 duplicate submission
may be rejected as a conflict or a need for corrected evidence with
the duplicate diagnostic. No unrevised automatic run may claim human
gap confirmation. The [pre-run condition](../evals/gold/release-v1/test-criteria.json)
expresses the explicitly tied chalk-driver case in its own paper as
an ambiguity check. The original plans, family and bytes remain frozen.

An eligible report needs a supported mandatory pass for each selected
revision. No blocking issue can coexist with readiness. The reported
rows must be in the checked set and in the discovery expansion or an
active, reviewed dependency. The only additional Mica choice in this
paper catalog is PULSE.1 through SEND.1 and FOLLOW.1. The judge classifies
scoped cells and positive relations separately before summing them.
A copied observation needs the same recorded origin. An assembly
relationship uses allocated evidence, not a link between two devices.
Negative labels require both endpoints and are separate from positive
recall. Historical or planned facts used as current fail the gate.
A missing reference pair with no applicable classification remains
unscored. Recomputing a rate requires the full expected case inventory.

Report counts summed over orders. A zero denominator means unavailable.
Test assertions detect wrong owners, duplicate selections, changed bindings,
lost demands, inconsistent readiness, mixed alternatives, blanket abstention
and dropped text. The release gate rejects any mandatory failure, cardinality
violation or critical wrong acceptance. The judge additionally rejects
wrong readiness, wrong ownership, silent residual changes, false exclusions,
out-of-pool choices and no useful completion where positive controls exist.
Blocked quality misses remain in the case ledger. A run on the same cases
after first execution must always disclose reuse.

### Isolated T15 acquisition

The parent renders and verifies each split. For each arm it stages just
the runtime package, the observation script, the six knowledge sources
and one order with its native manifest rows. The checked replay also
receives the exact row trace. The worker starts with isolated Python,
no inherited credentials, a private working directory and no evaluator
on the module path. It checks both the application import and that
`evals` is unavailable. This is separation of data and code paths,
not an operating-system sandbox. Comparisons use the returned records
after execution. No grade, split, answer or candidate hint enters the
runtime. The release wheel does not contain this experiment script.

Preserve touched cell text hashes and extents, lineage, direct joins,
fact sources, candidate checks, addressed issues and decisions. Record
a projected fact conflict only against participants that actually
contain the fact. Keep the raw issue target. Distinguish the conditional
FOLLOW.1 rule from the RELAY.1 port connection documented for M40 and
the three alder cases. When a joint SEND choice is active both are
required. Missing, stale, duplicate or misdirected connections fail.
No connection may activate an unrelated selection slot.

The two knowledge controls preserve the source book structure, configuration
bodies, field definitions, engineering verifier and released connection.
The attributes control removes the decision-bearing observations, retaining
only display rows. The rules control leaves an informational record and
removes the receiver obligation. Each has a separately hashed input and
snapshot. Report any loss against the original paper, including required
rules. Neither control is an operational policy.

### Measurement history and reuse

The [first registration](../evals/reports/v0.1-first/protocol.json)
covered the [development run](../evals/reports/v0.1-first/development/summary.md)
and the [failed validation](../evals/reports/v0.1-first/validation/manifest.json).
The [journal](../evals/reports/v0.1-first/validation/attempt.jsonl)
contains 72 captures. Eight orders hit an optional reference field
that the replay diagnostic treated as mandatory. One hit a conflict
between a workbook comparison and a joint requirement. No validation
summary, application default or held-out result came from that attempt.
Keep this failure even after an updated reader can interpret the bytes.

Measurement version 2 registers a new evaluator and reuses both
development and validation, including all orders with known misses.
The lock, gold, input papers, retrieval and decision policies, cutoffs,
resource limits and acceptance criteria stay unchanged. The application
now explains disagreements between order fields and joint requirements.
Preserve both setups and the costs of both attempts.
Measure advice only against the corresponding new baselines. No test
order was executed in measurement version 1. The single test execution
still requires a prior decision.

The new registration stores `measurement_version` and `first_attempt`.
The latter fixes the five hashes for the earlier protocol, mandatory
receipt, receipt file and both manifests. Verify their root digest,
each complete inventory and the absence of a passing first validation.
Do this before registration and when rendering the final report.

### Direct evidence and joint obligations

For both fixed replays, copy any required diagnostic codes from the
independent paper. The absence of this optional list adds no extra
codes. Keep the reference bytes unchanged. The judge still needs a
specific, addressed reason for each open requirement.

First reconstruct each hard exclusion from a known native fact,
the original current assertions and a confirmed workbook value.
For an assessed revision use that same instance, target and definition
to check the engineering operands. When the reviewed allocation
agrees or is absent, require the same typed failure. When it imposes
a different value, require `CONFLICT` with no order value,
`UNKNOWN` with reason `ORDER_CONFLICT`, and all the facts, definition,
allocation and obligation evidence. A different unknown reason or
an unrelated failure cannot explain the native comparison.

If an assessed exclusion has no independently proven required failure
on the revision, require its owner in `MISSING_ASSESSMENT_CONTEXT`
alongside any incomplete retrieval. Check the exact reason, the
preparation stop and zero visited nodes. An excluded revision outside
the fixed pool cannot cause this stop. Do not give correct-abstention
credit solely for blocking an approval. The registered reason must
also hold for each affected function.

### Paired application identities and explanations

The first runtime has SHA-256
`10edbf2c198e511e5df2f1747ed514a0c3b60156b749d05083474df48be9488d`.
The reviewed application for the second registration has SHA-256
`d36f31cb3f3c3144f59054f2666d1b1a460c4b053afdec306ea7ef52ff653865`.
The acquisition process computes the digest from its staged files.
Each observation must agree with the independently recorded build.
Use the former explanation only for the first runtime. Never infer
the application version from an order name or a missing question.

For the revised build, inspect a participant's assigned fields,
known current facts and checked operands on the same instance.
A conflict requires both different typed values, the joint
participants and the exact template revision in the question.
Require all matching check IDs, the fact and assertions, request,
interface assertions, template and current clause references. These
initial orders contain no reviewed edits. Verify identical questions
on both unresolved participants and no transfer to other functions.
Require the specific missing-context guidance when the conflict
also invalidates the last proof supporting an exclusion.

Reconcile all 112 development and 72 validation observations with
the first registration. Ignore only measured clocks and replace
the recorded application digest with the stated second digest.
Independently reconstruct each new issue, the explanatory text,
its participant questions and evidence, and the resulting identities
of the preparation, plan, payload and report. Verify the corresponding
audit summary. Demand equality for the remaining data, including
the signed replay, discovery, checks, selection map, open states,
search bounds, approval eligibility and resource counts. A difference
outside this scope requires investigation before proceeding.

### Paired M4 protocol · version 0.1

The versioned record in `evals/reports/v0.1/protocol.json` pins the
implementation and these criteria. The split hashes predate the study.
Use a clean, committed checkout. Without `--output` both commands
verify the reviewed reports in `evals/reports/v0.1`. They check native
readback, inventory, byte pins, pair bindings and recomputed metrics.
If a directory, manifest or pin is missing, stop and recover the
original evidence. The reader never tries to regenerate it.

```sh
uv run --frozen python -m evals.runners.ablate_retrieval --split study-dev
uv run --frozen python -m evals.runners.ablate_retrieval --split validation
```

To collect a new development measurement, choose an unused directory
outside `evals/reports`. The command checks directory identities,
including aliases on case-insensitive volumes. It creates only the
normalized destination. An existing file or directory and a
symbolic link in the final position are all invalid.
The command below executes the 14 development orders using the
current controls. Inspect `summary.md` and `manifest.json` in that
directory. Keep the acquisition separate from the registered study.

```sh
uv run --frozen python -m evals.runners.ablate_retrieval --split study-dev --output runtime/development-check
```

For a historical repeat of the v0.1 validation only, use a separate
clean checkout of `0bead8848e2602e11c4fcc090d3fd5247e60bacb`, the
recorded validation source. There the command was
`uv run --frozen python -m evals.runners.ablate_retrieval --split validation --output runtime/validation-reuse`.
It requires an unused output path. The current build differs from
that registration and rejects a fresh v0.1 validation. Previously
seen cases remain seen. Keep the one-time test sealed.
The original M1 `--split dev` and `--split development` commands
keep their smoke scope.
A failed worker gets an error entry, including all dependent experiments
that could not run. An incomplete ledger has no passing summary and the
command exits nonzero.

1. For every order run independent row, function and hybrid discovery.
   All use the same native sources, compiled snapshot, preparation limit of
   500, 10,000-node and 30-second planner limits and no model. Use the
   application cutoff of 20 except on the development shelf-dial and
   paired-beacons families, which keep the M1 stress cutoffs of 1 and 2.
   Preserve all rows including zero hits. Query limits, pre-expansion hits,
   expansion and checked families are different observations. A function
   query produces no raw row hits. Its raw recall is zero by construction.
   A derived receiver can enter after expansion and before checks.
2. Serialize the row trace once per order. Both replays independently
   decode those exact bytes. The diagnostic evaluator uses signed
   observations (+1 for typed match, −1 for typed mismatch and zero for
   unknown or inapplicable comparisons) once per revision, lineage and
   sign. Opposite signs cancel. Choose only the single highest positive
   total per owner. Apply no subsequent correction. Report hypothetical
   proposals outside the checked families, failed conditions, absent
   receiver, excluded functions, unverified checks, wrong choices and
   missed abstentions. The checked replay cannot fill an omitted family
   member or dependency. Keep its blocking reasons even if the selected
   IDs happen to match. Count missing choices and incorrect alternatives
   separately. The map comparison never grants review eligibility.
3. Only after those experiments, reproduce the function control. Compare
   interpretation of the same parse receipts with and without the Mica
   language profile. Measure normalized assertions, requirements, clause
   inventory and unresolved clauses before linking. Compare a unique,
   complete, preference-optimal plan without blocking planner issues with
   the independently validated report on the same plan. Repeat after
   removing coverage where available. Separately acquire the two disabled
   knowledge variants described above, each against the unaltered order.
   Score each against the original standard. Deliberately suppressed checks
   and knowledge are controls and have no vote on policy adoption.
4. The separate loopback experiment pairs every development and validation
   function run with a new process using the same first applicable packet.
   Check exact business identity outside the latency fields. Use the
   application worker's one-revision comparison profile, the pinned
   local Qwen model, tokenizer, template, schema and generation settings
   in the [endpoint guide](model-endpoint.md). Reserve 512 tokens in 8192,
   allow one call and 30 seconds per order, no retry, repair, follow-up,
   cache or paid service. Preserve non-applicability, unsent packets,
   provider counts when known, local charges, failures and proposal status.
   Require at least one sent attempt per population with positive
   provider input and output and a reply other than MODEL_TIMEOUT,
   MODEL_UNAVAILABLE, ENDPOINT_REJECTED or INVALID_ENVELOPE. A truncated
   or semantically invalid metered reply demonstrates inference.
   It contributes no valid suggestion. Retain known usage on a late
   timeout separately. Reject pre-reply counts. The measurement
   addresses optional advice only. M2 separately covers extraction,
   linking and full comparisons.

### Frozen quality and resource limits

Require all 127 mandatory nodes and their three phases, zero duplicate
decision or export choices and zero approvals with a known critical
conflict. The database and export gates include real attempted duplicate
writes and readback. Apply the additional grading rules above. Incomplete
searches, empty results and conservative failures remain in the denominator.
Require useful completion where positive references exist.

Each discovery arm is limited to 300 seconds of process time, 120 seconds
in the deterministic pipeline, 1024 row queries, 500 distinct checked
definitions and 10,000 search nodes per order. No exhausted planner budget
or model usage is allowed. Cold process time includes Python startup,
input and compilation, plus instrumentation. Pipeline time excludes them.
OS file caching is uncontrolled. A truncated raw query is retained as
such, independently of later family completion. Pipeline ceilings are
local operational bounds, not production latency targets. Report totals
and per-order counts including incomplete comparisons and service cost.
CPU, electricity, hardware and staff costs are unknown.

On validation only, apply the same test to checked row and hybrid discovery
against function discovery. No new critical wrong acceptance or loss of a
correct abstention is acceptable. Require a gain in complete orders or
measured human review effort without regression in either, and all gates
and limits above. Among qualifiers choose higher complete-order correctness,
then lower measured effort, then lower comparable cost. Retain function on
a tie with baseline or absent measurements. No human study is authorized
or available here. Report human seconds and corrections as UNKNOWN.
Selection-map edits, pipeline latency and automated browser timing do not
supply this information.

### Held-out execution

After validation, pin the source, evidence and default in
`evals/reports/v0.1/decision.json` and commit before running
`uv run python -m evals.runners.run_suite --split test`. Only this policy
is eligible for the first execution. No intervention, model experiment
or retuning is allowed on that population. If output exists, verify
the preserved result only. A new version must disclose reuse, including
failed and partial attempts. No subsequent result restores unseen status.

### What an observation must establish

The offline verifier reconstructs the inventory of substantive rows
from the native clauses, including unresolved scope and rows without
hits. Use the recorded terms and fields to count higher-priority
competitors for every returned position. Compare exact owner, exact
revision ID, exact configuration ID, descending distinct term count
and then ascending revision ID. Repetition across fields cannot buy a
higher position. Apply the check to the original and widened passes.
A widened pass keeps the whole lexical order, then new matches from
compound words and finally unmatched visits in release order. A visit
by itself is never a raw hit. Verify both identity and contribution
sources. Reconcile the recorded signs by lineage before scoring. An
omitted query must fail even if both replay branches omitted it.

Separate direct evidence for a confirmed owner from later preparation
of dependencies. Unmapped functions can trigger their own lexical and
broad explorations with limits 20 and 100. Reconstruct the current
evidence for each name and add only genuine matches to the expanded
set. Distinguish a complete visit with zero matches from an order
with no exploration. The offline verifier imports no runtime retrieval,
planning or validation functions.

Preparation has to account for its settings, complete and unsupported
regions, pending work, actual search and report. Require the released
revision, complete native citations and the exclusion or assessment
record for each candidate. A chosen revision must have survived both
retrieval and assessment. Reconcile each measured field with its own
released definition, subject, evidence, operands, comparator and result.
The measurement covers the typed Mica comparisons in this frozen
catalog. An unsupported comparator requires a new protocol.

The archived v0.1 acquisition component vector includes the workbook reader
(`xlsx-values-v2`), package checks (`xlsx-package-v25`), row links
(`order-link-v9`), joint actions (`source-actions-v2`) and reviewed
domain evidence (`domain-evidence-v2`). Require these values for all
arms. Derive the expected report identifier and version separately for
each order. A simple case can still have a `whole-order-v1` report.

New development acquisition and its readback use `xlsx-package-v26`.
The runner pins the expected controls before reading any worker output.
A caller checking an archive supplies its expected manifest digest.
After the digest check, reconstruct the historical cases with the
v0.1 component vector. Supplying the old software description alone
does not switch to historical verification. The registered protocol,
freeze, grading policy, one-time test guard and receipts are unchanged.
The comparison still requires the exact expected component vector.
Interchanging those observations and the historical v25 contract
in either direction fails. No archived measurement is attributed
to v26. A fresh release study requires its own registration.

Reconstruct row ownership from the original label, explicit statements
and registered vocabulary. Preserve unassigned rows, scope, blank
fields, incomplete declarations and opposing evidence. A missing
identity cannot certify an exclusion. Reconcile an unexpected label
with the original question and target even if the projection suggests
a known function. Verify the votes and connector evidence for both
owners of a disputed row. Test the two vocabulary interpretations
against the same immutable source records.

Verify the preparation of each requested joint behavior. Account
for missing or ambiguous templates, repeated requests, conflicting
scope, signed exclusions, pending negatives, required ownership,
interface evidence, clauses and operating domain. Check the exact
issue identity, message, target and citations. A valid refusal
cannot create obligations. Retain an early participant conflict
through the plan and report with zero visited nodes.

When an active dependency conflicts with a negative claim, require
the native demand evidence, rule revision and trigger. A signed
exclusion also keeps its function reference. Check a rule-domain
conflict separately against the remaining alternatives and their
failed checks. Do not attach a losing branch's conflict to a
feasible alternative.

For this catalog, test even a singleton instance against its original
label, reviewed identity and scope. Each signed fitment citation must
include the fitted value and the signer on one row of the registered
layout. Include all required but unselected functions and all unknown
demands with their actual target and evidence in the blocker inventory.

Compute the candidate partition again from the confirmed workbook
attributes. Require a supported, unitless exact comparison, usable
current evidence and no unresolved subject ambiguity. Do not move
a candidate-specific engineering condition such as ONE_OF to this
filter. Check all remaining open comparisons and the family outcome.
Compare each pair of discovery or replay arms that prepared the same
context. Check this before using the first alternative for advice.
Each registered run also verifies the copy of the acquisition script
in its isolated directory before starting it.

Reconstruct the full set of demand votes, policy and evidence for each
owner. Check all open local issues, outstanding questions, signal
context and clarifications against that order. The ordinary timing
sample must omit all three diagnostic sections of the separate audit.
An advisory measurement with a packet and no attempt must reproduce
the same frame-construction failure locally. The replay checks the
measured transport boundary only. It consumes no tokens and cannot
substitute for a live response.

Rebuild the entire set of native disputes. Derive the targets and
evidence from typed disagreements, uncertain joins and conflicting
applicability votes. Reject invented identity disputes even when all
cited cells and aliases exist. Check these findings again in preparation,
planning and validation. Require raw blockers to match the original
parse failures and decision rows.

Check elapsed time on the original receipt and before adding the two
vocabulary samples to the report. In the audit process, input and
execution precede the sequential interpretations with and without
normalization. Require positive integer nanoseconds for every interval
and at least that sum for the enclosing process. This establishes a
bound. It cannot reconstruct wall time at a later date.

Both normalization controls preserve the parse receipts as
`native_receipts`. Reconcile their documents, cells and primary
assertions with the source. The enabled arm must agree with the order.
The disabled arm must preserve ordinary statements, native fields and
all spans. Mica-only prose becomes unresolved. Check each interpretation
for repeated or missing requirements, lost references, changed issues
and unattributed dispositions. Only the original parse and the
registered vocabulary switch are allowed as causes of differences.

The four frozen Mica layouts require complete parse receipts with
the registered archive limits, mapped columns, header addresses
and every supported cell. The header row can move with the data.
The enabled control must return the original interpretation issues
excluding separate decision-table blockers. Verify the complete set
of native questions and residuals. A later source question requires
a matching original issue, exact citations and the same text.

Before computing the model summary, read the final compressed
observations from the run directory. Require the exact canonical
payload that produced the journal, within 64 MiB before and after
decompression. A well-formed earlier snapshot or an incomplete
journal cannot pass. Compute the report from the verified disk data.

Require the assessed candidate set for each packet and the recorded
unique search witness for approval. Reconcile the union of identifiers
that support the decision with the actual payload, revision and
validation report. Compare coverage with independent local checks
and with every participant and port of an active composition. The
coverage-removal control must still describe the same order. Its
revision may change with the evidence union. The previous checks,
issues and the targeted new mismatch must remain attributable.

In each arm cross-check the following before computing a grade.

| Evidence | Independent check |
| --- | --- |
| Workbook and row | Match the SHA-256 of each file to its document, business revision, parser, layout and native address. Reconstruct one literal assertion per cell. Verify the exact inventory of excerpts, roles, facts, linked sources and referenced documents, including zero-hit rows. |
| Selection sources | Preserve the historical parent and submitted rows as separate tables. Reproduce their identities and the order snapshot. A duplicate function within a table blocks the search, as does a submitted choice awaiting review. |
| Search | Follow potential dependencies from confirmed and tentative discoveries through the released alternatives, rules and composition templates. Verify guards and prepared families before checking selected dependencies. A missing fixed-pool candidate stays missing. |
| Candidate | Reconcile all field targets and local participant checks with the assigned requirements, formal behavior, ports and cited clauses. Keep the check for each unselected alternative. Check exact scalar types, units, enumerations and nonempty sequences before assigning a failure. A Boolean cannot stand for an integer. |
| Decision | Match the complete function inventory, candidate lists, disposition, questions, preferences and selected map. The automatic revision starts at generation zero with no parent. Verify issue scope, identity, evidence, propagation, stopped searches and the independent approval disposition. |
| Assembly | Use the participant allocations to join a current interface assertion to the logic labels covered by that participant. Keep this directed relation distinct from physical device identity. Reject missing, reversed and repeated pairs. |

For each original data column, read its field and scope text, the
field address, the scope address and the horizontal merge range
directly from the worksheet. Record no merge as an explicit null.
Verify those fields for each mapped cell before grading any arm,
including cells with no value. Sharing the same text does not
allow substitution of an adjacent scope address.

The source readback retains the scalar digest before conversion to
display text. A numeric zero and text `0` have different receipts.
For the two decision tables compare the ordered rows, including
repetitions, with the workbook bytes. Bind the historical metadata
even when it has no effect on the current choice. No historical
selection supplies an extra decision slot.

The run uses the Mica scope on 2026-01-01, no prior baseline or
supplemental signal list and the reviewed v1 registry (twenty aliases
and five fit policies). Its canonical SHA-256 is
`2ae26702f8c1f3e6c51769243bf8d46940d494945aeb279855016fea69478340`.
Changing a clause under the vocabulary control cannot alter the typed
value in the common input. Reconcile claims with the literal fields
of that vocabulary before grouping the current facts.

A truncated row can be covered by its confirmed, complete family.
An unknown owner or a truncated named exploration still requires the
retrieval stop. Verify the exact evidence for that stop and for each
fixed-pool omission. Compare missing-requirement evidence with the
original assertions. Compare each failed family's references with its
obligations and failed or unresolved checks.

For this automatic catalog, form the product of available alternatives,
at most 4 × 3 × 2 × 2 × 2. Keep a single empty entry for a family
without options. Project each assignment onto its required prefixes.
Start at the empty prefix, follow the smallest eligible family first
and break ties by function ID. Recompute the registered dependency
guard on every prefix, including paths outside the selected result.
Stop on a conflict or missing family. Count each prefix once.
Check rejection order and reasons, the preference ties and the
shared choices across optimal leaves. A blocked search has zero
visits. The recorded clock remains a separate observation.

Derive the actual native clauses from the complete visible row,
including labels, trim and unresolved lines. Check their disposition,
references, interpretation and resulting requirement in each arm.
Reconstruct pairs from current cells, scoped aliases and applicable
fit policies. A pair needs both rows' evidence, its original review
state, direction and method. Require pairwise support across each
connected group. A competing unresolved row prevents a structural
endpoint match. An exact shared registered identity still holds
within a fully connected group.

Only the unique, scoped and supported Boolean operand can resolve
the FOLLOW.1 guard. Two devices reporting the same value leave the
guard unknown. Keep the rule citation and only the usable evidence.
A hard unknown rejects that parent. A false guard adds no dependency.
Independently match the signal, output and input to a connection
in an allocated template. A true dependency does not authorize
sharing a signal. Account for all reasons at each visited prefix.
Keep the signal and rule as issue targets. Neither is a function.

Verify the ascending revision order in
each packet before selecting any first alternative for advice.

The observer implements the frozen catalog's ordinary requirement forms,
direct Boolean composition ports and dependency actions. Extending the
catalog or changing deterministic question text requires an explicit
observer and protocol review. The native and vocabulary controls do not
supply reference answers. The separate case references determine whether
the measured behavior is correct.

These checks establish agreement among recorded observations.
They cannot prove that an arbitrary simulator or source document
is correct. The separate references and executable scenario tests
supply those checks.

### Receipt verification and interruption

`attempt.jsonl` starts with the ordered case population, split, commit,
build fingerprint and input seal. Every arm has a start and completion
record. Each successful capture is synced before replacing that order's
partial compressed JSON. On interruption keep the existing directory,
including partial records. Investigate the first missing completion.
A missing output directory cannot authorize rerunning a sealed test.

On initial acquisition each reopened observation must match the
canonical bytes captured by the parent. Grade the persisted
observations and check the journal, inventory and grade files
before publishing either summary. A failed readback is a failed
run even if all application calls returned successfully.

The initial archive check and later readback bound each artifact,
including the manifest and journal, to 64 MiB before hashing. Check
compressed and expanded observations separately. A failed journal
read stops publication and leaves the attempt for diagnosis.

Check independent validation before assigning any credit for a
refusal. Reconstruct the added blocker IDs and their supporting
references from the verified proposal and its original requirements.
A blocked proposal with contradictory replay results is a failed
measurement. Keep the original capture and the measurement error.
Only the deliberately damaged coverage control should report a
coverage replay discrepancy. Genuine adverse measurements, including
an independently exhausted verification budget, stay in the study.
Require the ordinary and audit runs to agree. If the only issue
was a timeout in the independent challenge on an otherwise clean
proposal, keep it in the original grade. The missing coverage
blocks that search in the damaged control. Reject a claim that
the challenge ran there. Retain any limit from the planner in
both reports. Apply size limits to the command's first read of
the policy decision and to advice baseline readback as well.

A selection timeout can occur before the first visit or immediately
after a feasible leaf. Keep the order in the denominator in both
cases. Check the planner and validator's respective fixed messages
for the same selection issue. Verify all other issue fields exactly.
Report `search_exhausted` even with a complete candidate inventory
and a feasible witness. An exhausted search fails the resource gate.

When a timeout follows a rejected leaf, compare the full set of
dependency failures from the visited branches with both the plan
and the report. Require the original scope, identity, message and
proof. With a feasible witness retain the rejection history and
omit those branch failures from the final blockers. In either case
keep a measured timeout in the denominator and fail the resource gate.
Do not credit a refusal merely because the same issue ID survived
into validation. Recover every addition at the phase that could
produce it. A claimed verification timeout in the plan, a resource
conflict without the exact visited port pair and its original
citations, an unsupported tie or an extra selection
timeout invalidates measurement. Keep the raw attempt and the error,
without issuing a score or a successful summary.
Check the complete finding for the coverage removal control even
on an already blocked order. Replacing its explanation with a
verification timeout or adding a second reason invalidates the
measurement before scoring.

The optional advice arm uses a separate `attempt.jsonl`. It registers
the deterministic input digests, software fingerprint and ordered names
for both splits. Each response or error updates the compressed observations
before the journal records completion. An interrupted call can leave a
start with no completion. Preserve that directory for diagnosis. The
runner refuses to reuse it. Only a complete, successful population with
a matching journal can receive a summary. The advice arm never reopens
the held-out run.

The compressed observations include source, preparation, plan, decision
and validation records. Check the full hash chain and the projections
before comparing with independent references. Distinguish logical row
queries from replay inputs. `unique_hits` counts raw revisions.
`unique_expanded` counts the effective discovery set or the actual fixed
pool. `unique_definitions` counts distinct assessed revisions.
`unique_retrieved` counts the union of those sets. Replay still includes
the application cost of verifying the given trace. A widened hybrid
second pass may search 100 definitions. It never extends the row cutoff
or fills a fixed-pool hole. Record zero hits and truncated queries on the
input trace even during replay.

Pre-register the policy criteria, software and mandatory receipt before
validation. Hash the native input loader and anchor types alongside
their package entry points, the renderers, runners and staged capture
script. Record the runtime source inventory, dependency lock
and this protocol separately. Seal the protocol, development and validation manifest
digests in `receipts.json`. Compare the registered source with both
captures. Pin the complete policy decision separately before the
first test. Verify the historical measurements against their receipt
hashes and original software metadata without reusing the current
application as an oracle.
