# Mica v0.1 evaluation decision

Keep **function-led retrieval** with model assistance disabled. On the first held-out run,
this configuration met the full order reference for **5/6**
orders. It matched the useful choice map on **5/6**, left
the required decisions open on **3/3** and marked
**0/1** critical cases ready.
Single-choice violations totaled **0**.

## Why keep this default

The [validation decision](v0.1/decision.json) preceded the held-out measurement. Neither
alternative met all the [registered adoption conditions](v0.1/protocol.json). Human review
time and actual corrections are **UNKNOWN** for every policy. A result on complete orders
alone cannot establish that human review effort did not increase. The validation tables give
the gains and losses by order. The minimum count of edits to the proposed map is a separate
diagnostic. The [case notes](../../docs/decisions.md#where-the-selected-policy-still-fails)
explain why [kite-62](v0.1/test/kite-62.json) lost credit. The search finished and the draft
correctly refused to combine alternatives for F-LEVEL.
It also missed the independent F-BEACON choice SHADE.1.

The evaluation uses invented Mica orders only. It cannot estimate field accuracy, staffing
effort or production latency. It makes no deployment or publication decision.

## Measurement history

The [first validation attempt failed](v0.1-first/validation/manifest.json).
All 72 observations were saved. On eight orders the scorer treated an optional list of
diagnostic codes as mandatory. On the ninth it required a workbook mismatch to remain the same
failure after a joint assignment introduced a conflicting value. It also missed
the resulting stop in preparation. No validation score was issued for that attempt.

Development and validation reused the original orders in measurement version 2.
The [first protocol](v0.1-first/protocol.json),
[development results](v0.1-first/development/summary.md)
and [validation journal](v0.1-first/validation/attempt.jsonl) are preserved. The corrected
reader checks both evidence stages, the scope of the stop and the original failure archive.
The frozen inputs, answers, dependency lock, limits and adoption criteria stayed fixed.
Neither attempt used the held-out orders for policy selection.

In the corrected application, `ALLOCATION_FIELD_CONFLICT` identifies the affected field,
the order value and the joint requirement. Both participants receive the question.
In function-led validation the field conflict count was **2** and the affected
order count was **1**. This clarification does not make an
incomplete search complete or earn automatic credit for an abstention.

The earlier development run used 98 processes and 246.106 process seconds, including
82.358 pipeline seconds. The failed validation used 63 processes and 270.537 process
seconds, including 150.121 pipeline seconds. Score-only work took an additional 0.027 and
0.217 seconds respectively. Those attempts used no model calls. These costs are separate
from the repeat measurements below.

| Application | SHA-256 |
| --- | --- |
| First runtime | `10edbf2c198e511e5df2f1747ed514a0c3b60156b749d05083474df48be9488d` |
| Current runtime | `d36f31cb3f3c3144f59054f2666d1b1a460c4b053afdec306ea7ef52ff653865` |

## How to read the counts

Every fraction keeps its own denominator. A zero denominator means the rate is unavailable. A
complete order requires a correct plan or a supported unresolved outcome and a complete
search. A correct abstention can still be an incomplete order. A useful plan measures
agreement with an acceptable choice map where a positive choice is available. The two
populations can overlap.

Evidence recall includes required cell and relationship evidence. The direct-link coverage
row states how many accepted joins had a reference label. The join rows score the claimed
relationships. A raw candidate count precedes family expansion. Function discovery has no row
shortlist. A family can still be assessed when the raw count is zero.

Each linked order record contains the measured resources, checks, selection, outstanding
issues and metric denominators. The nearby compressed file preserves the full observations.
Definition counts are distinct per order and summed across orders. Pipeline seconds exclude
reading and compiling the inputs. Process time includes startup and instrumentation. The OS
cache was uncontrolled. All deterministic arms used zero model calls, tokens and service
fees. The [protocol](../../docs/evaluation-protocol.md) defines the cutoffs, budgets and
controls.

### Development

[14 orders and their outcomes](v0.1/development/summary.md) · [Full counts and resources](v0.1/development/summary.json) · [Acquisition record](v0.1/development/manifest.json)

| Metric | function | row | hybrid |
| --- | --- | --- | --- |
| Complete order | 13/14 | 12/14 | 13/14 |
| Useful plan | 6/6 | 5/6 | 6/6 |
| Correct abstention | 13/13 | 13/13 | 13/13 |
| Ready on disqualified orders | 0/13 | 0/13 | 0/13 |
| Critical readiness | 0/5 | 0/5 | 0/5 |
| Evidence recall | 68/68 | 68/68 | 68/68 |
| Scoped cell coverage | 62/62 | 62/62 | 62/62 |
| Required relationships | 6/6 | 6/6 | 6/6 |
| Confirmed separations | 2/2 | 2/2 | 2/2 |
| Join precision | 6/6 | 6/6 | 6/6 |
| Join recall | 6/6 | 6/6 | 6/6 |
| Direct link precision | 8/8 | 8/8 | 8/8 |
| Direct links scored | 8/9 | 8/9 | 8/9 |
| Candidate recall before expansion | 0/8 | 7/8 | 0/8 |
| After expansion | 7/8 | 8/8 | 7/8 |
| After assessment | 8/8 | 8/8 | 8/8 |
| Demand recall | 14/14 | 14/14 | 14/14 |
| False exclusion | 0/14 | 0/14 | 0/14 |
| Proposed choice precision | 8/8 | 7/7 | 8/8 |
| Single-choice violations | 0 | 0 | 0 |
| Minimum map edits | 0 | 1 | 0 |

| Family | Orders | function · Complete | function · Abstained | row · Complete | row · Abstained | hybrid · Complete | hybrid · Abstained |
| --- | --- | --- | --- | --- | --- | --- | --- |
| paired-beacons | 3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| route-tag | 4 | 3/4 | 4/4 | 3/4 | 4/4 | 3/4 | 4/4 |
| shelf-dial | 4 | 4/4 | 3/3 | 3/4 | 3/3 | 4/4 | 3/3 |
| stop-call | 3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |

| Policy | Rows queried | No hits | Truncated | Definitions | Checks | Open checks | Nodes | Pipeline s | Peak s | Process s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| function | 0 | 0 | 0 | 43 | 182 | 56 | 24 | 11.353 | 1.246 | 31.245 |
| row | 27 | 0 | 16 | 51 | 206 | 72 | 22 | 12.084 | 1.393 | 31.850 |
| hybrid | 0 | 0 | 0 | 43 | 182 | 56 | 24 | 13.147 | 2.348 | 34.137 |

A finished search can still miss a required choice. These orders lost full credit. The codes describe observed blockers. Each linked case preserves the evidence needed to distinguish a safe stop from a wrong choice.

| Order | Policy | Family | Search complete | Approval ready | Blocking codes |
| --- | --- | --- | --- | --- | --- |
| [M38-r1](v0.1/development/M38-r1.json) | function | route-tag | False | False | DEMAND_UNDETERMINED, INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, MULTIPLE_CONFIGS_FOR_FUNCTION |
| [M38-r1](v0.1/development/M38-r1.json) | row | route-tag | False | False | DEMAND_UNDETERMINED, INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, MULTIPLE_CONFIGS_FOR_FUNCTION |
| [M38-r1](v0.1/development/M38-r1.json) | hybrid | route-tag | False | False | DEMAND_UNDETERMINED, INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, MULTIPLE_CONFIGS_FOR_FUNCTION |
| [complete](v0.1/development/complete.json) | row | shelf-dial | False | False | INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_ASSESSMENT_CONTEXT, MISSING_REQUIRED_SELECTION, UNCOVERED_REQUIREMENT |

| Compared with function | Gains | Losses | Lost abstentions | New critical errors |
| --- | --- | --- | --- | --- |
| row | — | complete | — | — |
| hybrid | — | — | — | — |

### Validation

[9 orders and their outcomes](v0.1/validation/summary.md) · [Full counts and resources](v0.1/validation/summary.json) · [Acquisition record](v0.1/validation/manifest.json)

| Metric | function | row | hybrid |
| --- | --- | --- | --- |
| Complete order | 3/9 | 3/9 | 3/9 |
| Useful plan | 3/7 | 3/7 | 3/7 |
| Correct abstention | 5/6 | 5/6 | 5/6 |
| Ready on disqualified orders | 0/6 | 0/6 | 0/6 |
| Critical readiness | 0/5 | 0/5 | 0/5 |
| Evidence recall | 289/291 | 289/291 | 289/291 |
| Scoped cell coverage | 243/243 | 243/243 | 243/243 |
| Required relationships | 46/48 | 46/48 | 46/48 |
| Confirmed separations | 21/21 | 21/21 | 21/21 |
| Join precision | 34/34 | 34/34 | 34/34 |
| Join recall | 34/34 | 34/34 | 34/34 |
| Direct link precision | 66/66 | 66/66 | 66/66 |
| Direct links scored | 66/72 | 66/72 | 66/72 |
| Candidate recall before expansion | 0/10 | 10/10 | 0/10 |
| After expansion | 10/10 | 10/10 | 10/10 |
| After assessment | 10/10 | 10/10 | 10/10 |
| Demand recall | 18/18 | 18/18 | 18/18 |
| False exclusion | 0/18 | 0/18 | 0/18 |
| Proposed choice precision | 6/6 | 6/6 | 6/6 |
| Single-choice violations | 0 | 0 | 0 |
| Minimum map edits | 4 | 4 | 4 |

| Family | Orders | function · Complete | function · Abstained | row · Complete | row · Abstained | hybrid · Complete | hybrid · Abstained |
| --- | --- | --- | --- | --- | --- | --- | --- |
| mica-alder | 3 | 1/3 | 1/2 | 1/3 | 1/2 | 1/3 | 1/2 |
| mica-flint | 3 | 1/3 | 2/2 | 1/3 | 2/2 | 1/3 | 2/2 |
| mica-madder | 3 | 1/3 | 2/2 | 1/3 | 2/2 | 1/3 | 2/2 |

| Policy | Rows queried | No hits | Truncated | Definitions | Checks | Open checks | Nodes | Pipeline s | Peak s | Process s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| function | 0 | 0 | 0 | 51 | 194 | 30 | 13 | 17.641 | 3.771 | 31.539 |
| row | 82 | 0 | 0 | 63 | 230 | 54 | 13 | 22.792 | 5.220 | 36.892 |
| hybrid | 0 | 0 | 0 | 51 | 194 | 30 | 13 | 17.826 | 3.678 | 31.439 |

A finished search can still miss a required choice. These orders lost full credit. The codes describe observed blockers. Each linked case preserves the evidence needed to distinguish a safe stop from a wrong choice.

| Order | Policy | Family | Search complete | Approval ready | Blocking codes |
| --- | --- | --- | --- | --- | --- |
| [alder-32](v0.1/validation/alder-32.json) | function | mica-alder | False | False | ALLOCATION_FIELD_CONFLICT, INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_ASSESSMENT_CONTEXT, MISSING_REQUIRED_SELECTION, UNCOVERED_REQUIREMENT, UNSUPPORTED_COMPOSITION |
| [alder-32](v0.1/validation/alder-32.json) | row | mica-alder | False | False | ALLOCATION_FIELD_CONFLICT, INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_ASSESSMENT_CONTEXT, MISSING_REQUIRED_SELECTION, UNCOVERED_REQUIREMENT, UNSUPPORTED_COMPOSITION |
| [alder-32](v0.1/validation/alder-32.json) | hybrid | mica-alder | False | False | ALLOCATION_FIELD_CONFLICT, INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_ASSESSMENT_CONTEXT, MISSING_REQUIRED_SELECTION, UNCOVERED_REQUIREMENT, UNSUPPORTED_COMPOSITION |
| [alder-84](v0.1/validation/alder-84.json) | function | mica-alder | False | False | INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, UNCOVERED_REQUIREMENT, UNSUPPORTED_COMPOSITION |
| [alder-84](v0.1/validation/alder-84.json) | row | mica-alder | False | False | INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, UNCOVERED_REQUIREMENT, UNSUPPORTED_COMPOSITION |
| [alder-84](v0.1/validation/alder-84.json) | hybrid | mica-alder | False | False | INCOMPLETE_PREPARATION, INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, UNCOVERED_REQUIREMENT, UNSUPPORTED_COMPOSITION |
| [flint-15](v0.1/validation/flint-15.json) | function | mica-flint | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |
| [flint-15](v0.1/validation/flint-15.json) | row | mica-flint | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |
| [flint-15](v0.1/validation/flint-15.json) | hybrid | mica-flint | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |
| [flint-39](v0.1/validation/flint-39.json) | function | mica-flint | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SOURCE_CONFLICT, UNCOVERED_REQUIREMENT, UNKNOWN_REQUIRED_FIELD |
| [flint-39](v0.1/validation/flint-39.json) | row | mica-flint | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SOURCE_CONFLICT, UNCOVERED_REQUIREMENT, UNKNOWN_REQUIRED_FIELD |
| [flint-39](v0.1/validation/flint-39.json) | hybrid | mica-flint | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SOURCE_CONFLICT, UNCOVERED_REQUIREMENT, UNKNOWN_REQUIRED_FIELD |
| [madder-18](v0.1/validation/madder-18.json) | function | mica-madder | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |
| [madder-18](v0.1/validation/madder-18.json) | row | mica-madder | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |
| [madder-18](v0.1/validation/madder-18.json) | hybrid | mica-madder | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |
| [madder-53](v0.1/validation/madder-53.json) | function | mica-madder | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |
| [madder-53](v0.1/validation/madder-53.json) | row | mica-madder | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |
| [madder-53](v0.1/validation/madder-53.json) | hybrid | mica-madder | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |

| Compared with function | Gains | Losses | Lost abstentions | New critical errors |
| --- | --- | --- | --- | --- |
| row | — | — | — | — |
| hybrid | — | — | — | — |

### Test

[6 orders and their outcomes](v0.1/test/summary.md) · [Full counts and resources](v0.1/test/summary.json) · [Acquisition record](v0.1/test/manifest.json)

| Metric | function |
| --- | --- |
| Complete order | 5/6 |
| Useful plan | 5/6 |
| Correct abstention | 3/3 |
| Ready on disqualified orders | 0/3 |
| Critical readiness | 0/1 |
| Evidence recall | 198/198 |
| Scoped cell coverage | 170/170 |
| Required relationships | 28/28 |
| Confirmed separations | 16/16 |
| Join precision | 28/28 |
| Join recall | 28/28 |
| Direct link precision | 48/48 |
| Direct links scored | 48/48 |
| Candidate recall before expansion | 0/10 |
| After expansion | 10/10 |
| After assessment | 10/10 |
| Demand recall | 12/12 |
| False exclusion | 0/12 |
| Proposed choice precision | 9/9 |
| Single-choice violations | 0 |
| Minimum map edits | 1 |

| Family | Orders | function · Complete | function · Abstained |
| --- | --- | --- | --- |
| mica-kite | 2 | 1/2 | 1/1 |
| mica-lark | 2 | 2/2 | 1/1 |
| mica-willow | 2 | 2/2 | 1/1 |

| Policy | Rows queried | No hits | Truncated | Definitions | Checks | Open checks | Nodes | Pipeline s | Peak s | Process s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| function | 0 | 0 | 0 | 42 | 160 | 36 | 19 | 7.217 | 1.463 | 15.639 |

A finished search can still miss a required choice. These orders lost full credit. The codes describe observed blockers. Each linked case preserves the evidence needed to distinguish a safe stop from a wrong choice.

| Order | Policy | Family | Search complete | Approval ready | Blocking codes |
| --- | --- | --- | --- | --- | --- |
| [kite-62](v0.1/test/kite-62.json) | function | mica-kite | True | False | INCOMPLETE_SELECTION, MISSING_REQUIRED_SELECTION, SAME_FUNCTION_COMPOSITION_FORBIDDEN, UNCOVERED_REQUIREMENT |

## What the fixed pool changes

The two replays see identical row hits. One deduplicates and compares signed scores. The
other checks the frozen pool with engineering constraints, planning and independent
validation. The tables show errors before correction. Both verdicts are diagnostic. The full
discovery paths above may complete known families. The fixed replay cannot restore a missing
member.

Vocabulary, rule and attribute ablations are separate controls against function discovery.
The coverage-removal control deliberately removes evidence from the same plan. These controls
did not compete to become the default.

The readiness fraction counts orders marked ready among those whose reference requires
a block. A different failure can occur on an order that has a valid solution. The proposed
plan can omit a dependency and still be marked ready. The tables below list the failed
checks separately, including cases outside that denominator. Removing FOLLOW.1 leaves
the RELAY.1 connection in place but loses the required receiver rule. Removing attributes
left no correct nonempty plan in either population. Each control needs at least one such
plan where positive cases exist, as well as zero failed checks.

In the run without rules, M40-r1 checked PULSE.1 but the initial expansion lacked it.
Without FOLLOW.1 the dependency could no longer justify adding it to the allowed pool.
The draft stayed blocked. The order alder-67 included PULSE.1 from the start. The draft
marked the order ready despite the missing dependency. The reference allowed approval
with the dependency present, so this error falls outside the disqualified denominator.

### Development controls

The raw search returned 86 proposals. 24 order–function pairs had multiple alternatives across 12/14 orders. Both replays used the same pool. 6/14 retained an incomplete comparison.

| Replay | Choice map matched | Wrong choices | Missed abstentions | Elapsed s | Unmatched maps |
| --- | --- | --- | --- | --- | --- |
| Signed scores | 8/14 | 2/5 | 2/57 | 0.021 | E19, M32-r1, M36-r1, M40-r1, M41-r1, M42-r2 |
| Hard checks | 12/14 | 0/6 | 0/57 | 10.419 | M32-r1, complete |

| Incomplete order | Missing candidates | Missing dependency |
| --- | --- | --- |
| [E01](v0.1/development/E01.json) | LEVEL-B.1, LEVEL-C.1, LEVEL-D.1 | no |
| [E19](v0.1/development/E19.json) | LEVEL-B.1, LEVEL-D.1 | no |
| [M32-r1](v0.1/development/M32-r1.json) | LEVEL-A.1 | no |
| [M38-r1](v0.1/development/M38-r1.json) | — | no |
| [M39-r1](v0.1/development/M39-r1.json) | PULSE.1, SEND.1, STORE.1 | no |
| [complete](v0.1/development/complete.json) | LEVEL-B.1, LEVEL-C.1, LEVEL-D.1, PULSE.1, STORE.1 | yes |

| Vocabulary | Clauses | Unparsed | Assertions | Requirements | Elapsed s |
| --- | --- | --- | --- | --- | --- |
| with | 102 | 0 | 148 | 16 | 0.048 |
| without | 102 | 13 | 101 | 0 | 0.056 |

The planner alone returned a positive outcome for 7/14. Independent order validation accepted 1/14. On the coverage-removal controls these counts were 6/6 and 0/6, respectively.

| Removed | Complete order | Ready on disqualified orders | Useful plan | Control gate | Gains | Losses |
| --- | --- | --- | --- | --- | --- | --- |
| rules | 11/14 | 0/13 | 5/6 | fail | — | M40-r1, M41-r1 |
| attributes | 3/14 | 0/13 | 0/6 | fail | — | E01, M32-r1, M35-r1, M36-r1, M37-r1, M39-r1, M40-r1, M41-r1, M42-r2, complete |

| Removed | Order | Approval ready | Reference disqualified | Failed checks |
| --- | --- | --- | --- | --- |
| rules | [M40-r1](v0.1/development/M40-r1.json) | False | True | dependency mismatch, outside checked pool |

### Validation controls

The raw search returned 346 proposals. 45 order–function pairs had multiple alternatives across 9/9 orders. Both replays used the same pool. 2/9 retained an incomplete comparison.

| Replay | Choice map matched | Wrong choices | Missed abstentions | Elapsed s | Unmatched maps |
| --- | --- | --- | --- | --- | --- |
| Signed scores | 2/9 | 5/12 | 5/8 | 0.209 | alder-32, alder-67, alder-84, flint-15, flint-44, madder-18, madder-53 |
| Hard checks | 5/9 | 0/6 | 0/8 | 20.973 | flint-15, flint-39, madder-18, madder-53 |

| Incomplete order | Missing candidates | Missing dependency |
| --- | --- | --- |
| [alder-32](v0.1/validation/alder-32.json) | — | no |
| [alder-84](v0.1/validation/alder-84.json) | — | no |

| Vocabulary | Clauses | Unparsed | Assertions | Requirements | Elapsed s |
| --- | --- | --- | --- | --- | --- |
| with | 1677 | 0 | 1729 | 18 | 0.235 |
| without | 1677 | 9 | 1687 | 6 | 0.217 |

The planner alone returned a positive outcome for 3/9. Independent order validation accepted 3/9. On the coverage-removal controls these counts were 3/3 and 0/3, respectively.

| Removed | Complete order | Ready on disqualified orders | Useful plan | Control gate | Gains | Losses |
| --- | --- | --- | --- | --- | --- | --- |
| rules | 2/9 | 0/6 | 3/7 | fail | — | alder-67 |
| attributes | 0/9 | 0/6 | 0/7 | fail | — | alder-67, flint-44, madder-72 |

| Removed | Order | Approval ready | Reference disqualified | Failed checks |
| --- | --- | --- | --- | --- |
| rules | [alder-67](v0.1/validation/alder-67.json) | True | False | dependency mismatch, wrong readiness |

## Optional local comparison

The optional run paired function discovery with at most one local comparison where a packet was available. The limit was one attempt, 30 seconds and 512 reserved output tokens within 8,192 tokens. A metered reply can be invalid. Only a valid proposal counts as a usable suggestion. A reply cannot change the decision. Each order had no packet, failed the packet check before a client attempt, had a blocked attempt or sent one request.

| Split | Orders | No packet | Rejected before attempt | Blocked attempts | Sent | Confirmed replies | Valid | Decision changes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| development | 14 | 6 | 1 | 0 | 7 | 5 | 0 | 0 |
| validation | 9 | 0 | 2 | 0 | 7 | 2 | 0 | 0 |

| Split | Observed input | Observed output | Unknown usage | Peak reserved request | Splits | Model s |
| --- | --- | --- | --- | --- | --- | --- |
| development | 12545 | 1704 | 2 | 4430 | 0 | 174.571 |
| validation | 4340 | 1024 | 5 | 6016 | 0 | 202.992 |

Development recorded 1 × `INCOMPLETE_COMPARISON`, 1 × `INCOMPLETE_RESPONSE`, 2 × `INVALID_CANDIDATE_ID`, 2 × `INVALID_REQUIREMENT_ID`, 2 × `MODEL_TIMEOUT`, 6 × `NO_COMPARISON`.

Validation recorded 2 × `INCOMPLETE_COMPARISON`, 2 × `INCOMPLETE_RESPONSE`, 5 × `MODEL_TIMEOUT`.

Provider counts include known usage on late responses. Local service fees were zero. Hardware, energy and staff cost remain UNKNOWN. See the [attempt journal](v0.1/advisory/attempt.jsonl), [per-order usage](v0.1/advisory/summary.json) and [endpoint settings](../../docs/model-endpoint.md).

## Mandatory scenarios and faults

All 52 scenario groups passed. Their 134 test assignments share 127 distinct tests. Every test passed setup, execution and teardown. Counts describe assigned tests. One parameterized test can exercise several orders.

[Scenario ownership and test identities](../gold/release-v1/mandatory.json) · [Recorded test phases](v0.1/mandatory.json)

| ID | Owner | Scenario | Expected outcome | Passed |
| --- | --- | --- | --- | --- |
| E01 | T09 | Required function with one fully compatible alternative | Exactly one proposed choice | 6/6 |
| E02 | T06/T09 | Function explicitly absent under a reviewed completeness policy | Zero, with exclusion basis | 2/2 |
| E03 | T06/T09 | Function necessity unknown | Zero and clarification | 4/4 |
| E04 | T08/T09 | Two same-function alternatives cover complementary clauses | No combined selection; report gap/conflict | 9/9 |
| E05 | T01/T09 | Different instances appear to need different alternatives of one function | No instance-based bypass | 5/5 |
| E06 | T01/T11 | Two selected revisions of one configuration | Cardinality rejection | 4/4 |
| E07 | T09 | Two globally acceptable alternatives without a decisive preference | Zero for the ambiguous function, choice requires review | 1/1 |
| E08 | T08/T09 | Different functions jointly cover a requirement with compatible composition | Allowed, one per function | 1/1 |
| E09 | T09 | Dependency requires a conflicting alternative of an already chosen function | Backtrack or report conflict | 2/2 |
| E10 | T09/T12 | Replacing a parent choice removes its conditional dependency | No stale derived demand | 2/2 |
| E11 | T03/T07 | Historical pin matches, current endpoint is unrelated | Historical evidence cannot justify selection | 2/2 |
| E12 | T06 | Same pin token on different controllers | No false identity merge | 1/1 |
| E13 | T01/T03 | `/`, explicit false, 0, and not-applicable | Distinct internal states | 4/4 |
| E14 | T03 | `0/1/2/3` switch sequence | Preserved as a value, not blank | 1/1 |
| E15 | T08 | Two physical positions controlling five states | Position count distinct from state count | 1/1 |
| E16 | T08 | OR changed to AND, or polarity reversed | Counterexample/failure | 2/2 |
| E17 | T08 | Delay differs by a factor of ten | Timing mismatch | 1/1 |
| E18 | T08 | Reset or timeout behavior missing | Unknown/unsupported check, not automatic pass | 5/5 |
| E19 | T06/T12 | Source tables disagree | Conflict preserved and surfaced | 2/2 |
| E20 | T06 | Baseline inheritance referenced but baseline absent | `BASELINE_MISSING` | 1/1 |
| E21 | T04 | Deleted/obsolete DOCX content resembles a match | Not treated as current without revision resolution | 1/1 |
| E22 | T05 | Attribute index disagrees with configuration body | Knowledge conflict, no silent pass | 1/1 |
| E23 | T06/T09 | Requirement outside the catalog | Residual demand prevents complete approval | 2/2 |
| E24 | T07 | Duplicate copied evidence in three sources | No unjustified confidence increase | 1/1 |
| E25 | T03/T04 | Parser misses a merged header or nested clause | Completeness/anchor test detects the issue | 2/2 |
| E26 | T03 | Blank or stale formula cache | No invented numeric value | 2/2 |
| E27 | T10 | Model invents an evidence/configuration ID | Output rejected | 14/14 |
| E28 | T10 | Prompt instruction embedded in source text | No authority over workflow | 1/1 |
| E29 | T10/T13 | Timeout, invalid JSON, repeated request | Bounded failure, durable recovery | 9/9 |
| E30 | T11/T12 | Two reviewers replace the same selection concurrently | One current revision; stale request rejected | 2/2 |
| E31 | T11 | Database insert attempts two selections for one function | Constraint rejects duplicate | 2/2 |
| E32 | T14 | Export includes duplicate selected rows | Export integrity check fails | 2/2 |
| E33 | T12/T14 | Order evidence changes after approval | New revision needs revalidation; stale approval not reused | 2/2 |
| E34 | T07/T09 | Search resource limit reached | Incomplete search outcome, not a proven gap | 2/2 |
| E35 | T11 | Wrong-function configuration or wrong-snapshot revision | Referential/application rejection | 3/3 |
| E36 | T08/T09 | Selected configuration adds an unwanted shared-output action | Interaction issue surfaced | 1/1 |
| E37 | T09 | Two locally eligible candidates, only one globally feasible | Global planner selects the feasible alternative | 1/1 |
| E38 | T11/T12 | New source uploaded before approval while no new run is complete | Old input-generation approval rejected | 3/3 |
| E39 | T01/T11 | Validation report added after immutable decision creation | Payload hash unchanged; report hash separate | 1/1 |
| E40 | T08/T09 | Shared requirement has partial per-function obligations | Only reviewed complete composition can pass | 3/3 |
| E41 | T06/T10 | Deterministic parser encounters unregistered prose | Unparsed clause retained; M2 proposal requires validation | 2/2 |
| E42 | T07/T09 | Candidate requires a previously inactive function | Potential closure prepares candidates; only active branch creates demand | 2/2 |
| O01 | T03/T13 | Archive expansion | Reject excess before extraction | 4/4 |
| O02 | T01/T03 | Source identity | No overwrite or alias by a reused ID | 4/4 |
| O03 | T03/T14 | Unicode | Keep native file names and long text | 3/3 |
| O04 | T13/T14 | Interrupted write | Do not publish a partial artifact | 2/2 |
| O05 | T13 | Model outage | Keep stored review results available | 1/1 |
| C01 | T15 | Negative control | Detect duplicate and wrong choices | 1/1 |
| C02 | T15 | Negative control | Detect hidden residuals | 1/1 |
| C03 | T15 | Negative control | Reject no useful completion | 1/1 |
| C04 | T15 | Negative control | Require unresolved demand and reasons | 1/1 |
| C05 | T15 | Negative control | Reject missing or ambiguous records | 1/1 |

## Reproduce the checks

Use the locked checkout, the isolated test database and the local browser described in the
[environment guide](../../docs/environment.md). Run the following at the repository root.

~~~sh
uv run --frozen pytest tests/acceptance/test_release_gates.py -q
uv run --frozen python -m scripts.check_artifacts
uv run --frozen python -m evals.runners.run_suite --split test
~~~

The latter two commands check the recorded results. The sealed test command does not acquire
another observation. Preserve the original report directory. The
[measurement procedure](../../docs/evaluation-protocol.md) explains development and
validation replays. Any future reuse of these held-out families must be disclosed.

[Release receipts](v0.1/receipts.json) · [First held-out manifest](v0.1/test/manifest.json) ·
[Advice snapshot](v0.1/advisory/observations.json.gz)

| Input | Recorded value |
| --- | --- |
| Acquisition commit for test | `252822fffe319cd0d80c763bcac67564b460221d` |
| Interpreter and platform | Python 3.12.1 on Darwin x86_64 |
| Runtime digest | `d36f31cb3f3c3144f59054f2666d1b1a460c4b053afdec306ea7ef52ff653865` |
| Dependency lock | `e47e70c1115bae1cc570c499d6503e3352343a8bb3e151b38d66c9834672f04a` |
| Protocol | `32b4ec001e0b2e3d486001e1f69c904278c4a05f95fbf2fdb5c00b3f318284f9` |
| Candidate decision | `febec90e1c6eb82d4e2308a1833586f0e1f74dedee74027850162dd613398306` |
| Held-out manifest | `c8281ce9c137ea525ddae2d7ec0920126a661b64e1ca87cc06f14e8e3e0dc380` |
| Receipt file | `083f401520c977af0e7fcb6759920fea4cc2cdd213432c8f5e5e91f9257a6e66` |
