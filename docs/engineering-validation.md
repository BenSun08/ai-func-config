# Deterministic engineering verification

## Candidate fields

Call `check_candidate(context, candidate)` on a projected order context and an
exact member of the released family. A hash binds each revision, snapshot ID
and comparison definitions. Rebuild evidence from retained inputs when a source
or definition changes. At a persistence boundary, derive the context again.
A hash supplied by the caller alone cannot authenticate the source.

One difference row covers one field of one device against the complete
configuration. An uncovered second device produces a separate unknown. A
required failure prevents eligibility, however many preferences pass. A
required unknown, a blocking issue or a complete lack of applicable checks
also prevents eligibility. The difference rows preserve the underlying
order facts, assertion and definition block IDs and typed operands. Follow
them through the packet for document hash, business revision and native span.
This verifier replays current, supported native evidence. Editing its origin
to label it human-confirmed invalidates that replay. Human answers need a
separate review record and a new decision generation (T12). Historical
values and model proposals cannot establish the operand.

The T05 attribute workbook supplies released field definitions. Small in-memory
catalogs can declare `ConfigRevision.conditions` directly. Definitions with
the same scope and code must agree across the entire family. A missing field
on one alternative remains visible. Each definition has one decision role.
A false reviewed `applies_when` predicate permits an explicit inapplicable row
only when no conflicting or positive operand is present.

| Operator | Interpretation |
| --- | --- |
| EQ | Same scalar type and value, exact case and enumeration domain. Controller, endpoint, pin, signal, direction and interface are separate, scoped conditions. |
| ONE_OF | The order permits one registered enumeration value or a nonempty list of distinct registered values. Compare a single candidate value. An invalid or absent domain leaves an unknown. |
| RANGE_WITHIN | Closed order interval [lower, upper] containing the candidate scalar in the identical unit. |
| SEQUENCE_EQUALS | Same typed entries, order and repetitions. Physical positions are an independent integer. |
| SET_EQUALS / SET_CONTAINS | Equal distinct typed members, or candidate includes every requested member. A binding is one complete object with the declared role and endpoint fields. |
| Behavior reference | Requires separate behavior verification. Equal labels alone leave an unknown. |

For quantities declare the order unit in the operand or through a reviewed
field suffix such as `delay_ms`. Dimensionless quantities use `1`. There is
no implicit unit conversion. Missing or incompatible units leave an unknown.

The E15 native test supplies two physical positions and the five-entry sequence
`[0,2,4,6,0]`. Both pass independently. Changing the position count to five
and swapping the middle entries causes two separate failures with both
operand pairs retained. Run `uv run pytest tests/unit/test_candidate_validation.py
-q` to generate and verify these rows from synthetic XLSX.

## Truth tables and event traces

`verify_behavior(requirement, candidate, domain)` consumes typed predicates
and transitions. It never executes expressions in source text. Each behavior
definition must cite evidence. An extracted order clause can be compared
only with a formal candidate definition tied to that candidate's source
blocks and a domain supplied independently of the candidate.

The supported finite domain includes Booleans, enumerated modes and integer
thresholds with EQ, LT, LE, GT, GE, ALL, ANY and NOT predicates. Combinational
rules assign a typed value or forbid a value. Defaults apply only to undriven
outputs. At most 12 Boolean inputs and 4,096 combinations **before** filtering
are enumerated. Empty, ill-typed, contradictory, uncovered and over-budget
domains cannot prove a pass.

Exact comparison includes extra outputs. Specified-condition comparison
checks required and prohibited outputs and identifies the rest as unassessed.
An unassessed material output needs review. Unknown polarity is distinct
from a known reversal. The E16 OR/AND probe finds A true and B false with
the required output true and no assignment from AND.

