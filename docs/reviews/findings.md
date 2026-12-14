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
