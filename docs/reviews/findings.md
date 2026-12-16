# Independent review record

All references are local commits. Each review reads the cumulative changes against
the design and the parent task. An implementation pass and regression evidence
are separate from reviewer acceptance. Severity and line references refer to the
reviewed version. The [progress ledger](../progress.md) records verification runs.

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
