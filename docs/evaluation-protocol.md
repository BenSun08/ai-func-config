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

The offline check verifies the reviewed measurements against a separate
byte digest and replays the deterministic controls. It does not execute
the model or regenerate recorded timings. See the [M2 report](../evals/reports/m2-comparison.md)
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

T15.2 paired commands and T15.3 first execution are PLANNED.