A manual check can address a specific `UNVERIFIED_BEHAVIOR`
only when the review offers it. It requires confirmed native
evidence for one requirement and instance, an unchanged check,
no hard failure and no blocking context issue. Record a basis,
tested scope and PASS or FAIL. See the [review policy](review-transitions.md#manual-evidence-across-validator-changes)
for changes to the check, configuration or knowledge.

A timed trace starts with all inputs at zero milliseconds and explicit initial
output values. A sample updates the named inputs together. A rising or falling
edge requires a prior sample. A level triggers at each active sample. A rising
reset cancels a pending timer. A timeout runs from assignment. After the last
sample, inputs remain fixed until pending timers expire. The verifier compares
the ordered output changes, time tolerance and levels immediately before,
at and after required boundaries. It does not infer priority for simultaneous
commands or retriggers. Coverage requires observed assignments and each
required reset and timeout. Per check the limits are 128 rules across both
definitions, 64 named inputs, 128 traces and 4,096 total input steps. Timed
prohibitions and competing timed drivers are outside this subset.

E17 raises the input at 5 ms. The required 3-second timer changes state at
3,005 ms. The 30-second alternative changes at 30,005 ms. At 3,004, 3,005 and
3,006 ms the expected levels are false, true, true. All three observed levels
are false. E18 missing reset or timeout information leaves UNKNOWN.
`uv run pytest tests/unit/test_behavior.py -q` checks these records. Event
coverage is limited to the named traces and declared domain.

## Connected behavior

The `compose-v1` order grammar describes a need independently of revisions.
The example in `tests/unit/test_composition.py` uses
`COMPOSE ANNOUNCE CLAUSES emit,activate,clear DOMAIN powered INTERFACE dedicated`.
The order records one source-backed requirement. The verifier resolves it to
one reviewed template, compares the allocation against all requested clauses
and checks each selected port's identity, encoding, timing and reset contract.
A changed template with a reused ID is rejected. One scalar revision per
distinct participating function is mandatory.

For example, a lamp may be specified with a supply input while a
reviewed joint requirement calls for an edge signal. Check the
`ALLOCATION_FIELD_CONFLICT` issue for the current connection,
order statement, other participant's request and template. Compare
the cited values, including the difference between true and false.
If the order fact is wrong, provide a reviewed correction with its
basis. If the joint request is wrong, correct the source and rerun.
A local trace alone cannot settle the disagreement. The next
revision must pass independent verification before approval.

For this first verifier the template must include a finite, timestamped
`trace` with typed external `inputs`, expected output `changes` and named
clause `witnesses`. Step zero declares all initial levels. Simulator inputs
come only from the external schedule and the selected producers. A receiver
gets the **observed** transition times of its producer. Each declared witness
must exercise its allocated input and change the corresponding output.
Compare every emitted change including unrequested effects. The trace limit
is 4,096 steps, 64 participants and 256 allocations. Feedback, ambiguous
drivers, missing formalizations, multiple matching order scopes and text-only
verification procedures stay open.

The E40 probe starts idle. A press at 20 ms raises the event line. At 28 ms
the pulse ends and the lamp comes on. Acknowledgment at 60 ms turns the lamp
off at 72 ms. The held button does not emit another pulse through 100 ms.
The three obligations retain separate native and template references. An
18 ms receiver delay instead of 8 ms fails the comparison at 28 ms. The
partial-order and mismatched-domain probes return UNKNOWN. Reproduce with
`uv run pytest tests/unit/test_composition.py -q`.

## Evidence replay and bounds

Before comparing, replay each supported native operand and registered clause
from its current-order span. Check the native row identity, assertion,
template interpretation and resolved instance. A domain restriction cannot
use a historical or conflicting block as support. A reviewed correction
also removes contrary source values from the evidence available to
restrict simultaneous actions. Apply the same rule before filtering a
truth table or event trace. Every explicit input domain citation must
belong to the resolved device, even within one function. A corrected
value that differs from the original disqualifies the corresponding
assertion, other projections of the same clause, the full-cell
assertion and the block. A distinct, undisputed projected assertion
on another line keeps its own support. Cite that assertion directly.
An unresolved clause or an outstanding source conflict still blocks
the shared cell. Corroborating an unchanged value preserves its support. The limit is 128 cited references. An invalid citation
produces `UNKNOWN` with reason `UNVERIFIED_DOMAIN_EVIDENCE`. Correct
the domain or the cited source before verifying behavior. A manual
check of a clause within the disputed scope cannot validate the scope.
Joint and per-device
results preserve the input evidence. An explicit binding outside the typed
binding-list grammar remains a question. Model statements alone cannot
satisfy a required check, earn preference credit or eliminate an alternative.

DECIMAL accepts exact integers and represented decimal values. Boolean false
and numeric zero remain distinct. The finite signal lists together may name
at most 4,096 typed values. All predicate leaves must be well-typed even
when another operand determines the result. The offered time window must
fit inside the required one. A bare native AFTER clause with no initial
state does not establish the metadata needed by the timed verifier.

The joint verifier supports direct Boolean rising edges with active-high
pulses, explicit widths, a return to low and an exact schedule. It verifies
actual driver and receiver semantics and the connected graph. A synchronized
external input cannot witness an unused wire. Remaining unknowns include
allocation-level uncertainty, even when the joint outcome is a failure.
A complex predicate outside this subset requires independent review.

## Shared output consistency

For each `ARBITRATED` output, check the declared port map and its formal
behavior independently before comparing owners. Resolve output aliases
to physical identities. Contradictory defaults, an unbound target, unsupported
expressions, partial formalizations or missing definition evidence prevent a
pass. For combinational Boolean drivers, the independent verifier checks
the normalized rules over all Boolean input assignments, within the same
12-input and 4,096-combination limits. This is a consistency check. It
cannot establish that a driver meets an order requirement. Constant outputs
can be compared directly. A shared timed drive needs a separately supported
arbitration contract. Identical signatures cannot resolve ambiguous internal
priority. A reviewed ownership claim without a formal program retains its
separate policy check. All results are scoped to the immutable order and
catalog of one `OrderConstraints` instance.
