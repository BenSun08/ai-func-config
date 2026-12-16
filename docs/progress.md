# Implementation progress

Design: Bus_Config_AI_Detailed_Design_EN_v3.md
Plan: Bus_Config_AI_Implementation_Plan_EN_v1.md
## Persistent goal ledger

The [implementation plan, §6](Bus_Config_AI_Implementation_Plan_EN_v1.md#6-detailed-implementation-tasks)
defines scope, dependencies, tests and acceptance per subtask. This ledger records
the state of those same tasks. Each range below includes all three subtasks unless
split in the dated evidence. The next step is the first open subtask in dependency
order. Unstarted gates have no results. Git subjects and the entries below identify
each evidence commit. Local integration is distinct from remote CI or release.

| Gate | Task and dependency | Status | Evidence or next action |
| --- | --- | --- | --- |
| M0 | T01 contracts → T02 native anchors | MERGED_LOCAL | Through 556b6a9, see M0 repairs below. 171 foundation checks repeated locally. |
| M1 | T03–T06 parsing, knowledge and order linking after M0 | MERGED_LOCAL | Through e9c0a3d, see individual evidence below. |
| M1 | T07 retrieval after T05–T06 | MERGED_LOCAL | 3afb549, R01–14 closed, 175 checks after integration. |
| M1 | T08 checks after T05–T07 | MERGED_LOCAL | 6df2fd4, R01–21 closed, 206 checks after integration. |
| M1 | T09 planning after T01–T08 | MERGED_LOCAL | fe5552a, two reviews approved, 87 checks and artifact replay on main. |
| M2 | T10 semantic assistance after M1 | MERGED_LOCAL | ee40219, two approvals, three real measurements, 232 checks and artifact replay on main. |
| M3 | T11 persistence after T09 | MERGED_LOCAL | 245046b, R01–04 and C01–06 closed. 78 checks and migration replay on main. |
| M3 | T12 review after T09/T11 | MERGED_LOCAL | fac20a2, R01–05 and C01–03 closed. 68 checks on main. |
| M3 | T13 application after T10–T12 | MERGED_LOCAL | 288816f + 48211ad, 52 feature findings and S08 closed. Migration and 63 checks on main. |
| M3 | T14 export after T11–T13 | MERGED_LOCAL | 452cc2a, dual approval, 1475 checks and artifacts. Migrations, 29 checks and artifacts repeated on main. |
| M4 | T15 evaluation after application and T02 | IN_PROGRESS | Evaluator approved through 40dc452. Integrate the reviewed application, check the updated experiment and register before acquiring validation or test. |
| M4 | T16 operations after M3 and T15 gate | TODO | T16.1 isolated packaging |
| Final | Integrated system after T16 | TODO | Independent review, regression and readiness report |

## Current execution

### 2026-12-15 · Initial reconciliation and T07 review

Started clean on local main at `7e6fbbc`, identical to the existing T07 branch.
`git branch --no-merged main` was empty and `git worktree list` showed one checkout.
All pre-existing branches and ignored outputs are retained. Review range
`e9c0a3d..7e6fbbc` includes the existing T07 implementation and the goal text.
Repair branch `codex/fix-t07-handoff`. This goal authorizes local review, commits
and verified local integration only. No remote action.

Unless specified, Python commands in this execution use
`UV_CACHE_DIR=/private/tmp/busconfig-uv-cache uv run --offline --frozen`.
`busconfig doctor` returned 0 with disabled inference, Python 3.12.1 and a writable
data path. `pytest tests/unit/test_retrieval.py -q` passed 13. The three T01 files
plus `tests/acceptance/test_anchor_integrity.py` passed 171. No existing CI workflow
was found. PostgreSQL, Docker and a model server were absent from PATH at startup.
The earlier T06 registry does not interpret the full Mica language. Extend the
source-side grammar and released semantics before T09 native acceptance without
changing the reference answers.

### T07.1–3 · Reconcile evidence, catalog and frontier

The starting suite passed 429 checks. [R01–R12](reviews/findings.md) each gained
a regression before repair. The initial failing groups in
`pytest tests/unit/test_retrieval.py -q -k ...` covered catalog and trace,
instance scope and parents (7), rank and packet integrity (3), conflicts, aliases,
unknown owners and material (4), and open scope and scoring (3). Corrected the R08
probe to include the preamble, then reproduced the actual failure. The first
repair left a shared-cell conflict (28/29). Scope the applicability dispute to
its clause. An additional digest replacement test failed until the projected
context pinned the family separately. Focused rerun passed 30. One overlapping
suite observed a mid-edit import mismatch (29 failures). After edits stopped,
`ruff check .`, `ruff format --check src synthetic evals tests`, `pytest tests -q
--tb=short` (446 passed in 94.35s) and `git diff --check` passed. Awaiting
independent replay and local integration. Next is T08.1.

### T07 · Second repair pass

Reviewer replay against `8d2f599` closed the twelve original probes and identified
R13 and R14. Confirmed both before repair. For R13 `pytest tests/unit/test_retrieval.py
-k out_of_scope_copy -q` failed (0 instead of 1), then passed along with 31 focused
checks and 94 interpretation, linking and identity checks. The legacy, direct catalog
and changed projection probes for R14 failed to reject six invalid calls. After
repair, 6 focused and 37 retrieval checks passed. `ruff check .`, `ruff format --check
src synthetic evals tests`, `pytest tests -q --tb=short` (453 passed in 75.30s)
and `git diff --check` passed. Next re-review and integration before T08.1.

Environment feasibility only. Anonymous downloads of llama.cpp b13170, Qwen2.5
0.5B Instruct Q4_K_M and Lima 2.3.1 matched pinned SHA-256. A loopback-only,
offline CPU model probe returned a true Boolean in JSON, 35 prompt and 13 output
tokens. Verified template and tokenizer endpoints. Stopped the probe server.
T10 must still measure actual application behavior.

### T07 · Integration gate

Independent cumulative re-review of `e9c0a3d..eb5f3ed` approved local integration.
All fourteen confirmed issues are FIXED_AND_VERIFIED with [probe evidence](reviews/findings.md).
The implementation is unchanged since the 453-test run. Only the review record
and this ledger change at the gate. Next verify the fast-forward and begin T08.1.

### T07 merged · T08 scope

Local main advanced from `7e6fbbc` to `3afb549` by fast-forward. On that exact
tree `pytest tests/unit/test_retrieval.py tests/unit/test_entity_linking.py
tests/unit/test_order_interpretation.py tests/unit/test_identity_contracts.py
tests/unit/test_selection_contracts.py -q` passed 175, and `git diff --check`
passed. No remote update. Created `codex/t08-attribute-validation` at this base.

T08.1 starts with difference rows for scoped typed conditions and bindings.
T08.2 will exercise truth tables, counterexamples and bounded traces. T08.3
will verify allocation, interfaces and joint behavior of reviewed templates.
Each consumes the pinned evidence of the prior tasks. Plan §6 and design
§§10.4–12 define acceptance. No selection or model work in this feature.

### T08.1 · Engineering fields

The first E15 test failed on the missing validator. The native operand test first
preserved the array as unparsed. Implemented the bounded JSON property syntax,
scoped field projection, revision pinning and deterministic difference matrix.
Follow-up red probes caught imprecise JSON decimals, unregistered fields and
a changed decision role. Added the missing precision, inventory and hash checks.
`pytest tests/unit/test_candidate_validation.py -q --tb=short` passed 42 including
the compiled Mica release, a native packet round trip and E15.
`pytest tests/unit/test_{retrieval,order_interpretation,entity_linking,knowledge_compiler,rules,identity_contracts,selection_contracts}.py tests/integration/test_knowledge_release.py -q --tb=short`
passed 279. Fixed a Ruff import order and a line length, then `ruff check .`,
`ruff format --check src synthetic evals tests` and `git diff --check` passed.
Behavior requirements remain unknown until verified. Next T08.2.

### T08.2 · Finite comparison

Started at `8a9fb83`. The OR/AND probe failed for missing Transition and then
the missing verifier. One reset probe initially supplied the same predicate
twice through its helper. Fixed the test input. Added red probes for trigger
mismatch, measured boundary levels and native candidate integration, then
implemented each. `pytest tests/unit/test_behavior.py -q --tb=short` passed
19 including E16–E18. Candidate tests passed 42 and the same seven unit
files plus release integration as T08.1 passed 279. Ruff check, format
check (54 files) and diff check passed. See [measured cases and scope](engineering-validation.md).
Next T08.3, allocate and verify reviewed compositions. No real-order claims.

### T08.3 · Reviewed composition

Started at `3724034`. The first probe failed because the verifier was absent.
The native compose grammar, exact template membership, per-port comparisons
and observed signal propagation passed 14 tests. Three further red probes
exposed missing per-clause witness checks, applicability conflict handling
and modified assumptions. Replayed the registered source and witnesses after
the repair. `pytest tests/unit/test_composition.py -q --tb=short` passed 17.
The T08 command from §6 passed all 78. Ruff check, format check (56 files),
`pytest tests -q --tb=short` (531 passed in 89.11s) and diff check passed.
See [E40](engineering-validation.md#connected-behavior). Next verify the
T05/T08 method and preference boundary, then independent T08 review.

### T08 · Method and preference integration

Self-review at `b0a672c` identified an integration gap with T05. The versioned
comparator name prevented preference eligibility. Optional differences also
removed choices from the hard domain and blocked a validation report. Ran
`pytest tests/unit/test_{rules,candidate_validation}.py -q -k 'versioned_method or explicit_model_method or report_preserves_soft' --tb=short`.
All 5 probes failed, 2 still failed after the first correction, then 5 passed
after fixing domain pruning. T08 passed 79. `pytest tests/unit/test_{rules,identity_contracts,selection_contracts,knowledge_compiler}.py tests/integration/test_knowledge_release.py -q --tb=short`
passed 199. Ruff check, format check (56) and diff check passed. Next independent
cumulative review from `3afb549`.

### T08 · Changes requested and first repair

The independent review of `3afb549..8ef5fdf` ran 536 tests in isolation
and raised [sixteen findings](reviews/findings.md#t08--engineering-verification).
They include twelve P1 and four P2. Kept the branch separate. The first
four groups of red probes in the T08 files recorded 10, 1, 5 and 5 failures
for source replay, evidence, applicability, behavior, wiring and scope.
The candidate/rules/retrieval group with
`-k 'decimal_follows or independently_proven or resolved_instance or positive_clause or declared_binding or hide_a_viable'`
failed 10 of 16 before its repair and passed all 16 after it. Intermediate
candidate, behavior and retrieval checks passed 114. Added conservative
replay of native values and requirements. Retained material extra effects
per resolved instance. Narrowed exact joint verification to evidenced
direct edge interactions and made timing uncertainty explicit.

`pytest tests/unit/test_composition.py -q --tb=short` passed 23. T08's
three files passed 112. `pytest tests/unit/test_{retrieval,order_interpretation,entity_linking,knowledge_compiler,rules,identity_contracts,selection_contracts}.py tests/integration/test_knowledge_release.py -q --tb=short`
passed 287. Fixed two import-order findings and a long test line from Ruff.
Repeated T08 (112), `ruff check .`, `ruff format --check src synthetic evals tests`
(57 files), `pytest tests -q --tb=short` (573 passed, 79.61s) and
`git diff --check`. Next cumulative independent re-review before local integration.

### T08 · Second repair after independent re-review

Independent results for `3afb549..80bd3b4` confirmed 573 tests and closure
of R01–16. [R17–21](reviews/findings.md#t08--first-cumulative-re-review)
required further work. Replayed five original and two further reviewer probes
with `PYTHONPATH=src:.:tests/unit .venv/bin/python -B` and synthetic inputs.
The T08 command with
`-k 'identity_replay or omitted_native or evidence_projection or incomplete_driver or simultaneous_witness or wrong_port_owner or oversized_allocation'`
failed 13 of 15. All 15 passed after repairing ledger replay, projected
identity checks and attribution of failures. Combined T08 passed 127 and
the same affected suite passed 287. Fixed Ruff E501 in a test. Added
two more human-origin and exclusion regression tests. The filtered
`pytest tests/unit/test_{candidate_validation,retrieval}.py -q -k 'changed_owner or human_origin' --tb=short`
passed 3. T08 passed 128, `ruff check .`, `ruff format --check src synthetic evals tests`
(57), `pytest tests -q --tb=short` (590 passed in 84.10s) and `git diff --check`
passed. Next repeat the cumulative independent review. A separate `python -`
probe parsed the four profiled table types for 12 rendered anchor orders.
All original ledgers replayed. The 11 unparsed native clauses remain an
explicit T09 prerequisite alongside the full reviewed field index.

### T08 · Integration gate

Independent verification of `3afb549..7d0994c` approved local integration.
All 21 findings are FIXED_AND_VERIFIED. The [review record](reviews/findings.md#t08--integration-decision)
distinguishes the independent checks from the 590-test integrating run.
Only documentation changed after the last code review. Next fast-forward
and verify on local main, then start the native prerequisite for T09.1.

### T08 merged · T09.1 planning

Local main advanced from `3afb549` to `6df2fd4`. Verified the merged HEAD with
`pytest tests/unit/test_{candidate_validation,behavior,composition,rules,retrieval}.py -q --tb=short`
(206 passed), Ruff check, diff check and clean status. Created
`codex/t09-single-choice-planning` at that SHA. T09.1 starts with two bounded
prerequisites. First compile a separate reviewed Mica bundle and verify
attribute coverage and native proof of behavior. Then interpret the
remaining registered phrases, columns and reviewed aliases from the native
orders. Keep the original artifacts independently reproducible. Next integrate
discovery, checks, composition allocations and potential dependencies.
T09.2 owns bounded search. T09.3 owns independent validation, CLI, the paired
replay and M1 acceptance. Follow the named tests in plan §6 and gates in §8.

### T09.1a · Reviewed native demo

First `pytest tests/integration/test_native_demo.py -q --tb=short -x`
failed on the missing renderer. All 8 passed after implementation, including
two independent renders, legacy byte equality, release replay and corrupt
review probes. `pytest tests/unit/test_candidate_validation.py -q --tb=short -k one_of`
failed 3 of 8 before implementing enum permission and passed all 8 after it.
Repeated the demo tests. `pytest tests/unit/test_{candidate_validation,behavior,composition,knowledge_compiler,rules,retrieval}.py tests/integration/test_knowledge_release.py tests/acceptance/test_anchor_integrity.py -q --tb=short`
passed 342. Ruff check, format check (60 files) and diff check passed.

`python -m synthetic.renderers.demo --output runtime/persistent-m1/demo`,
`busconfig knowledge compile --input runtime/persistent-m1/demo/knowledge --output runtime/persistent-m1/knowledge --publish`
and a Python `load_published_snapshot` check produced the same local ID
`sha256:7ccb3f0bf3578ff469bef96a87bf3629f0e8f5108273eefe5ed1762e1478df4d`.
13 eligible revisions, 10 workbook definitions and 30 body-linked assertions.
Next T09.1b, exact order-side semantics and aliases before planning.

### T09.1b · Native order replay and scope

`pytest tests/integration/test_native_demo.py -q --tb=short -x` first
failed on the missing order entry point. A one-sided edit to an assertion
was rejected by the linked contract. The stronger probe edits both the
claim and resolved fact, then verifies native replay detects it. A focused
`-k 'projected_clause or separate_complete or tampered_derived'` run found
that only the first projected property was scored and the complete schedule
was missing. All 31 demo tests passed after the changes.
`pytest tests/unit/test_{order_interpretation,entity_linking,candidate_validation,composition,retrieval,identity_contracts,selection_contracts}.py tests/integration/test_xlsx_parser.py tests/integration/test_native_demo.py tests/acceptance/test_anchor_integrity.py -q --tb=short`
passed 425. Ruff check and format (62 files), diff check passed.

`python -m synthetic.renderers.demo --output runtime/persistent-m1/demo-b`
and `cmp runtime/persistent-m1/demo{,-b}/knowledge/knowledge-inputs.json`
succeeded. Loaded all 14 order folders against the existing release.
Native replay succeeded for all. Single-row cutoff 1 kept only C/B/D on
the three-table dial. Current disagreement and duplicate submitted
choices remain explicit. The jointly driven lamp passed only with current
interface evidence. Next T09.1c, potential preparation and rule context.

### T09.1c · Potential assessment closure

`pytest tests/unit/test_preparation.py -q --tb=short -x` first failed
on the missing interface. The first eight passed, including a real 501
function input at the default 500 limit. The added
`-k 'joint_trace or stale_settings or unsupported_allocation'` group
caught a standalone joint trace passing with an unverified allocated
attribute. Requiring the same released field evidence inside the joint
verification fixed it. The full file passed 11. The affected run
`pytest tests/unit/test_{retrieval,composition,candidate_validation,rules,knowledge_compiler,identity_contracts}.py tests/integration/test_{native_demo,knowledge_release}.py -q --tb=short`
passed 339. Ruff check, format check (66 files) and diff check passed.

`python -m synthetic.renderers.demo --output runtime/persistent-m1/live/bundle`
and `busconfig knowledge compile --input runtime/persistent-m1/live/bundle/knowledge --output runtime/persistent-m1/live/knowledge --publish`
produced the allocation-aware local release
`sha256:3af2c1ee19512da76c2457a14e0718498ea09e53365ac7d20b77de8ae5ea1480`.
A Python loop reloaded it and prepared all 14 orders. The connected lamp
and counter have one locally eligible choice each. The alternative-mode
counter retains two before whole-order search. Next T09.2, including
the planner-side preparation propagation test before closing T09.1.

### T09.2 · Bounded global selection

`pytest tests/unit/test_planner.py -q --tb=short -x` initially failed on
the missing planner. The first 16 tests passed, including T09.1 issue
propagation. A Python loop over all 14 native directories exposed the
distinction between E19's correct issue and an overly generic assessment.
The expanded `-k 'conflicting_sources or mismatched_arbitration or incomplete_ownership or before_root'`
run reproduced the state error. Corrected conflict classification and
preserved evidence for open fitment. All 20 passed. The affected run
`pytest tests/unit/test_{preparation,composition,candidate_validation,rules,selection_contracts,identity_contracts}.py tests/integration/test_native_demo.py -q --tb=short`
passed 283. Ruff check, format check (69 files) and diff check passed.

The native mode-choice case visited four nodes and kept STORE.1 with DC.1
after rejecting the conflicting SEND.1 branch. The equal driver pair
remained unselected. The connected case retained both distinct owners.
No validation report or approval follows from these planner results alone.
Next T09.3, independent validation, native CLI and paired smoke gate.

### T09.3a · Independent validation

`pytest tests/unit/test_order_validation.py -q --tb=short -x` failed
first on the missing decision constructor. The first 14 passed, including
forged coverage, ambiguous winner, wrong owner, duplicate external rows,
orphan dependency, omitted residual, stale budget and extra output probes.
Corrected two lint findings. The expanded file passed 16, including report
binding and an independently detectable lower-preference automatic choice.
`pytest tests/unit/test_{planner,selection_contracts,identity_contracts,preparation}.py -q --tb=short`
passed 122. Ruff check, format check (72 files) and diff check passed.

Complete signed inventory can pass independent validation. Unknown
applicability elsewhere still blocks approval on narrow examples. The
validator uses no planner or model calls. Next T09.3b, native CLI and
hash-bound draft artifacts, then paired experiments and M1 verification.

### T09.3b · Runnable native drafts

The first two `pytest tests/acceptance/test_m1_pipeline.py -q --tb=short -x`
runs found the missing local compilation receipt and missing run command.
All 8 passed after implementing the entry point and adding tamper, budget,
overwrite, repeatability and inert Markdown checks. Removed an unused import.
`pytest tests/unit/test_{settings,order_validation}.py tests/integration/test_knowledge_release.py -q --tb=short`
passed 62. Ruff check, format check (74 files) and diff check passed.

`busconfig knowledge compile --input runtime/persistent-m1/live/bundle/knowledge --output runtime/knowledge --publish`
and the exact §5.5 command
`busconfig run --order runtime/anchors/orders/E01 --knowledge runtime/knowledge --model disabled --output runtime/runs/E01`
returned 0. The [checked-in example](examples/m1/E01/draft.md) repeats it
with the final Markdown spacing. Repeated with the live bundle's M35-r1,
E19 and complete folders to runtime/runs/{E04,E19,complete}. Python readback
checked all seven file hashes in each manifest. Only complete passed validation
eligibility. No approvals were issued. Next T09.3c, fixed-pool comparison,
paired smoke report and local verification script.

### T09.3c · Paired M1 comparison and verification

`pytest tests/acceptance/test_m1_pipeline.py -q --tb=short -k 'frozen or freezing' -x`
initially failed on the unsupported fixed pool, then passed 4. The
`-k paired_smoke` test found the missing runner and then passed, including
changed hash, policy and pool probes. The first verification script and
artifact module calls found the missing entry points. Corrected a Ruff
variable naming error. The paired command
`python -m evals.runners.ablate_retrieval --split dev --output evals/reports/m1`
wrote the [report](../evals/reports/m1/summary.md). Each checked policy matched
4/4. Raw shelf hits missed the only compatible revision on the three-table
control. The diagnostic score policy failed 1/2 required abstentions.
There were zero model calls. Human review time is unmeasured.

`pytest tests/unit/test_planner.py tests/unit/test_order_validation.py tests/acceptance/test_m1_pipeline.py -q --tb=short`
passed 49. `UV_OFFLINE=1 bash scripts/verify.sh` passed lint, formatting,
473 unit, 147 integration, 69 acceptance checks and the artifact checks.
`pytest tests/acceptance/test_m1_pipeline.py -q --tb=short -k 'paired_smoke or E01' -x`
passed 3 after adding direct file comparisons. E01 regenerated byte for byte.
All four records matched except the excluded elapsed measurements.
`ruff check .`, `ruff format --check src synthetic evals tests scripts` and
`git diff --check` passed. The §8 gate
`pytest tests/unit tests/integration/test_xlsx_parser.py tests/integration/test_docx_parser.py tests/acceptance/test_m1_pipeline.py -q --tb=short`
passed 580. Next independent review of T09 and integrated M1, then adjudicate
and rerun regressions before local integration.

### T09 and M1 · Repair source, planning and validation counterexamples

Two isolated reviewers of `6df2fd4..58bacfb` requested changes. The original
`pytest tests -q --tb=short` run finished with 689 checks. That run overlapped
the start of repairs and does not certify them. See [the findings](reviews/findings.md).

- `pytest tests/unit/test_order_validation.py -q --tb=short -k 'coverage_certification or unresolved_question or metadata_replay or exclusive_claim'` failed 9 then passed 9.
- `pytest tests/integration/test_native_demo.py -q --tb=short -k orphan_fit` failed 4 then passed 4.
- `pytest tests/unit/test_planner.py tests/unit/test_order_validation.py -q --tb=short -k 'rehashing_a_changed or removed_submission or replay_cannot_change'` failed 6 and passed the newly covered restored duplicate. `pytest tests/unit/test_planner.py -q --tb=short -k exhausted_tie` failed. The union passed 8 after repair. Adding preparation, native demo, order interpretation and retrieval to both files passed 171.
- `pytest tests/integration/test_xlsx_parser.py tests/integration/test_native_demo.py -q --tb=short -k 'hidden_column or hidden_demand'` failed 6 then passed 6. Both files plus order interpretation passed 127.
- `pytest tests/unit/test_planner.py tests/integration/test_native_demo.py -q --tb=short -k 'opposed_drive or current_connection_conflicts'` reproduced both risks and then passed 2. Added conservative checks for opposed shared drives and withheld exclusion where current connections need clarification. `pytest tests/integration/test_native_demo.py -k approved_profile -q --tb=short` passed 3.

`pytest tests/unit/test_planner.py tests/unit/test_order_validation.py tests/unit/test_preparation.py tests/integration/test_native_demo.py tests/integration/test_xlsx_parser.py tests/unit/test_order_interpretation.py tests/unit/test_retrieval.py tests/unit/test_candidate_validation.py -q --tb=short`
passed 307. Ruff lint and formatting plus `git diff --check` passed.
Next close the draft consistency, experiment and exit-code findings before
the cumulative re-review.

### T09 and M1 · Repair output validation and comparison integrity

The draft and recorded experiment tests
`pytest tests/acceptance/test_m1_pipeline.py -q --tb=short -k 'splice or rewritten or falsified or incomplete_comparison'`
failed 11 then passed 11. `-k storage_failure` reproduced exit 2 on ENOSPC.
The CLI now returns 3 on output failures and verifies the draft before
writing. `-k 'storage_failure or splice or rewritten or native_files'` passed
11. `-k 'paired_smoke or E01' -x` passed 3. `pytest tests/unit/test_planner.py tests/unit/test_order_validation.py tests/acceptance/test_m1_pipeline.py -q --tb=short`
passed 76. Ruff checks (79 formatted), artifact and diff checks passed.

Reran `python -m evals.runners.ablate_retrieval --split dev --output runtime/persistent-m1/review-1/paired`
and the §5.5 E01 command with fresh output `runtime/persistent-m1/review-1/E01`.
`diff -qr` found no draft differences. All four case files agreed outside
elapsed time. Replaced the measurements and manifest with the verified rerun.
Other tests were running concurrently, so elapsed values do not establish
a throughput ranking. `python -m scripts.check_artifacts` passed again.
Next cumulative independent T09 and M1 reviews and the full regression and
milestone checks on the repaired candidate.

### T09 re-review · Arbitration across named outputs

Independent cumulative reviews at `fc3e34b` confirmed the first 11 issues
fixed. Reopened the gate for [I11, I12 and INT-09](reviews/findings.md).
`pytest tests/unit/test_shared_outputs.py -q --tb=short` first failed
10/11. Reversing the foreign-definition case to leave the verified alternative
available still failed the two negative cases. After normalizing the physical
drive identity all 11 passed. `pytest tests/unit/test_planner.py tests/unit/test_order_validation.py tests/unit/test_composition.py -q --tb=short`
passed 84. Ruff and diff checks passed. The concurrent 730-test invocation
started from `fc3e34b` and overlapped this work. Repeat it on a fixed commit.

A separate `PYTHONPATH=src:.:tests/unit uv run --offline --frozen python -B /private/tmp/bcfg.aE8HD1/m1_stress.py`
probe used a temporary synthetic native table with 24 required functions.
The last 15 had two alternatives, and the first and last shared an exclusive
output. The planner reached 10,000 nodes, retained 4,992 rejected branches,
blocked approval and serialized a 6,826,665-byte plan. Process high-water RSS
was 174 MiB through serialization. This is one observed point, not a peak
guarantee at 500 functions. Next repair the comparison and summary checks.

### M1 re-review · Reconstruct recorded artifacts

`pytest tests/acceptance/test_m1_pipeline.py -q --tb=short -k 'regenerated or retains_candidate'`
first failed 10/11. One altered coverage test initially failed closed for
noncanonical file formatting. Rewriting with canonical JSON and a final
newline exposed the missed coverage change as intended. The full group then
passed 11 after repair. `-k 'retains_candidate or falsified'` passed 13.
`python -m scripts.check_artifacts` reproduced the native draft and paired
cases from fresh fixtures and recompiled knowledge. The complete M1
acceptance file passed 36. Ruff check, format check (80 files) and diff
check passed. Next cumulative independent review and fresh M1 gate.

### T09 · Individual drive consistency after 7694a7b

The M1 integration review approved the archive. The T09 reviewer reproduced
[I13](reviews/findings.md) after verifying I01–12. The T09 gate stayed open.
`pytest tests/unit/test_shared_outputs.py -q --tb=short -k 'contradictory or disjoint or unverified_input'`
failed 7/10 before repair and passed all 10 afterward. The entire file passed
21. `pytest tests/unit/test_planner.py tests/unit/test_order_validation.py tests/unit/test_behavior.py tests/unit/test_composition.py -q --tb=short`
passed 109. Ruff lint, format (81 files), and diff check passed.
The preceding 752-test run overlapped the new work. Next re-review the
additional drive check, rerun all tests on the fixed commit and validate
the M1 gate before integration.

### 2026-12-15 · T09 and M1 verification

Both cumulative [reviews](reviews/findings.md) approved `f5b50ef` after
repairs. Clean HEAD before and after each invocation, no skips or expected
failures. The earlier M1 run begun at `7694a7b` crossed a commit boundary
and is excluded. On `f5b50ef` ran the following independently.

- `ruff check .`, `ruff format --check src synthetic evals tests` passed.
  `pytest tests -q --tb=short` passed 762 in 187.28 s.
- `pytest tests/unit tests/integration/test_xlsx_parser.py tests/integration/test_docx_parser.py tests/acceptance/test_m1_pipeline.py -q --tb=short`
  passed 642 in 146.31 s. `python -m scripts.check_artifacts` reproduced the
  paired smoke, scores, summary and native draft. `git diff --check` and
  `git diff --check 6df2fd4..HEAD` passed.
- `uv build --offline --wheel --out-dir "$out"`, `uv pip install --offline --target "$out/installed" --no-deps "$out"/*.whl`
  in a fresh temporary path, `uv pip check --offline` (25 installed packages)
  and a Python wheel inspection passed. The package excluded evals, gold and
  synthetic sources. Outside the checkout with PYTHONPATH=installed, ran
  `python -B -m busconfig.cli run` as above against E01, M35-r1, E19 and
  complete. Verified matching payload hashes and only complete eligible.
  `diff -qr "$out/E01" docs/examples/m1/E01` returned 0.

M1 meets §8 for the controlled native examples. Narrow positive orders
retain unknown applicability, and no test here proves production accuracy
or capacity. The smoke is too small to pick the retrieval default.
This session to this gate used approximately 2.3 elapsed hours of active
work including overlapping tests and about 0.45 h for T09 review/rework.
Prior implementation hours and human effort are unknown. Allow another
2–4 active hours for M2 including real CPU runs and review, subject to
measured packet latency. Next integrate locally and begin T10.1.

### Local M1 integration and T10.1 · Model client

Fast-forwarded `codex/t09-single-choice-planning` to local main at
`fe5552a46e4e2306670c5317699a0b20c6dfd8ed`. On clean main
`pytest tests/unit/test_planner.py tests/unit/test_order_validation.py tests/acceptance/test_m1_pipeline.py -q --tb=short`
passed 87 in 66.72 s. `python -m scripts.check_artifacts` and
`git diff --check` passed. Started `codex/t10-model-adapter` there.

`pytest tests/unit/test_model_contracts.py tests/integration/test_model_adapter.py -q --tb=short -x`
first failed on the missing module. With a scripted client and mock HTTP,
56 passed. Three new launcher/probe tests failed before implementation,
then 59 passed. The real backend warned about default cross-origin access.
The new `-k local_launcher` initially failed. Locked it to same origin
and disabled the UI. All 60 passed. `pytest tests/unit/test_settings.py tests/unit/test_identity_contracts.py tests/unit/test_behavior.py tests/acceptance/test_m1_pipeline.py -q --tb=short`
passed 132. Ruff lint, format check (88 files) and diff check passed.

The [local server and probe commands](model-endpoint.md) ran twice with
the hash-checked Qwen model. After the CORS change, the positive probe
returned true in 703.85 ms (59 calculated and reported input tokens,
13 output). An intentional local schema rejection after the real call
exhausted exactly one repair (129/12 tokens across two attempts).
The 0.1 s fault injection reached three real dispatches, two retries,
177 calculated inputs and unknown provider counts. Stopped both server
instances and confirmed clean exit. No inference quality claim here.
Next T10.2, evidence-bound adapters and missing-context handling.

### T10.2a · Extract and propose links

`pytest tests/unit/test_model_sources.py -q --tb=short -x` first failed
on missing adapters. All 24 then passed against native XLSX fixtures.
Adding `-k 'clue or hypothesis'` exposed a missing position clue from a
control description (1 failed, 2 passed). Included current control and loom
text in pair evidence and required the matching citation. All 27 passed.
The two T10 plan files passed 61 including E28. `pytest tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_identity_contracts.py tests/integration/test_native_demo.py -q --tb=short`
passed 136. Ruff check, format check (91 files) and diff check passed.
Repeated the M1 isolated wheel build/install and imported both packaged
prompts outside the checkout. They matched the source bytes (679 and 554
characters). Next T10.2b, whole-candidate comparison and split integrity.

### T10.2b · Validate complete comparisons

`pytest tests/unit/test_model_comparison.py tests/unit/test_model_contracts.py -q --tb=short -x`
first failed on the missing module. The next run exposed a test setup
error. E01 needed 11,684 scripted input bytes grouped and 8,843 for the
first part, so the default byte window blocked dispatch before the invalid
citation could be tested. Gave just the semantic tests a 32,000-byte
fixture budget. Kept the independent one-byte-over, small-window and
exhaustion tests. The two files passed 54. The four T10 files passed 110.
Repeated isolated wheel installation outside the repository with all three
prompt byte comparisons passing. `pytest tests/unit/test_preparation.py tests/unit/test_retrieval.py tests/unit/test_candidate_validation.py tests/unit/test_order_validation.py tests/unit/test_planner.py tests/acceptance/test_m1_pipeline.py -q --tb=short`
passed 215 in 84.21 s. Ruff lint, format (94 files) and diff checks passed.
Next T10.3, predeclare held development cases and run the actual local
comparison.

### T10.3a · Freeze the development targets before inference

[The comparison protocol](model-endpoint.md#development-comparison-protocol-v1)
and nine reference outcomes precede the measured run. Authored the
dispositions independently of any model result. The tail fixture adds a
10,000-character qualifier and exception in the original native logic cell.
`pytest tests/integration/test_model_comparison_report.py -q --tb=short -x`
initially failed on the missing input builder. After implementation it
passed 2. Corrected one ambiguous loop variable. Repeated the file (2 passed)
and `pytest tests/acceptance/test_anchor_integrity.py tests/integration/test_native_demo.py tests/unit/test_model_sources.py tests/unit/test_model_comparison.py -q --tb=short`
(144 passed). Ruff lint, format check (97 files) and diff check passed.
Regenerated knowledge and native evidence twice with equal identities.
M1 matched every predeclared selection and eligibility. Next T10.3b,
instrument and verify all arms including invalid replies and no-call cases.

### T10.3b · Paired runner and trace validation

Development targets pinned at `5798ccc`. `pytest tests/integration/test_model_comparison_report.py -q --tb=short -k manifest -x` failed
first on the missing runner. The first two manifest and offline tests
passed after implementation. A new cap test reproduced an unintended
increase for a custom 1,024-token setting. Reject a non-frozen HTTP
configuration before preflight. The coordinated tamper test first failed
on missing replay. The full file passed 23 after repair. Ruff removed two
unused imports and fixed import ordering. `pytest tests/unit/test_model_contracts.py tests/integration/test_model_adapter.py tests/unit/test_model_sources.py tests/unit/test_model_comparison.py tests/unit/test_identity_contracts.py tests/unit/test_settings.py tests/integration/test_native_demo.py -q --tb=short`
passed 223. Ruff check, format (99 files) and diff check passed.

`python -m evals.runners.compare_models --split dev --output /private/tmp/bcfg.aE8HD1/m2-offline1 --offline`
finished both nine-order controls with unchanged decisions. Zero disabled
calls. Seven scripted calls returned valid examples, two cases blocked
before dispatch. This run cannot satisfy the live gate. Next T10.3c,
run on a fixed commit with the actual local endpoint and retain all failures.

### T10.3c · First real comparison at 2fd23e9

With the documented launch and live variables, ran `/usr/bin/time -l uv run --offline --frozen python -m evals.runners.compare_models --split dev --output evals/reports/m2`
on clean `2fd23e9`. Exit 0 in 118.91 s. `validate_report(require_live=True)`
and `verify_replay` against the separate offline CLI output passed. The
runtime source digest also matched. Preserved the [first measurement](../evals/reports/m2-v1/observation.md)
under m2-v1. The server logged no truncation on any of eight completions,
including preflight. Ctrl-C reached both the time wrapper and server.
The wrapper returned 1 after a second interrupt and printed the RSS
statistics. `lsof -nP -iTCP:18193 -sTCP:LISTEN` showed no remaining listener.

Six live outputs failed semantic validation. One admitted, unreviewed
link was unsupported on an ambiguous order. All decisions were unchanged.
Keep these adverse results. Next reproduce the missing discriminating
evidence, harden proposal admission and rerun on the identical development
orders without changing any reference answers.

### T10.3d · Verify link preferences and version the prompts

First results retained at `09ce844`. `pytest tests/unit/test_model_sources.py -q --tb=short -k 'preference_needs or both_unresolved or ambiguous_device'`
first failed 4/6. Added a positive corroborating location to the existing
span control and exercised the former no-location input separately.
All 6 and then all 32 passed after fixing [M2-S01](reviews/findings.md).
`pytest tests/unit/test_model_comparison.py tests/unit/test_model_sources.py -q --tb=short -k 'response_slots or inventory_counts'`
failed 2 before adding trusted response reference groups and explicit
counts, then passed 2. All five T10 files passed 140. `pytest tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_preparation.py tests/unit/test_identity_contracts.py tests/integration/test_native_demo.py -q --tb=short`
passed 147. Lint, format (100 files), diff check and isolated wheel prompt
byte comparisons passed. The previous offline command to a fresh m2-offline2
path retained all decisions. Next repeat the live comparison under
[protocol v2](model-endpoint.md#development-comparison-protocol-v2).

### T10.3e · Repeat live M2 and verify measurements

Ran the identical three-arm CLI at clean `9cd6a22` after the versioned
change, with the same CPU, tokenizer and endpoint. Exit 0, 126.51 s for
the whole command. HTTP consumed 12,512 input and 1,449 output tokens in
7 calls. One response reached its output limit. All six complete responses
failed semantic checks. No final decision changed and none of eight
ineligible orders was accepted. The server exited 0 and its parent logged
a child RSS high-water mark of 883,482,624 bytes. Details and limitations
are in the [paired report](../evals/reports/m2-comparison.md). Direct
Python checks matched all 27 order/decision identities and frozen settings
against v1, verified the runner's reported source digest against its exact
tree, then matched the disabled/scripted records to a separate offline
capture. Keep optional inference disabled.

`pytest tests/integration/test_model_comparison_report.py -q --tb=short -k edited_m2_capture -x`
failed on the missing capture check. The expanded capture group passed 7.
`pytest tests/unit/test_model_contracts.py tests/integration/test_model_adapter.py -q --tb=short`
passed 64. `pytest tests/unit/test_model_comparison.py tests/unit/test_model_sources.py tests/integration/test_model_comparison_report.py -q --tb=short`
passed 83. `python -m scripts.check_artifacts` checked both M2 runs and
reproduced M1 and the offline M2 controls. Ruff lint, formatting and diff
checks passed. Next independent T10 and M2 reviews and full regression.

### T10 review repairs · Source corroboration (T10-R1/R2)

At `59b9115`, `pytest tests/unit/test_model_sources.py -k 'authority or replay or oversized_link' -q --tb=short` failed six regressions before the repair.
Then 6 and all 39 source cases passed. `pytest tests/unit/test_model_contracts.py tests/integration/test_model_adapter.py -q --tb=short tests/unit/test_model_sources.py tests/unit/test_model_comparison.py` passed 123.
`pytest tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_preparation.py tests/unit/test_identity_contracts.py tests/integration/test_native_demo.py -q --tb=short` passed 147. Ruff lint, format and diff checks passed. See the [review record](reviews/findings.md).
Next T10-R3 and independent cumulative review.

### T10 review repairs · Exclusion proof (T10-R3)

In an isolated `git archive 59b9115` with archive import paths and the
project virtual environment, Ruff lint and format passed. `python -B -m
pytest -p no:cacheprovider tests -q --tb=short` passed 909.
`python -B -m scripts.check_artifacts` and cumulative diff check passed.
These results describe the pre-repair candidate.

`pytest tests/unit/test_model_comparison.py -q --tb=short -k exclusions_need`
first failed 5, including dispatch with the sole passing E01 revision
omitted. A separate partial-family probe initially expected the error at
dispatch. The existing domain model already rejected an incomplete
inventory, so the test now checks that earlier failure. Seven focused
tests and all 26 comparison tests passed.
`pytest tests/unit/test_retrieval.py tests/unit/test_candidate_validation.py tests/unit/test_preparation.py -q --tb=short`
passed 128. Repeated the two T10.3e pytest commands (64 and 95 passed),
artifact replay and Ruff/diff checks. Next M2 result capture validation
and linked-order registry consistency.

### M2 review repairs · Registry and original issue inventory

`pytest tests/unit/test_model_sources.py -q --tb=short -k bound_registry`
first failed 2, reproducing a new preference with an empty registry and
a duplicated conflict after R1. Both passed after preserving the original
registry and replaying the resolver from source issues only. With the
additional linked-order variant, `pytest tests/unit/test_model_sources.py tests/unit/test_entity_linking.py -q --tb=short` passed 53, then 54 after adding planned-use scope. Ruff lint, formatting and diff check passed.
Next close M2-INT-01 and M2-INT-02 for evaluation integrity.

### M2 review repairs · Preserve adverse results and check telemetry

`pytest tests/integration/test_model_comparison_report.py -k 'paired_regressions or inconsistent_measurements' -q --tb=short`
first failed 20. All 20 passed after repair. The repeated two T10 groups
passed 64 and 117, followed by successful artifact replay, lint, format
and diff checks. Added an actual scripted retry and repair trace and
ran the same selection with `or real_client_retry` (21 passed), then the
complete report file (51 passed). See [M2-INT-01 and 02](reviews/findings.md).
Next align explicit function IDs and preserve non-scalar cell evidence.

### M2 review repairs · Explicit pins and typed native evidence

`pytest tests/unit/test_model_sources.py -k explicit_function_id -q --tb=short`
first failed 3/8. The shared explicit-ID predicate preserved M1 behavior.
Then 8 focused, 51 source and the T10-R1/R2 affected suite (147) passed.
`pytest tests/unit/test_model_sources.py -k 'typed_row or applicability_basis' -q --tb=short`
first failed 4. All 4, all 55 source tests and the same affected suite
plus `tests/integration/test_xlsx_parser.py` (200) passed after repair.
Lint, format and diff checks passed. The first T10 reviewer reported
R1–R3 but terminated before a final verdict. Integration requested changes
on INT-01–06. Repeat the whole feature review independently, the M1→M2
review and the full verification. Captures remain pinned to their actual
measurement revisions.

### T10 cumulative review · Native roles and context

Full check at clean `8e179c8` passed 958, both artifact replays, Ruff
and cumulative diff checks. Further independent probes found issues.
Reproduced in an isolated archive of the same commit using
`python -B -m pytest -p no:cacheprovider` with archived package imports.
The source selections `-k 'derived_fact or projected_location'`,
`-k non_order_role` and `-k double_edit` failed 7, 6 and 1.
`pytest tests/unit/test_model_sources.py -k multiline_cell -q --tb=short`
also failed. After fixing C01/C04/C05/C06, 15 focused and 70 source tests
passed. Repeated the affected 200-test suite above. Ruff lint, format and
diff checks passed. Next individual behavior comparisons and report integrity.

### T10 cumulative review · Independent failure attribution

In the isolated `8e179c8` archive,
`pytest tests/unit/test_model_comparison.py -q --tb=short -k 'joint_behavior_failure or native_dictionary_exclusion'`
failed twice. The first probe used the wrong definition handle, corrected
to the one for INK.2 before observing the missing rejection. After the
first repair 7 focused and 181 affected tests passed. A further
`-k local_steady_supply` probe showed that checking only claimed fields
allowed a different engineering failure to substitute for an actual
dictionary exclusion. Corrected the shared predicate and replayed the
entire inventory. `pytest tests/unit/test_model_comparison.py -k 'native_dictionary or joint_behavior_failure or exclusions_need or local_steady_supply' -q --tb=short`
passed 8. `pytest tests/unit/test_model_comparison.py tests/unit/test_candidate_validation.py tests/unit/test_behavior.py tests/unit/test_retrieval.py tests/unit/test_preparation.py -q --tb=short` passed 182.
Lint, formatting and diff checks passed. Next close C03 and INT-07.

### M2 cumulative review · Dispatch and reporting consistency

The `8e179c8` archive failed all nine
`pytest tests/integration/test_model_comparison_report.py -q --tb=short -k paired_capture_enforces`
regressions before repair. All 9 and the complete 60-test report file
then passed with Ruff lint, format and diff checks. No reference outcomes
or archived measurements changed. Next cumulative reviews and final M2
verification.

### T10 cumulative review · Joint pass and source vocabulary

At clean `e51dfd3`, the full suite passed 985, plus lint, formatting,
cumulative diff and artifact replay. Ran the same live three-arm command
as T10.3e with fresh output `/private/tmp/bcfg.aE8HD1/m2-live3`.
The CLI exited 0 after 172.45 s, the server shut down with exit 0 and
no listener. `validate_report(require_live=True)`, `code_hash()`,
`verify_replay` and pairwise `_stable` comparisons verified all 27 rows.
See [the post-review check](model-endpoint.md#t10-post-review-live-check).
Archived the exact three files as `evals/reports/m2-verification`.
The `-k 'edited_m2_capture and verification'` check first failed, then
all 7 capture-mutation cases passed after adding an independent pin.

On a fresh archive, `pytest tests/unit/test_model_comparison.py tests/integration/test_model_comparison_report.py -q --tb=short -k 'joint_behavior_pass or new_source_reports or joint_behavior_failure'`
initially failed 4/9. After C07 and C08, all 9 and then the two files
plus `tests/unit/test_behavior.py` (122) passed. Archive artifact replay
succeeded. Back in the checkout, repeated the 9 tests, then both
T10.3e groups (64 and 168), `python -m scripts.check_artifacts` for
all three captures, Ruff lint/format and diff checks. All passed.
Next repeat cumulative review and full regression on a clean commit.

### T10 and M2 · Local milestone gate

`fe5552a..afbb4d5` passed both independent cumulative reviews, including
the separate M1→M2 probes in [the findings](reviews/findings.md).
On the clean candidate, ran `ruff check .`, `ruff format --check src synthetic evals tests scripts`,
`pytest tests -q --tb=short` (994 passing in 210.31 s), `python -m scripts.check_artifacts`,
`git diff --check` and `git diff --check fe5552a..HEAD`. All passed.
Verified HEAD and the unmodified worktree before and after the run.

The [paired development report](../evals/reports/m2-comparison.md) and
[third capture](model-endpoint.md#t10-post-review-live-check) show no live
gain. The measured optional endpoint stays off. Three measurements use
the same nine cases. They provide boundary evidence only. The third
measurement used `e51dfd3`, with offline replay on the reviewed candidate.

Approximately 1.2 elapsed hours of active M2 work included about 0.75 h
of measurement-driven changes, review and rework. Human effort is unknown.
Allow 5–9 active hours for M3 including real transactions, application,
browser and workbook checks. Main uncertainties are review propagation,
worker recovery and the browser/office environment. Next fast-forward to
local main, verify and start T11.1.

### Local M2 integration and T11 scope

Fast-forwarded `codex/t10-model-adapter` to local main at
`ee40219eca97a5f96804ad8de23810132dca3e7e`. On clean main repeated both
T10.3e groups (64 + 168 passing), `python -m scripts.check_artifacts`
including the three live captures, Ruff lint, format and diff checks.
All passed. No remote action. T11 branches here. First pin the
PostgreSQL schema, project database roles and migration checksums.
Then implement locked writes and prove recovery, concurrent replacement,
generation changes and report isolation under design §14. Review, workflow
and export belong to T12–14.

### T11.1 · PostgreSQL identity and migration

Preflighted the project-only VM, checked Docker/Compose versions,
`docker compose --env-file .env.dev.local -f deploy/compose.dev.yaml up -d db`
and `ps` inside it, the two non-superuser logins and the disposable marker.
Matched both configuration digests to the checkout. Loopback inside the
host sandbox was denied, so the project database checks below ran with
approved access to the private tunnel. A first offline lock attempt in a
temporary copy lacked cached HTTPX metadata. Resolved the lock there and
cached the driver, then `uv add --offline "psycopg[binary]"` in the
checkout produced the identical metadata and lock (3.3.10). Documented
the repository protocol before service callers.

A fresh isolated schema first reported `42P01` when selecting from
`selection`. `pytest tests/integration/test_revision_repository.py -q --tb=short`
failed to import persistence. After implementation all 20 passed.
A bulk insert probe timed the final commit after inserting 40/200/500
synthetic catalog rows via `unnest` in one statement (1,200 padding
characters per configuration). The first shell wrapper missed the heredoc
terminator. Corrected and measured 0.0124/0.1358/0.9274 s. Checking touched
parents per statement plus a complete deferred check preserved all 20
tests. Repeating the probe took 0.0027/0.0031/0.0538 s. These single
measurements are diagnostic only.

Expanded the file to 23 passing tests including concurrency, rollback,
projection, both cross-order pointers with an existing approval and
immutable records. `busconfig db migrate` twice on the fresh application
database returned applied then current for `001_core.sql`,
`sha256:a1d381f19b345d30164848f243f8c9edee81a50f00e5691fde4c3d9c66591e76`.
`pytest tests/unit/test_settings.py tests/unit/test_identity_contracts.py tests/unit/test_selection_contracts.py tests/acceptance/test_m1_pipeline.py -q --tb=short` passed 151.
`uv build --offline --wheel --out-dir "$out"`, isolated
`uv pip install --offline --target "$out/installed" --no-deps "$out"/*.whl`,
`uv pip check --offline` (27 packages) and a wheel import outside the
checkout reproduced the checksum. No evaluation data was packaged.
Ruff lint/format and diff checks passed. Next T11.2.

### T11.2 · Atomic writes and idempotency

`pytest tests/integration/test_repository.py tests/integration/test_concurrency.py -q --tb=short`
failed on the missing records module, then `-k report` on the missing
repository. After implementation the first 11 passed. With two further
interleavings all 13 passed on real PostgreSQL. Distinct backend PIDs
met at a barrier. E30 produced one winner, one `STALE_REVISION` and
zero partial writes. Concurrent retries returned one result, a changed
request conflicted, a different order could commit, and an injected
audit failure rolled back the entire write. No sleeps or simulated DB.
`pytest tests/integration/test_revision_repository.py -q --tb=short`
passed 23 including E31/E35. `pytest tests/unit/test_identity_contracts.py tests/unit/test_selection_contracts.py tests/integration/test_knowledge_release.py -q --tb=short`
passed 113. Ruff lint, formatting and diff checks passed.
Next T11.3, including durable access to pinned evidence, E38 and E39.

### T11.3 · Generation and restart boundaries

`pytest tests/integration/test_repository.py tests/integration/test_concurrency.py -q --tb=short -k 'upload or late_worker or preserves_decision or native_proof or evidence_with'` failed nine times before implementation
(missing generation and evidence operations), then passed nine.
Applied the same component binding to M1 drafts and persisted proofs.
`pytest tests/integration/test_repository.py tests/integration/test_concurrency.py -q --tb=short` passed 22 and
`pytest tests/integration/test_revision_repository.py -q --tb=short` passed 23. On a second repository instance
reconstructed the complete signed case, M42-r2 including its historical
table, and conflicting E19. Each independent replay reproduced the
original validation report. E38/E39 also reject late generation changes,
preserve the original decision hash and retain historical results.
`busconfig db migrate` reported the current checksum. Ruff lint, format
and diff checks passed. `pytest tests/acceptance/test_m1_pipeline.py tests/unit/test_order_validation.py tests/integration/test_knowledge_release.py -q --tb=short`
passed 84. `python -m scripts.check_artifacts` replayed the recorded
baselines. Next cumulative T11 review, full verification and local gate.

### T11 review · Durable identities

Full local gate at clean `896444f` passed 1,039 tests plus artifact
replay, Ruff and cumulative diff checks. The first review identified
R01–04 but ended before a verdict. In an isolated archive with
`python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_persistent_identity.py`,
five new cases failed and same-content relocation passed. On the same
code `pytest tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py -q --tb=short -k 'stable_configuration_owner or duplicate_selection_key or position_of_a_configuration'` failed three more.

Added migration 002, preserving the applied 001 bytes.
`pytest tests/integration/test_persistent_identity.py tests/integration/test_revision_repository.py -q --tb=short` passed 32 then 37 after explicit
legacy upgrade, rollback, shared-subset and registration checks.
The T11 plan command passed 22.
`pytest tests/unit/test_identity_contracts.py tests/integration/test_knowledge_release.py tests/integration/test_native_demo.py -q --tb=short`
passed 111. Made the CLI error-redaction test inject a diagnostic to remove
the dependency on a particular unused local port. The separate
`-k database_diagnostic` test passed. Only that diagnostic uses simulated
connection failure. Corrected a blank line flagged by Ruff. Repeated `pytest tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py -q --tb=short` (59 passing) with a fresh schema
per live case and `busconfig db migrate` twice on the private application
database. Migration 002 was applied then current, SHA-256
`3aa946f8eb02cb4b6e585e464ecf9b5a87e22aecf22e57d409d77b8b68a8bd31`. The wheel check above also found both
checksums after installation. Ruff lint, format and diff checks passed.
Next a fresh cumulative feature review and full regression.

### T11 cumulative review · Active input context

Full local gate at clean `54a3011` passed 1,053 tests, artifact replay,
Ruff and cumulative diff checks. The second review confirmed C01–03,
suggested C04 and identified the missing check in C05. Reproduced eight
failures against a fresh archive via
`python -B -m pytest -p no:cacheprovider tests/integration/test_input_bindings.py -q --tb=short`.
On the same version `-k 'duplicate_configuration or published_rule'`
failed three more times. Migration 003 and independent context
reconstruction passed all 11, then 13 after adding backfill and
deferred rollback checks. The five database files listed in
[the operating guide](database.md) passed 73, including a simultaneous
upload and pointer change. Applied migration 003 to the project-only
development database and confirmed a repeat returned current on all
three. SHA-256 for 003 was `94c38fccf4554b5913f4c5bc29a73dd71602f360a8de10daf5ded1bcdae6c0d8`.
`pytest tests/unit/test_identity_contracts.py tests/integration/test_knowledge_release.py tests/unit/test_order_validation.py tests/unit/test_order_interpretation.py -q --tb=short`
passed 131.

In another check using the `54a3011` archive,
`-k native_input_requires` exposed the risk of omitting evidence on
a native order. Guarded that case while preserving non-native storage
examples. That test passed and the complete database command from
the guide passed 74. Ruff lint, formatting and diff checks passed.
Next repeat cumulative independent review and regression on a clean
commit.

### T11 cumulative review · Free-form metadata during upgrade

At clean `c114dc0`, 1,068 tests passed. Reproduced C06 on a fresh archive
with `python -B -m pytest -p no:cacheprovider tests/integration/test_input_bindings.py -q --tb=short -k 'opaque_baseline or upgrade_preserves_typed'`.
Two failed with PostgreSQL 22023 on abstract contexts and two passed on
typed baselines. The unreleased 003 must handle the earlier inputs before
the next migration can run. Adjusted that candidate directly. Preserved the
first trial installation in its own stopped volume and started a fresh one
with `docker compose -p busconfig-dev-v2 --env-file .env.dev.local -f deploy/compose.dev.yaml up -d --wait db`.
Neither recorded checksums nor old data were changed.

The same four tests passed, including metadata with similar header names.
The five-file command in [database.md](database.md) passed 78.
`busconfig db migrate` applied all three on the fresh volume, then
reported all current. Final 003 SHA-256 is `4b31ccf819cb1248ec32f7c9c9a67e610f88e84159fafc7b17b52610d9f29006`. Wheel installation
and checksum inspection passed. Ruff flagged I001 in the upgrade test.
`ruff check --fix tests/integration/test_input_bindings.py` separated the
imports. Lint, formatting and diff checks then passed.
Next repeat cumulative independent review and the clean feature gate.

### T11 · Verified for local integration

Independent cumulative approval covers `ee40219..2573b00`, including
the ten closed [findings](reviews/findings.md). At clean `2573b00`,
`ruff check .`, `ruff format --check src synthetic evals tests scripts`,
`pytest tests -q --tb=short` (1,072 passed), `python -m scripts.check_artifacts`,
`git diff --check` and `git diff --check ee40219..HEAD` passed. All database
checks ran on real PostgreSQL 16 with per-test schemas. No remote CI
or deployment was requested. Next fast-forward the documentation gate
and repeat the database checks on local main before T12.1.

### T11 local integration · T12.1 selection commands

Fast-forwarded `codex/t11-postgres-revisions` to local main `245046b`.
On that exact HEAD the five database files passed 78 tests, all three
migrations reported current, Ruff lint, format and diff checks passed,
and the working tree was clean. Created `codex/t12-human-review` there.

Plan the public service against native Mica inputs and PostgreSQL.
Preserve the source ledger, compare both dependency graphs and
independently revalidate every child. The command is authenticated at
the service boundary in T13. First prove the replacement, clearing,
wrong-owner, E10, untrusted-review, independent selection and replay
paths via `pytest tests/integration/test_review_service.py -q --tb=short`.
The first run failed to collect because `busconfig.review` did not exist.
After implementation 6 passed and one failed. The proposed SEND/PULSE
pair lacks the required shared-signal connection template on a standalone
order. The planner correctly reported RESOURCE_CONFLICT. Kept that rejection
and separated the M42-r2 historical case from a live change with a new
synthetic reviewed indicator rule. No reference outcomes changed.
`-k 'locally_valid or removed_parent or live_replacement or same_review'`
passed 4, then the full service file passed 10, including simultaneous
same-key writes. `pytest tests/unit/test_selection_contracts.py tests/unit/test_planner.py tests/unit/test_order_validation.py tests/unit/test_identity_contracts.py tests/integration/test_native_demo.py tests/integration/test_revision_repository.py tests/integration/test_input_bindings.py -q --tb=short`
passed 227. Ruff, formatting and diff checks passed. Next T12.2, evidence
clarifications, scoped manual verification and library gaps.

### T12.2 · Material evidence and invalidation

After `8b41c9c`, `pytest tests/integration/test_review_evidence.py -q --tb=short`
failed to import the planned clarification command. After implementation
7 failed and 4 passed. EvidencePacket had no representation of a reviewed
assertion or manual result as a check citation. Allowed only the
corresponding function, subject, fact and assertion set or the exact
check, configuration, scope, outcome and release. All 11 then passed.
`pytest tests/unit/test_review_values.py -q --tb=short` passed 8.
Two additional tests with `-k 'simultaneous_answers or pins_cannot'`
passed. Repeated the service, evidence and value files together, 31
passed. `pytest tests/unit/test_order_interpretation.py tests/unit/test_order_validation.py tests/unit/test_candidate_validation.py tests/unit/test_retrieval.py tests/unit/test_planner.py tests/unit/test_preparation.py tests/integration/test_native_demo.py tests/integration/test_input_bindings.py -q --tb=short`
passed 275. Ruff, formatting and diff checks passed. The E10 removal
case also ran in the service suite. The approval-specific E33 case
requires T12.3 next. No approval feature is claimed at this point.

### T12.3 · Transactional approval

After `f2a4f89`, `pytest tests/integration/test_review_approval.py -q --tb=short`
failed to collect without ApproveDecisionCommand. All 16 initial cases then
passed on PostgreSQL. The upload and approval interleavings use real
connections and explicit synchronization in each direction. A second
report between verification and lock acquisition, a failed audit write,
a manufactured eligibility result and an unrecorded choice all failed
closed. Wrapped two long SQL lines after Ruff E501. `-k 'storage_examples or manual_approval or new_report'`
passed 3 more. The four-file [review suite](review-transitions.md)
passed 50 and the five-file [persistence suite](database.md) passed 78.
Ruff lint, formatting and diff checks passed. Next run the complete clean
gate and independent review against the full feature.

### T12 independent findings · Preflight and exact parent replay

Clean `2c7043f` passed Ruff, format, `pytest tests -q --tb=short`
(1,122), `python -m scripts.check_artifacts` and the cumulative
diff check. Independent review reproduced R01–04 but ended before a
verdict. See [findings](reviews/findings.md) for the evidence including
a fifth local finding. In a separate `git archive 2c7043f`, the regression
file `tests/integration/test_review_preconditions.py` failed 8 cases
with `python -B -m pytest -p no:cacheprovider -q --tb=short` and one
each as added with `-k entire_generation` and `-k change_parent_knowledge`.
The latter two permitted an approval despite an unintended change in
the native source or knowledge release.

After the repairs, `pytest tests/integration/test_review_preconditions.py -q --tb=short`
passed 10. Repeated the four T12.3 files (50 passed).
`pytest tests/unit/test_entity_linking.py tests/unit/test_order_interpretation.py tests/unit/test_order_validation.py tests/unit/test_preparation.py -q --tb=short`
passed 84. All five persistence files (78), Ruff lint and formatting
and diff checks passed. Used the same locked environment and disposable
PostgreSQL database. Next, rerun the full gate and obtain a new independent
verdict on the entire T12 diff. No integration yet.

### T12 · Cumulative review corrections

A new independent reviewer confirmed R01–05 on `a1b3802` and requested
changes for [C01–03](reviews/findings.md). This clean candidate passed
`pytest tests -q --tb=short` (1,132), Ruff, formatting, diff and artifact
replay. It did not pass the independent gate. Used `git archive a1b3802`
with the locked interpreter, `PYTHONPATH` pointing at the archive
and `python -B -m pytest -p no:cacheprovider -q --tb=short` in isolated
PostgreSQL schemas.

- `test_review_preconditions.py -k current_binding` initially failed two
  of six, the logic exclusion and the pin assertion link. All six then
  passed, the other 60 T12 tests and 162 related cases passed on the
  connection correction alone.
- `test_review_service.py -k non_dependency` lost LIGHT.1 and
  `test_review_preconditions.py -k order_wide_parse` accepted a gap on
  incomplete materials. Each failed first. Replayed actual rule effects
  as well as dependency edges in the impact. Shared the complete source
  check between service and planner. `-k 'gap or non_dependency or conditional'`
  on review service, preconditions and evidence passed all six selected cases.
- With all three changes together the five-file
  [review suite](review-transitions.md) passed 68. `pytest tests/unit/test_entity_linking.py tests/unit/test_order_interpretation.py tests/unit/test_order_validation.py tests/unit/test_preparation.py tests/integration/test_native_demo.py tests/acceptance/test_m1_pipeline.py tests/unit/test_planner.py tests/unit/test_rules.py tests/unit/test_composition.py -q --tb=short`
  passed 259. Compared all eight changed source and test files with
  the tested archive using `cmp`. Both Ruff commands and diff checks passed.

A separate live database journey on the same combined sources alternated
INK.2 and WAX.1 sixteen times, reopened the repository after every write,
compared preview with actual impact six times and approved the final
revision. The first and last preview took 1.246 and 2.735 seconds. The
last write took 2.620 seconds and approval 2.056 seconds during other tests.
These timings measure local service latency. Human effort was not measured.
A second 16-edit run compared the same history using fresh connections,
one shared read connection twice and fresh connections again. Replay took
1.157, 0.657, 0.597 and 1.296 seconds respectively with equal verified
hashes. Test and implement read connection reuse for the T13 worker and
UI paths, retaining all evidence checks.

Next, repeat the full gate and request a new verdict on the exact
candidate before merging into local main.

### T12 · Verified for local integration

Independent cumulative approval covers `245046b..00a196a`, including
eight closed [findings](reviews/findings.md). On clean `00a196a`,
`ruff check .`, `ruff format --check src synthetic evals tests scripts`,
`pytest tests -q --tb=short` (1,140 passed), `python -m scripts.check_artifacts`,
`git diff --check` and `git diff --check 245046b..HEAD` passed.
The review flow used actual isolated PostgreSQL transactions. Browser
and HTTP authorization remain in T13 and workbook generation in T14.
No remote CI or release. Next fast-forward the documentation gate and
repeat the review checks on local main before T13.1.

### T12 integration and T13.1 prerequisite · One history connection

Advanced local main from `245046b` to `fac20a2` by fast-forward.
Confirmed the SHA, migration status, Ruff, formatting, clean status and
`git diff --check`. Repeated the five-file T12 suite against PostgreSQL
on main (68 passed). No remote changes. Started
`codex/t13-durable-review-app` from this verified commit.

T13 targets durable re-entry, authenticated HTTP commands and the
browser flow. Enqueue and publish against the same pinned source and
knowledge. Keep the reviewed work visible after failed execution.
Implement workbook contents in T14. Before worker integration address
the measured T12-C04 handoff.

During the prior gate a separate archive of `00a196a` needed 13 database
connections for one replay of four changes and a fact correction.
A one-connection experiment passed the same test. Repeated on the T13
branch, `pytest tests/integration/test_review_reads.py -q --tb=short`
initially reported two failures, 13 connections and no history context.
Readers now share one read-only repeatable-read snapshot
per history replay, including event, parent, source, context and knowledge
retrieval. All hash and domain checks remain active. A concurrent writer
can advance the order while an existing reader retains the original
history. The same test file passed both cases. The T12 and T11
suites below also passed, with Ruff, formatting and whitespace clean.

```bash
uv run --offline --frozen pytest tests/integration/test_review_reads.py -q --tb=short  # 2 passed
uv run --offline --frozen pytest tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/unit/test_review_values.py tests/integration/test_review_preconditions.py -q --tb=short  # 68 passed
uv run --offline --frozen pytest tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py -q --tb=short  # 78 passed
```

All checks used disposable schemas for database operations. Next T13.1 durable worker.

### T13.1 · Worker, checkpoints and CLI

Started from `9d1f54d` on the T13 branch. Before the branch change, an
isolated export of the T12 code exercised claims and the real database.
Four process tests initially failed because the stage methods did not
exist. Four later tests caught the missing CLI and an unhandled worker
exception. Five further adversarial cases reproduced disclosure of the
private token, invalid bounds, unsafe failure details, weak checkpoint
binding and incomplete stage fields. The updated five passed in their
isolated schema. On the branch the workflow file started with an
import error for the missing workflow module.

The worker reopens pinned bytes and verifies material and reviewer
evidence before reuse. Migration 004 adds durable attempts and a
transactional tie between the exact run, order, generation, knowledge
and decision event. Tested a two-connection race, late and cancelled
responses, three expiries, disk failure, interrupted clarification,
reviewed re-entry and a forced loss of the last lease inside publication.
The CLI exercise started three new Python processes using the same
disposable database schema and artifact directory. The first committed
INGEST. The second resumed from ASSESS and reached SUCCEEDED. The third
reported IDLE. The order had one creation event and one run event.
See [operator steps](api.md). Three additional tests initially failed for the missing model settings argument.
Pinned a single optional comparison to the effective HTTP model profile.
An actual loopback 503 at preflight recorded MODEL_UNAVAILABLE with zero
inference calls and the independently validated LEVEL-A.1 selection.
Cancellation while the server held the HTTP request discarded the late
response. A worker profile change made no request. This tests failure
handling. The real model quality evidence remains the M2 report.

```bash
uv run --offline --frozen pytest tests/integration/test_workflow_api.py -q --tb=short  # 23 passed
uv run --offline --frozen pytest tests/integration/test_native_demo.py tests/integration/test_review_reads.py tests/integration/test_revision_repository.py tests/integration/test_input_bindings.py tests/integration/test_concurrency.py tests/integration/test_review_service.py tests/integration/test_review_approval.py -q --tb=short  # 124 passed
uv run --offline --frozen pytest tests/integration/test_worker_advice.py -q --tb=short  # 3 passed
uv run --offline --frozen pytest tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py tests/integration/test_revision_repository.py tests/integration/test_input_bindings.py -q --tb=short  # 139 passed
uv run --offline --frozen pytest tests/integration/test_workflow_api.py -q --tb=short -k 'worker_cli_resumes or crash_after_stage or cancel_prevents_commit'  # 3 passed
```

The 23 stage tests passed both before and after advisory integration.
The last three also passed with explicit checks on the selection and
report after CLI restart. Fixed an import order and a long docstring.
Ruff, format and whitespace checks passed. Migration 004 has only run
in disposable schemas at this stage. Next T13.2 authenticated API.

### T13.2 · HTTP boundary and access

After `e98c014`, added the plan's API dependencies and a development
browser driver using the offline cache. No change to existing direct
requirements. The frozen lock matched the prior isolated dependency
trial. Changed the server command to use a factory with no forwarded
identity, WebSocket or access-log handling. This allows importing test
routes without reading operational credentials.

```bash
export UV_OFFLINE=1
uv add --no-sync fastapi "uvicorn[standard]" jinja2 python-multipart && uv add --no-sync --dev pytest-playwright
uv sync --frozen
```

The HTTP tests first failed collection on the missing API package.
Nine initial tests passed over a real loopback Uvicorn socket with
disposable PostgreSQL schemas. The setup test then failed collection
on the missing access-file generator. Added an exclusive owner-only
file and checked that retries preserve existing content. Exercised
the application factory, spoofed role headers, origin and CSRF checks,
expiry and logout, duplicate keys and streaming limits.


```bash
uv run --offline --frozen pytest tests/integration/test_auth.py tests/unit/test_local_access.py -q --tb=short -k 'application_factory or owner_only'  # 2 passed
uv run --offline --frozen pytest tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py -q --tb=short  # 11 passed
uv run --offline --frozen pytest tests/unit/test_settings.py tests/integration/test_repository.py tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py -q --tb=short  # 66 passed
```

Ruff, formatting and diff checks passed. The authorization middleware
already rejects the planned privileged routes. Recheck those operations
against actual records once the handlers exist. Next T13.2 source and
knowledge imports, followed by run, review and export requests.

### T13.2 · Intake, knowledge review and run status

Started at `feebc15`. Five HTTP cases returned 404 before the handlers
existed. Implemented multipart preflight, private storage, immutable
mapping receipts, explicit knowledge binding, reviewed publication,
enqueue, cancel and status routes. The first five passed. Of five
extra scenarios, three passed and two exposed a missing contents
view and malformed document bytes admitted as a blocked knowledge
draft when the declared hash matched. Added pre-compilation archive
checks and a read-only, hash-verified detail view. Both focused cases
passed. Tested two simultaneous clients with one resulting upload and
one run, a forced rollback after knowledge insertion, historic M42-r2
scope and selection, explicit full replacement and byte tampering.


```bash
uv run --offline --frozen pytest tests/integration/test_http_api.py -q --tb=short -k 'knowledge_review or knowledge_archive'  # 2 passed
uv run --offline --frozen pytest tests/integration/test_http_api.py -q --tb=short  # 10 passed
uv run --offline --frozen pytest tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/integration/test_workflow_api.py tests/integration/test_native_demo.py tests/integration/test_knowledge_release.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py -q --tb=short  # 152 passed
```

Ruff, formatting and whitespace checks passed. Next T13.2 review,
approval and export HTTP commands with exact version checks.

### T13.2 · HTTP review commands and export admission

Started at `2b09a49`. Eight initial review tests (array_selection_rejected, stale_edit, clarify_and_approve) failed on missing decision routes. Added consistent, verified artifact projections and reuse of T12 commands. Twelve initial review HTTP cases passed, then two additional demand and typed fact cases. Two export admission tests failed with missing routes, then passed. Concurrent retries with the same request identity created one queued job. Superseding the decision blocked a fresh current export while still allowing an explicitly historical approved job. Pending downloads are denied. Actual workbook publication and downloads remain planned for T14.


```bash
uv run --offline --frozen pytest tests/integration/test_review_http.py -q --tb=short -k 'explicit_demand or fact_false'  # 2 passed
uv run --offline --frozen pytest tests/integration/test_export_api.py -q --tb=short  # 2 passed
uv run --offline --frozen pytest tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py -q --tb=short  # 63 passed
uv run --offline --frozen pytest tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/unit/test_review_values.py tests/integration/test_review_preconditions.py tests/integration/test_review_reads.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py -q --tb=short  # 102 passed
```

Ruff, format, whitespace passed. Next T13.3 live review pages and browser acceptance.

### T13.3 · Local review application and browser acceptance

Base `213afbf` on `codex/t13-durable-review-app`. Built the local
[review flow](review-demo.md) and inspected [11 captures](examples/ui/README.md).
No external web resources or live inference are needed. The first
keyboard test could not find 访问令牌. Early runs also exposed the missing
stylesheet, ambiguous knowledge selector, clipped second candidate at
320 px and focus after Escape. Added explicit labels and focus return,
then inspected 320, 768, 1024 and 1440 px. Two additional tests reproduced
opening an obsolete revision and losing a confirmed action's reply.
Now an order opens only its current generation, and retry uses the
original key. Demo construction and distinct presentations of zero
and string zero initially failed. Both are covered in the passing run.

Local PostgreSQL, Chrome 158 and real Uvicorn. Used the evidence
directory setting documented in the walkthrough for the browser suite.

```bash
uv run --offline --frozen pytest tests/browser/test_other_review_paths.py -q --tb=short -k 'upload_leaves or retry_after_lost'  # 2 passed
uv run --offline --frozen pytest tests/integration/test_review_demo.py tests/unit/test_ui_values.py -q --tb=short  # 3 passed
uv run --offline --frozen pytest tests/browser -q --tb=short -s  # 10 passed
uv run --offline --frozen pytest tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py tests/integration/test_review_demo.py tests/unit/test_ui_values.py -q --tb=short  # 66 passed
uv run --offline --frozen pytest tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/integration/test_review_preconditions.py tests/integration/test_review_reads.py tests/integration/test_native_demo.py -q --tb=short  # 104 passed
uv run --offline --frozen python -m synthetic.renderers.review --output runtime/persistent-m3/ui
uv build --offline --wheel --out-dir /private/tmp/bcfg.aE8HD1/wheel-t13
node --check src/busconfig/ui/assets/app.js && node --check src/busconfig/ui/assets/inputs.js
uv run --offline --frozen ruff check . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
```

The final three suites ran in order, 110.72 s, 233.97 s and
331.07 s. JavaScript syntax, Ruff, format and patch checks passed.
Compiled all 14 templates. An isolated Python import from the
extracted wheel (`uv run --offline --frozen python -I -`) verified
the 21 UI files byte for byte, 14 templates and six SQL migrations.

Next on the same branch, address R01–10 from the independent review
of the worker and HTTP implementation. The first twelve probes against
the fixed archive failed, including a sorting error when both concurrent
requests returned 200. Correct that test and verify the fixes before
the cumulative review and integration gate. T14 rendering remains open.

### T13 · First independent review and recovery checks

Worker and HTTP candidate `fac20a2..213afbf`, UI `b13835a`.
The reviewer requested changes. See [R01–10](reviews/findings.md)
for locations and scope. I confirmed concurrent cancel returned two
successes, HTTP replay depended on deployment defaults, a repeated
import inherited a reviewer, and worker termination appeared idle.
I confirmed the same release or document set could displace a correction
or its pending recovery. After correcting the concurrent probe to sort
by status, 13/13 failed before repair. All now pass.

The second 10 probes failed before repair. Two of them initially failed
inside the test because the edited preparation hash was stale. I supplied
complete alternate computations under the same lease, observed all four
bad stage outputs accepted (`-k foreign_stage`) and now verify all four
are refused. Additional failures covered gap confirmation, external IDs
and damaged workbook bytes. Path codec tests initially failed import.
A running browser process encountered a new template before its new
filter was loaded. A fresh process passed the entire import flow.
Two more real browser tests open a slash and Unicode function and commit
an eligible `WAX+1` configuration through preview and confirmation.

On reviewing §5.5 I also corrected the worker and migration command
exit statuses. Six checks failed with 1 or 2 for operational failures.
They now require 3 for operational failure, 2 for invalid settings,
and sensitive connection details are excluded from both output streams.
Focused commands and final individual outcomes follow.

```bash
uv run --offline --frozen pytest tests/integration/test_workflow_consistency.py -q --tb=short  # 13 passed
uv run --offline --frozen pytest tests/integration/test_workflow_evidence.py -q --tb=short  # 10 passed
uv run --offline --frozen pytest tests/unit/test_function_routes.py -q --tb=short  # 24 passed
uv run --offline --frozen pytest tests/browser/test_review_flow.py -q --tb=short -k browser_from_empty  # 1 passed
uv run --offline --frozen pytest tests/integration/test_revision_repository.py tests/integration/test_workflow_consistency.py -q --tb=short -k 'database_diagnostic or worker_reports_preclaim'  # 6 passed
uv run --offline --frozen pytest tests/browser/test_review_flow.py -q --tb=short -k 'external_function or external_choice'  # 2 passed
```

An intermediate feature invocation passed 123 cases in 499.65 s.
The subsequent regression command included a duplicate launcher
inside the pytest arguments and exited 4 at argument parsing.
That command provided no regression evidence. The following rerun
uses the final worker statuses, both additional browser flows and
one launcher per suite.

### T13 · Corrected worker and HTTP gate

The corrected final commands on the R01–10 changes after `b13835a`
ran in order against disposable local schemas.

```bash
uv run --offline --frozen pytest tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py tests/integration/test_review_demo.py tests/unit/test_ui_values.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/unit/test_function_routes.py tests/browser -q --tb=short  # 125 passed
uv run --offline --frozen pytest tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/integration/test_review_preconditions.py tests/integration/test_review_reads.py tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py -q --tb=short  # 141 passed
uv run --offline --frozen ruff check . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
node --check src/busconfig/ui/assets/app.js && node --check src/busconfig/ui/assets/inputs.js && uv run --offline --frozen python -c 'from busconfig.ui.routes import _TEMPLATES as t;print(len([t.get_template(x) for x in t.list_templates()]),"templates")'
```

The complete feature ran in 581.70 s. Persistence and review ran
in 389.81 s. No skips. Checks include the preclaim failures, same
key across two concurrent runs, immutable parents, original file
recovery, real browser choices and the changed migration exit code.
All syntax, template, Ruff and patch checks passed. R01–10 are
FIXED_AND_VERIFIED locally. Re-review against the final candidate
is still required. The parallel inspection of the original UI
requested changes for U01–08. Next incorporate the reproduced UI
and typed answer repairs from an isolated local copy, review the
cumulative feature, then run the full gate before integration.

### T13 · Restart outside the source environment

The native review example under `runtime/persistent-m3/ui` is the only
input. An isolated Python 3.12.1 environment under a temporary directory
received the wheel and runtime dependencies only. Resolving the exported
requirements offline with `uv pip install --require-hashes` needed
uncached registry metadata. Synchronizing directly from the frozen lock
worked without fetching anything.

```bash
out=/private/tmp/bcfg.aE8HD1/wheel-recovered
uv build --offline --wheel --out-dir "$out"
UV_PROJECT_ENVIRONMENT="$out/local" uv sync --offline --frozen --no-dev --no-install-project
uv pip install --python "$out/local/bin/python" --offline --no-deps "$out"/*.whl
uv pip check --offline --python "$out/local/bin/python"
PYTHONPATH="$PWD" uv run --offline --frozen python -B "$out/client.py"
```

The installed runtime loaded 14 templates and six migrations. All 33
installed packages were compatible. The temporary client used
`tests.postgres.isolated_schema(apply=False)` and `tests.http_cases`
as an external driver. Each server or worker ran the installed
interpreter with `-I` outside the checkout. A temporary bootstrap injected
the guarded schema into `Database.from_env`. It verified that the runtime
could not import `tests`, `synthetic` or `evals`. Files under `$out` are
local probes. See [the walkthrough](review-demo.md) for durable inputs
and commands.

The migrated schema started empty. Four successive Uvicorn processes
used the same private store. After release review, upload and enqueue,
the first worker process finished INGEST. The next API rejected the
old cookie, returned the original run on replay and showed one attempt.
A fresh worker process drained ASSESS, PLAN and VALIDATE. Run
`RUN-64f92616d078495b9e3736a2faf65605` reached WAITING_REVIEW, each
stage on attempt 1. A third API previewed and applied `F-TAG = INK.2`,
approved the child and accepted a pinned export request. The fourth
replayed all three operations with the same keys. Two revisions, the
same approval, one export ID and a 409 on premature download were
confirmed. This check covers queue admission. T14 owns file publication.

### T13 · Scoped function evidence, form recovery and numeric fidelity

The UI review on `213afbf..b13835a` requested changes. The worker
and HTTP repairs are in `d0d2337`. The independent [findings](reviews/findings.md)
and the browser regressions cover U01–08. Work is on
`codex/t13-durable-review-app` with only synthetic files. A separate
temporary archive of `b13835a` used the current worker and API changes
to allow isolated UI development while the earlier checks ran.

With the repository interpreter, `-B -m pytest -p no:cacheprovider -q --tb=short`
and the temporary sources first on the import path, the first recovery
probes failed. I corrected a Playwright event waiter and a field label.
The following subsets reproduced a wrong decimal approval, rounded
integer, missing enum array support, unavailable approval retry and
a stale approval action. One integer control passed. The corrected
browser files then passed 16 tests in 167.43 s. An extra range and
nested-number test passed separately. The Mica profile has no interval
property, so this last test uses the shipped serializer and the Python
validator with a synthetic field definition.

```text
tests/browser/test_recovery.py
tests/browser/test_typed_answers.py tests/browser/test_recovery.py -k 'sequence_numbers or one_of or (lost_reply_followed and approve)'
tests/browser/test_recovery.py -k competing_approvals
tests/browser/test_typed_answers.py tests/browser/test_recovery.py
tests/browser/test_typed_answers.py -k range_and_nested
```

The final working tree adds explicit status feedback and records
[screen evidence](examples/ui/README.md). The following checks used
the dedicated test database, per-test schemas, local HTTP and fresh
Chrome contexts. The optional `BUSCONFIG_UI_EVIDENCE_DIR` pointed
to a temporary private directory.

```bash
uv run --offline --frozen pytest tests/browser/test_typed_answers.py tests/browser/test_recovery.py -q --tb=short  # 17 passed
```

The 17 focused checks ran in 180.48 s, followed by the full feature
and affected suites.

```bash
uv run --offline --frozen pytest tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py tests/integration/test_review_demo.py tests/unit/test_ui_values.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/unit/test_function_routes.py tests/browser -q --tb=short -s  # 142 passed
uv run --offline --frozen pytest tests/integration/test_review_reads.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/unit/test_candidate_validation.py tests/unit/test_retrieval.py -q --tb=short  # 151 passed
uv run --offline --frozen ruff check . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
node --check src/busconfig/ui/assets/app.js && node --check src/busconfig/ui/assets/inputs.js && uv run --offline --frozen python -c 'from busconfig.ui.routes import _TEMPLATES as t;print(len([t.get_template(x) for x in t.list_templates()]),"templates")'
```

The feature and affected suites ran in 685.91 and 143.94 s.
The typed values reached the stored review and blocked or allowed
actual approvals as expected. Busy retries recovered one committed
change or approval. A new session preserved inputs and renewed CSRF
for the same local identity only. The old decision and generation
remained mandatory. Checks also exercised the scoped evidence and
two forms of historical run. No skips. Ruff, format, patch, both
JavaScript checks and all 14 template loads passed. U01–08 are
FIXED_AND_VERIFIED locally. Next verify the exact UI correction with
the original reviewer and independently review the full T13 range.
Local integration and full regression are pending.

### T13 · Cumulative corrections and execution compatibility

The full pre-correction gate at `aee30a0` passed 1,285 tests in
1,493.26 seconds, lint, format, patch and artifact replay. Both
independent [reviews](reviews/findings.md) requested further changes.
The UI reviewer also verified U01–08 on that commit. The main working
tree remained unchanged during that run. Parallel work used separate
`git archive` trees. The C07 implementer owned only the worker files
`jobs`, `records`, `runner`, `stages` and the version test. I inspected
the diff before copying, rechecked all five with the other corrections
and verified 278 file hashes under src, tests, scripts, synthetic and
evals against the tested archive.

For each archive I set `PYTHONPATH=$PWD/src:$PWD:$PWD/tests/unit` and
used the checkout's interpreter with `-B -m pytest -p no:cacheprovider
-q --tb=short`. Only the marked test database, private blob directories,
loopback HTTP and disposable Chrome profiles were used. Subsets below
also used `-s` for unbuffered evidence.

- `tests/browser/test_exclusion_trace.py` reproduced two inaccessible
  check trails. Two session tests in `test_recovery.py` failed on U09
  and U10. All four passed after the changes.
- `tests/integration/test_http_boundary.py tests/integration/test_review_http.py
  tests/browser/test_recovery.py -k 'never_rounds or duplicate_keys_actor or
  (competing_approvals and True) or superseded_validation'` initially had
  four failures. Three passed after repair. A new JavaScript scope error
  caused one failure and a teardown error. Compare keys from the recorded
  transaction instead. Both competing approval variants passed on rerun.
- `tests/browser/test_review_eligibility.py` failed twice. The first
  recovery probe accidentally targeted a different owner's Socket and
  stopped at INVALID_FACT. After scoping the probe to F-TAG,
  `tests/integration/test_resume_clarification.py tests/browser/test_pending_review.py`
  on the untouched baseline had three failures at the actual missing
  receipt and browser affordance. All five passed after repair. The
  [new screen](examples/ui/pending.png) shows generation 2, accepted
  reason, details, explicit recovery and a disabled ordinary run.
- `tests/integration/test_worker_versions.py` initially accepted
  mismatched row limits and validation versions. Five additional drift
  cases failed. Relabeling a truncated trace revealed the need to check
  each search pass. The final eight passed in 31.29 s and 28 workflow
  and evidence cases in 128.31 s in the worker archive. This supplements
  the integrated checks below.
- The final isolated target group
  `tests/browser/test_exclusion_trace.py tests/integration/test_review_http.py -k 'exclusion_evidence or manual_check_is_scoped or demand_preserves or clarify_and_approve'`
  passed seven cases in 67.26 s. The repeated manual and false demand
  answers used the original command and key internally and created only
  one child each.

### T13 · Upgrade and API process interruption

I built two runtime wheels from the before and after exports, each
with a fresh venv and 33 compatible packages. Both loaded 14 templates
and six migrations. Their isolated interpreters could import none
of tests, evals and synthetic. Commands from each corresponding source
tree, with separate temporary `out` paths and the offline UV cache

```bash
uv build --offline --wheel --out-dir "$out"
UV_PROJECT_ENVIRONMENT="$out/local" uv sync --offline --frozen --no-dev --no-install-project
uv pip install --python "$out/local/bin/python" --offline --no-deps "$out"/*.whl
uv pip check --python "$out/local/bin/python" --offline
```

The temporary client ran from the checkout with
`PYTHONPATH="$PWD" uv run --offline --frozen python -B /private/tmp/bcfg.aE8HD1/wheel-v1/client.py`.
It used the guarded schema injection described above and the native
review-missing example. It ran six separate API processes and isolated
workers with `-I`. The completed v1 receipt survived the upgrade.
A second v1 run stopped after INGEST. The v2 worker exited 3 with
VERSION_MISMATCH, without a new attempt or decision. A new hybrid run
completed. The disposable API process exited 43 at an injected exit
immediately before recomputation after the durable answer. A fresh
process recovered the recorded Socket input and produced a single
F-TAG = INK.1 child. The first probe compared the entire HTTP receipt
to the smaller approval record. I corrected that assertion to check
the generation and affected ID fields separately. A complete second
rehearsal passed, including replay from another fresh process. Approval
for `0de7b673-66c3-4e6a-99db-11fb8d3114f1` remained current with
three total decisions. Temporary test state was discarded.

### T13 · Integrated repair checks

On the local feature branch, the focused repair suite passed in
258.97 seconds and both JavaScript module checks, all 14 templates,
Ruff lint, format and patch checks passed.


```bash
uv run --offline --frozen pytest tests/integration/test_resume_clarification.py tests/integration/test_worker_versions.py tests/integration/test_http_boundary.py tests/integration/test_review_http.py::test_clarification_never_rounds_original_numbers tests/browser/test_exclusion_trace.py tests/browser/test_pending_review.py tests/browser/test_review_eligibility.py tests/browser/test_recovery.py -q --tb=short  # 34 passed
uv run --offline --frozen ruff check . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
node --check src/busconfig/ui/assets/app.js && node --check src/busconfig/ui/assets/inputs.js && uv run --offline --frozen python -c 'from busconfig.ui.routes import _TEMPLATES as t;print(len([t.get_template(x) for x in t.list_templates()]),"templates")'
```


A temporary projection audit (`PYTHONPATH=$PWD uv run --offline --frozen
python -B /private/tmp/bcfg.aE8HD1/probe-controls.py`) considered all 20 native development
examples and 100 function views. All 278 original candidate checks
were reachable. The issues cited 59 checks, none inaccessible. There
were 61 offered fields. Replaying the 55 that had an existing non-null,
valid value preserved the field, source and owner. The others are
covered separately by the missing or invalid input tests. This field
audit used the unmodified demo signal context, without the manual
fixture's reduced signal list. There were 258 valid local file links
in 27 tracked Markdown documents and no forbidden imports in 97
runtime files in a separate AST audit.

### T13 · Evidence and Linux runtime checks

A supplementary synthetic API driver ran with
`PYTHONPATH="$PWD" uv run --offline --frozen python -B /private/tmp/bcfg.aE8HD1/review-probe.py`.
The five isolated order histories covered choice, manual verification,
fact, gap and negative demand. The first three allowed approval. The
last two stayed unapproved. Eight explicitly labeled requests matched
their individual queued receipts and the recorded review hashes
replayed. A temporary reference inventory over those five snapshots
and the 20 native examples checked 1,509 references
in evidence ID and source assertion lists, counting each ID once per case. Review requests and the
aggregate review digest accounted for the extra reviewed references.
There were no unaccounted references or conflicting definitions for
shared plan and validation issue IDs. T14 still needs the actual
renderer, independent reload and publication tests.

For a runtime feasibility check, used
`uv export --offline --frozen --no-dev --no-emit-project --no-hashes --no-header --no-annotate`
to select runtime versions, then verified the individual files against
the SHA-256 and length in `uv.lock`. Of 32 public CPython 3.12 Linux
AMD64 packages, five connections initially failed and four timed out.
Two connections with longer timeouts recovered all nine. No dependency
change. Sent only this isolated bundle and the new application wheel
to the project's local VM. The Python 3.12.16 image ran without network
access, with a read-only root and UID 65534. The wheel was
`1a00829eb5e8550deebfa9d16077e9fc41ed6e59546c974c280a3b5a54c03398`.
A temporary venv under /tmp used
`pip install --only-binary=:all: --no-index --find-links=/w -r /w/runtime.txt /w/ai_func_config-*.whl`.
All copied checksums, `pip check`, `busconfig --help`, worker imports,
six migrations and 14 templates passed. No test, evaluation or
generator imports were available. This tests offline installation.
Deployment, volumes, health and restoration remain separate T16 gates.

### T13 · Live local interruption and deterministic fallback

Used the hash-checked local [Qwen launcher](model-endpoint.md),
the synthetic complete order, real HTTP requests and PostgreSQL.
The temporary client changed no runtime code. The two command lines
used the local server archive and weights described in the M2 notes.

```bash
.venv/bin/python -B -m scripts.serve_model --server "$SERVER" --weights "$WEIGHTS"
PYTHONPATH=$PWD uv run --offline --frozen python -B /private/tmp/bcfg.aE8HD1/live-interrupt.py
```

First approved the deterministic LEVEL-A.1. After the server logged
a real inference task, GET status showed RUNNING ASSESS with a
persisted running attempt. Cancelled
`RUN-fb80a5b28a134cb6a6189535b7698964` over HTTP. The assessment
worker returned after 25.64 seconds in total. Its response was counted
once as stale, with no output attached, no new decision and no change
to the current approval. A fresh request using the same settings
(`RUN-b24bb7fd526e4637a474e07953265e39`) sent exactly one comparison.
The checker rejected INVALID_CANDIDATE_ID. The completed decision
again selected LEVEL-A.1 and remained eligible but unapproved. The
earlier approval was historical. The server reported 2,375 prompt
and 317 generated tokens in each trial, 24.63 and 25.89 seconds of
inference respectively, concurrent with regression work. This was a
recovery check, outside the M2 and M4 evaluation denominators. Stopped
the server, verified its cleanup message and closed loopback port.

### T13 · Feature and affected regression

The content-matched archive ran the following two groups in order.
They used the same local PostgreSQL service and separate schemas.

```bash
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py tests/integration/test_review_demo.py tests/unit/test_ui_values.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/unit/test_function_routes.py tests/integration/test_worker_versions.py tests/integration/test_resume_clarification.py tests/browser -s  # 164 passed
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/unit/test_review_values.py tests/integration/test_review_preconditions.py tests/integration/test_review_reads.py tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py tests/unit/test_retrieval.py tests/unit/test_candidate_validation.py -s  # 266 passed
```

The suites took 854.34 and 371.61 seconds. No skips. All 278 file
hashes still agree. Next re-review U09–11, C01–07 and S01 independently
and run the full candidate gate before local integration and T14.1.

### T13 · Final cumulative review corrections

The C reviewer independently verified C01–07 on `707b96b`, including
one older and one newer worker on the same isolated database. The UI
reviewer verified U09–11 and S01. Both the cumulative and UI inspections
requested further changes. [Review evidence](reviews/findings.md#t13--review-of-707b96b)
covers the findings, including the link from C05 and saved answers in
C01 when a receipt contains issues.

A local `git archive 707b96b` copy kept the running tree and check
inputs separate. The tests used the locked project Python, isolated
PostgreSQL schemas, real loopback HTTP and headless Chrome. `py` was
the absolute path to `.venv/bin/python` in the checkout. I verified
the loaded package location and SHA-256 for each code and test file.

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD:$PWD/tests/unit"
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_http_api.py -k 'wrong_ooxml or staging_failure' -s  # 3 failed, 2 passed before repair, 5 passed after
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_auth.py tests/browser/test_review_eligibility.py tests/browser/test_recovery.py -k 'logout_requires or incomplete_source or new_validation or validation_upgrade or late_cancel' -s  # 5 failed before repair
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_knowledge_history.py -s  # 2 failed before repair
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_receipt_issues.py -s  # 3 failed before repair
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_auth.py tests/browser/test_review_eligibility.py tests/browser/test_recovery.py tests/browser/test_knowledge_history.py tests/browser/test_receipt_issues.py tests/integration/test_http_api.py -k 'logout_requires or incomplete_source or new_validation or validation_upgrade or late_cancel or receipt_survives or import_preserves_issues or wrong_ooxml or staging_failure' -s  # 15 passed
```

Both a renamed DOCX and an invalid workbook type had returned 503. A
workbook with a synthetic macro content type but no code was accepted.
Invalid file types now return 422 before any change to input generation.
Storage failure still returns 503. A logout with mixed identity formerly
returned success with a reusable cookie. Cookie-only logout now checks
the origin and CSRF proof, and server-side revocation is observable.

Approval replay rejected an outdated report even on the original build.
The eligibility projection now checks the version too. A stale tab
closes the action after rejection. Read-only roles get guidance suited
to their access. An unauthorized poll and a delayed cancellation now
keep the cancel control disabled until a fresh read. For a corrupted
or missing knowledge source, the original receipt remains visible
and new publication stays blocked.

Additional acceptance probes used a second copy with two test-only
files. I used the same `py` and `PYTHONPATH` settings.

```bash
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/probe_remap.py tests/browser/probe_all.py -s
```

Both temporary probes passed in 59.91 s. I added an unmapped worksheet
to E01, interrupted processing after saving `required=false`, opened
the order from a new browser session and resumed it. The saved value
was still false. In the second probe the browser uploaded 34 native
workbooks for all 20 orders. I checked each role and revision, including
the external and parent records. All document widths matched a 320 px
viewport. E19, M38-r1 and review-manual without optional signal inputs
showed their respective issues on complete imports. I inspected the
rendered mapping screens for E19 and M38-r1. Permanent regression
coverage includes those three issues, recovery and a full incomplete
import repair followed by a new run.

I also exercised an installation without the development packages.
Two independent `uv build --offline --wheel` runs yielded identical
SHA-256 `611fa292f1ba3af4b797e8e245ce28f5c1cdd3f8325c7b348eadd0b3c5ecef01`. The first
inventory comparison counted ZIP directories. After excluding directory
entries, all 124 application files matched the source bytes. All
14 templates loaded. In a fresh runtime installed from the frozen lock,
`uv pip check` found 33 compatible packages.

```bash
out=/private/tmp/bcfg.aE8HD1/t13f-wheel
uv build --offline --wheel --out-dir "$out/a"
uv build --offline --wheel --out-dir "$out/b"
cmp "$out/a/"*.whl "$out/b/"*.whl
UV_PROJECT_ENVIRONMENT="$out/runtime" uv sync --offline --frozen --no-dev --no-install-project
uv pip install --offline --python "$out/runtime/bin/python" --no-deps "$out/a/"*.whl
uv pip check --offline --python "$out/runtime/bin/python"
# Temporary driver from the checkout, installed server and worker from the wheel
PYTHONPATH="$PWD" uv run --offline --frozen python -B /private/tmp/bcfg.aE8HD1/t13f-wheel/client.py
```

The HTTP driver and disposable database fixture ran in the test environment.
The installed processes ran with isolated Python, no project on their
import path and only the temporary schema override. They rejected the
renamed file, accepted valid E19 on retry and showed the conflict.
A corrupted original kept its knowledge receipt and a warning, which
cleared after exact restoration. The mixed logout failed and the
cookie-only logout revoked the session. Four server processes and two
worker processes recovered the four stage receipts, two revisions, the
approval and a single queued export request. Workbook generation is T14.

A first cross-platform replay used a historical ignored demo and
omitted the native order inventory. The CLI rejected the order path.
The local comparison showed the old template did not include the
later required input and steady-supply fields. Its knowledge snapshot
started with `7ccb3f0b`. The clean example uses `3af2c1ee`. I kept the
historical files and reference answers intact. A freshly generated
native bundle supplied the six reviewed knowledge files, order inventory
and E01 workbook.

```bash
uv run --offline --frozen python -m synthetic.renderers.demo --output "$out/fresh"
"$out/runtime/bin/busconfig" knowledge compile --input "$out/fresh/knowledge" --output "$out/new-knowledge" --publish
cmp "$out/new-knowledge/snapshot.json" runtime/knowledge/snapshot.json
"$out/runtime/bin/busconfig" run --order "$out/fresh/orders/E01" --knowledge "$out/new-knowledge" --output "$out/verifiedE01" --model disabled
# In the offline Linux test container with the read-only input directory mounted at /w
/tmp/testenv/bin/busconfig knowledge compile --input /w/knowledge --output /tmp/kb --publish
/tmp/testenv/bin/busconfig run --order /w/orders/E01 --knowledge-id sha256:3af2c1ee19512da76c2457a14e0718498ea09e53365ac7d20b77de8ae5ea1480 --knowledge /tmp/kb --model disabled --output /tmp/run
cd /tmp/run
sha256sum -c /w/expected.txt
```

The clean run used the wheel above plus 32 dependency wheels checked
against the lock, a read-only filesystem with temporary scratch space,
UID 65534 and no network. In both macOS and Linux the native knowledge
pin matched. The SHA-256 of every E01 artifact, including the manifest,
matched the [eight tracked files](examples/m1/E01). Model calls were zero.

The two broader groups ran in sequence on identical inputs.

```bash
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py tests/integration/test_review_demo.py tests/unit/test_ui_values.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/unit/test_function_routes.py tests/integration/test_worker_versions.py tests/integration/test_resume_clarification.py tests/browser -s  # 177 passed
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/unit/test_review_values.py tests/integration/test_review_preconditions.py tests/integration/test_review_reads.py tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py tests/unit/test_retrieval.py tests/unit/test_candidate_validation.py tests/integration/test_xlsx_parser.py tests/integration/test_knowledge_release.py tests/integration/test_native_demo.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -s  # 472 passed
```

The two suites took 932.78 and 398.11 seconds. No skips. The checksums
of 280 files in `src`, `tests`, `scripts`, `synthetic` and `evals`
agreed between the verified copy and the candidate. The preceding full
suite on `707b96b` passed all 1,307 tests in 1,801.47 seconds plus lint, format, diff and artifact replay. Next verify the repaired feature
independently and run the full suite before local integration.

### T13 · Preserve workbook policy and receipts across upgrade

Independent rechecks of `cbedaa5` closed F01–04 and U12–14. See the
[upgrade review](reviews/findings.md#t13--review-of-cbedaa5) for
F05–06 and S02. Continued from a `git archive cbedaa5` copy with the
project venv, real isolated PostgreSQL schemas, HTTP and Chrome. The
unchanged checkout ran the full suite in parallel.

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD:$PWD/tests/unit"
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_workbook_policy.py tests/browser/test_workbook_policy_ui.py -s  # 5 product failures and 1 fixture failure, then 7 passed
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_workbook_policy_ui.py -s  # 2 failures after separating order and knowledge setup, before repair
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_workbook_policy_ui.py::test_policy_visible_before_approval tests/integration/test_workflow_evidence.py::test_first_approval_needs_intact_native_sources_but_receipt_replays -s  # 2 failures before preflight
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_workbook_policy.py tests/browser/test_workbook_policy_ui.py tests/integration/test_workflow_evidence.py::test_first_approval_needs_intact_native_sources_but_receipt_replays -s  # 9 passed after preflight
```

The first UI fixture reused two versions of one synthetic definition
in a single schema. Separating the cases reproduced the real problems.
Both an old queue entry and a post-ingestion checkpoint survived a
package policy change. A retired template could be approved and an
old knowledge receipt page returned 422. Later, an otherwise eligible
draft could show an enabled approval with an unsupported or damaged
source. Recheck the native types, pin execution and preserve signed
receipts. The final focused group took 67.18 seconds.

Ran two actual version-pair checks using temporary audit drivers.
Each used separate processes and two disposable schemas. The old
process imported a released Mica library, signed a template order,
left two other decisions ready for review, queued three runs including
one after INGEST and recorded a separate knowledge release with an
attribute template. The upgrade process used the same database and
objects. No parser patch was active in these checks.

```bash
git archive 707b96b | tar -x -C "$work/old"
PYTHONPATH="$PWD" uv run --offline --frozen python -B "$work/verify.py" "$firstRepair"
PYTHONPATH="$PWD" uv run --offline --frozen python -B "$work/verify_h.py" "$preflightRepair"
```

Both versions of the repair blocked the retired template and preserved
the signed replay. All three unfinished runs failed with
`VERSION_MISMATCH`. A new key worked on the ordinary file. A retired
template failed with `INVALID_DOCUMENT`. Replacement and first
approval succeeded on generation 2. The former decision was still
readable. The new knowledge check returned a conflict for a fresh
release and retained the signed receipt and reason. The second run
also verified the eligibility and source problem before submission.
The committed tests reproduce these conditions through a scoped
simulation of the former reader and version marker.

### T13 · Two installed versions and pending export bindings

Built the previous `707b96b` tree and the repaired tree in separate
directories. Each used a fresh runtime environment. Two builds of the
repaired wheel compared equal. SHA-256 was
`cb5c37bb852ab0739d09898c2fed53f2224aa61ff371cf9936927ef9098f340d`.
Each installation passed its 33-package check. Compared each
wheel's 124 application files with its source and loaded 14 templates.
The installed processes ran with `python -I` outside the checkout and
had no evaluator, tests or fixture package on their import path.

```bash
# Per archive, out is the temporary installation directory for that version.
uv build --offline --wheel --out-dir "$out/a"
# Repeat the new build and compare.
uv build --offline --wheel --out-dir "$out/b"
cmp "$out/a/"*.whl "$out/b/"*.whl
UV_PROJECT_ENVIRONMENT="$out/runtime" uv sync --offline --frozen --no-dev --no-install-project
uv pip install --offline --python "$out/runtime/bin/python" --no-deps "$out/a/"*.whl
uv pip check --offline --python "$out/runtime/bin/python"
# Temporary HTTP driver and independent long-text submission check.
PYTHONPATH="$PWD" uv run --offline --frozen python -B /private/tmp/bcfg.aE8HD1/t13i-mixed-install/run.py
"$py" -B -m pytest -p no:cacheprovider -q --tb=short /private/tmp/bcfg.aE8HD1/preflight-check/test_delivery.py -s
```

Only the schema selection changed in the installed runtime. Each API
used the temporary database and the same content store. Three old API
processes and two old CLI workers (`--drain`, `--once`) created the
signed and unsigned orders and unfinished jobs. Three new API processes
and two new `--drain` invocations repeated the order upgrade checks.
Both drains correctly returned 3 for the rejected jobs, first for
version mismatches, then for a retired template alongside valid work.
The corrected order was approved on generation 2. Signed replay and
the earlier decision remained available.

The separate HTTP check passed in 33.67 seconds, comparing all 35,745
characters of a selection reason and 14,018 of an approval reason in
the audit log. Replacing INK.2 with WAX.1 left distinct historical
approved and current draft requests. A repeated signature returned
the original receipt. A fresh request for the old approval as current
failed. The pending download returned 409 as required at this boundary.
T14 must also verify the bytes and complete long text after export.

### T13 · Upgrade regression and role-specific guidance

The first archive ran the feature and affected regression groups in
sequence (184 passed in 1,147.38s and 472 passed in 552.24s). Repeated the same groups after the source preflight.

```bash
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py tests/integration/test_review_demo.py tests/unit/test_ui_values.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/unit/test_function_routes.py tests/integration/test_worker_versions.py tests/integration/test_resume_clarification.py tests/integration/test_workbook_policy.py tests/browser -s  # 185 passed in 1,219.09s
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/unit/test_review_values.py tests/integration/test_review_preconditions.py tests/integration/test_review_reads.py tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py tests/unit/test_retrieval.py tests/unit/test_candidate_validation.py tests/integration/test_xlsx_parser.py tests/integration/test_knowledge_release.py tests/integration/test_native_demo.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -s  # 472 passed in 424.63s
```

A separate Chrome exercise checked three access levels at 320, 414
and 1440 CSS pixels, a damaged original in an open tab, a missing
original, restoration, first approval and reopening the signed result
without the file. The first pass found one viewer instruction for an
action available only to editors and reviewers. Three other checks
passed. Kept the mapping link and gave the viewer a contact instruction.
The final diff against the preflight copy changed only the decision
template and its corresponding browser test. Checked the rendered
guidance and disabled buttons at narrow and desktop widths.

```bash
"$py" -B -m pytest -p no:cacheprovider -q --tb=short "$checks/test_preflight.py" -s  # 4 passed in 53.25s
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_workbook_policy_ui.py tests/browser/test_review_eligibility.py tests/browser/test_knowledge_history.py tests/browser/test_review_flow.py -s  # 14 passed in 238.90s
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_workbook_policy.py tests/integration/test_workflow_evidence.py tests/integration/test_review_http.py -s  # 32 passed in 287.24s
```

On the pending working tree the exact plan commands also passed.

```bash
uv run --offline --frozen pytest tests/integration/test_workflow_api.py tests/integration/test_auth.py -q  # 31 passed
uv run --offline --frozen pytest tests/browser/test_review_flow.py -q  # 6 passed
uv run --offline --frozen ruff check .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
uv run --offline --frozen python -m scripts.check_artifacts
git diff --check
```

The two pytest groups took 107.34 and 99.17 seconds respectively.
The artifact check reproduced the native example, paired smoke and
all three offline controls for the recorded real-model results.
All 138 internal heading links and 266 links to files resolved.
The import boundary check covered 97 runtime modules. The final copy
and the candidate matched by SHA-256 across all 282
files in the code and test directories. The earlier `cbedaa5` full
suite passed 1,320 checks in 1,949.14 seconds with artifact replay.
Next verify the new commit independently and run
the complete candidate before integrating the feature.

### T13 · Mapping and receipt recovery on upgrades

Reproduced [the receipt and preview findings](reviews/findings.md#t13--review-of-0879499)
in a fresh archive of `0879499`. The isolated checkout used the original
project interpreter in `$py`, disposable PostgreSQL schemas, loopback
HTTP and Chrome. The first four commands preceded the corresponding fixes.

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD:$PWD/tests/unit"
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_receipt_recovery.py -s  # 6 failed
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_receipt_guidance.py -s  # first two failed
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_receipt_guidance.py -k reimport_retains -s  # 1 failed
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_receipt_guidance.py -k preview_projects -s  # 1 failed
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_receipt_recovery.py tests/browser/test_receipt_guidance.py -s  # 10 passed in 85.24s
```

For the migration probe, archived `fac20a2` and `0879499` with
`git archive`. Ran a temporary two-process check with
`PYTHONPATH="$PWD" uv run --offline --frozen python -B "$probe/check.py" "$candidate"`.
Loaded migrations 001–003 using T12 and created a signed order, an
unsigned draft and a signed order with a later native upload. T13
initially required migration. It applied 004–006 once and no migrations
on repeat. Both versions preserved approval, evidence, decision, event
request, input and validation digests. Before the repair, the last
order exposed two HTTP 404s. After it, the three histories, decisions
and sources pages were readable. The unsigned draft without its original
reported `STORAGE_UNAVAILABLE`. The signed order remained approved.

A separate temporary probe on the repair measured the concurrent
preflight flagged by the reviewer. Ran
`"$py" -B -m pytest -p no:cacheprovider -q --tb=short "$probe/test_large.py" -s`
(1 passed in 17.65s). Repacked both complete workbooks uncompressed
with valid trailing whitespace in the application properties. Each
file was 16,773,120 bytes. A real HTTP upload took 1.384s, the worker
3.932s and the new signature 1.131s. Concurrent decision reads at
1, 4 and 8 requests had median/max seconds of 0.316/0.316, 1.055/1.155
and 2.060/2.126 respectively. No read added an event. Both submissions
returned one receipt and exactly one event. These are individual local
bursts during other test traffic. They measure original byte size and
digest work, with few source cells. No throughput guarantee or dense
worksheet performance estimate follows.

Ran the feature and affected regressions on the repaired archive.
Refreshed the replacement preview and competing approval images from
the real browser flows.

```bash
export BUSCONFIG_UI_EVIDENCE_DIR="$evidence"
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py tests/integration/test_review_demo.py tests/unit/test_ui_values.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/unit/test_function_routes.py tests/integration/test_worker_versions.py tests/integration/test_resume_clarification.py tests/integration/test_workbook_policy.py tests/browser -s  # 195 passed in 1,023.26s
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/unit/test_review_values.py tests/integration/test_review_preconditions.py tests/integration/test_review_reads.py tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py tests/unit/test_retrieval.py tests/unit/test_candidate_validation.py tests/integration/test_xlsx_parser.py tests/integration/test_knowledge_release.py tests/integration/test_native_demo.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -s  # 472 passed in 413.09s
```

Matched the 284 source, test, script, synthetic and evaluation files
by SHA-256 after transfer. The unchanged `0879499` checkout independently
ran Ruff, all 1,328 pre-repair tests (1,769.71s), the recorded
artifact replays and the diff check from `fac20a2` with
`uv run --offline --frozen pytest tests -q --tb=short` and
`uv run --offline --frozen python -m scripts.check_artifacts`.
Ruff, format, diff and both `node --input-type=module --check` checks
passed. Collected 1,338 unique IDs from 65 modules on the repair. The
other 19 modules were checked in this working tree after transfer.

```bash
uv run --offline --frozen pytest tests -q --collect-only
uv run --offline --frozen pytest tests/acceptance/test_anchor_integrity.py tests/acceptance/test_m1_pipeline.py tests/integration/test_docx_parser.py tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py tests/unit/test_behavior.py tests/unit/test_composition.py tests/unit/test_entity_linking.py tests/unit/test_identity_contracts.py tests/unit/test_model_comparison.py tests/unit/test_model_contracts.py tests/unit/test_model_sources.py tests/unit/test_order_interpretation.py tests/unit/test_order_validation.py tests/unit/test_planner.py tests/unit/test_preparation.py tests/unit/test_selection_contracts.py tests/unit/test_settings.py tests/unit/test_shared_outputs.py -q --tb=short  # 671 passed in 170.75s
```

Next recheck this repair and the cumulative T13 candidate.

### T13 · Status polling and run history

The clean integration check on `df14b70` rechecked 284 digests, Ruff
(194 files) and 1,338 collected tests. Workflow and auth passed all 31
in 149.34 s. The primary Chrome suite had one failure and five passes
in 171.13 s. During polling, draining the first flow returned QUEUED
after INGEST. The command chain stopped before the artifact check.

Two independent PostgreSQL connections then established a reproducible
cause of early exit. A poll kept the only ready row invisible to claim.
The original browser run did not include a lock trace. Replaced the
shared lock and two reads with a single statement. With an open poll,
the worker now leases the job and a second poll sees its attempt.
No extra waits, retries or assertion changes to the original flow.
Historical failures also direct both roles to the current order once
a later run exists. An unbound existing source shows role-specific help.

```bash
pytest tests/integration/test_workflow_api.py::test_polling_status_does_not_hide_queued_work tests/browser/test_receipt_recovery.py::test_import_before_web_receipts_has_a_recovery_path -q --tb=short
pytest tests/browser/test_receipt_guidance.py::test_earlier_failure_after_same_generation_retry -q
pytest tests/browser/test_review_flow.py -q
```

The poll and guidance pair failed as expected on the old implementation.
The same-generation retry also failed in a separate archive on `df14b70`.
Replayed those three together against the repair, 3 passed in 28.51 s.
The unchanged primary suite passed all six in 93.34 s. Local main remains `fac20a2`. Next
resolve F08–10 and recheck the complete application before integration.

### T13 · Preserve the current generation through release changes

Local branch `codex/t13-durable-review-app` at `e32e282` before this
repair. Reproduced the independent findings in
`tests/integration/test_legacy_context.py` using fresh PostgreSQL
schemas, HTTP and private synthetic originals. All eight initial
checks failed. The first signal checks expected an eligible run on
material that requires review. Corrected the fixture assertions to
require a real decision and no worker error. Both directions then
failed on the wrong signal inventory. Chrome offered the same release
as a new binding. Domain scope, date and absent scope all became
approvable at first. Same-version associations returned 200 and
advanced the generation. After repairing the source projection and
worker replay, those ten checks passed in 80.32 s, including the
existing recovery path with a superseded decision.

```bash
pytest tests/integration/test_legacy_context.py -q --tb=short
pytest tests/integration/test_legacy_context.py::test_signal_inventory_tracks_latest_input tests/browser/test_receipt_recovery.py::test_signed_native_order_can_rerun_without_rebinding -q --tb=short
pytest tests/integration/test_legacy_context.py -k unreplayable -q --tb=short
pytest tests/integration/test_legacy_context.py tests/browser/test_receipt_recovery.py::test_signed_native_order_can_rerun_without_rebinding tests/browser/test_receipt_recovery.py::test_import_before_web_receipts_has_a_recovery_path tests/integration/test_http_api.py::test_mapping_before_knowledge_requires_explicit_context tests/integration/test_workflow_consistency.py::test_rebind_does_not_displace_pending_clarification -q --tb=short
```

The alias change exposed S06 (1 failure, 2 passes). Added replay of
the original snapshot with the same parsed inputs. The next combined
run had 14 passes and a loopback HTTP connection reset on a status
GET after draining. The exact removed-signal case passed in 13.53 s
alone. Both server and client had five-second idle expiry. The
precise timing of that reset is unknown. Retire idle fixture connections
after two seconds. Keep the same request timeout and pool capacity.
No retries or changes to the running application.

The final combined command passed 15 in 129.14 s. Three approval
attempts returned 409 APPROVAL_BLOCKED. An interrupted correction
resumed and a deliberate native rerun kept input generation zero.
Ran `python -B -m pytest -p no:cacheprovider "$probe/test_idle.py" -q -s --tb=short`
(1 passed in 15.99 s). A real Uvicorn GET used a new socket after
each of 2.25, 4.95 and 5.05 seconds and reused it on the next immediate
read. Both UI modules passed `node --input-type=module --check`.
See [source context findings](reviews/findings.md#t13--active-source-context-after-upgrade).
Next run the exact application checks, affected suites, two-version
migration, packaging and independent reviews. T14 remains pending.

### T13 · Post-repair installation and two-process checks

Archived `fac20a2` and `b7d9080` separately. Repeated the earlier
`check.py` exercise against the latter and ran a second upgrade with
the cumulative reviewer's two-process probe, adding positive assertions
on retained requirements and negative assertions on attempts to sign.
Each pair used a separate marked disposable schema.

```bash
git archive fac20a2 | tar -xf - -C "$probe/old"
git archive b7d9080 | tar -xf - -C "$probe/app"
PYTHONPATH="$PWD" "$py" -B "$original/check.py" "$probe/app"
(cd "$probe/app" && PYTHONPATH="$PWD/src:$PWD:$PWD/tests/unit" "$py" -B "$probe/unbound.py")
```

The old process applied migrations 001–003. The new one required
004–006 and its repeat applied nothing. Approval, evidence, decision,
event request, input and validation digests survived the first pair.
The second checked an existing upload without a mapping, three roles,
missing and restored originals and same-key recovery to `IN-2`.
The added, removed and unchanged signal inventories produced 2, 1 and
2 original requirements respectively. The old date and unverified
scope each retained UNVERIFIED_ORDER_SCOPE and a rejected signature
with HTTP 409 APPROVAL_BLOCKED.

Repeated the local package check on two separate `git archive` copies
of `b7d9080`. Both wheels matched byte for byte, SHA-256
`12c89ff8a9d370982b78d6aa9f4804545bc27bcf30e3cb162d4f7502fdd2e6fe`.
An isolated interpreter compared all 124 packaged application files
with their sources, compiled 14 Jinja templates and imported the runtime
modules without installing any evaluator, tests or synthetic renderer.
All 33 packages passed compatibility checks. The installed doctor
reported a writable temporary store and disabled model on Python 3.12.1.

```bash
# From each separate archive, using the matching a or b destination.
uv build --offline --wheel --out-dir "$out/$name"
cmp "$out/a/"*.whl "$out/b/"*.whl
UV_PROJECT_ENVIRONMENT="$out/runtime" uv sync --offline --frozen --no-dev --no-install-project
uv pip install --offline --python "$out/runtime/bin/python" --no-deps "$out/a/"*.whl
uv pip check --offline --python "$out/runtime/bin/python"
BUSCONFIG_ENV=test BUSCONFIG_DATA_DIR="$out/environment" BUSCONFIG_MODEL_MODE=disabled "$out/runtime/bin/busconfig" doctor
```

Installed the wheel into the isolated runtime and used a second
process to drain the worker with an open database status reader and
concurrent HTTP polling. Used the project's disposable schema fixture
in the parent and `"$out/runtime/bin/python" -I` in each child.
Neither synthetic authoring nor evaluation code was importable.
Observed the complete order through successful drain in 16.220 s and
the incomplete order through WAITING_REVIEW in 14.568 s. Observed 48 reads per order.
Every read had one active attempt precisely when the run was RUNNING.
Both finished with four first attempts and one decision. The test
exercised installed `Runner.run_once` with a schema-specific database.
See the separate CLI restart test above.

### T13 · Cumulative regression on b7d9080

Local main remained `fac20a2`. Ran three disjoint groups in sequence
against the unchanged candidate. A separate collection compared all
test IDs and module memberships. Observed 1,352 unique tests in 66
modules. All passed with the default disabled model except for the
explicit model controls. The actual inference runs above are separate.

```bash
pytest tests/integration/test_workflow_api.py tests/integration/test_worker_advice.py tests/integration/test_auth.py tests/integration/test_http_boundary.py tests/unit/test_local_access.py tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_export_api.py tests/integration/test_review_demo.py tests/unit/test_ui_values.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/unit/test_function_routes.py tests/integration/test_worker_versions.py tests/integration/test_resume_clarification.py tests/integration/test_workbook_policy.py tests/integration/test_legacy_context.py tests/browser -q --tb=short  # 209 in 1,411.12 s
pytest tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/unit/test_review_values.py tests/integration/test_review_preconditions.py tests/integration/test_review_reads.py tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py tests/unit/test_retrieval.py tests/unit/test_candidate_validation.py tests/integration/test_xlsx_parser.py tests/integration/test_knowledge_release.py tests/integration/test_native_demo.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -q --tb=short  # 472 in 392.31 s
pytest tests/acceptance/test_anchor_integrity.py tests/acceptance/test_m1_pipeline.py tests/integration/test_docx_parser.py tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py tests/unit/test_behavior.py tests/unit/test_composition.py tests/unit/test_entity_linking.py tests/unit/test_identity_contracts.py tests/unit/test_model_comparison.py tests/unit/test_model_contracts.py tests/unit/test_model_sources.py tests/unit/test_order_interpretation.py tests/unit/test_order_validation.py tests/unit/test_planner.py tests/unit/test_preparation.py tests/unit/test_selection_contracts.py tests/unit/test_settings.py tests/unit/test_shared_outputs.py -q --tb=short  # 671 in 158.69 s
ruff check .
ruff format --check src synthetic evals tests scripts
pytest tests -q --collect-only
pytest tests/integration/test_workflow_api.py tests/integration/test_auth.py -q  # 32 in 162.65 s
pytest tests/browser/test_review_flow.py -q  # 6 in 154.96 s
python -m scripts.check_artifacts
git diff --check fac20a2..HEAD
```

Ruff passed with 195 files formatted. Reproduced native draft,
paired cases, signed scores, recorded summary and offline controls.
Checked the three existing model captures. Neither the 38 repeated
checks nor independent probes inflate the 1,352 count.

### T13 · State the effect of changing source inputs

The independent UI and cumulative reviewers approved `b7d9080`.
See the [integration reviews](reviews/findings.md#t13--independent-integration-approvals-of-b7d9080).
Before merging, addressed S07 in two isolated copies from that same
commit. Kept the main checkout fixed for the regression run. Compared
the changed template and tests with the tested archive.

```bash
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_legacy_context.py::test_native_decision_pin_prevents_destructive_noop
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_receipt_recovery.py::test_import_before_web_receipts_has_a_recovery_path
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_legacy_context.py tests/browser/test_receipt_recovery.py tests/browser/test_pending_review.py tests/browser/test_receipt_guidance.py
"$py" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_legacy_context.py::test_native_decision_pin_prevents_destructive_noop tests/browser/test_receipt_recovery.py::test_import_before_web_receipts_has_a_recovery_path tests/browser/probe_switch.py tests/browser/test_receipt_recovery.py::test_signed_native_order_can_rerun_without_rebinding -s
```

The signed control passed and the pending message failed on the
original. The second red test showed the form omitted the review reset.
The first prompt repair passed 24 cases in 252.02 s. With both
prompts in place the five targeted cases passed in 93.11 s. The last
command includes a temporary two-release probe with a live
Chrome assertion. The 1440 px capture placed the warning immediately
before **保存关联**. The old correction remained false and a new review
used the original true. The editor could not sign (403). The reviewer
confirmed the new decision (200). Next re-review this narrow patch
against the approved parent, then integrate after all checks.

### T13 · Integration authorization

Both independent reviewers approved the cumulative application on
`b7d9080`. The UI reviewer separately approved the remaining source
and guidance changes on `f8cdad1`. Rechecked the three files against
the focused archive. Across `fac20a2..f8cdad1` the feature implements
the durable stage queue, authenticated local API and browser review
including export admission. See [review records](reviews/findings.md)
and [browser setup and replay](review-demo.md).

```bash
pytest tests/integration/test_legacy_context.py tests/browser/test_receipt_recovery.py tests/browser/test_pending_review.py tests/browser/test_receipt_guidance.py -q --tb=short   # 24 passed in 167.45s
pytest tests/browser/test_review_flow.py -q   # 6 passed in 81.43s
python -m scripts.check_artifacts
git diff --check fac20a2..HEAD
```

Ruff and format checks passed. Replayed the primary workflows and
verified the native, paired and model captures after the prompt changes.
Repeated the two-archive offline wheel comparison and isolated runtime
checks on `f8cdad1`. SHA-256 `d23677bd959209affad5f6d39b0c33e38712697f6465b85da2ce550a8b4d9349`. See the 1,352
tests on its reviewed parent. Comparing the two installed wheels
by member showed only the sources template and packaging RECORD
changed. The remaining patch updated this template, its assertions
and documentation. No remote CI was invoked.

Local main is still `fac20a2`. Next integrate locally, run the
application migration twice, then repeat the workflow, authorization,
review and export-request checks on main before beginning T14.

### T13 · Integration at 288816f and clean checkout correction

Fast-forwarded `codex/t13-durable-review-app` from `fac20a2` to
`288816f` on local main. Ran the following on the integrated tree.

```bash
uv run --offline --frozen busconfig db migrate
uv run --offline --frozen busconfig db migrate
uv run --offline --frozen pytest tests/integration/test_workflow_api.py tests/integration/test_auth.py tests/integration/test_export_api.py tests/integration/test_legacy_context.py tests/browser/test_review_flow.py tests/browser/test_receipt_recovery.py tests/browser/test_receipt_guidance.py -q --tb=short
```

The isolated application database applied 004, 005 and 006. The immediate
repeat reported 001–006 current. The combined tests passed (63
in 321.98s). The independently verified T13 scope ends at a pinned
export request and authorized access to ready files.

S08 surfaced during integration. `ruff check .` returned I001 on the
owner-only setup test. Reproduced in a fresh Git archive using
`ruff check --no-cache tests/unit/test_local_access.py`. Moved one
import into its local group on `codex/fix-t13-clean-lint`. Added
`--no-cache` to the verification script to protect clean checkouts.
Inspected the test-only import change against the isolated fix.
`pytest tests/unit/test_local_access.py -q` passed (1), both Ruff
checks, format, diff check and `bash -n scripts/verify.sh` passed.
Next integrate the verification correction, recheck main and start T14.

### T13 · Final local checks and T14 handoff

Fast-forwarded the verification-only correction to `48211ad`.
On the integrated tree, `pytest tests/unit/test_local_access.py -q`
passed (1), `ruff check .`, `ruff check --no-cache .`, formatting,
shell syntax and `git diff --check` passed. From now on include
uncached lint at each gate. The previous product check on `288816f`
covers the unchanged application.

Created `codex/t14-workbook-export` from that commit. Design §§13.4,
14 and 17 require one catalog row per configuration, exact version
and source links, and separate approval and report status. Verify
reopened selections against persisted rows before any publication.

1. T14.1 project the linked order, knowledge, selection, checks, open
   issues, coverage and review into five sheets. Exercise conflicts,
   unresolved owners, historical evidence and connected coverage.
2. T14.2 reject a changed workbook or stale publication and process
   queued requests with crash recovery. Test E32 and failures at the
   file, lease and transaction boundaries.
3. T14.3 exercise approval and replacement through the application,
   inspect saved examples in a viewer and verify E33. Run the
   cumulative review and the cross-feature M3 gate before integration.

### T14.1 · Pinned five-sheet export

On `codex/t14-workbook-export` from `48211ad`, the first ten real
database cases failed on the missing export package. The initial
workbooks then passed nine of ten. M40 exposed an incorrect UNKNOWN
on verified connected traces. Added the inverse control removing one
participant's trace from the pinned validation. Both failed, then
passed after matching the joint rows in the independent report.
Added an unparsed Chinese tail and planned, historical, false, zero
and missing value checks. The [column dictionary](export-columns.md)
covers all 89 fields.

```bash
pytest tests/integration/test_workbook_export.py -q --tb=short  # 13 passed in 46.65s
pytest tests/integration/test_export_api.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/integration/test_revision_repository.py tests/unit/test_selection_contracts.py tests/unit/test_order_validation.py tests/unit/test_candidate_validation.py -q --tb=short  # 208 passed in 175.36s
ruff check --no-cache .
ruff format --check src synthetic evals tests scripts
git diff --check
```

Projected 25 captured synthetic decisions with no unresolved references.
Reopened the native cases with openpyxl. Previewed the five tables
with the spreadsheet renderer and opened the draft in LibreOffice
Calc. Required functions now come first. The complete sample contains
13 revision rows, three hard failures, one selection and nine scoped
exclusions. E19 kept ten actionable findings. No application job
publishes this initial writer. T14.2 must verify the saved package,
protect the destination and attach the file under the order lock.
The final reproducible pair and viewer inspection belong to T14.3.

### T14.2 · Reopen, verify and atomically publish

Built on `d0f353b`. Six negative cases caught the missing verifier,
duplicate selections, incomplete writes, corruption and unsafe
destinations. Three more caught altered captions and scope. Four
queue tests first failed with no export processor. The download test
then found that an intact HTTP copy with a new local name failed
verification. Only a matching READY object receipt can authorize
that name change. Direct output remains bound to its supplied name.

Use the disposable loopback PostgreSQL database and real API.
The first three groups below are focused reruns, so do not sum
their counts with the feature suite.

```bash
pytest tests/integration/test_workbook_integrity.py -q --tb=short  # 27 passed in 149.47s
pytest tests/integration/test_export_worker.py -q --tb=short -k saved_download  # 1 passed in 14.14s
pytest tests/integration/test_export_worker.py -q --tb=short  # 9 passed in 99.33s
pytest tests/integration/test_workflow_api.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/integration/test_worker_versions.py tests/integration/test_http_boundary.py tests/integration/test_export_api.py tests/integration/test_review_approval.py tests/integration/test_concurrency.py tests/unit/test_selection_contracts.py -q --tb=short  # 130 passed in 350.56s
pytest tests/integration/test_workbook_export.py tests/integration/test_workbook_integrity.py tests/integration/test_export_worker.py -q --tb=short  # 53 passed in 328.01s
ruff check --no-cache .
ruff format --check src synthetic evals tests scripts
git diff --check
```

The combined run includes four early T14.3 status and long-text
cases in the working copy. Keep the examples and viewer checks for
the next commit. The worker takes the oldest eligible workflow or
export, verifies the stored bytes and checks lease and order scope at
attachment. A lost attempt cannot make its object downloadable.
See [publication semantics](contracts.md) and [job behavior](api.md).
Next complete T14.3 and the independent reviews.

### T14.3 · Current and historical exports

On `4a70071`, real PostgreSQL and loopback HTTP. The early focused
status and Unicode cases passed (4 in 34.62s), followed by the Chrome
download flow (1 in 39.80s). The Calc print preview of the full index
split evidence across nearly 190 pages. Reproduced the missing print
range in a failing test. Kept the full filterable index and added an
A3 summary. Its test passed in 6.17s.

```bash
python -m scripts.export_examples "$SCRATCH/m3-pair-b"
pytest tests/acceptance/test_workbook_examples.py -q --tb=short  # 1 passed in 0.23s
pytest tests/integration/test_workbook_export.py -q  # 18 passed in 90.64s
pytest tests/integration/test_workbook_export.py tests/integration/test_workbook_integrity.py tests/integration/test_export_worker.py -q --tb=short  # 54 passed in 330.76s
pytest tests/browser/test_export_flow.py -q --tb=short  # 1 passed in 33.83s
ruff check --no-cache .
ruff format --check src synthetic evals tests scripts
git diff --check
```

Generated and verified both [example files](export-columns.md#compare-two-saved-examples)
via a fresh order. Read their XML separately and traced positive and
negative operands through `trim!C4`, `logic!B4` and the Word definitions.
The signed copy has one choice, no open issues and a verified obligation.
The later draft has zero choices, three open issues and unknown coverage.
The browser exercised an independent change from INK.2 to WAX.1, then
downloaded both revisions. Reopened the copies and checked the hashes.

Imported the files into a spreadsheet renderer and used
`soffice --headless --convert-to pdf`, `pdftoppm` and the PDF text layer.
Verified the Chinese headers, status, symbols, wrapped locations, review
and source IDs, nine pages per summary with repeated label and footer,
and continuation excerpts with the first two of 139 numbered parts.
See [inspection limits](export-columns.md#screen-and-print-inspection).
Next review the cumulative T14 change and integrated T11–T14 behavior
against the M3 gate.

### M3 review ledger · Candidate 147cc23

Two independent reviewers examined fixed archives, one for
`48211ad..147cc23` and one for `ee40219..147cc23`. Local merge
is on hold while findings are reproduced and verified. The original
milestone run uses an isolated `git archive` of that candidate so that
repair work cannot change its code mid-run.

- M3-I01 · Report each worker attempt's own state across lease loss,
  cancellation and a later claim. First repair below.
- M3-I02 · Reproduce an upgrade retaining the same native bytes.
  Check the immutable document registry, old generation status,
  fresh input and cross-order replay.
- T14-R01–05 · Check rejected combinations, unknown and cyclic
  evidence, incomplete proof, type-sensitive report identity and
  issue links from residual clauses. Keep the open findings distinct
  from a verified approval or an authorization to merge.

As an additional installation check, `uv build --offline --wheel`,
`uv sync --offline --frozen --no-install-project --no-dev` in a separate
environment, `uv pip install --offline --no-deps`, `uv pip check` and
`busconfig doctor` succeeded. Verified imports from site-packages,
all six migrations, 14 templates, four UI assets, three prompts, 11
export files and no gold or tests in the wheel. The external demo
renderer initially lacked its template directory. Added `templates/`
and `config/layouts/mica-function-library-v1.json` to the separate
synthetic input harness. No source or gold directory was present.
`python -B -m scripts.export_examples out` then regenerated both copies
through the installed application and passed the same XML checks.

### M3-I01 and T14-R08 · Worker lease and attempt reporting

On the T14 branch after 147cc23, forced expiry before a successful or
failed return, a new claim, cancellation and advancement to ASSESS.
The focused run had five failures and one passing cancellation control
in 34.54 s. The worker now reports the state transition of its own
attempt. Exit 3 survives successful drain recovery. No stale output
became current.

```sh
uv run --offline --frozen pytest tests/integration/test_workflow_consistency.py -q --tb=short -k worker_reports_own_attempt  # 6 passed in 45.39 s
uv run --offline --frozen pytest tests/integration/test_workflow_consistency.py tests/integration/test_workflow_api.py tests/integration/test_worker_versions.py tests/integration/test_worker_advice.py tests/integration/test_export_worker.py -q --tb=short  # 63 passed in 605.02 s
```

Next verify the download recovery and the pinned workbook proof
repairs independently, then the reader upgrade path and M3 review.

### M3-I03 · Keep failed downloads recoverable

Changed the browser's test observer from a navigation response event
to the visible alert because the old native attachment path can cancel
navigation before the event. The regression then failed on a missing
ARTIFACT_MISMATCH alert. A single authenticated request, ETag and browser
SHA-256 checks now precede handing bytes to Chrome. Inspected the failure
screenshot and visible retry link. The original approval remains intact.

```sh
uv run --offline --frozen pytest tests/browser/test_export_flow.py -q --tb=short -k history_reports  # 1 passed in 27.64 s
uv run --offline --frozen pytest tests/browser/test_export_flow.py tests/browser/test_recovery.py tests/browser/test_review_flow.py tests/integration/test_export_api.py -q --tb=short  # 26 passed in 309.54 s
node --input-type=module --check < src/busconfig/ui/assets/app.js
```

Next finish and recheck export evidence, then the reader upgrade path.

### T14-R02–04 and R06 · Bind workbook claims to typed proof

Reproduced 12 failures with one passing control in 161.34 s against
147cc23. Checked report attachment through PostgreSQL, local file
replacement and the HTTP queue. Exercise mismatched Boolean, numeric,
nested and counterexample values, ghost and circular proof, missing rows,
an incomplete port proof and both owners of a connected requirement.
A prepared candidate check remains distinct from an independent check.
Rebuild only the pinned composition identity for comparison. Never
substitute it for a missing validation row.

```sh
uv run --offline --frozen pytest tests/integration/test_workbook_proof.py -q --tb=short  # 13 passed in 69.88 s
uv run --offline --frozen pytest tests/integration/test_workbook_export.py tests/unit/test_order_validation.py tests/unit/test_composition.py tests/unit/test_candidate_validation.py -q --tb=short  # 155 passed in 172.23 s
uv run --offline --frozen python -m scripts.check_artifacts
```

Used a separate source archive during the first M3 regression. M1 and
M2 artifacts reproduced, including all three recorded model runs.
Also projected all 25 retained synthetic pipeline samples. Both M40
results refer to all nine checks each, including EVENT_TRACE.
With the same files in the working tree and a short-circuit reference
lookup, reran the first command. All 13 passed in 51.77 s.
Next address branch reasons, clause ownership, filenames and repeated
long notes, then regenerate both examples.

### T14-R01, R05, R07 and P1 · Explain branches and residuals

Before repair, all six new checks failed in 39.31 s on a copy with
the pinned proof fix. One additional unknown-owner control failed in
8.12 s. The repaired seven passed in 33.41 s. The subsequent 42
workbook and queue checks passed in 335.28 s.

```sh
uv run --offline --frozen pytest tests/integration/test_workbook_explanations.py tests/unit/test_export_text.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_workbook_export.py tests/integration/test_workbook_proof.py tests/integration/test_export_api.py tests/integration/test_export_worker.py -q --tb=short
uv run --offline --frozen python -m scripts.export_examples <new-directory>
uv run --offline --frozen pytest tests/acceptance/test_workbook_examples.py tests/unit/test_export_text.py -q --tb=short  # 2 passed in 1.68 s
uv run --offline --frozen pytest tests/integration/test_workbook_export.py tests/integration/test_workbook_proof.py tests/integration/test_workbook_explanations.py tests/integration/test_export_api.py tests/integration/test_export_worker.py tests/browser/test_export_flow.py -q --tb=short  # 50 passed in 326.61 s
```

The known F-TAG residual at logic!B4 [77,116) has two issue links.
An unowned fitment has links without an invented owner. M41 keeps the
DC.1 + SEND.1 rejection distinct from the chosen combination. For a
60,000-character repeated line-break note in five review_reason cells,
`physical` produced 3,334 continuation rows instead of 16,670. At 25
copies the new row count stayed 3,334. This is a matrix measurement,
not a maximum-size spreadsheet performance guarantee.

Generated both downloads with a real worker. After filenames were
added the signed summary spilled three rows onto a tenth page.
Reduced only manifest padding. Regenerated in a separate archive,
checked all seven cases again (43.86 s), compared the writer and
test source files, and copied the verified examples. Checked the
result and issue views, coverage, comparisons, manifest and a printed
page with the independent renderer and Calc. PDF text checks confirmed
the two upload names, correct banner and footer on all 18 pages.
Direct XML acceptance verifies the file hashes, six names per file,
source cells, signatures, labels and reopened selections.
Next resolve the separate workflow ordering regression and reader
upgrade, then re-review the accumulated M3 repairs.

### M3-I06 · Stable workflow attempt order

On the first archived M3 gate at 147cc23, the unit and integration
step reported 1,253 passes and one failure in 1,911.53 s. The chained
browser, acceptance and artifact steps did not execute. A model outage
test observed INGEST last while ASSESS was active. A separate rerun of
all three advice cases passed. Retained the failure and reproduced a
definite sorting defect in a disposable schema with forced timestamps.
No change to the system clock or to production schema defaults.

```sh
uv run --offline --frozen pytest tests/unit tests/integration -q --tb=short  # 1 failure
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest tests/integration/test_worker_advice.py --tb=short -q --durations=6  # 3 passed in 26.19 s
uv run --offline --frozen pytest tests/integration/test_workflow_api.py -q --tb=short -k logical_attempt_order  # 1 failed in 5.28 s then 1 passed in 7.09 s
uv run --offline --frozen pytest tests/integration/test_worker_advice.py tests/integration/test_workflow_api.py tests/integration/test_workflow_consistency.py tests/integration/test_worker_versions.py -q --tb=short  # 55 passed in 259.14 s
```

After 297b42d, order the attempt log by stage index and attempt
number. Exercise the original expired claimant, a retry and the
following stages. Next finish the upgrade checks and rerun the full
gate on the fixed candidate.

### M3-I02 · Reader-aware re-import and signature preflight

After e1486c7, applied the isolated reader repair. Five of six new
checks failed before repair in 80.66 s. An unrelated digest conflict
was the control. Preserved the accepted v2 identifiers and added a
conditional legacy recovery path. Verified the upgrade message and
disabled approval on an already open tab and after reload. Re-import
keeps the original bytes and creates a new generation. The prior signed
receipt remains retrievable. See [the identity decision](decisions.md).

```sh
uv run --offline --frozen pytest tests/integration/test_reader_upgrade.py tests/browser/test_reader_upgrade_ui.py -q --tb=short  # 6 passed in 53.43 s
uv run --offline --frozen pytest tests/integration/test_reader_upgrade.py -q -k layout_version --tb=short  # 1 passed in 2.04 s
uv run --offline --frozen pytest tests/integration/test_workbook_policy.py tests/integration/test_input_bindings.py tests/integration/test_persistent_identity.py tests/integration/test_native_demo.py tests/integration/test_workflow_api.py tests/browser/test_workbook_policy_ui.py tests/browser/test_receipt_guidance.py -q --tb=short  # 110 passed in 244.79 s
uv run --offline --frozen python -m scripts.check_artifacts
node --input-type=module --check < src/busconfig/ui/assets/app.js
```

The repair archive matched the applied sources. Both artifact families
reproduced. A prior reader label and the pre-versioning ID convention
were simulated on the current native workbook implementation. Next
check component-only validator changes and repeated history reads.

### M3-I04 · Component-aware validation reports

At 64d16bd all three independent component changes left the approval
hint live (three failures in 28.81 s). Preserve the original v1 version
for its fixed tuple. Pin any other tuple in the report ID and version,
then compare it on read and at checkpoint attachment. Signed history
and original eligibility remain unchanged.

```sh
uv run --offline --frozen pytest tests/integration/test_validator_versions.py -q --tb=short  # 3 passed in 47.00 s
uv run --offline --frozen pytest tests/unit/test_order_validation.py tests/integration/test_review_approval.py tests/integration/test_worker_versions.py tests/browser/test_review_eligibility.py -q --tb=short  # 56 passed in 195.35 s
uv run --offline --frozen python -m scripts.check_artifacts
```

Both artifact suites reproduced. Next verify bounded history reads and
the additional export edge cases identified on the re-review of e1486c7.

### T14-P1 · Multiple distinct dense notes

A second independent pass on e1486c7 verified T14-R01–08, 36 test
cases, 20 native orders, seven workbook XML structures and corruption
controls. It requested changes for R09 and a multi-note lease failure.
See [the findings](reviews/findings.md). Initial same-field de-duplication
was insufficient across distinct fields. Use reversible JSON for dense
line breaks without extending the lease or changing accepted input sizes.

```sh
uv run --offline --frozen pytest tests/unit/test_export_text.py -q  # 1 failed, 1 passed before, 2 passed after
uv run --offline --frozen pytest tests/integration/test_workbook_explanations.py -k large_multiline -q --tb=short --durations=2  # 1 passed, 42.36 s
uv run --offline --frozen pytest tests/unit/test_export_text.py tests/integration/test_workbook_explanations.py tests/integration/test_workbook_integrity.py tests/integration/test_workbook_export.py tests/acceptance/test_workbook_examples.py -q --tb=short  # 55 passed, 560.01 s
```

On an isolated 86131a8 archive with only the text fix, repeated the
reviewer's `python -B probe_multi_verify.py` using the same six HTTP
requests. On M40-r1 clarify F-TAG, F-BEACON and F-LEVEL as absent,
confirm SEND.1 and PULSE.1, then approve. Give each command 31,500
newlines and `核实 ` followed by the function ID or `approval`. Each
body used 63,127–63,249 bytes. Instead of expiring at 202.29 s the first
default worker attempt completed in 31.38 s (25.57 s CPU, process peak
165.7 MiB). A viewer downloaded 234,905 bytes. Compared SHA-256,
independently reassembled every reason from 1,565 TEXT rows and verified
the signed receipt against PostgreSQL. The saved approved and draft
examples have 4,025 and 4,040 text cells respectively and no dense values.
Next finish R09 and M3-I05, then repeat both fixed-candidate reviews.

### T14-R09 · Search limits in exported drafts

A common issue ID binds the conflict and its provenance. Different
messages from the planner and validator belong in the same row with
their respective origins. Changed non-message fields still reject the
export. The original limit cases failed three times, including
EXPORT_REJECTED for a queued job. Four corruption controls passed.

```sh
uv run --offline --frozen pytest tests/integration/test_export_limits.py -q --tb=short  # 7 passed, 86.07 s
uv run --offline --frozen pytest tests/integration/test_workbook_proof.py tests/integration/test_workbook_explanations.py tests/integration/test_export_worker.py tests/integration/test_export_api.py tests/browser/test_export_flow.py -q --tb=short  # 33 passed, 374.99 s
```

Also repeated the reviewer's `python -B probe_budget_http.py` with
download assertions. With search_max_nodes=1, model disabled and the
native M40-r1 upload, the run reached WAITING_REVIEW with one search
limit. Each workbook reopened as DRAFT — UNRESOLVED with nine issues,
both messages for the limit, zero selections and no approval. The
queued download matched the pinned digest. Next finish M3-I05 and
request independent verification of the cumulative candidate.

### M3-I05 · Recheck immutable parents without repeated decoding

The regression on 86131a8 failed after eight alternating F-TAG choices
(20.64 s). The same test passed in 20.11 s with the bounded repository
digest cache. The criterion is the count of full evidence loads. See
[the decision](decisions.md) for the remaining database work.

```sh
uv run --offline --frozen pytest tests/integration/test_review_reads.py -q --tb=short -k choice_history -s
uv run --offline --frozen pytest tests/integration/test_review_reads.py -q --tb=short  # 4 passed in 49.88 s
uv run --offline --frozen pytest tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_preconditions.py tests/integration/test_review_approval.py tests/integration/test_review_http.py tests/integration/test_workflow_consistency.py tests/integration/test_export_worker.py -q --tb=short  # 105 passed in 948.51 s
uv run --offline --frozen pytest tests/integration/test_review_reads.py -q --tb=short  # 4 passed in 50.64 s
uv run --offline --frozen pytest tests/browser/test_review_flow.py tests/browser/test_review_eligibility.py tests/browser/test_knowledge_history.py tests/browser/test_export_flow.py -q --tb=short  # 13 passed in 199.05 s
uv run --offline --frozen python -m scripts.check_artifacts
```

The focused and 105-case regression suites ran in an isolated copy.
Matched the three implementation files and the regression byte for byte
before repeating the focused check and Chrome on the combined checkout.
The prior M1 and M2 artifacts reproduced. An import scan of 109 modules
confirmed no evaluation imports in runtime code and no model or planner
imports in the domain and validation packages. The scan of 293 local
file links and 147 internal section links found no broken target.
Next request T14 and M3 integration reviews at the same SHA and rerun
the M3 gate before any merge.

### T14-R10 · Reopen connected decisions at the original trace version

Fixed-candidate export review (48211ad..5211f00) and M3 review
(ee40219..5211f00) both requested changes. See [R10 and I07](reviews/findings.md).
A cold restart on 5211f00 independently reproduced I07 with a new
signature and a downloaded approved file. The report contained both
PASS and FAIL. This blocks local integration.

R10 before repair on 5211f00: the draft and approved version-change
checks failed. Corrected the fixture's report hash and reproduced both
attached comparator substitutions (two failures in 18.31 s). After
repair, the draft test had expected a short receipt label. Changed it
to check the full unresolved display label. Used isolated PostgreSQL,
loopback HTTP, Chrome and the locked local cache for the affected suites.

```sh
uv run --offline --frozen pytest tests/unit/test_composition.py -k supported_verifiers -q --tb=short  # 1 passed
uv run --offline --frozen pytest tests/integration/test_export_versions.py -q --tb=short --durations=3  # 4 passed in 69.09 s
uv run --offline --frozen pytest tests/unit/test_composition.py tests/unit/test_planner.py tests/unit/test_order_validation.py tests/integration/test_workbook_proof.py tests/integration/test_workbook_export.py tests/integration/test_export_limits.py tests/integration/test_validator_versions.py tests/integration/test_export_worker.py tests/browser/test_export_flow.py -q --tb=short  # 137 passed in 491.24 s
uv run --offline --frozen pytest tests/integration/test_export_versions.py -q --tb=short --durations=3  # after two partial draft controls, 6 passed in 145.64 s
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
```

All 25 stored synthetic draft projections also built with a simulated
composition version change. This was an in-memory projection check.
The signed HTTP test separately verified identical downloaded bytes.
Next finish the manual version rollback repair and repeat both reviews
on the combined candidate before merge.

### M3-I07 · Manual checks after a comparator change

Working from 6ef0493 on `codex/t14-workbook-export`. The cold HTTP
probe on the previous candidate 5211f00 reproduced active PASS and
FAIL on one F-TAG / INK.1 subject after an upgrade and rollback. A new
signature and workbook were issued. The independent probe failed in
43.83 s. Two regression cases also failed at the erroneous approval
hint (64.62 s). The repaired subject keeps the v1 ID, but the versioned
digest still rejects a stale request. After the repair both cases passed
in 106.48 s and the independent probe observed zero selections and
HTTP 409 APPROVAL_BLOCKED in 29.93 s.

The original active pair could still mislead the workbench on an
existing record. The legacy replay test failed on the displayed
approval action (36.23 s), then passed in 41.65 s. Real PostgreSQL
and isolated Chrome, with the original sources and no model, gave
the following further results.

```sh
uv run --offline --frozen pytest tests/unit/test_candidate_validation.py -k manual_subjects -q --tb=short  # 1 passed in 1.18 s, four checks across two devices
uv run --offline --frozen pytest tests/integration/test_manual_versions.py -q --tb=short --durations=3  # 3 passed in 105.75 s
uv run --offline --frozen pytest tests/browser/test_review_eligibility.py -k manual_conflict -q --tb=short  # 1 passed in 54.96 s
uv run --offline --frozen pytest tests/integration/test_manual_versions.py -q --tb=short --durations=3  # 3 passed in 121.98 s, added signed downloads
```

Copied the repair from the isolated 5211f00 archive and kept the
6ef0493 connected workbook checks. Reopened signed exports for both
historical and current decisions, each with only its own manual answer.
The first attempt to model an already signed unsafe legacy report
correctly hit the new independent replay guard before creating the
fixture. Simulated the former check lookup for the signing step as
well. This reproduced a real stale current approval (34.09 s).
The new read uses the exact input, selection and signed report in one
SQL statement. The isolated test passed in 31.60 s. Existing manual
approval, upload races and report supersession also passed.

```sh
uv run --offline --frozen pytest tests/integration/test_manual_versions.py -q --tb=short --durations=3 -k signed_legacy && uv run --offline --frozen pytest tests/integration/test_review_approval.py -k "manual_approval or new_report or upload" -q --tb=short  # 1 + 5 passed, the latter in 29.91 s
uv run --offline --frozen pytest tests/acceptance/test_workbook_examples.py -q --tb=short  # 1 passed
```

Scanned 109 runtime modules for forbidden imports, 295 local file
links and 147 section references without a finding. The named-test
inventory found all plan test names through T14. T15 and T16 have
nine named tests left to implement. Complete the combined regression,
repeat both reviews and run a fresh M3 gate before any local merge.

### M3-I07 · Historical and current reports after repair

The first combined regression covered 171 cases. With the additional
current-approval query, reran the four version cases and the 28 affected
approval, export and UI tests in a clean 6ef0493 archive with the changes.
The original UI guard for an incomplete later report also hid a valid
earlier signature's export (Chrome regression failed in 27.58 s). Compute
the signed and current checks independently in one read snapshot.
Verified in the checkout that the export used the historical report
digest and the worker finished. Then clarified which report was affected
and inspected [both Chrome captures](examples/ui/README.md) at 1440 × 980.
Compared the final eleven code and test files byte for byte with the
isolated browser run.

```sh
uv run --offline --frozen pytest tests/unit/test_candidate_validation.py tests/unit/test_order_validation.py tests/unit/test_review_values.py tests/integration/test_validator_versions.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/integration/test_workbook_proof.py tests/integration/test_export_versions.py tests/browser/test_review_eligibility.py -q --tb=short --durations=5  # 171 passed in 498.85 s
uv run --offline --frozen pytest tests/integration/test_manual_versions.py -q --tb=short --durations=3  # 4 passed in 196.80 s
uv run --offline --frozen pytest tests/integration/test_review_approval.py tests/integration/test_export_api.py tests/integration/test_validator_versions.py tests/browser/test_review_eligibility.py -q --tb=short --durations=3  # 28 passed in 271.27 s
uv run --offline --frozen pytest tests/browser/test_review_eligibility.py -k incomplete_supplement -q --tb=short  # 1 passed in 33.28 s
uv run --offline --frozen pytest tests/integration/test_manual_versions.py tests/integration/test_review_reads.py tests/integration/test_export_api.py tests/integration/test_workbook_export.py::test_approval_uses_signed_report_if_another_is_attached tests/browser/test_review_eligibility.py -q --tb=short --durations=5  # 16 passed in 336.34 s
uv run --offline --frozen pytest tests/browser/test_review_eligibility.py -k "manual_conflict or incomplete_supplement" -q --tb=short  # 2 passed in 64.79 s with the final wording
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
```

Before the final wording change, built with `uv build --offline --wheel`
in a runtime-only source tree. The first comparison helper shadowed
zsh's path variable. Renamed the local variable, checked all 136 source
files and ran the build. Installed the wheel with `uv pip install --offline
--no-deps` into a separate no-dev locked environment. `uv pip check
--offline` passed for 33 packages. `python -I -B` verified import isolation,
wheel content and byte identity. `busconfig doctor` and
`python -B -m scripts.export_examples ../examples` over real PostgreSQL
produced a historical INK.2 approval and a later draft with one unresolved
function and three issues. Checked the five sheet labels and selected
rows and verified the signed hashes and receipt. Recheck packaging and
all layers on the committed candidate. Independent T14 and M3 approvals
and local integration are still pending.

### 2026-12-15 · T14-R11 / M3-I08 · historical file currency

Independent export review of `48211ad..b4eeece` requested R11 and R12.
The corresponding integration review ended without a decision after
flagging I08. The two file findings refer to the same behavior.
The full M3 archive at `5211f00` finished with 1,301 unit + integration,
63 browser and 93 acceptance cases, followed by the artifact check.
The later archive at `b4eeece` is still running separately. Neither
establishes acceptance of the final repairs.

Used `git archive 5211f00`, `uv build --offline --wheel` on `b4eeece`
and two isolated synthetic requests across old and new processes.
The original files and both hashes survived, the valid historical
approval reprinted, and the conflicting new signature returned 409.
An additional check for job currency failed on both projections, which
still indicated current even though there was no effective approval.

Both reads now check the effective signature for approved files.
History reuses the same approval across the list. No change to file
scope at creation, download rights, original bytes or draft pinning.

- `uv run --offline --frozen pytest tests/integration/test_manual_versions.py tests/browser/test_review_eligibility.py -k signed_legacy -q --tb=short` failed on both the API flag and the absent
  historical indicator in Chromium before repair.
- `uv run --offline --frozen pytest tests/integration/test_manual_versions.py tests/browser/test_review_eligibility.py tests/integration/test_export_worker.py -k 'signed_legacy or worker_download_receipt' -q --tb=short` passed all three cases including a normal
  current approved export.
- `uv run --offline --frozen pytest tests/integration/test_export_api.py tests/integration/test_export_versions.py tests/integration/test_export_worker.py tests/browser/test_export_flow.py -q --tb=short` passed 19 checks in 268.01 seconds.
- Ruff, formatting and whitespace checks passed. A separate R12 regression
  (`uv run --offline --frozen pytest tests/integration/test_manual_report.py -q --tb=short`) already fails as expected on an altered
  instance. Its new file is reserved for the next commit.

Next repair R12, then repeat cross-build file reads, both independent
reviews and the M3 gate on the combined committed candidate.

### 2026-12-15 · T14-R12 · binding manual comparisons on read

File currency was repaired in `305225f`. For R12 the review projection
now checks the exact original comparison digest, the result, scope
and request reference and accounts for every manual PASS once. The
validation evidence stays immutable. A mismatched comparison gives
a visible draft with a link to rerun the order. The signed report
is checked independently of later supplements. No planner, inference
or full validation was added to the display path.

- `uv run --offline --frozen pytest tests/integration/test_manual_report.py -q --tb=short` first failed on
  `instance_id`. `uv run --offline --frozen pytest tests/browser/test_review_eligibility.py -k changed_manual_requirement -q --tb=short` failed because
  Chromium did not show the mismatch after a changed requirement.
- `uv run --offline --frozen pytest tests/integration/test_manual_report.py tests/browser/test_review_eligibility.py -k 'manual_pass_requires or changed_manual_requirement or incomplete_supplement' -q --tb=short` passed three targeted
  tests in 46.41 seconds. Changed instances, requirements and comparators
  retained a nominal passing report but disabled approval, returned
  HTTP 409 on submission and failed rendering without publishing a file.
  The original legitimate approval reprinted successfully.
- `uv run --offline --frozen pytest tests/unit/test_candidate_validation.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/integration/test_workbook_proof.py tests/integration/test_manual_versions.py tests/browser/test_review_eligibility.py -q --tb=short` passed 135 cases in 441.58 seconds.
- Checked 299 internal file targets, 148 section links and imports across
  109 runtime modules. Ruff, formatting, `git diff --check` and
  `uv run --offline --frozen python -m scripts.check_artifacts` passed.

Next run both reviews, all M3 layers and the cross-build upgrade on this
committed tree before integrating. T15.1 remains pending the application gate.

### 2026-12-15 · T14-R12b–d / M3-I09 · draft and legacy verification

The export and integration reviews of `802126a` confirmed closure of
the earlier cases and requested changes. See [the findings](reviews/findings.md).
Reviewers ran separate focused tests and exercised actual files and
browser controls. The older `b4eeece` archive finished 1,313 unit and
integration tests in 2,474.73 seconds. These superseded archives remain
separate from final candidate verification.

Two clean `git archive 802126a` builds using `uv build --offline --wheel`
and `cmp` produced byte-identical wheels, SHA-256
`37b171e198e5bc85676c45411b22d2b5baf813ad99ca0f29ad60f97737960c85`. `uv pip check --offline`
verified 33 installed packages. All 136 runtime members matched the
tree. Isolated Python could not import test, synthetic or evaluation
packages. `busconfig doctor` succeeded. The earlier cross-build
regression now passed from an actual `5211f00` process to the installed
wheel. Original files kept their hashes, both conflicting file views
became historical, reapproval failed and legitimate historical reprint
succeeded. Input generation 3 reran as a draft with no choices.

Followed [the demo](review-demo.md) with a temporary Chromium driver and
an installed Uvicorn API and CLI worker, using a schema-specific database
factory only to isolate this run. Applied the six migrations twice,
ran `python -m synthetic.renderers.review --output ../walk-inputs`
in a separate harness, uploaded all six knowledge files and two order
workbooks, ran `busconfig worker --drain`, compared cells B4 and C4,
chose INK.2 and replaced it with WAX.1. The old tab received 409.
Approved WAX.1, queued a file, stopped the API and drained the worker.
After restarting and signing in, downloaded the approved workbook.
A later clear removed the current approval. The earlier file downloaded
again with the original bytes (SHA-256 prefix `308bfee21116`). The
new draft had zero selections (`cbc56e583ff1`). Checked all five sheets,
titles, revision IDs, filters, frozen panes, validation and file hashes
for all three downloads. The final screenshot showed both the historical
file marker and the historical signature. No page errors or off-site
requests occurred.

- `uv run --offline --frozen pytest tests/integration/test_manual_report.py -q --tb=short` initially failed for an
  additional manual result encoded via the comparator. Running it with
  `-k ineligible_supplement` failed on the read flag even though the
  workbook correctly rejected an altered instance. With
  `-k manual_pass_requires`, a further negative case caught a second
  claim on the same reviewer request by a check marked EXACT_FIELD.
- Resolve the effective method in one property with no storage changes.
  Verify each claimed manual result, including claims on request
  references, while retaining drafts with omitted checks. A printable
  incomplete draft now has an explicit regression control.
- `uv run --offline --frozen pytest tests/integration/test_manual_report.py tests/browser/test_review_eligibility.py -k 'manual_pass or changed_manual_requirement or incomplete_supplement' -q --tb=short` passed 4 cases after all
  repairs, including Chromium.
- `uv run --offline --frozen pytest tests/unit/test_identity_contracts.py tests/unit/test_candidate_validation.py tests/unit/test_order_validation.py tests/acceptance/test_workbook_examples.py tests/integration/test_workbook_proof.py tests/integration/test_manual_versions.py tests/integration/test_review_evidence.py tests/browser/test_review_eligibility.py -q --tb=short` passed 190 cases in 550.30 seconds.
- Ruff and formatting passed. Checked imports for 109 runtime modules
  and 299 file links and 148 section links. No broken target found.

Next repeat both independent reviews and the M3 suite on the combined
candidate. No merge, T15 implementation or test-split run yet.

### 2026-12-15 · T14 and M3 · dual approval and installed walkthrough

Both cumulative reviews approved the same source tree at `ec9092b`.
See [acceptance details](reviews/findings.md#t14-and-m3--acceptance-of-ec9092b).
All R01–R12, R12b–d, performance and I01–I09 findings have a
FIXED_AND_VERIFIED disposition. No pending implementation changes.
The full regression on this candidate is still running independently
of the older `802126a` archive. For `b4eeece`, 65 Chromium and 93
acceptance checks and `scripts.check_artifacts` also completed after
the 1,313 earlier checks. This is historical evidence.

Repeated the cold installation from `git archive ec9092b`. The archive
passed Ruff and formatting. Two `uv build --offline --wheel` runs in
different directories and `cmp` yielded the same package SHA-256,
`b6fdccfe3006593f0c6c34d6d0b6464608bf2cd0ce2bf47110b98caca0e11eac`. Verified all 136 installed
runtime resources against the tree, `uv pip check --offline` (33
packages), isolated Python import boundaries and `busconfig doctor`.
The application and worker did not have the test, evaluation or synthetic
code installed.

- Repeated the two-build PostgreSQL exercise from `5211f00` into the
  installed `ec9092b`. Both files retained their SHA-256 values
  (prefixes `3a5d087d28c9` and `d5fd32ed25e8`). A valid historical
  report reprinted. A conflicting old signature was historical on
  both reads, reapproval failed, and re-evaluation remained a draft.
- Repeated the cold [browser walkthrough](review-demo.md) using the
  installed CLI worker and a separate Uvicorn process. Only database
  schema selection was injected for isolation in the disposable test
  database. The same PostgreSQL server remained running. Applied all
  six migrations, then rechecked them unchanged. Native knowledge and
  order uploads, the stale 409, approval, file queue, server restart,
  download and subsequent clearing all passed. Chromium made no off-site
  requests. A visual check of the history page distinguished the historical
  approved file and signature from the current draft. The approved WAX.1
  workbook and the original download after invalidation both had SHA-256
  `30eb0ed04e295c7ff34a8b4a9457c6b5ad573a67874ef557f10dee383e871e09`.
  The draft (`d4a1607ae04a`) selected nothing. Reopened all three downloads
  and checked five sheets, exact decision, report and file hashes.

Next collect full gate results in the isolated source archives. Only a
passing final application gate allows local integration. The validation
and test authoring drafts remain separate. No held-out run has occurred.

### 2026-12-15 · M3 verification before local integration

T11–T14 cover persistence and migration, immutable review and approval,
the durable workflow, API and UI, and the five-sheet exports. See
[dual approval](reviews/findings.md#t14-and-m3--acceptance-of-ec9092b),
the [workflow](review-demo.md) and the [column and inspection notes](export-columns.md).
The [draft](../tests/fixtures/exports/draft.xlsx), [approved example](../tests/fixtures/exports/approved.xlsx)
and [reload results](../tests/fixtures/exports/reload.json) use synthetic data.

Ran these commands in separate clean source archives with the locked
environment, isolated PostgreSQL 16 schemas and local Chromium.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest tests/unit tests/integration -q --tb=short && uv run --offline --frozen pytest tests/browser -q --tb=short && uv run --offline --frozen pytest tests/acceptance -q --tb=short && uv run --offline --frozen python -m scripts.check_artifacts
```

| Git source | Unit and integration | Browser | Acceptance | Artifacts |
|---|---|---|---|---|
| 802126a, preceding repair | 1314 in 2777.39 s | 67 in 693.64 s | 93 in 75.96 s | PASS |
| ec9092b, reviewed candidate | 1315 in 2330.45 s | 67 in 558.52 s | 93 in 54.14 s | PASS |

Both sequences exited zero. No skipped or expected-failure cases.
The artifact checks reproduced the M1 draft and pairs and replayed
the three M2 captures offline. These times include overlapping test
processes. The independently installed application and cross-version
exercises are documented above. The only changes through `af21a36`
since `ec9092b` are in this ledger and the review record.
`git diff --check 48211ad..HEAD` passed.

M3 used approximately 12.1 elapsed hours of focused work including
overlapping checks, about 9.6 h from the first implementation candidates
through review, repairs and regression. Human effort is UNKNOWN.
Estimate 10–18 focused hours for M4. Uncertainties include the frozen
comparison, container toolchain, restore checks and rework. The existing
model comparison provides no adoption evidence. Shared deployment is
outside this goal. Next fast-forward T14 locally, repeat the migration,
export and browser checks, then start T15.1.

### Local M3 integration and T15 scope

Fast-forwarded `codex/t14-workbook-export` to local main
`452cc2a5ee7c019894a19951d3fcc38e4274b442`. The three changed files since
`ec9092b` are the plan, ledger and review record only. On that clean
main, lint, format and diff passed. Ran

```sh
uv run --offline --frozen busconfig db migrate
uv run --offline --frozen busconfig db migrate
uv run --offline --frozen pytest tests/integration/test_workbook_export.py tests/integration/test_manual_report.py tests/integration/test_export_versions.py tests/browser/test_export_flow.py tests/acceptance/test_workbook_examples.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
```

All six migration checksums were current in both passes. 29 tests
passed in 202.56 s. M1 artifacts and three M2 records reproduced.
No outstanding M3 blocker. No remote action. T15 branches here.

T15.1 will pin the mandatory E01–E42 and five operational checks,
keep the original Mica development orders intact and isolate new
validation and test families from the runtime. Corrupted decisions,
lost demands and blanket abstention must fail independent controls.
One isolated contributor owns only the new interlock renderer and its
development acceptance test in a temporary archive of this base.
The integrating author reviews both before adoption. T15.2 will compare
three discovery orientations and two policies on identical row hits,
then isolate normalization, attributes, rules and order validation.
T15.3 will record the policy before one held-out evaluation. Human
review time remains UNKNOWN unless independently measured. No tuning
on test. No real data, paid inference, tagged or remote release.

### 2026-12-15 · T15.1 · native freeze, independent grading and fault matrix

Branch `codex/t15-evaluation` from `452cc2a5ee7c019894a19951d3fcc38e4274b442`.
See [the protocol](evaluation-protocol.md#m4-synthetic-01-review),
[frozen inputs](../evals/gold/release-v1/freeze.json) and
[case-level mandatory results](../evals/reports/v0.1/mandatory.json).
The input inventory hashes to `b72de19e2b39078f3f45ff955c84628c649ba34fd580885cb3072d602a545132`.
The 14 development orders include the original 12 and two M1 demos.
A separate author designed each additional split from the fictional
source contracts before any matching. The original validation and test
papers had SHA-256 `b776f9f81d8d23cf9405dc1962be963a10acd71f5610e9351aa70d5aab2a2537`
and `9b4d05be1b5d0b30ed17ba85f43900e9955c61cd3e3b1f3f2aaacd3132d59816` respectively.
No trial snapshot or optional case entered the comparison.

Checked all table cells against 243 validation and 170 test references.
The static readback covers types, scopes, spans through full text and
exact native addresses. Added seven missing row-label references to
the supplementary development join map after its verifier rejected
dangling endpoints. The original T02 files and answer maps are unchanged.
Compiled no predictions on test or validation. Only the developer-side
data integrity checks opened the reserved files.

Inspected both files from the isolated interlock contributor at this
base, compared SHA-256 and reran the five checks locally, first without
the renderer (five errors), then with it (five passing). The author
also reproduced three unmapped cases before supplying the reviewed
alias. The typed fixture uses native DOCX and XLSX, no Mica publication.
A and B chose I1.1 and I2.1. BOTH remained blocked, with independent
counterexamples for both forced options. The unregistered subject did
not receive a selection.

`pytest tests/acceptance/test_release_gates.py -q --tb=short` initially
failed importing the absent judge. Six passed after the first controls,
then the missing matrix and native audit tests failed as added.
Three further red tests covered pool membership and readiness evidence,
classification of direct joins and rechecking a receipt. Final run 16
passed in 6.73 s. The deliberate omission of line 450 was detected.
`uv run --offline --frozen pytest tests/unit/test_behavior.py tests/unit/test_candidate_validation.py tests/unit/test_planner.py tests/unit/test_order_validation.py tests/integration/test_native_demo.py tests/integration/test_docx_parser.py tests/integration/test_xlsx_parser.py tests/acceptance/test_interlock.py tests/acceptance/test_anchor_integrity.py tests/acceptance/test_m1_pipeline.py -q --tb=short`
passed 391 in 110.45 s. The isolated contributor also reported 299
passing checks on the smaller archive regression.

`uv run --offline --frozen python -m evals.runners.mandatory --output evals/reports/v0.1/mandatory.json`
passed 127 distinct nodes in 122.79 s, including real PostgreSQL and
Chromium. All 42 design scenarios, five operational cases and five
negative controls passed. No missing, skipped or extra nodes.
Repeated the same command to a fresh output after the last judge checks.
127 passed in 120.37 s, `cmp` reported identical receipts. Recombining
each split's input and reference reproduced all 15 original paper cases.
Ruff lint and format (230 files), diff, local Markdown links and import
boundary checks passed. Next T15.2 on development only, then a control
freeze before validation. No release policy yet.

### 2026-12-15 · T15.1 · pre-experiment review corrections

`25b069c` was the original freeze and matrix commit. A read-only reviewer
confirmed five problems, two integration risks and one test gap.
See [A01–A08](reviews/findings.md#t151--independent-review-before-the-validation-experiment).
The paper orders, original answers, split manifest and native hashes
are unchanged. Supplemented the originally explicit human driver
choice in the test paper with its machine-readable ambiguity check
before any execution. The separate criterion SHA-256 is
`a535bc1a450971edaf2cadcff3692de988c957e01669b7c97973d6bff82dc24a`. No test results exist yet.

Reproduced the invalid approved conflict and the invented gap on
development controls. The duplicate's edit distance changed from two
to one when reversing rows. Ran `pytest tests/acceptance/test_release_gates.py
-q --tb=short` with subsets for the new criteria. Red groups of 5, 5, 3
and 7, followed by 21, 26, 29 and 36 passing respectively. The extra
truncated-text probe passed through the independent content comparison
even after updating the temporary inventory hash. Final focused time
6.29 s. Ruff, format, diff and local links passed.
Repeated `python -m evals.runners.mandatory --output <new-path>` with
the local test database and real Chromium. 127 passed in 118.75 s.
`cmp` matched the committed receipt. Request isolated recheck on this
commit while implementing T15.2 with development data only.

### 2026-12-15 · T15.1 · scope and active dependency recheck

Independent recheck of `4073477` closed all original examples and
identified additional A01b, A02b, A04b and A05b/A07b cases. See
[the probes](reviews/findings.md#t151--grader-recheck-at-4073477).
Ran focused `pytest tests/acceptance/test_release_gates.py -q --tb=short`
with the new subsets. Nine, two and four failed before their fixes.
47 passed after owner, applicability, dependency and native endpoint
repairs. 51 passed in 6.29 s after the identifier validation.
Reran the reviewer's `recheck_boundaries.py` and `recheck_more.py`
against the working changes. All 14 handmade development controls
retained full credit. Incorrect target codes lost abstention credit,
false support, stale edges and noncurrent facts failed the gate and
the relabelled bridge raised the expected endpoint error.
Final rerun after the strict identifier change passed the 51 focused
checks. The original 127 mandatory nodes still passed (118.83 s)
and `cmp` again reproduced the receipt. The isolated T15.2 knowledge
fixtures and a red development capture test are deliberately outside
this repair commit. Next recheck and continue development observations.

### 2026-12-15 · T15.2 · isolated native acquisition and control inputs

T15.1 reviewer approved `862dde0`. See [findings](reviews/findings.md).
Inspected the isolated knowledge contributor's renderer and acceptance
test from the pinned base and checked both hashes on transfer. No editor
was allowed to run a validation or held-out application case. The first
local import failed without the helper. Under `uv run --offline --frozen`:

- `pytest tests/acceptance/test_knowledge_ablations.py -q` passed 15
  in 7.80 s. `pytest tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py tests/integration/test_knowledge_release.py tests/integration/test_native_demo.py -q --tb=short`
  passed 153 in 48.92 s.
- `pytest tests/acceptance/test_evaluation_capture.py -q --tb=short` first lacked the module,
  then reproduced an import failure on a symlinked Python installation,
  a non-JSON control date and a joint-edge false rejection. Resolve
  standard library paths, encode the control in JSON mode and retain
  the distinction between the active rule and the physical connection.
  Four tests passed in 18.83 s. A full development-only function probe
  found the M40 adapter issue and M38 correctly refusing a duplicate
  submission with an incomplete search. Keep the latter in the ledger.
- `pytest tests/acceptance/test_release_gates.py tests/acceptance/test_knowledge_ablations.py tests/acceptance/test_m1_pipeline.py tests/acceptance/test_anchor_integrity.py tests/acceptance/test_interlock.py -q --tb=short`
  passed 163 in 70.94 s. Ruff, format, diff and local links checked.

Next, replay identical row bytes with an independent diagnostic scorer.
Compare the three end-to-end arms, run the four separate controls and
check the manifests on development. Predeclare limits and commit the
experiment before running validation. No policy or held-out run yet.

### 2026-12-15 · T15.2 · paired evaluation engine before validation

Baseline `de96ad2`. Extended the M1 entry point. Rebuild the split,
stage one order per worker, run discovery for every order, replay
the frozen row bytes, then run the controls. The evaluator recomputes
typed scores without the production comparator. Check the exact order,
source ledger and clause spans, versions, knowledge, settings, obligations,
candidate family inventory, attempted and completed checks, reasons
and original case population before aggregating. Compress the raw JSON,
leave per-case and summary records readable. Persist acquisition errors
with a failing gate. Keep archival verification separate from execution.

A development-only Python harness using `materialize`, `capture` and
`compare` on 14 orders measured 12/14 row and 13/14 function and hybrid
complete outcomes. Fixed-row map matches were 8/14 score-only and 12/14
checked. Six fixed searches were incomplete. M38 rejected the duplicate
but did not complete. On `complete`, all four trim rows were truncated at
one result outside the confirmed set. The row frontier stayed incomplete.
No application changes or threshold adjustment. Replayed the temporary
set through the report writer and readback for an engineering check.
These provisional records are outside the release directory.

The initial paired tests failed on missing imports. Altered bytes and
a failed acquisition had no writer or verifier yet. After implementation
58 release tests passed. Two more red probes showed a resealed trace
could drop its final clause and a disabled capture could carry hidden
advice. Bind every row to the order, its ordered clauses and block text,
and reject model metadata in deterministic records. 60 passed in 25.09 s.
Separate bounded advice and first-execution tests first failed for absent
modules. No network calls in these controls. Final commands:

- `pytest tests/acceptance/test_release_gates.py -q --tb=short tests/acceptance/test_evaluation_capture.py`
  passed 69 in 48.61 s.
- `pytest tests/acceptance/test_m1_pipeline.py tests/acceptance/test_anchor_integrity.py tests/acceptance/test_knowledge_ablations.py tests/unit/test_retrieval.py tests/unit/test_model_comparison.py tests/unit/test_model_contracts.py tests/unit/test_model_sources.py tests/integration/test_model_comparison_report.py tests/integration/test_model_adapter.py -q --tb=short`
  passed 378 in 107.95 s.
- Ruff, formatting, links and diff checks passed.

Next run the committed development experiment and review this engine
independently before freezing the source and limits for validation.
Validation and held-out application execution remain untouched.
The T15.3 entry point was included now to pin the same software and to
exercise refusal of an early or repeated test attempt. No policy issued.

### 2026-12-15 · T15.2 · development preflight and independent B01–B07 remediation

`d5f5d73` on the evaluation branch. Ran
`python -m evals.runners.ablate_retrieval --split study-dev --output <fresh-path>`.
The complete development ledger and readback passed with the same
12/14, 13/14 and 13/14 discovery results as the pilot. The
[review](reviews/findings.md#t152--preflight-review-at-d5f5d73) requested
changes to evidence verification before sealing. The original trial is
engineering evidence only. Validation and test business data remain unused.

Additional probes outside the release populations used the following paths.

- A development-only native size probe used `append_order` and `capture` with
  8,342 characters, 435 clauses and a final unsupported exception.
  Length and final-clause hash agreed. One residual blocked eligibility.
  Pipeline elapsed 4.725 s. No inference.
- Launched the private offline CPU service with `python -m scripts.serve_model`
  and ran `python -m busconfig.models.probe --exercise-failures`. Probe,
  two intentional schema rejections and three 100 ms timeouts passed.
  Ran `capture(..., audit=False, advice=True)` on development M36 (no
  applicable packet or call) and complete (one local HTTP call, 2,375
  input and 317 output tokens, 20.418 s). INVALID_CANDIDATE_ID, unchanged
  deterministic output. Stopped the local process. These probes do not
  replace the subsequent paired model comparison.
- Reproduced the reviewer counterexamples using copies of the committed
  build's development records. Eight of nine focused tests went red.
  Two interruption/reopen tests also failed. Preserve the source records,
  audit all membership, direction and check projections, bind advisory
  coverage and persist the attempt ledger before a dispatch. Replayed
  all 12 projection probes against new captures. Each was rejected.
  A new Shelf probe exercised lexical and widened limits, with one and
  seven retrieved revisions respectively. Replaying the full 14 orders
  through `_gather`, `_report` and `verify` exposed input iteration order
  dependence. Sort the registered case list explicitly. The replay then
  passed with 31 files plus the manifest and 225 ordered journal entries.
- `pytest tests/acceptance/test_release_gates.py -q --tb=short tests/acceptance/test_evaluation_capture.py`
  passed 80 in 50.70 s, then 88 in 55.83 s with the additional controls.
- `pytest tests/acceptance/test_m1_pipeline.py tests/acceptance/test_knowledge_ablations.py tests/unit/test_retrieval.py tests/integration/test_model_comparison_report.py -q --tb=short`
  passed 157 in 80.77 s.
- Ruff, formatting, documentation links and diff checks passed.

Next request a fixed-commit recheck. An independent audit of main at
`452cc2a` identified prerequisite gaps EG-01 through EG-05. Repair those
on a separate branch, validate and review before freezing the runtime.
Repeat the development capture on the integrated software. No formal
evaluation, adoption decision or test launch yet.

### T15.2 · Reconcile reported and original evidence

2026-12-16. The [second development review](reviews/findings.md#t152--development-receipt-audit-on-724a81f)
verified B03 and B05–07 and requested further work on B01, B02
and B04. I reproduced the failures at 724a81f. The new permanent
suite failed 26 cases on that base and passed 26 in an isolated copy.
I reviewed the witness reconstruction against the real payloads,
copied the three reviewed files into the dedicated T15 worktree
and verified its own Python imports after `uv sync --locked --offline`.

I executed two synthetic development captures in private archive
copies, each with 14 orders. Both used the original 724a81f input
revision and computed the actual code fingerprints in their own tree.
The second tree contained the repairs. Neither capture is the release
measurement. These were the commands with `$work` pointing to local
scratch and `$repo` to the checkout containing the interpreter.

```sh
cd $work/b15-red && export PYTHONPATH="$PWD/src:$PWD" && export PYTHONDONTWRITEBYTECODE=1
$repo/.venv/bin/python -B -c 'from pathlib import Path; from evals.runners import study as s; assert Path(s.__file__).is_relative_to(Path.cwd()); assert s.execute("development",Path("review-development"),"724a81f35030ecdd9cb5577603100a0babff9e19")'
cd $work/b15-red && export PYTHONPATH="$PWD/src:$PWD" && export PYTHONDONTWRITEBYTECODE=1
for f in source controls archive; do $repo/.venv/bin/python -B ../t15b-probes/recheck_$f.py || exit 1; done
cd $work/audit15 && export PYTHONPATH="$PWD/src:$PWD" && export PYTHONDONTWRITEBYTECODE=1
$repo/.venv/bin/python -B -c 'from pathlib import Path; from evals.runners import study as s; assert Path(s.__file__).is_relative_to(Path.cwd()); assert s.execute("development",Path("review-development"),"724a81f35030ecdd9cb5577603100a0babff9e19")' && (
cd $work/audit15 && export PYTHONPATH="$PWD/src:$PWD" && export PYTHONDONTWRITEBYTECODE=1
for f in source controls archive; do $repo/.venv/bin/python -B ../t15b-probes/recheck_$f.py || exit 1; done
)
```

The original receipts rejected changes after the external seal.
Before that seal, seven incorrect observations and a coverage control
for a different order received credit. Removing the switch row from
M36 changed the score result from GLINT.1 to SHADE.1. Both joint
traces on M40 could fail without losing credit. Four altered copies
also survived an archive replay. On the repaired implementation all
eight local checks rejected the changes. The archive replay now
reports the wrong validation payload on E01, missing rows on M36,
incomplete independent checks on M40 and different decision sources
on complete. Unchanged development outcomes remained 12/14 for row
and 13/14 each for function and hybrid.

```sh
uv run --offline --frozen pytest tests/acceptance/test_observed_integrity.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_evaluation_capture.py tests/acceptance/test_release_gates.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_m1_pipeline.py tests/acceptance/test_knowledge_ablations.py tests/acceptance/test_anchor_integrity.py tests/acceptance/test_interlock.py tests/unit/test_retrieval.py tests/integration/test_model_comparison_report.py -q --tb=short
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
```

The T15 worktree passed 26 targeted tests, 88 capture and gate tests
and 218 affected tests. Lint, formatting of 243 files and whitespace
checks passed. Request a new fixed-commit review. The release protocol
must wait for earlier-gate integration and the corresponding observation
version checks. No validation or held-out business run was made.

### T15.2 · Check measurement witnesses

2026-12-16. The [independent preflight](reviews/findings.md#t152--measurement-witnesses-on-929fe50)
closed B01b, B02b and B04b at `929fe50`. I reproduced W01–07 before
changing the observer. The reviewer had a genuine development receipt
with SHA-256 `9b697680f6add78fdec0f59ff275e9aa743624a1874cb71ebf1800472a3890bb`.
The altered development archive
`7d856698a50aabd87481eb3584812433416db9fc5d8c17be2036fabcf4a3b08c`
verified with its own digest. The original pin refused it. This
prompted a check on the inputs of the first measurement.

I used scratch archives of `929fe50` and its development captures.
The first permanent preparation, field and normalization cases failed
33 times with one control. The excluded winner also reproduced.
An isolated implementation verified the ranking and unknown-function
cases. Three fixtures initially did not introduce a broad-only token.
With those corrected, each demonstrated the missing rejection.
I inspected that implementation and merged just three functions
and the import into my updated observer. The isolated ranking changes
passed 22 tests and 42 affected cases. All 59 adjacent hit exchanges
and 27 deletions of identity sources were refused. Nine additional
native orders or policy combinations ran. The combined focus passed
83, and affected tests passed 306. Another six failures showed that
the disabled language control could still change a disposition, drop
an issue or add a requirement. Fixed those cases and checked the
original 14 controls. The final focus passed 89.

The following commands ran in the disposable development directories
with `$repo` pointing to the checkout containing the interpreter.
Temporary reviewer scripts and captures are local diagnostic material.
The permanent tests below retain the conditions.

```sh
cd "$work/bc-verify"
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
p="$repo/.venv/bin/python"
$p -u -B -c 'from pathlib import Path; from evals.runners import study as s; assert Path(s.__file__).resolve().is_relative_to(Path.cwd()); assert s.execute("development",Path("review-development"),"929fe50fcbb101c8da6c0b7d45f0e90dacb201f5")'
$p -u -B witness_archive.py
```

The trial used the base commit ID and its own computed software
fingerprints, including the new capture and ranking code. Manifest
`8dc2546851852a27bdbd5f3adab6f9151b41d97a8c10f81430fe50f1bd54cc85`
passed. The altered run failed on all five orders. E01 had a changed
interpretation, M32 a different first hit, M38 missing preparation,
M40 a false owner and complete a different source operand. I also
verified the same 31 files with the stricter normalization rules.
An initial interpreter path check failed before evaluation. I used
`python -PBu -` with the revised module path first, verified that
import and called `study.verify` with the recorded digest. Readback
passed for 98 pipeline records, 120 packets and 14 controls. Replaying
the reviewer's individual probes refused 28 inconsistencies and
accepted all six real named-function captures. Correct development
outcomes remained 12/14 row and 13/14 function and hybrid. Map-only
replay was 8/14 by score and 12/14 with checks. Six checked replays
had incomplete searches.

On the actual T15 worktree I then ran these commands.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_observed_integrity.py tests/acceptance/test_row_proofs.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_evaluation_capture.py tests/acceptance/test_release_gates.py tests/acceptance/test_m1_pipeline.py tests/acceptance/test_knowledge_ablations.py tests/acceptance/test_anchor_integrity.py tests/acceptance/test_interlock.py tests/unit/test_retrieval.py tests/integration/test_model_comparison_report.py -q --tb=short
```

Ruff passed, 246 files were formatted, whitespace passed and the
test commands passed 89 and 306 cases. W01–07 are FIXED_AND_VERIFIED
by the author. Request a new independent review of the fixed commit.
The earlier application corrections are on a separate branch. Reconcile
the version receipts and repeat development after their integration.
Nothing in this entry is a registration, validation or held-out run.

### T15.2 · Reconcile source and decision inventories

2026-12-16. The [independent review](reviews/findings.md#t152--contradictory-observations-before-the-first-seal)
on `e5efc13` reproduced the genuine development run
`bef46b1eee3b525a61f9614e1aa844f0922dcb858f6e2153b77c8ad2937326f9`.
The reviewer's independent recount agreed. Rebuilding the manifest
for six coupled substitutions produced
`a7783d1dbb9fca3f31cddda54936d498c7019762e8b390cd20de3fe1ecb7e464`.
This inconsistent population passed its own first check. Hybrid correct
orders increased from 13 to 14 of 14. Candidate checks fell from 182 to
172, incomplete checks from 56 to 50 and unique assessed revisions from 43 to
41. Literal assertions in the disabled control rose from 101 to 106.
Replaying against the original digest failed as intended. No evidence
of these changes was found in the genuine archive.

I replayed the reviewer cases in a disposable archive and tested the
related boundaries independently. M38 could lose its source stop, M36
could lose the origin of a blocker, M40 lost four local checks and two
unknowns and E01 gained five literal claims. A separate artificial
reference for M40 changed evidence coverage from 4/5 to 5/5. A process
interruption also lost the first optional advice result. No live model
was needed for these controls.

```sh
cd "$work/t15-ir"
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
p="$repo/.venv/bin/python"
$p -Bu preflight.py
$p -Bu scope_probes.py
$p -Bu joint_probes.py
$p -Bu extra_cases.py
$p -Bu type_and_assembly.py
```

The first permanent comparison set had 16 failures and one pass.
I corrected the unsupported registration and participant fixtures
and reproduced six type and assembly failures. Three interruption
controls failed. Separate isolated implementations first reproduced
47 decision and 22 source failures. The expanded suites passed 68
decision and 40 source checks. I inspected both sets of changes and
combined them with the local comparison, source blocker, disposition
and advice fixes. A trial on genuine records caught seven rejected
applicability cases and nine with an ablated attribute definition.
Preserve the applicability references and keep a missing field's
assigned requirement. Recheck the initial automatic revision and
the full approval state even on a clean report.

```sh
$p -Bu ir_invalid.py
$p -Bu ir_ready.py && $p -Bu trial.py && $p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observed_integrity.py tests/acceptance/test_capture_origin.py tests/acceptance/test_decision_inventory.py tests/acceptance/test_advisory_journal.py tests/acceptance/test_row_proofs.py -x
```

The trial accepted 98 genuine records and eight supplementary examples.
All six coupled substitutions now fail before a complete summary can
be written. The first verification wrapper expected an exception where
the report builder returned false. Corrected the wrapper and verified
six per-order errors, no successful summary and refusal even with a
recomputed digest. The original manifest still hashed to
`8dc2546851852a27bdbd5f3adab6f9151b41d97a8c10f81430fe50f1bd54cc85`.
The scratch tests passed 221. Following a host restart I repeated the
following in the actual T15 worktree.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_observed_integrity.py tests/acceptance/test_capture_origin.py tests/acceptance/test_decision_inventory.py tests/acceptance/test_advisory_journal.py tests/acceptance/test_row_proofs.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_evaluation_capture.py tests/acceptance/test_release_gates.py tests/acceptance/test_m1_pipeline.py tests/acceptance/test_knowledge_ablations.py tests/acceptance/test_anchor_integrity.py tests/acceptance/test_interlock.py tests/unit/test_retrieval.py tests/integration/test_model_comparison_report.py -q --tb=short
```

Ruff passed, 253 files were formatted, and whitespace passed. The
focused and affected commands passed 221 and 306 cases respectively. The author checks address IR01–09. Require independent
review of the cumulative candidate and repeat development with the
approved upstream changes. The registration, validation and held-out
evaluation remain pending.

### T15.2 · Verify the original workbooks and search limits

2026-12-16. The [cumulative review of 1635ad2](reviews/findings.md#t152--cross-check-the-source-and-search-at-1635ad2)
returned CHANGES_REQUESTED. The reviewer independently enumerated
the complete development experiment. Its untouched results agreed
with the prior implementation. A new first seal also accepted six
orders with contradictory observations. The original pin detected a
later replacement, but it could not detect an invalid first result.

In an isolated copy I reproduced the row disposition error, then
independently changed a native value and a projection on complete,
the ambiguity evidence and leaf count on M39, the connection edge
on M40, the context on M42, the unresolved inventory on E19 and the
visit count on E01. All eight additional changes were accepted.
The new permanent search checks first failed 13 of 13 and the
second group failed 19 of 21. Checking clarifications initially
rejected genuine orders with an omitted empty list. After handling
that encoding, all 21 passed and all 98 development captures were
again readable. The two isolated implementation reviews used these
same original workbooks for typed values and special decision
tables. The independent typed controls went from 25 failures and one
pass to 30 passes, with 218 related passes. The table work first
failed on the three reader substitutions, then passed 21 checks
and a further 23 related checks.

I inspected both changes, combined their source checks and repeated
the complete archive experiment in a temporary directory. These
local diagnostic scripts are outside the tracked application.

```sh
cd "$work/t15-frontier"
export PYTHONPATH="$PWD/src:$PWD:$work/reviews/t15_ir_review"
p="$repo/.venv/bin/python"
$p -Bu -P trial.py
$p -Bu -P trial2.py
$p -Bu -P archive_controls.py attempt2
```

The original development manifest remained
`4bba23f1ec8bc9a15ccd704c48351996ae0f20e2956ee37634de97f86275c26b`.
All 14 per-order records and the aggregate were identical on
readback. The reconstructed measurement manifest was
`9ea987f96ccef33c9f2f795a6c4fcb72347a55ec55a69ed17c3f0311661ecbd2`.
All eight substitutions and three faulty reader runs failed,
including an omitted submission row on M38 and altered parent
metadata on M42. With the six orders changed together, the new
first measurement recorded six errors, produced no summary and
failed even against its own new digest. None of these previews
is a release measurement.

The combined scratch run passed 303 and failed one test that
removed an issue but left a clarification referring to it. The
checker correctly rejected that change earlier than this test
expected. Keep the separate unbound-clarification check. Remove
only the relevant clarification in the fact-conflict probe so it
reaches the intended check even when several questions exist.

Repeated the following from the linked evaluation worktree at
`1635ad2`, with the nine files compared to the reviewed copy.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_decision_inventory.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_row_proofs.py \
  tests/acceptance/test_native_values.py \
  tests/acceptance/test_decision_sources.py -q --tb=short
uv run --offline --frozen pytest \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/unit/test_retrieval.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
```

The first linked run passed 305 tests. One fixture still assumed a
single clarification. Select the answer by the issue ID. On the
final files Ruff passed and 256 files matched the formatter. The
focused and related suites each passed 306 tests.

Next obtain a new independent review of the complete comparison
feature. Then integrate the prerequisite application versions and
recheck the combined controls before registering any experiment.
Validation, test and the M4 advice experiment remain unopened.

### T15.2 · Verify clauses, links and search prefixes

2026-12-16. The [fresh independent review](reviews/findings.md#t152--reconcile-the-first-capture-at-e71800c)
of `862dde0..e71800c` returned CHANGES_REQUESTED. It demonstrated
that the changed output of an acquisition process could reach the
first measurement while appearing internally consistent. The
unchanged archive digest continued to protect subsequent readbacks.

I reproduced the search, link, disposition and target issues in a
fresh isolated copy of `e71800c`. All 30 new checks initially failed
to reject the altered evidence. Two more tests showed that the
family issue could disappear entirely or two requirement citations
could be exchanged. The reviewers' original five branch changes
were all admitted. I separately reproduced an unregistered link
policy on the original unversioned profile. The additional direct
advice-order control already passed on the repaired observer.

Two developers used separate archives of the same commit. One
recreated an altered trim reading and wrong requirements. The first
12 failures included a real faulty producer. The original observer
also accepted two changes to field visibility. The 36 final clause
controls and two prior typed tests passed. The other developer used
offline HTTP transports and a development packet. Twelve of 19 new
checks initially failed. After correction the advice and journal
suites passed 22 cases. Five capture tests passed with nine deselected
and 67 model comparison checks passed. I inspected both diffs and
integrated the changes with the link and search proofs.

```sh
p="$repo/.venv/bin/python"
cd "$work/irrr-native-fields"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_native_clauses.py
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/acceptance/test_native_values.py::test_typed_properties_survive_both_vocabulary_controls \
  tests/acceptance/test_capture_origin.py::test_native_control_keeps_ordinary_properties_and_a_named_unknown
cd "$work/irrr-advice-status"
export PYTHONPATH="$PWD/src:$PWD"
$p -B advice_control.py
$p -B status_control.py
$p -B -m pytest -p no:cacheprovider tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_advisory_journal.py -q --tb=short
$p -B -m pytest -p no:cacheprovider tests/acceptance/test_evaluation_capture.py -k 'advice or profiles' -q --tb=short
$p -B -m pytest -p no:cacheprovider tests/integration/test_model_comparison_report.py -q --tb=short
$p -B recheck_status.py
```

The complete 14-order simulated journal included seven rejected
attempts. Rebuilding it with invented counts, entirely absent usage
or only transport failures failed the audit. One metered truncation
and six rejections yielded one confirmed inference and zero usable
proposals. This earlier client could record usage after a failed
connection close. Reconcile the newer client and its shared attempt
checks during integration. No real advice run has been started.

For the combined development preview I used the following local
diagnostics. The temporary scripts exercise original, unregistered
measurements on development only.

```sh
cd "$work/t15-search-recheck"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_search_evidence.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_search_evidence.py \
  -k 'cannot_lose or own_assertions'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_native_clauses.py tests/acceptance/test_advisory_status.py \
  -k 'not completed_search and not zero_choice and not cannot_lose'
$p -Bu preflight.py verify
$p -Bu six.py rerun1
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_search_evidence.py \
  -k 'versionless or first_revision'
```

The intermediate 68 tests passed with 19 deselected. All 32 search
and evidence controls then passed. The two additional policy and
advisory checks went from one failure to both passing with 32
deselected. Replaying 98 pipeline observations and 14 score-only
controls reproduced every development record and aggregate from
the original manifest
`4bba23f1ec8bc9a15ccd704c48351996ae0f20e2956ee37634de97f86275c26b`.
Whole-order scores remained 12/14 for row and 13/14 for function
and hybrid. These are development diagnostics.

The contradictory archive
`0ec49b5e9931fb54da813af6dd85ac1487f3629eb0fe21a9a6ec0898e9fc0c80`
previously scored 13/14 for all three policies. I checked the
original file hashes, then replayed all 14 inputs through the
repaired measurement step. Eight observations remained admissible.
Each of E01, M32, M37, M41, M42 and complete failed for its own
changed field. The 14 captures remained intact, the gate failed
and no Markdown or JSON summary was created.

I compared all twelve source and test files on the linked T15
worktree with the isolated copy. The linked commands were

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_decision_inventory.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_row_proofs.py \
  tests/acceptance/test_native_values.py \
  tests/acceptance/test_decision_sources.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/unit/test_retrieval.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
```

Lint, formatting across 262 files and whitespace checks passed.
The focused group passed 395 cases in 710.39 seconds. The
affected regression passed 306 in 359.29 seconds.

Next review the cumulative measurement feature, then integrate the
verified prerequisite versions and check the combined controls. No
validation or held-out business measurement has taken place.

### T15.2 · Bind the measurement to its original rows

2026-12-16. The [independent review](reviews/findings.md#t152--check-native-ownership-and-candidate-evidence-at-295797c)
of `862dde0..295797c` requested changes before registration. I
copied its synthetic development probes into a private archive of
`295797c` and checked the retained records before and after changing
the verifier. These diagnostics used the root interpreter.

```sh
cd "$work/t15-origin-validator"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -Bu verify_prior.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_scope.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_scope.py -k 'candidate_partition'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_scope.py -k 'staged_dispatch'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_scope.py tests/acceptance/test_advisory_journal.py tests/acceptance/test_advisory_status.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_scope.py -k 'signature_references'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_scope.py -k 'signature_references or instance_owner'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_capture_origin.py -k 'resealed_packet_requires_exact_native_evidence'
$p -Bu verify_prior.py
$p -Bu preflight.py verify
```

- The previous verifier accepted all five contradictory receipts.
  The nine first regression cases failed. A partial fix still
  accepted the invented exclusion. Five of seven candidate partition
  controls and all three changed dispatcher controls failed before
  their fixes. The first expanded check passed 41 tests. I corrected
  an assumption that every packet has a nonempty assertion list.
- Two additional worker changes attached a foreign fitment or
  signature to an otherwise valid exclusion. Both were accepted
  before the same-row check. The extra check initially reported a
  row problem before the more specific instance mismatch. After
  ordering these diagnostics, all four worker probes passed.
- With the final changes all five contradictions were rejected and
  the three ordinary controls remained admissible. A missing schedule
  alone remained measurable, with the expected loss of credit.
  I regraded an earlier unregistered 14-order development archive
  (manifest SHA-256 `4bba23f1ec8bc9a15ccd704c48351996ae0f20e2956ee37634de97f86275c26b`).
  All 98 pipeline observations and 14 score-only replays reproduced
  the complete original grades and summary. Complete orders stayed
  12/14 for row and 13/14 each for function and hybrid. These are
  diagnostics on the earlier application build.
- The linked focus run passed 414 cases and exposed two missing or foreign assertion
  references raising KeyError. These records did not earn credit.
  Reject with an explicit evidence error before looking up an
  assertion. The nine isolated packet checks, five contradictions
  and full archive regrade then passed again.

I compared all twelve changed files in the T15 worktree with the
verified copy and ran these offline checks.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest \
  tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_decision_inventory.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_row_proofs.py \
  tests/acceptance/test_native_values.py \
  tests/acceptance/test_decision_sources.py \
  tests/acceptance/test_observation_scope.py -q --tb=short
uv run --offline --frozen pytest \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/unit/test_retrieval.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
```

Ruff passed and all 264 files met formatting checks. The 416 focused
cases passed in 570.93 s and all 306 regression cases passed in
477.23 s. IR4-01–04 FIXED_AND_VERIFIED locally. Independent acceptance
pending.

Next review the cumulative evaluation feature and integrate the
separately reviewed prerequisite branch before registration. No
validation or held-out measurements were made.

### T15.2 · Verify the basis for each demand and comparison

2026-12-16. The [independent review](reviews/findings.md#t152--verify-each-demand-and-packet-at-80f84ef)
of `862dde0..80f84ef` requested changes after confirming IR4-01–04.
I checked the altered receipts against an archive of `80f84ef` and
added faults to the isolated development dispatcher. Neither a
matcher decision nor its own citation list establishes the truth
of that list. Check current demand support, coverage and open
questions against each verified native row.

```sh
cd "$work/t15-demand-audit"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_demand_evidence.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_demand_evidence.py tests/acceptance/test_advisory_status.py -k 'independent_discovery or preflight_failure'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_demand_evidence.py tests/acceptance/test_observation_scope.py tests/acceptance/test_advisory_status.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_demand_evidence.py -k 'signal_ids or bindings'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_demand_evidence.py tests/acceptance/test_advisory_status.py -k 'signal_ids or bindings or preflight_failure'
$p -Bu preflight.py
$p -Bu frameprobe.py
```

All eight initial evidence probes and all six audit and missing-call
probes failed before repair. Six targeted and 54 combined cases
passed after the first changes. I then found an extra signal could
enter a packet. The first binding control used an invalid reference,
then hit the existing local-proof rejection. Verify the registered
scope before the downstream proof. All five scope and preflight
controls passed, including the legitimate allocated comparison.

The private preflight driver checked the earlier development manifest
`4bba23f1ec8bc9a15ccd704c48351996ae0f20e2956ee37634de97f86275c26b`,
all 112 observations and their 14 case records. It verified identical
summaries after rescoring. The frame probe rejected audit reuse on all
three discovery arms. Seven comparisons could proceed to the transport,
six had no comparison and one reproduced the preflight failure. These
probes made zero model calls. They are development diagnostics only.

In the linked worktree, with PYTHONPATH unset, I compared each changed
module and test to the private copy and ran the following checks.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_demand_evidence.py \
  tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_decision_inventory.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_row_proofs.py \
  tests/acceptance/test_native_values.py \
  tests/acceptance/test_decision_sources.py \
  tests/acceptance/test_observation_scope.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/unit/test_retrieval.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
```

All 433 focused cases passed in 622.69 seconds. The 306 related
cases passed in 396.34 seconds. Lint, the format check on 266
files and whitespace checks passed. Both development drivers also
passed again after tightening the signal checks. IR5-01–04
FIXED_AND_VERIFIED locally. Independent acceptance pending.

Next obtain a fresh review and reconcile the outstanding input and
version changes before registration. No validation or test split
was measured.

### T15.2 · Check native disputes and sequential controls

2026-12-16. The [review of 06c35c8](reviews/findings.md#t152--verify-native-disputes-and-measured-controls-at-06c35c8)
requested changes. A fabricated dispute on M36-r1 changed its
advisory packet without changing the reported score. A second
probe changed 8,507,610 ns to 920,226,053,900 ns in E01. Five
controls were passing on earlier unrelated rejections. I traced
the review probes, reconciled the separate claims and controls
changes and verified the combined evaluator. No frozen source,
gold answer, metric threshold or application file changed.

```sh
cd "$work/t15-ir6-claims"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_source_conflicts.py \
  tests/acceptance/test_demand_evidence.py::test_each_demand_cites_exactly_its_own_native_support tests/acceptance/test_demand_evidence.py::test_candidate_questions_and_issues_come_from_the_parent_order tests/acceptance/test_native_values.py::test_conflicting_typed_inputs_need_their_original_blocker tests/acceptance/test_decision_sources.py::test_native_revision_is_checked_even_if_the_inventory_disagrees
cd "$work/t15-ir6"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py -k 'normalization_needs or normalization_and_pipeline or normalization_totals or advice_summary_must or existing_test_inventory or sealed_test_never or test_inventory_missing'
$p -Bu preflight.py
```

Eight negative controls initially accepted unsupported changes.
The isolated claims checks passed 27 cases in 118.21 seconds.
The added identity conflict was rejected on each recorded arm
without model calls. The time and control selection had 17 failures
and one pass in 25.30 seconds. After the repair and a further
unsealed-directory case, 19 passed in 18.23 seconds. Each altered
comparison now starts from a valid pair and reaches its own
rejection. A sealed destination must invoke verification even
if the archive directory has disappeared.

Rechecked the 14 development cases and 112 observations in the
earlier scratch preflight
`4bba23f1ec8bc9a15ccd704c48351996ae0f20e2956ee37634de97f86275c26b`.
The retained runtime and acquisition script matched. Case records
and summary were byte-identical. The respective row, function
and hybrid complete-order counts were 12, 13 and 13 out of 14.
This was a consistency check on a previous build, outside registration.

From the linked T15 tree after comparing all nine files with
the tested copy, ran the following.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_source_conflicts.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_demand_evidence.py \
  tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_decision_inventory.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_row_proofs.py \
  tests/acceptance/test_native_values.py \
  tests/acceptance/test_decision_sources.py \
  tests/acceptance/test_observation_scope.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/unit/test_retrieval.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
```

The focused selection passed 547 tests in 702.83 seconds and the
related regression selection passed 218 in 176.11 seconds. Lint,
format on 267 files and whitespace checks passed. IR6-01–03
FIXED_AND_VERIFIED locally. Independent acceptance pending.

Next re-review the complete observation boundary and reconcile
the newer source policies, then verify the actual integrated
candidate before registration. The held-out run has not started.

### T15.2 · Check interpretation evidence and reopen the advice run

2026-12-16. [Independent review](reviews/findings.md#t152--check-the-entire-source-inventory-and-stored-advice-at-263c330)
of `862dde0..263c330` requested changes. I read the E19 dispatch
fault and the replacement parse receipt. The reviewer reproduced
a false question in the eight-arm development score and an
incomplete input in both interpretations of a ready order.
The persistence fault used a synthetic stale snapshot.

```sh
cd "$work/t15-ir7"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_unparsed_evidence.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_unparsed_evidence.py -k actual_requirement_question
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_parse_inventory.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_parse_inventory.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_native_clauses.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_unparsed_evidence.py tests/acceptance/test_source_conflicts.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_parse_inventory.py -k 'vocabulary_question or enabled_interpretation'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_parse_inventory.py tests/acceptance/test_advisory_journal.py
$p -PBu ../t15-ir6/preflight.py
```

Five unsupported changes were accepted and one positive case passed.
Three initial faults were rejected by the application itself. I replaced
them with two valid captures that omitted the source of a real
baseline or catalog question. Both escaped detection before the fix.
The full source selection passed 21 cases in 119.95 seconds.

All ten initial parse faults escaped detection. A first revision
assumed a fixed third-row header, giving 60 passes, one failure and
25 fixture errors. After checking each header against its own
first data row, all 86 passed in 109.37 seconds. Of two extra cases,
the base vocabulary still accepted a changed message. Both controls
now use the original clause text. The combined parse and advice checks
passed 25 cases in 21.57 seconds. I verified the earlier 14 development
orders and 112 retained observations again. The scores and summary
matched the original `4bba23f1…` scratch result byte for byte.

A separate implementer fixed the persistence fault in an isolated
copy. I read both diffs and verified the two file hashes before
combining the fixes. These were the implementer's checks.

```sh
cd "$work/t15-ir7-advice"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_advisory_journal.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_evaluation_capture.py::test_advice_summary_must_describe_the_compared_revision \
  tests/acceptance/test_evaluation_capture.py::test_disabled_and_live_profiles_are_disjoint
```

The journal suite had eight failures and four passes before the
repair. The expanded 13 passed, with 39 passes in 26.72 seconds in
the related group. The first acquisition verifies the complete
payload before checking the journal. A stale but valid compressed
prefix cannot produce a summary or trigger an automatic retry.

In the linked T15 checkout I compared all eight files with the
combined scratch copy, then ran the following.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_unparsed_evidence.py \
  tests/acceptance/test_parse_inventory.py \
  tests/acceptance/test_source_conflicts.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_demand_evidence.py \
  tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_decision_inventory.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_row_proofs.py \
  tests/acceptance/test_native_values.py \
  tests/acceptance/test_decision_sources.py \
  tests/acceptance/test_observation_scope.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/unit/test_retrieval.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
```

On the T15 worktree, 577 focused tests passed in 709.28 seconds
and 218 related checks passed in 163.96 seconds. Ruff passed,
all 270 files were formatted and the diff check passed. IR7-01–03
are FIXED_AND_VERIFIED locally. Independent acceptance is pending.

Next obtain independent cumulative re-review, then reconcile
the source policy upgrades. No validation, held-out or live
advice measurement took place in these checks.

### T15.2 · Verify header locations and saved grades

2026-12-16. An [independent cumulative review](reviews/findings.md#t152--scope-coordinates-and-report-publication-at-47d63c8)
of `862dde0..47d63c8` requested two changes. I checked both
against the development population in an archive of `47d63c8`.

```sh
cd "$work/t15-ir8"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_scope_inventory.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_result_publication.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_scope_inventory.py \
  tests/acceptance/test_native_values.py tests/acceptance/test_parse_inventory.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_result_publication.py \
  tests/acceptance/test_release_gates.py -k 'publish_only or failure_preserves or interruption or altered_raw'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_result_publication.py \
  tests/acceptance/test_scope_inventory.py
```

All six misplaced field or scope coordinates escaped detection
before the change. The corrected checks passed 48 cases in
74.61 seconds. Five synthetic persistence faults left a passing
ledger while the intact control passed. After grading the saved
observations and checking the journal and grade files first,
nine cases passed in 45.24 seconds. I strengthened the tests
to check the exact errors. All twelve passed in 79.54 seconds.
No real storage loss occurred. Below, `$evaluation` is the linked
checkout of the local T15 branch.

```sh
cd "$evaluation"
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_scope_inventory.py \
  tests/acceptance/test_result_publication.py \
  tests/acceptance/test_unparsed_evidence.py \
  tests/acceptance/test_parse_inventory.py \
  tests/acceptance/test_source_conflicts.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_demand_evidence.py \
  tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_decision_inventory.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_row_proofs.py \
  tests/acceptance/test_native_values.py \
  tests/acceptance/test_decision_sources.py \
  tests/acceptance/test_observation_scope.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/unit/test_retrieval.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
```

Lint, format (272 files) and whitespace checks passed. The focused
suite passed 589 checks in 946.46 seconds. All 218 affected
regressions passed in 151.10 seconds. IR8-01 and IR8-02 are fixed
and verified locally, pending independent acceptance.

Next obtain independent review of this change and the integrated
input policies before registering the study. No validation, held-out
acquisition or model invocation occurred in this step.

### T15.2 · Verify validation issues before crediting a refusal

2026-12-16. The [independent review](reviews/findings.md#t152--independent-validation-and-bounded-readback-at-f94a70f)
of `862dde0..f94a70f` verified IR8 and requested two further changes.
The reviewer ran 65 checks plus separate fault probes. I used a
clean archive of `f94a70f` and development input only. The probes
substituted a single input to a real validator while preserving the
plan, decision, source bytes and eligibility for scoring.

```sh
cd "$work/t15-ir9"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_experiment_size.py \
  tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_result_publication.py -k 'oversize or contradict'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_experiment_size.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_experiment_size.py \
  tests/acceptance/test_result_publication.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py -k unfilled_assembly
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_result_publication.py -k oversize
```

Four validator discrepancies escaped detection initially. The first
dependency probe was rejected by the type contract. Substituting
a real but unrelated requirement reached the replay mismatch.
All five escaped scoring, and an eight-arm E01 ledger passed with
an ineligible selection. For the size probe I corrected an empty
build argument. Four oversized files then reached the open trap.
No memory exhaustion or real disk loss was required.

The initial fix passed 16 checks in 91.08 seconds. Rechecking a
development rehearsal exposed one false alarm on an unfilled
assembly. Its trace stops before verification of the interface.
The negative control failed in 10.62 seconds. Using the original
request citations accounted for all 98 report inventories across
14 development orders and seven report-producing arms in that
rehearsal. This was a check of the added issue IDs only. An oversized
journal stopped publication but raised before leaving the failure
ledger. A new test reproduced that case in 36.41 seconds. After
handling this read failure and correcting the assembly basis,
all 18 tests passed in 94.59 seconds.

```sh
cd "$evaluation"
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_experiment_size.py \
  tests/acceptance/test_result_publication.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_scope_inventory.py \
  tests/acceptance/test_unparsed_evidence.py \
  tests/acceptance/test_parse_inventory.py \
  tests/acceptance/test_source_conflicts.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_demand_evidence.py \
  tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_decision_inventory.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_row_proofs.py \
  tests/acceptance/test_native_values.py \
  tests/acceptance/test_decision_sources.py \
  tests/acceptance/test_observation_scope.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/unit/test_retrieval.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
```

Lint, format (274 files) and whitespace passed. The 18 focused
checks passed in 101.35 seconds, the 583 evidence and scorer checks
in 850.63 seconds and the 218 adjacent checks in 164.50 seconds.
IR9-01 and IR9-02 are FIXED_AND_VERIFIED locally.

The next step is independent acceptance, then verification with
the application changes. No official validation or held-out
acquisition, model call or business input was used.

### T15.2 · Account for independent search timeouts

2026-12-16. See the [independent review](reviews/findings.md#t152--independent-verification-limits-at-bb4d8c5).
On the development order complete the reviewer measured a
31.939 s pipeline and 35.468 s enclosing process. The order,
knowledge, plan and decision digests matched the ordinary path.
The single `SEARCH_LIMIT_REACHED` targeted verification.
Removing coverage caused the expected early stop.

I repeated this case against an archive of `bb4d8c5` by advancing
only the challenge clock in an isolated worker. The negative
controls used small synthetic receipt directories.

```sh
cd "$work/t15-ir10"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_experiment_size.py -k 'verification_timeout or sealed_command or advice_bounds'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_experiment_size.py -k "sealed_command or advice_bounds"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_experiment_size.py -k 'verification_timeout or sealed_command or advice_bounds'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_experiment_size.py \
  tests/acceptance/test_result_publication.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_search_evidence.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_experiment_size.py -k 'verification_timeout or sealed_command or advice_bounds'
```

Initially three failed and one passed in 25.73 s. The first read
of the receipts already passed through a size check during pin
lookup. The decision was decoded before the size check. Splitting
the advice tests showed that both a large manifest and a small gzip
with excessive expanded bytes were accepted on reread. Three of four
size checks failed in 3.50 s. The advice caller normally verifies
its inputs first. Applying the same bounds on every read also
protects the separate audit path.

After repair the five checks passed in 27.25 s and the related 372
in 549.36 s. I extended the test to compare two timed-out arms,
the unchanged decision and the deliberately damaged report,
and used real 64 MiB plus one byte sparse files with a guard
against opening them. All five passed in 27.05 s.

```sh
cd "$evaluation"
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_experiment_size.py \
  tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_result_publication.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_release_gates.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_search_evidence.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
```

The five files matched the tested copy. Lint, formatting on 274 files
and the whitespace check passed. On the branch 23 focused tests passed
in 90.97 s, then 349 related tests passed in 358.97 s. The recorded
native draft, paired cases, scores, summary, three model captures
and offline controls reproduced. IR10-01 and IR10-02 are locally
FIXED_AND_VERIFIED.

Repeat independent acceptance before integrating the original-source
policy changes and registering the candidate. Only development data
and simulated file failures were used.

### T15.2 · Count planner timeouts in the denominator

2026-12-16. See [independent review at 28066b3](reviews/findings.md#t152--planner-timeout-at-28066b3).
The reviewer delayed the last visit by 30.05 seconds on development
order complete. The pipeline took 32.049 s, the process 36.062 s.
It visited two nodes, checked 20 definitions, retained LEVEL-A.1
and one coverage claim, with no inference. The report had the same
selection timeout ID as the plan and a different message. The judge
would not score it. Before the first visit the deadline can also
expire with zero nodes.

I replayed both sides of each visit in the development worker.
Only the planner clock changed. The test requires an ineligible
result, counted failed order and `search_exhausted` breach. When
the witness has coverage, the independent removal control must
retain the selection timeout. I also changed one message at a time,
changed the report references and removed the zero-visit plan issue.

```sh
cd "$work/t15-ir11"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py -k 'planner_timeout_counts'
```

All four failed on the original in 39.82 s. After the correction
all four passed in 29.61 s. The missing-issue control showed that
the local check alone still accepted a zero-visit plan without
its own timeout, even though the later inventory check would
reject it. One failed and three passed in 34.92 s. Checking for
the plan's own issue passed all four in 34.14 s.

```sh
cd "$work/ir11-before"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_result_publication.py -k failed_search_is_in_the_written_denominator
cd "$work/t15-ir11"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_result_publication.py -k failed_search_is_in_the_written_denominator
```

I first narrowed just the references in the test harness, which
failed during input binding. Restricting both the in-memory
development inventory and references to complete reached all eight
arms. The original evaluator failed in 53.10 s with `Source blocker
lost or changed`. The new one passed in 43.66 s. A timeout only on
hybrid yielded 0/1 against the function result of 1/1, including
the case file, both summaries and an unsuccessful gate.

```sh
cd "$evaluation"
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_validation_disposition.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_experiment_size.py \
  tests/acceptance/test_result_publication.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_search_evidence.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/acceptance/test_result_publication.py \
  tests/acceptance/test_validation_disposition.py -q --tb=short
```

The linked tree matched the tested files. Lint, formatting on
274 files and the whitespace check passed. All 11 disposition
cases passed in 102.90 s and the related 365 passed in 523.69 s.
The recorded examples, scores, model captures and offline controls
reproduced. After adding the written denominator check I repeated
both test modules on the final files. All 20 passed in 209.55 s.
IR11-01 is locally FIXED_AND_VERIFIED.

Repeat independent acceptance. Preserve the original release
population and registration order. No model or evaluation of
the validation or held-out population was used for these checks.

### T15.2 · Preserve rule conflicts on timeout

2026-12-16. See [independent review at d7c090b](reviews/findings.md#t152--rule-conflict-before-the-first-witness-at-d7c090b).
On development M41-r1 the reviewer delayed the hybrid arm after
its third visit by 30.05 s. The pipeline took 32.205 s and the
process 35.135 s. It used 12 checks and no model. Row and function
each found STORE.1 and DC.1 on the fourth visit. Hybrid had only
rejected SEND.1 and DC.1. FOLLOW.1 required PULSE.1. All eight
arms and 17 journal entries were present but the evaluator
could not write the order score or summaries. Swapping the original
eleven references and rule identity for an empty order issue was
accepted. The reviewer independently recovered the exact proof.

I reproduced the third-visit failure and simulated the planner
deadline at each visited prefix on the original evaluator. These
private scripts used only the development data. They wrapped the
planner clock in a temporary capture process. The first saved the
raw function audit and its pins before measurement, so I could
grade the same bytes again. M38-r1 is blocked before search.
The other 13 orders yielded 37 observations including timeouts
before the first visit. Only M41-r1 at three visits raised
`Wrong issue scope`.

```sh
cd $work/t15-ir12-old && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/ir12-prefixes.py
cd "$work/t15-ir12"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_result_publication.py \
  tests/acceptance/test_search_evidence.py -k 'only_conflicts_from_visited or failed_search_is_in_the_written'
```

Both the audit and publication tests failed there. One control
passed in the 80.97 s run. The evaluator now checks the cause,
scope, message and full evidence of each retained conflict against
the visited choices. The tests also rekey altered evidence and
exercise both the earlier prefix and the later witness. All three
passed in 85.31 s, 42 deselected on each run. The eight-arm test
checks persisted function 1/1, hybrid 0/1, the budget breach and
the failed gate. All 37 original captures now reconcile.

```sh
cd $work/t15-ir12 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/ir12-prefixes.py check
cd $work/t15-ir12 && export PYTHONPATH="$PWD/src:$PWD"
nice -n 10 $repo/.venv/bin/python -Bu $work/ir12-extra.py
```

The second script ran four complete development baselines in all
eight arms. It substituted separate timeouts at the root boundary,
the first visit, the penultimate visit and the final visit where
distinct. I checked row, hybrid, fixed, both knowledge variants
and matching function and audit clocks. All 77 cases reconciled
with their other original arms and the affected reports stayed
ineligible. The complete order's row and fixed runs had no visits
to interrupt. The environment declined a lower CPU priority, so
the process ran at its normal priority. These clock injections do
not measure real latency.

I compared all five code and test files with the tested copy.
On the linked T15 branch I ran the following checks.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_result_publication.py
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_experiment_size.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_decision_inventory.py && uv run --offline --frozen python -m scripts.check_artifacts
```

The 45 search and publication cases passed in 241.28 s.
The 436 affected cases passed in 736.15 s. Ruff and formatting
passed on 274 files. The artifact checks reproduced M1 and the
offline M2 controls and checked all three recorded model arms.
IR12-01 is FIXED_AND_VERIFIED locally.

Repeat independent review and check the combined source policies
before registration. No validation or held-out experiment or model
call was used for this repair.

### T15.2 · Verify where a blocker originated

2026-12-16. [IR13-01](reviews/findings.md#t152--unproven-inherited-blockers-at-3bdeaa4)
concerned the first measurement of a development capture. The
independent reviewer held the other seven arms fixed. On M41-r1
the faulty hybrid plan could supply a resource issue, a verification
timeout before verification, or a selection timeout with unrelated
evidence. The first two earned 1/1 and the last scored 0/1 with
a resource failure. All three were invalid measurements.

I added a faulty tie, an unknown device question without a packet
and a conflict originating in preparation. The first four planner
mutations were accepted. The unknown device case raised a missing
key error. Preparation accepted the extra issue. Reproduction
in the isolated copy used these commands.

```sh
cd "$work/t15-ir13"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py -k planner_cannot_supply
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py -k preparation_cannot
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_validation_disposition.py
cd $work/t15-ir13 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/ir12-prefixes.py check
cd $work/t15-ir13 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/ir13-origin.py
```

The first two runs failed 5 and 1 cases in 40.65 and 39.99 s.
The corrections recover stage additions independently, including
candidate IDs on a tie, device IDs and all references for failed
families. The tests also verify that the failed order retains eight
captures and 17 events with no score or successful summary.
All 17 passed in 239.79 s. The first private probe rechecked
all 37 saved development timeout records. The second read the
reviewer's original records in place. The genuine rule failure
`43f1b6872cbeb0` returned its identical score. The three faulty
captures `cad72193ffa3d5`, `acdea894d52699` and `23e301a5bf205b`
were rejected. These are SHA-256 prefixes of the compressed bytes.

I compared the three files against the tested copy. On the linked
T15 branch I ran the following.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_disposition.py
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_search_evidence.py \
  tests/acceptance/test_result_publication.py \
  tests/acceptance/test_experiment_size.py \
  tests/acceptance/test_release_gates.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_knowledge_ablations.py \
  tests/acceptance/test_native_clauses.py \
  tests/acceptance/test_decision_inventory.py && uv run --offline --frozen python -m scripts.check_artifacts
```

On the linked branch 17 focused cases passed in 222.08 s and
470 affected cases passed in 847.60 s. Ruff passed and all 274
files were formatted. The artifact checker reproduced the native
draft, paired runs and offline controls and verified the three
recorded model captures. IR13-01 is FIXED_AND_VERIFIED locally.

Repeat independent review on the corrected commit. No held-out
orders, model calls or validation runs were used in this repair.

### T15.2 · Check the reason for a coverage refusal

2026-12-16. [IR14-01](reviews/findings.md#t152--incorrect-reason-for-coverage-rejection-at-dc7fd0d)
was reproduced on the reviewer's original eight development arms.
Only the audit differed from the control. The worker rebuilt the
report and its digest. Both audit inspection and first measurement
accepted the new explanation. The compressed capture has SHA-256
prefix `0f43236821ce2877`.

```sh
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/ir14-origin.py before
unset PYTHONPATH
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_observed_integrity.py -k 'test_coverage_removal_cannot or (test_coverage_removal_is_the_same and (message or extra))'
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_disposition.py -k test_coverage_removal_cannot
```

The first selection failed three cases in 97.05 s. Two cases
accepted a false message or an extra field. My first worker test
also assumed that M41-r1 could be approved. Its 1/1 score coexists
with three unresolved demands. After preserving those original
issues, the worker test failed for the intended missing refusal
in 38.85 s. The evaluator now checks the complete additional issue.
A rejected first measurement retains eight captures, 17 events
and the error without a score or a successful summary.

```sh
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/ir14-origin.py after
unset PYTHONPATH
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_observed_integrity.py -k 'test_coverage_removal_cannot or (test_coverage_removal_is_the_same and (message or extra))'
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_result_publication.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_experiment_archive.py \
  tests/acceptance/test_release_gates.py && uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_observed_integrity.py \
  tests/acceptance/test_result_publication.py \
  tests/acceptance/test_evaluation_capture.py \
  tests/acceptance/test_capture_origin.py \
  tests/acceptance/test_release_gates.py && uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
```

Both entry points now reject the saved substitution. The original
still scores 1/1. The three focused cases passed in 82.58 s.
The first regression command selected an archive test that exists
only in the private integration rehearsal. It collected no tests.
The corrected selection passed 259 cases in 768.11 s. The
artifact checks, lint, formatting and whitespace checks passed.
I repeated the omitted file on a separate combined copy. The
only changes from the preceding rehearsal were the three files
in this correction. The original development report was generated
with the preceding package policy and protocol. This was a replay
of those saved observations, without re-registering that report.

```sh
set -e -o pipefail
cd $work/release-preflight-16 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu - <<'PY'
from pathlib import Path
from evals.runners import study
from evals.runners.references import read_json,digest,scoring_references
old = Path('../release-preflight-15/preflight-development')
assert Path(study.__file__).resolve().is_relative_to(Path.cwd())
raw = (old/'manifest.json').read_bytes()
assert digest(raw)=="3cb981048f0898f6fac13e8f10589f723252465485ddce3b5bfc791b114c31ef"
m = read_json(raw)
refs = scoring_references("development")
assert m["split"]=="development" and set(m["orders"])==set(refs) and len(refs)==14
results={}
for name, case in m["orders"].items():
    path=old/(name+'.json.gz')
    assert digest(path.read_bytes()) == m['files'][path.name]
    data=study._observation(path)
    assert len(data)==8 and not case["errors"]
    result=study._record(case["pins"],data,refs[name],m["policy"])
    results[name]=result
    assert study._pretty(result)==(old/(name+'.json')).read_bytes(),name
study._journal(old,m,results)
print("14 x 8 arms, identical full results and verified journal")
PY
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_experiment_archive.py
```

All 14 development orders, each with eight arms, reproduced
byte-identical case results and the original journal. The archive
tests passed 18 cases in 3.80 s.

Repeat independent review before integration. No model call or
business evaluation on validation or test orders was made.

### T15.2 · Independent evaluator approval before application integration

2026-12-16. The [cumulative review](reviews/findings.md#t152--evaluator-approval-at-40dc452)
of the 55 files in `862dde0..40dc452` returned APPROVED. The
reviewer used a separate archive of the candidate. These are
development and control tests. They make no claim about reserved
orders, the deployed service or live model quality.

```sh
git diff --check 862dde0..40dc452
cd "$work/reviews/t15_ir14_review"
export TMPDIR="$PWD/.ir14-scratch" PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short --basetemp="$PWD/.ir14-pytest" \
  tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_search_evidence.py::test_only_conflicts_from_visited_paths_without_a_winner_reach_the_report \
  tests/acceptance/test_observed_integrity.py::test_coverage_removal_is_the_same_order_with_only_the_claims_removed \
  tests/acceptance/test_experiment_size.py \
  -k 'coverage_removal or planner_cannot_supply or preparation_cannot or only_conflicts_from_visited or planner_timeout_counts or test_reject_oversize or test_advice_bounds'
$p -B -m pytest -p no:cacheprovider -q --tb=short --basetemp="$PWD/.ir14-pytest-2" \
  tests/acceptance/test_advisory_journal.py \
  tests/acceptance/test_validation_disposition.py::test_independent_verification_timeout_survives_coverage_control \
  tests/acceptance/test_release_gates.py \
  -k 'advisory_journal or independent_verification_timeout or registered_attempt or test_inventory or sealed_test or pinned_limits or partial_population or failure_preserves_order or normalization_totals or skip_a_pair or altered_raw_bytes'
```

The diff check passed. The reviewer passed 26 cases in 230.45 s
and 25 in 43.45 s. The comparison with `dc7fd0d` accepted a valid
source in both versions. Only the old code accepted either faulty
coverage finding. The new code rejected all 13 additional changes.
Six failed first measurements kept their eight arms and 17 events
without a score or a successful summary. The valid M41-r1 case
scored 1/1 and still required review.

Next check the updated policy, evidence and version witnesses on
the integrated application. Obtain independent review before
registration. The experiment, default decision and release gate
remain open.

## Historical record through T07 implementation

## T07.1–T07.3 — Evidence retrieval and candidate enumeration

Started from a clean checkout at `e9c0a3d` and used the local
`codex/t07-hybrid-retrieval` branch. The run used synthetic sources and
the pinned fictional Mica release.

| Files changed | Result |
| --- | --- |
| `src/busconfig/retrieval/{__init__,evidence}.py` | Project scoped order facts, requirements, links and versioned excerpts. Preserve contrary evidence, copy lineage and questions. Finalize packets from separately supplied checks. |
| `src/busconfig/retrieval/candidates.py` | Add three discovery policies, a shared lexical index, full known-family traversal, bounded exploratory search, signed row traces, exclusion and open-comparison metadata, and frontier expansion. |
| `src/busconfig/domain/contracts.py`, `src/busconfig/knowledge/compositions.py` | Extend retrieval DTOs with provenance, snapshot/context binding, complete candidate parents, and full rule and template context. Preserve the existing composition imports and legacy DTO shapes. |
| `tests/unit/test_retrieval.py` | Verify source conflict, copy invariance, whole families, uncertainty and truncation, complete candidate parents, packet binding, release gating, and dependency discovery. |
| `docs/retrieval-baseline.md`, `docs/progress.md` | Record interfaces, the observed synthetic policy trace, limits and handoff. |

### Verification

Commands used `UV_CACHE_DIR=/private/tmp/busconfig-uv-cache uv run --offline --frozen`.

| Command or check | Observed result |
| --- | --- |
| `pytest tests/unit/test_retrieval.py -q --tb=short` before runtime edits | 8 failures for missing T07 interfaces and types. |
| Same focused command on the first implementation | A DTO declaration-order error was corrected, then 7 passed and 1 failed because conflict attribution marked a neighboring clause in the same cell as contrary. |
| Same focused command with four follow-up tests | 7 passed and 5 failed. The run exposed broad-search and unknown-comparison metadata, exact revision ranking for a tentative dependency, and acceptance of foreign source evidence. After correction, 12 passed. |
| Same focused command with release and full-rule assertions | 11 passed and 2 failed on a blocked knowledge draft and missing effective dates. After correction, the final named command `pytest tests/unit/test_retrieval.py -q` passed 13. |
| Same focused command with replay integrity assertions | 11 passed and 2 failed when a replay dropped a known revision or marked a pending frontier complete. Both are rejected after the fix. The named run passed 13. |
| `pytest tests/unit -q` | 257 passed. |
| `pytest tests/integration -q` | 116 passed. |
| `pytest -q` | 429 passed. |
| `ruff check .`, `ruff format --check src synthetic evals tests`, `git diff --check` | Passed. |
| `PYTHONPATH=tests/unit` with `python -`, native synthetic XLSX and pinned Mica smoke | The first example's generic labels also matched catalog headings. Invented labels isolated the intended cases. Function, row and hybrid made 0, 3 and 2 queries respectively. Row and hybrid each recorded one zero-hit row. The packet retained `SEND.1` and `STORE.1`, and the one-function frontier preserved pending `F-LAMP`. |

### Handoff

- Adopted exact unitless scalar comparison as the hard retrieval prefilter.
  Unapproved unit conversions and structured comparisons remain open for T08.
  Copy grouping uses linked entities or identical scoped row content for
  scoring. It does not resolve identities.
- Function-led remains the default from the design. Hybrid adds row queries
  where mappings or demand are unresolved. Search-pass limits apply to the
  shortlist and examined revision scope, and the frontier limit counts
  function contexts. Local indexing and token ranking sit outside those limits.
- Retained endpoints and signal IDs are source facts. Directional signal
  binding validation, actual check outcomes, obligation allocation, and the
  preparation-to-planner integration remain follow-on tasks. Policy adoption
  and performance comparisons remain unmeasured.
- Scoped self-review included the failing replay checks above and a staged
  diff inspection. No blockers to T07 remain. T08.1 is next. Begin with
  `test_two_positions_are_not_five_states` and
  `test_missing_critical_attribute_is_unknown`. Consume the same pinned context
  and return deterministic difference rows with operands and source IDs.

## T06 review repairs F01–F07

Starting point `891a233`. The following repairs supersede the earlier T06
handoff assessment. All verification used synthetic data.

- F01–F03. The trim policy requires signed Boolean fitment. Prose absence
  alone cannot exclude a function. Conflicting applicability is reported
  on the affected function. Source incompleteness prevents exclusions
  while retaining positive claims and outside-catalog residuals.
- F04 and F07. Uncertain links create questions for the affected canonical
  groups. An exact component match requires two supplied native IDs.
- F05. Extraction and replay share native span segmentation. Missing,
  duplicated and overlapping substantive spans fail validation.
- F06. Contextual linked orders retain the registry and interpretation
  issue IDs. Validation recomputes derived records and rejects disagreement.
  Shared deterministic logic lives in the domain order modules so validation
  stays independent of the planner and model. Public interpretation and
  linking entry points are unchanged.

### Verification

Commands used the existing project virtual environment.

- Initial `.venv/bin/pytest tests/unit/test_{order_interpretation,entity_linking}.py -q --tb=no`
  reproduced the defects with 16 failures and 26 passes before runtime edits.
- Final focused run with `--tb=short` passed 47 cases, including five
  additional replay, compatibility and conflict isolation checks.
- `.venv/bin/pytest tests/unit -q --tb=short` passed 244 tests.
- `.venv/bin/pytest tests/integration -q --tb=short` passed 116 tests.
- `.venv/bin/pytest -q --tb=short` passed 416 tests.
- `.venv/bin/ruff check .`, `.venv/bin/ruff format --check src synthetic evals tests`
  and `git diff --check` passed.
- A temporary XLSX smoke run using `PYTHONHASHSEED=11 PYTHONPATH=tests/unit .venv/bin/python -`
  passed canonical JSON to a second process with seed 37. Registry-checked
  replay returned identical bytes for 25 clauses and seven links, preserving
  ambiguity, conflict and unparsed blockers.

### Handoff

T07.1 is next. Use `replay_linked_order(data, aliases)` with an independently
pinned registry for persisted input. Regenerate pre-repair contextual T06
artifacts from pinned sources. Context-free legacy records remain readable
but cannot pass this replay entry point. Replay verifies consistency against
retained interpretation inputs. Original source authenticity requires
separate verification. See [the replay contract](source-language-templates.md#replay-and-compatibility).

## T06.1–T06.3 — Independent order interpretation and linking

The working tree started clean at `c7f5e9b`. The order stage now records a
versioned source-clause ledger before checking catalog function membership.
Native assertions retain their source IDs, spans, document byte hashes and business
revisions, and current, planned or historical scope. Linked-order JSON carries
root demand by function, residual demand and clarification questions. An
unresolved clause, a missing baseline, or conflicting current evidence
continues to block downstream completion.

| Files changed | Purpose |
| --- | --- |
| `src/busconfig/orders/{__init__,interpreter,templates}.py` | Add the public interpretation entry point, full-clause English/Chinese grammar and native provenance ledger. |
| `src/busconfig/orders/{linker,demands}.py` | Resolve scoped entities, keep link alternatives, compare current assertions, record baseline pins and classify root and residual demand. |
| `src/busconfig/domain/contracts.py` | Add typed order-stage records and enforce ledger, evidence and blocker references on replay. Legacy records can omit the new fields. |
| `config/aliases.yaml`, `docs/source-language-templates.md` | Document the grammar, entry points and serialization, and supply synthetic review scopes for Mica. |
| `tests/unit/test_order_interpretation.py`, `tests/unit/test_entity_linking.py` | Exercise E19, E20, E23 and E41, plus provenance, ambiguity, reviewed absence and serialization invariants with synthetic XLSX inputs. |
| `docs/progress.md` | Record evidence, decisions, limitations and the T07.1 handoff. |

### Commands and evidence

Python commands below used `UV_CACHE_DIR=/private/tmp/busconfig-uv-cache uv run --offline --frozen`.

- Initial red run with
  `pytest tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py -q --tb=short`
  collected 13 tests and failed all 13 because the order entry points and
  reviewed-alias type were missing. The first implementation passed those 13.
- Follow-up red runs verified dropped residuals and false label conflicts
  (2 failures), outside-catalog fitment and English/Chinese polarity (3
  failures), and a factual conflict copied without its blocker (1 failure).
  The final named command
  `pytest tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py -q`
  passed all 26 tests.
- `pytest tests/unit -q` passed 223 tests, `pytest tests/integration -q`
  passed 116 tests, and `pytest -q --tb=short` passed 395 tests.
- `ruff check .`, `ruff format --check src synthetic evals tests` (41 files)
  and `git diff --cached --check` passed.
- `python -` smoke loaded `config/aliases.yaml` and parsed the checked-in
  synthetic M33 trim, M34 trim and M41 logic workbooks with the native
  profiles. Each linked result round-tripped through canonical JSON.
  M33 was `NOT_REQUIRED` under reviewed signed false fitment, M34 was
  `UNDETERMINED` with a blank fitment, and M41 retained both prose clauses
  as `UNPARSED_REQUIREMENT`.
- With `PYTHONPATH=tests/unit`, a second `python -` smoke wrote
  `runtime/t06-example/linked-order.json` from synthetic XLSX files. The
  validated artifact contains 16 clauses, six link records across all three
  dispositions, two residual demands and six clarification questions.

### Scope and handoff

There are no implementation blockers for this slice. Reviewed policy scope is
explicit by layout and item for fitment and by layout, label and location for
aliases. Link records distinguish the deterministic disposition from human
review state. Baseline linkage uses an exact supplied snapshot ID. Applying
baseline values requires a separately reviewed inheritance policy. Prose
outside the registry requires clarification, and the behavior conflict
check compares explicit incompatible assignments under the same trigger
and linked entity. The author reviewed the staged diff inline as requested.
T07.1 is next. It consumes the linked evidence to retrieve support,
disconfirmation and missing fields without advancing the selection decision.

## T05.3 review repairs — 2026-12-04

Branch `codex/t05-3-review-fixes` starts at the reviewed commit `ba5b72b`.
The current synthetic release uses compiler `knowledge-v2` and snapshot ID
`sha256:aee46323567681d062a860dff5686fe4f05e731adf41eb1dc7b8f90960ec764a`.
The earlier release and its staging instructions are recorded below as history.

| Review finding | Repair and verification |
| --- | --- |
| 1. Word text | The catalog joins current runs within each native paragraph and keeps their source IDs. The synthetic tracked insertion replays as `Reset at 10 ms` in one paragraph. |
| 2. Eligibility | The manifest records a reviewer, source reference and explicit eligible IDs with the reviewed lifecycle or null. The gate rejects stale and withdrawn inclusions. Historical INK.1 can be deliberately retained. Excluded source assertions stay available in the embedded report. |
| 3. Empty families | The pinned profile supplies the function inventory for release, rules and compositions. F-EMPTY survives reload with zero candidates. |
| 4–5. Hard rules | Static conflict checking subtracts inclusive potential exception windows and groups equal numeric operands by evaluator semantics. Tests compare publication with evaluation before, inside and after the window and for 1 versus 1.0. |
| 6. CLI handoff | The renderer stages five reviewed files alongside the native tables and inventories them. Fresh renderer output feeds the documented compile command directly. Existing older packs need a fresh destination. |
| 7. Disk replay | The gate checks source and owner references, rebuilds projections, compares typed membership and rechecks conflicts and compositions. Regression cases carry matching checksums and content pins. |
| 8. Size | The writer and reader use an inclusive 64 MiB snapshot limit. Tests cover exact size, one byte over, bounded reads and clean output on rejection. |

### Commands and evidence

Python checks used the project environment. The uv runs used
`UV_CACHE_DIR=/private/tmp/busconfig-uv-cache uv run --offline --frozen`.

- `pytest tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -q` passed 82 tests.
- `pytest tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py tests/integration/test_knowledge_release.py -q --tb=short` passed 104 tests.
- The first completed `pytest -q --tb=short` run had 367 passes and two failures.
  The acceptance harness now compares array formulas by range and text and
  stages the five reviewed inputs in its isolated checkout. Running
  `pytest tests/acceptance/test_anchor_integrity.py -k 'fixture_manifest_hashes or gold_is_not_application_input' -q --tb=short`
  passed both cases.
- The final `pytest -q --tb=short` run passed all 369 tests. `ruff check .`,
  `ruff format --check src synthetic evals tests` (34 files) and
  `git diff --cached --check` passed. A separate SHA-256 comparison verified
  all 28 files listed in the checked-in anchor manifest.
- From a fresh temporary directory with the checkout selected by `UV_PROJECT`
  and on `PYTHONPATH`, ran `python -m synthetic.renderers.fixtures --suite anchors --output runtime/anchors`,
  `busconfig knowledge compile --input runtime/anchors/knowledge --output runtime/knowledge`
  and the same compile with `--output runtime/release --publish`. All returned 0.
  The draft and release matched byte for byte. The release, checksum and issues
  matched `docs/examples/mica-knowledge`. `shasum -a 256 -c snapshot.sha256`
  passed. Loading with the expected pin returned five functions, 13 revisions,
  five attributes, seven rules, one composition and zero issues.
- Read the original snapshot using `git show ba5b72b:docs/examples/mica-knowledge/snapshot.json`.
  The historical model verified its original content ID. The current gate
  requires reviewed membership and recompilation for a new release.

The tracked-text check used native synthetic DOCX and serialized release data.
Word desktop display and independent human approval of engineering eligibility
remain unverified. Reviewer attribution is supplied by the author. Keep pinned
input bytes for original-source replay. T06.1 is the next implementation task.

## Historical T05.3 — Local knowledge compilation and release

The release gate binds the effective DOCX library, reviewed attributes,
typed rules, composition contracts, layout profile and fact-path registry.
It preserves blocking source disagreements and writes the draft and issue
report even when an explicit release request is rejected. The fictional
Mica release contains five functions, 13 configuration revisions, five
attribute assertions, seven rule revisions, one composition and zero issues.

| Files changed | Purpose |
| --- | --- |
| `src/busconfig/cli.py`, `src/busconfig/knowledge/command.py` | Add the offline compile command, atomic output directory installation and explicit local release. |
| `src/busconfig/knowledge/snapshots.py` | Pin input receipts and compiled content, validate the catalog and source IDs, and load a release by checksum and independently selected snapshot ID. |
| `src/busconfig/knowledge/compositions.py`, `src/busconfig/knowledge/rules.py` | Validate reviewed cross-function contracts and detect overlapping equal-condition demands that cannot be satisfied under the authored prohibitions. |
| `templates/composition_templates.yaml`, `templates/knowledge-inputs.json` | Supply a fictional reviewed composition and the pinned input manifest for the example. |
| `docs/examples/mica-knowledge/{snapshot.json,snapshot.sha256,issues.json}` | Save the replayed local release, file checksum and publication issue list. |
| `docs/knowledge-authoring.md`, `docs/contracts.md`, `docs/progress.md` | Document authoring, staging, release, loading and observed results. |
| `tests/unit/test_knowledge_compiler.py` | Exercise blocked publication, every input pin, composition allocation and cardinality, source identity, hard-rule conflict, checksum replay and release preservation. |

### Commands and observed results

Invoked the uv commands below as `UV_CACHE_DIR=/private/tmp/busconfig-uv-cache uv run --offline --frozen …`.
The smoke in a temporary working directory also set `UV_PROJECT` to this checkout.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch` and `git log -4 --oneline` | Clean `codex/post-m0-review-repairs` at `44eab9a` before edits. |
| `pytest tests/unit/test_knowledge_compiler.py -k 'blocked_draft_cannot_publish or snapshot_hash_pins_all_inputs' -q --tb=short` | RED after correcting a missing test import. Both tests reached the CLI and failed because the knowledge command was absent. |
| `pytest tests/unit/test_knowledge_compiler.py -k invalid_composition -q --tb=line` | RED. Both composition defects reached the missing compile entry point. |
| `pytest tests/unit/test_knowledge_compiler.py -k 'known_rule_conflict or requires_matching_checksum' -q --tb=short` | RED. The local compiler released contradictory rules, and the loader accepted a byte edit. |
| `pytest tests/unit/test_knowledge_compiler.py -k collides_with_library_block -q --tb=short` | RED. The release gate accepted a document ID matching a native library block ID. |
| `pytest tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -q --tb=short` | GREEN. 82 passed. |
| `pytest tests/unit -q` and `pytest tests/integration -q` | 197 unit tests and 94 integration tests passed. |
| `pytest -q` | 347 passed across the full suite. |
| `ruff check .` and `ruff format --check src synthetic evals tests` | Lint passed and all 33 files passed formatting. |
| `busconfig knowledge compile --input runtime/anchors/knowledge --output runtime/knowledge` | The raw repository anchor pack returned 2 because it lacks the reviewed manifest. The same command returned 0 with the reviewed inputs staged under the same relative path in a temporary working directory. |
| `busconfig knowledge compile --input runtime/anchors/knowledge --output runtime/final-draft` and the same command with `--output runtime/final-release --publish` | Both returned 0 in the staged working directory. `shasum -a 256 -c snapshot.sha256` passed. `cmp` matched draft and release bytes, and `diff` matched the checked-in snapshot. The loader verified the pinned ID and the stated counts. |
| `git diff --check`, tracked source diff and `git diff --no-index` for new source and template files | Reviewed the implementation and example scope. The default-sandbox `git add` was denied at `.git/index.lock`. |

The saved snapshot ID is
`sha256:aaad282b6f6733160c128c8d8f3064aa0675d2a432941f6ad9930bc44f6023f2`.

**Ruling.** Use an explicit reviewed bundle manifest because the T02 fixture
workbooks use earlier authoring layouts. The guide stages a separate bundle
from the T05 templates and the same synthetic library. A caller with the raw
anchor pack needs this staging step.

**Handoff.** T06.1 starts with independently interpreting order source clauses.
Snapshot compilation checks authored knowledge. Candidate composition
verification, reviewer authentication and durable publication remain later
work. Branch-specific rule conflicts continue to be checked against actual
order facts by the rule evaluator.

# Historical record

Design: Bus_Config_AI_Detailed_Design_EN_v3.md
Plan: Bus_Config_AI_Implementation_Plan_EN_v1.md
Current milestone: M1 (deterministic baseline)
Current subtask: post-M0 review repairs for T03 through T05.2
Status: verified locally on `codex/post-m0-review-repairs`
Verified date: 2026-12-02 (Asia/Shanghai)
Next subtask: T05.3, compile a publishable snapshot

## Post-M0 review repairs

The repair branch starts at the reviewed commit `c4a27b3`. The independent
review compared that commit with the M0 repair merge `556b6a9`. All new
fixtures are synthetic and generated in the tests.

| Findings | Repair and regression coverage |
| --- | --- |
| 1, 7, 10 | Retain an unmapped second spreadsheet section as unresolved native evidence, account for inherited strike formatting, and reject duplicate profile keys. Tests cover the archived endpoint, a row strike with a cell override, and a duplicate scope mapping. |
| 2, 8 | Close an uncertain Word outline boundary and validate the full body of a complete configuration on replay. Tests cover an applied-style outline and an omitted body reference. |
| 3, 11 | Match attribute fields using the complete native table-row path and reserve native state markers. Tests cover sibling nested tables and a state marker supplied as a known string. |
| 4–6 | Allow exceptions between opposing hard effects. Verify the proposed branch and independently evidenced checks before emitting a preference. Tests cover compatible alternatives, conflicting guarded dependencies, an unknown selected check, and model-only versus corroborated evidence. |
| 9, 12 | Check worksheet work before editable decoding and preserve legacy report serialization. Tests cover worksheet and merged-range limits and omitted archive receipts. The worksheet default is 250,000 work units. |

Verification used `UV_CACHE_DIR=/private/tmp/busconfig-uv-cache` and
`uv run --offline --frozen`.

| Command | Observed result |
| --- | --- |
| `pytest tests/integration/test_xlsx_parser.py -q -k 'archived_section or row_strike or duplicate_mapping_keys'` | Three regressions failed on the reviewed code. |
| `pytest tests/integration/test_xlsx_parser.py -q -k 'worksheet_work_limit or legacy_parse_report' --tb=line` | Two regressions failed. The budget field was absent and legacy serialization added a null key. |
| `pytest tests/integration/test_docx_parser.py tests/unit/test_knowledge_compiler.py -q -k 'outline_level_from or omitted_body or reserved_state or same_native_table' --tb=line` | Four regressions reproduced the reported Word and attribute failures. |
| `pytest tests/unit/test_rules.py -q -k 'compatible_function_demand or own_dependency_guard or selected_revision or model_only_pass' --tb=line` | Four regressions reproduced the exception and preference failures. |
| `pytest tests/integration/test_xlsx_parser.py tests/integration/test_docx_parser.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -q` | 164 passed. |
| `pytest -q` | 335 passed. |
| `ruff check .` and `ruff format --check src synthetic evals tests` | Lint and formatting passed. |

The automated regressions inspect native XLSX and DOCX inputs. Desktop Office
rendering and production resource ceilings remain unverified.

T05.3 owns binding authoring and assessment inputs to the knowledge snapshot
and validating the publication gate.

## T05.2 — Reviewed experience rules

The [authoring workbook](../templates/experience_rules.xlsx) and [compiled predicates](experience-rules-example.json)
contain one fictional example of each of the seven rule types. On the dark-trim
example, selecting `SEND.1` activates the receiver dependency and its explicit
exception to `DARK.1`. Replacing it with `STORE.1` removes both the derived receiver
demand and the exception. A failed independent receiver check still produces a
blocking conflict citing the rule evidence and the failed check.

| Files changed | Purpose |
| --- | --- |
| `src/busconfig/knowledge/rule_contracts.py`, `src/busconfig/knowledge/rules.py` | Validate versioned drafts, source row identity, typed conditions, actions and exceptions. Evaluate scoped current facts and proposed selections, preserving uncertainty, hard conflicts and provenance. |
| `src/busconfig/knowledge/compiler.py` | Share the existing normalized sheet reader and precision check with the rule compiler. |
| `src/busconfig/domain/contracts.py`, `docs/contracts.md` | Extend the existing rule result with typed effects, applicability questions and excepted revisions. Empty extensions preserve earlier serialized results. |
| `templates/experience_rules.xlsx`, `docs/experience-rules-example.json`, `docs/knowledge-authoring.md` | Supply an authoring guide, separate source and rationale fields, seven examples and a reproducible compiled draft. |
| `tests/unit/test_rules.py`, `docs/progress.md` | Exercise the named outcomes, exception and branch behavior, invalid drafts, evidence, workbook replay and the existing result boundary. Record actual checks and the next task. |

### Commands and observed results

All uv commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch`, `git diff --stat`, `git diff --cached --stat`, `git log --oneline --decorate -4` | Started at T05.1 commit `f6c2931` with the root `.DS_Store` as the only change. |
| `git rm -f -- .DS_Store`, `git commit -m "Remove tracked root Finder metadata" -- .DS_Store`, `git switch main`, `git merge --ff-only codex/t05-1-configuration-attributes`, `git switch -c codex/t05-2-experience-rules` | Requested cleanup in `17232c1`. Local main fast-forwarded to that commit before T05.2 began. Checked ancestry with `git merge-base --is-ancestor f6c2931 main` and file absence with `test ! -e .DS_Store`. |
| `uv run pytest tests/unit/test_rules.py -q --tb=line` before validation logic | Three named tests first reached the missing module. With the result shell, all three failed on behavior: missing prohibition, missing UNKNOWN result and accepted code-shaped condition. |
| Focused RED runs with `-k 'shared_rule_evaluation or distinct_hard or overlapping_versions'`, `-k 'erase_current_order or decisive_missing'`, `-k 'numeric_literal or rule_formulas'`, `-k basis_and_reviewed` | Exposed result replay incompatibility, an unrelated exception, overlapping revisions, a lost independent failure, an unnecessary clarification, decimal rounding and a missing separate source reference. The formula/informational regression already passed. |
| Bundled Node `/private/tmp/busconfig-t052/template.mjs`, then `uv run python -` for the compiler and documented replay | Visually inspected Guide and both halves of Rules. Re-imported the saved XLSX, verified all seven typed rules against the saved JSON and retained the workbook SHA-256. Native Excel interaction was not exercised. |
| `uv run python -` using the saved rules on the dark-trim order, first with SEND.1 and then STORE.1 | Four effects on each branch, with RECEIVER.1 replaced by DARK.1. Only the first branch excepted DARK.1. Both results had zero issues and round-tripped through RuleEvaluation. |
| `uv run pytest tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -q` | 64 passed (36 attribute and 28 rule tests). |
| `uv run pytest tests/unit -q`, `uv run pytest tests/integration -q`, `uv run pytest -q` | 179 unit, 86 integration and 321 full-suite tests passed. |
| `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests` | Lint passed and all 30 Python files passed the format check after formatting the shared reader call and sorting the test imports. |
| `uv run busconfig knowledge compile` | Exit 2. The current CLI exposes only doctor. The parent plan assigns the knowledge CLI to T05.3. |
| `git diff --check`, `git diff --cached --check`, `git diff --cached --stat` and scoped staged diff | Reviewed task code, tests, docs, saved example and workbook. The cleanup is in its separate earlier commit. |

**Handoff.** No T05.2 blockers. The evaluator uses a single supplied order/scope
and proposed branch. Direct reviewed exceptions are supported. Multi-step
exception chains require review. Preferences need independent candidate
assessments. Reviewer attribution is author-supplied. T05.3 owns whole-snapshot
validation, checksums and the knowledge CLI. The compiled rule example is a draft.

## T05.1 — Reviewed configuration attribute import

The [authoring workbook](../templates/configuration_attributes.xlsx) indexes five
fictional library facts over three configuration revisions. The [import report](attribute-import-example.json)
records three definitions, both input hashes, workbook row cells, native DOCX
blocks and zero issues. E22 produces a blocker with the edited row and the
contradictory source block. Duplicate keys have no winner. Current effective
Word text can belong to a historical catalog revision, so the assertion carries
the revision lifecycle separately.

| Changed files | Purpose |
| --- | --- |
| `src/busconfig/knowledge/__init__.py`, `src/busconfig/knowledge/compiler.py` | Add the attribute import entry point, typed records and draft report. Verify each assertion against the exact owner, revision, scoped native field and review attribution. |
| `config/layouts/mica-function-library-v1.json` | Map the existing synthetic library headings to catalog identities using T04's effective parser. |
| `templates/configuration_attributes.xlsx` | Provide editable normalized definitions and facts plus a formula-derived wide display. |
| `tests/unit/test_knowledge_compiler.py` | Cover E22, owner/revision validation, the actual template, duplicate rows, types, units, scopes, source identity and review. |
| `docs/knowledge-authoring.md`, `docs/attribute-import-example.json`, `docs/progress.md` | Document the authoring contract, reproducible example, observed checks and handoff. |

### Commands and observed results

All uv commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch`, `git diff --stat`, `git diff --cached --stat`, `git log -5 --oneline --decorate` | Started on main at `9c4ba70` with only the existing root `.DS_Store` edit. Created the local task branch with `git switch -c codex/t05-1-configuration-attributes`. |
| `uv run pytest tests/unit/test_knowledge_compiler.py -k 'attribute_body_disagreement or config_owner_and_revision' -q --tb=short` | RED twice. Six cases reached the missing importer. With an empty report implementation all six then specifically failed because the draft was unblocked. |
| Focused compiler runs with `-k 'not template'`, `-k template`, `-k scoped_typed`, `-k distinct_ids` and `-k historical_library` | First 21 import checks passed, then the native template passed. Later RED checks exposed two incorrect unit acceptances, one unsupported explicit dimensionless label, a document ID collision, and missing catalog identity/lifecycle in the assertion. |
| `uv run pytest tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -q` | Exit 4, missing T05.2 test file, zero tests collected. Ran the T05.1 test file separately. `uv run busconfig --help` lists only `doctor`; the knowledge CLI is assigned to T05.3. |
| Bundled Node, `/private/tmp/busconfig-t051/build.mjs` and `/private/tmp/busconfig-t051/check-view.mjs` | Rendered and inspected all three sheets. Reloaded the saved workbook in the artifact engine and verified FALSE, numeric zero, an edited TRUE and duplicate detection. Native Excel interaction was not tested. |
| `uv run python -` with the code in [the authoring guide](knowledge-authoring.md#reproduce-the-example-import), then `cmp - docs/attribute-import-example.json` on replay | Produced the checked-in report and verified byte-for-byte replay. |
| `uv run pytest tests/unit/test_knowledge_compiler.py -q`, `uv run pytest tests/unit -q`, `uv run pytest tests/integration -q`, `uv run pytest -q` | 36 attribute tests, 151 unit tests, 86 integration tests and 293 full-suite tests passed on the final code. |
| `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests`, `git diff --cached --check` and scoped staged diff review | Lint passed, all 27 Python files passed format checking and the staged diff passed whitespace checking. Reviewed the eight task files; the existing root `.DS_Store` edit remained unstaged. |

**Handoff.** No T05.1 blockers. The importer corroborates structured two-cell
fields under an explicit effective-content policy. Free-prose verification
and richer applicability require further work. A clean attribute report is
one input to the subsequent release gate. The next subtask is T05.2, with
reviewed experience rules, restricted predicates and unknown applicability.
Snapshot compilation and the knowledge CLI belong to T05.3.

## T04.3 — DOCX extraction completeness and structural loss

The [extraction report and visual review](docx-profile.md#extraction-completeness-report-and-visual-review)
reconciles five source configuration headings with four mapped occurrences in
the synthetic fixture. Two occurrences claim the same revision. The unmapped
heading, its unassigned clause, both conflicting bodies, and the unsupported
text box retain native evidence. The import is incomplete.

| Files changed | Purpose |
| --- | --- |
| `src/busconfig/ingest/docx_parser.py` | Count physical headings independently of extraction, report each conflicting identity and locate opaque embedded regions. |
| `src/busconfig/domain/contracts.py`, `docs/contracts.md` | Record optional DOCX counts, validate unit totals on deserialization and support earlier reports. |
| `tests/integration/test_docx_parser.py`, `tests/fixtures/docx/structural-loss.docx` | Exercise both named outcomes, compare native headings and ordered units with a hand-counted inventory, and verify replay and identity conflicts. |
| `docs/docx-profile.md`, `docs/progress.md` | Record the reviewable fixture results, visual evidence, verification and next subtask. |

### Commands and observed results

All uv commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch`, `git diff --stat`, `git diff --cached --stat`, `git log -3 --oneline` | Started at `b52ad25` on the existing branch. Only the pre-existing root `.DS_Store` edit was present. |
| `uv run pytest tests/integration/test_docx_parser.py -k 'duplicate_config_id_is_reported or unknown_embedded_content_is_reported' -q --tb=short` before runtime edits | 2 failed, 34 deselected. No issue cited the duplicate headings. The nested paragraph's generic warning supplied neither object's review target. |
| Focused DOCX runs with `-k structural_loss_matches_native` and `-k identity_conflicts` before runtime edits | The fixture had no count receipt. All four catalog conflicts incorrectly returned a complete result. |
| `uv run pytest tests/integration/test_docx_parser.py -q` after the initial change | 40 passed, 1 failed. The ownership fixture reuses a stable ID across two functions and three source headings including its historical revision. Corrected the test to check the exact affected headings. |
| Focused DOCX run with `-k structural_counts_survive` | Reproduced acceptance of inconsistent serialized counts before adding the contract validators. |
| Documents skill `render_docx.py tests/fixtures/docx/structural-loss.docx --output_dir /private/tmp/busconfig-t043-render` | Located the helper at the skill root after an initial path lookup failed. Inspected the single rendered page. The two duplicate headings and yellow text box were visible. |
| `.venv/bin/python -` with ZipFile/lxml and `uv run python -` with the parser | Native inventory confirmed the heading positions and wrapped insertion. Parse returned 28 blocks, four mapped occurrences and six blockers. `shasum -a 256 tests/fixtures/docx/structural-loss.docx` produced the digest in the report. |
| `uv run pytest tests/integration/test_docx_parser.py -q` | 42 passed, including both named cases, nested tables, E21 and the pinned structural-v1 replay. |
| `uv run pytest tests/unit -q`, `uv run pytest tests/integration -q`, `uv run pytest -q` | 115 unit, 86 integration and 257 full-suite tests passed. |
| `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests` | Lint passed. After formatting the final fixture-test edit, all 24 Python files passed format checking. |
| `git diff --check`, `git diff --cached --stat`, scoped `git diff --cached`, `git diff --cached --check` | Reviewed staged scope, code, fixture, report and whitespace before committing locally. |

**Handoff.** No T04.3 blockers. The counts cover declared heading levels in
the main body. Embedded content stays opaque and the visual renderer can omit
tracked paragraphs. The existing v1 structural receipt still replays. Earlier
v2 reports without counts need a fresh parse for this audit. T05.1 owns typed
attribute assertions, the derived wide display and import validation.

## T04.2 — Explicit DOCX effective content

The synthetic [E21 document](../tests/fixtures/docx/e21.docx) produced three
configuration revisions, 23 source blocks and zero issues under its declared
`WORD_FINAL` policy. The first revision retained 15 body blocks and returned
13 in its effective view. “Pulse twice” and the nested-cell “West” were both
deleted. The current text retained “pulse once” and the wrapped insertion
“Wait for the return signal.” The later timestamp on the deletion had no effect.

| Files changed | Purpose |
| --- | --- |
| `src/busconfig/ingest/docx_parser.py` | Add versioned traversal of tracked runs and paragraphs, revision metadata and scoped blocking issues. Inspect applicable styles and preserve structural-v1 replay. |
| `src/busconfig/domain/contracts.py` | Add the explicit profile policy, its receipt on the parse result, and the effective-body accessor keyed by the native configuration heading. |
| `tests/fixtures/docx/e21.docx`, `tests/fixtures/docx/e21.profile.json` | Supply a native synthetic deletion, replacement, wrapped paragraph and nested-cell deletion under a declared policy. |
| `tests/integration/test_docx_parser.py` | Test the named E21 outcomes, ownership, paragraph boundaries, scoped blockers, inherited formatting and old-version replay. |
| `docs/contracts.md`, `docs/docx-profile.md`, `docs/decisions.md`, `docs/progress.md` | Record the API, supported and unsupported features, checks and handoff. |

### Commands and observed results

All uv commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch --untracked-files=all`, `git log -2 --oneline` | Started on the existing local branch at `26aaa84`. The pre-existing edit to `.DS_Store` was outside the task. |
| `uv run pytest tests/integration/test_docx_parser.py -k unresolved_revision_blocks_publication -q --tb=short` before runtime edits | The missing-policy case failed at the assertion for a blocking `REVISION_POLICY_MISSING` issue. |
| `uv run pytest tests/integration/test_docx_parser.py -q --tb=line` before runtime edits | Five new cases failed, 14 previous cases passed. The profile rejected the explicit policy. |
| Focused DOCX `pytest -k` runs before their fixes | Reproduced inherited strikes passing as current, loss of native paragraph grouping, and a local formatting issue masking a later move-range boundary. Also reproduced duplicate style definitions overwriting a strike and diagnostics shifting main-part source IDs. An initial unsupported-element handler name collision broke three existing cases and was corrected. |
| Documents skill `render_docx.py tests/fixtures/docx/e21.docx --output_dir /private/tmp/busconfig-t042-render` | Inspected the single rendered page. The inline replacement, nested deletion and configuration headings were visible. This renderer omitted the body-level wrapped insertion. |
| `uv run python -` with ZipFile and independent lxml XPath lookups | All 23 extracted paths resolved against the original XML and all text matched. Native marks 21–24 were deletion, insertion, insertion and deletion. Verified the omitted paragraph directly at `//w:ins/w:p/w:r/w:t`. The effective view contained 21 current blocks across the document and the raw result retained two deleted blocks. |
| `uv run pytest tests/integration/test_docx_parser.py -q` | 34 passed, including all three named outcomes and the T04.1 hierarchy replay. |
| `uv run pytest tests/unit -q`, `uv run pytest tests/integration -q`, `uv run pytest -q` | 115 unit, 78 integration, 249 full-suite tests passed. |
| `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests` | Lint passed. All 24 Python files passed the format check. |
| `git diff --cached --stat`, scoped `git diff --cached`, `git diff --cached --check` | Reviewed the staged task files and checked whitespace before the local commit. |

**Handoff.** No T04.2 blockers. A missing policy, unresolved ownership or
unsupported revision structure blocks effective content. A direct ambiguous
formatting issue confined to one unit leaves independently resolved siblings
available for review. The effective view supplies input to later knowledge
approval. T04.3 owns the structural inventory and duplicate active-identity checks.

## T04.1 — DOCX heading and table hierarchy

The [native fixture](../tests/fixtures/docx/hierarchy.docx) produced **three
configuration revisions under two functions**, with 18 source blocks and zero
structural issues. The first revision has ten body blocks. Its nested table
sits between two paragraphs of the same outer cell. The next two revisions
each own one body paragraph. All fixture data is synthetic.

| Files changed | Purpose |
| --- | --- |
| `src/busconfig/ingest/docx_parser.py` | Traverse guarded Word bytes in native order, maintain heading ownership and cite unsupported content. |
| `src/busconfig/domain/contracts.py` | Define the DOCX catalog profile and add ordered configuration references to the shared parse result. Older reports default to an empty tuple and retain their JSON shape. |
| `tests/integration/test_docx_parser.py` | Verify ordered bodies, native coordinates, version boundaries, incomplete extraction and serialized references. |
| `tests/fixtures/docx/hierarchy.docx`, `hierarchy.profile.json`, `hierarchy.json` | Supply a native library, its explicit catalog mapping and a replayable hierarchy. |
| `docs/docx-profile.md`, `docs/decisions.md`, `docs/progress.md` | Document the profile, versioned output, verification and handoff. |

### Commands and observed results

The uv commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch`, `git log -3 --oneline` | Started on the local T03.3 branch at `54664cc` with one pre-existing edit to `.DS_Store`. |
| `uv run python -` with ZipFile and lxml on the Mica library | Observed the title, function heading, function preamble, revision headings and tables interleaved in a 37-child body. |
| `uv run pytest tests/integration/test_docx_parser.py -q --tb=short` before production edits | The named test collected and failed at the missing parser entry point. With the initial incomplete-input cases, the file had four failures before implementation and four passes afterward. |
| Same file with `-q --tb=line` and focused `-k` runs | Reproduced a wrapped heading extending the previous revision, an XML-prefix dependency, a false complete result for foreign markup, and acceptance of invalid serialized references. Later red cases exposed ambiguous outline ownership, a wrapped subheading losing its parent, duplicate catalog labels overwriting a revision, and an unsupported main-part region going unreported. |
| Documents skill `render_docx.py tests/fixtures/docx/hierarchy.docx --output_dir /private/tmp/busconfig-t041-render` | Rendered and inspected one page. Confirmed the nested North/South table, the following text inside its parent cell, and the subsequent headings. |
| `uv run python -` using ZipFile, SHA-256 and an independent XPath lookup | Confirmed the report hash and resolved all 18 recorded native paths. The table markers located actual tables and every text block matched the native Word text. |
| `uv run pytest tests/integration/test_docx_parser.py -q` | 14 passed, including the named test and exact saved-hierarchy replay. |
| `uv run pytest tests/unit -q`, `uv run pytest tests/integration -q`, `uv run pytest -q` | 115 unit, 58 integration, 229 full-suite tests passed. |
| `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests` | Lint passed. After formatting the final test, all 24 Python files passed the format check. |
| `git diff --cached --stat`, `git diff --cached`, `git diff --cached --check` | Reviewed the scoped changes and checked whitespace before the local commit. |

**Handoff.** No T04.1 blockers. Effective status remains unresolved for all
structural evidence, including tracked content. T04.2 owns revision policy and
effective-content tests. T04.3 owns the independent structural inventory and
duplicate active-identity checks.

## T03.3 — Partial ingestion and shared archive guards

| Files changed | Behavior |
| --- | --- |
| `src/busconfig/ingest/file_guard.py` | Bound the local read, verify the pinned hash, preflight every ZIP directory entry, then check member sizes and CRCs in bounded reads. |
| `src/busconfig/ingest/xlsx_parser.py`, `src/busconfig/domain/contracts.py` | Guard each import before workbook decoding, serialize the effective limits on complete and partial results, and check IDs against caller-supplied prior imports. Retain typed errors for rejected input. |
| `tests/integration/test_xlsx_parser.py` | Cover the four named behaviors, inclusive limits, invalid metadata, malformed native input, cache decoding, shared DOCX guards and older reports. |
| `tests/fixtures/xlsx/{partial,reordered}/pins.normalized.json`, `tests/fixtures/xlsx/value-rules/{pins,switches}.normalized.json` | Reparsed all four native workbooks and verified that only the effective limits were added to their reports. |
| `docs/contracts.md`, `docs/progress.md` | Record the import API, defaults, compatibility, verification and next task. |

The unknown-header case added a column to an otherwise fully mapped sheet.
The issue names `pins!F5`, the unmapped column is `pins!F`, and the parser
retains the raw text at `pins!F6` as unresolved. The four checked-in reports
replayed exactly. The [partial pin report](../tests/fixtures/xlsx/partial/pins.normalized.json)
has seven blocking layout issues. The switch value report has three formula
issues. The reordered pin and value pin reports are complete.

### Commands and observed results

All uv commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command | Result |
| --- | --- |
| `git status --short --branch --untracked-files=all`, `git log -2 --oneline`, `git switch -c codex/t03-3-ingestion-guards` | Started from T03.2 at `937c5e2`. The pre-existing `.DS_Store` edit is outside the task. |
| `uv run python -` using ZipFile and read-only openpyxl | Inspected the partial pins workbook (10 members, 19,112 expanded bytes), switch value workbook (9 members, 18,178 bytes) and function-library DOCX directory (17 members, 844,479 bytes). Read the two worksheets' original header and scope rows. |
| `uv run pytest tests/integration/test_xlsx_parser.py -q --tb=line` before runtime changes | 11 failed, 25 passed. A payload read occurred in all four unsafe-directory cases. The limits API, persisted limits and prior-import argument were missing. The unknown-header test already passed with the existing profile. |
| Same test file with `-q -k 'inclusive_boundaries or typed_rejection' --tb=line` | Three additional pre-implementation failures. The original non-ZIP and wrong-format inputs raised raw library errors. |
| `uv run pytest tests/integration/test_xlsx_parser.py -q --tb=line` after initial implementation | 37 passed. Two pinned-report comparisons differed only in the new limits field. Fresh parses matched all historical fields before regenerating the reports. |
| Same test file with `-q -k invalid_cached_value --tb=line` and `-q -k unrecognized_zip_version --tb=line` | Each check failed first with a library exception. The final suite verifies typed rejection for an unreadable cached number and an unsupported ZIP version. |
| `uv run pytest tests/integration/test_xlsx_parser.py -q` | 44 passed, including all four named tests and the existing scope, blank, formula and hyperlink regressions. |
| `uv run pytest tests/unit -q`, `uv run pytest tests/integration -q`, `uv run pytest tests/acceptance -q`, `uv run pytest -q` | 115 unit, 44 integration, 56 acceptance. Full suite 215 passed. |
| `uv run python -` loading each normalized JSON and replaying its declared source and profile | Four exact report matches, including both pinned parser versions. |
| `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests` | Lint passed. All 22 Python files passed the format check. |
| `git diff`, `git diff --cached --stat`, `git diff --cached --check` | Reviewed the code, tests, reports and documentation. Scoped whitespace check passed. |

**Handoff.** No T03.3 blockers. Defaults are 16 MiB input, 2,048 members
and 64 MiB total expanded per file. These configurable limits apply to ZIP
data. Cross-import checks require the caller's prior results in the same
identity namespace. Existing reports without a recorded policy retain unknown
limits. T04.1 can use the shared guard before reading the DOCX hierarchy.

## T03.2 — Spreadsheet values and formula caches

The value parser preserves native scalar types and emits assertions linked to
the source cells. It records stored formula results for review. The existing
structure parser version replays both T03.1 JSON examples. This local task
branch starts at `d7ad941`. The pre-existing `.DS_Store` edit is outside
the task commit.

| Files changed | Purpose |
| --- | --- |
| `src/busconfig/ingest/xlsx_parser.py` | Emit typed assertions, retain cached results and diagnose formulas using the pinned local bytes. |
| `src/busconfig/domain/contracts.py`, `config/layouts/value-{pins,switches}-v1.yaml` | Add the optional scoped applicability mapping and declare the two synthetic layouts. |
| `tests/fixtures/xlsx/value-rules/{pins,switches}.xlsx` and adjacent `.normalized.json` reports | Provide native E11–E15/E26 examples with exact locators and issue references. |
| `tests/integration/test_xlsx_parser.py` | Test the values, cache review, scopes, range formulas, partial mappings and old-version replay. |
| `docs/{contracts,decisions,progress}.md` | Document assertion semantics, versioning, verification and handoff. |

| Scenario | Source cells and observed result |
| --- | --- |
| E11–E12 | In the [pin report](../tests/fixtures/xlsx/value-rules/pins.normalized.json), D4/E4/F4 contain current vent, historical lamp and planned spare. North and South have the same J1/P7 in B4:C4 and B5:C5. Their rows have distinct source subjects. All 12 cells produced assertions and the report has zero issues. |
| E13–E15 | In the [switch report](../tests/fixtures/xlsx/value-rules/switches.normalized.json), D4 is Boolean false, F4 is integer zero, G4 is a slash blank, and E5 is an ordinary blank. Blank E4 is inapplicable with explicit false D4 as evidence. C4 retains `0/1/2/3`. B5 records two physical positions and C5 independently retains the five-state sequence. |
| E26 | The switch report has 21 source blocks and 21 assertions. B6 contains `=1+1` with no stored result. D6 and F6 contain `=TRUE()` and `=2+2` with deliberately inconsistent stored false and zero. All three asserted results are missing. One `FORMULA_CACHE_MISSING` issue and two `FORMULA_CACHE_UNVERIFIED` issues cite the exact blocks and make the report incomplete. |

### Commands and observed results

The uv commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch --untracked-files=all`, `git log -3 --oneline`, `git switch -c codex/t03-2-xlsx-values` | Inspected the tree first and branched from the local T03.1 commit. The baseline parser suite passed all 15 cases. |
| `uv run python -` using openpyxl on original pins, trim and switches workbooks | Inspected sheet names, cells, types and merges. The trim source contained native Boolean false at B4 and a blank at C4. |
| `uv run python -` using the existing synthetic `save_native` writer and local ZIP/XML editing | Wrote the two synthetic examples, inserted the two deliberate caches and reopened both workbooks in formula and data-only views. |
| `uv run pytest tests/integration/test_xlsx_parser.py -q --tb=short` before runtime edits | Five new tests failed and 15 existing tests passed. The three named cases found no typed assertions. The cache case also found no saved value metadata. |
| Same command after initial implementation | The five new cases passed. One T03.1 assertion still required every output to have zero assertions. Updated it to check that hidden cells produce no assertions and the external formula yields a missing value. Added separate old-version replay checks. |
| Same command with range-output cases | Two failures reproduced a stored numeric zero being accepted as known in an array or data-table output cell. The parser now preserves its cache, its own cell and the formula anchor, and requires review. |
| `uv run pytest tests/integration/test_xlsx_parser.py -q` | Final named suite passed all 24 cases. |
| `uv run pytest tests/unit -q`, `uv run pytest tests/integration -q`, `uv run pytest tests/acceptance -q`, `uv run pytest -q` | 115 unit, 24 integration and 56 acceptance tests passed. The full suite passed all 195 tests. |
| `uv run python -` using the pinned anchor manifest and independent native cell reads | All 74 observations across 18 Mica worksheets agreed on raw text, value type and scope. Both new normalized reports round-tripped. A separate replay matched all four saved reports against fresh parses. |
| `uv run python -` on temporary native variants | Only Boolean false triggered inapplicability. Numeric zero and text `false` left the blank missing. A hyperlink on an uncached formula did not supply a cached value. |
| `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests` | Lint passed and all 21 Python files passed the format check. |
| `git diff --cached --stat`, scoped `git diff --cached`, `git diff --cached --check`, `git diff --name-only` | Reviewed the 12 task files and the saved reports. The whitespace check passed. Only `.DS_Store` had an unrelated edit. |

**Handoff.** No T03.2 blockers. Formula freshness requires external evidence
or review. Mappings and source-row identities precede cross-document linking
and engineering checks. T03.3 owns archive limits, unsafe entry rejection,
cross-import identity checks and the Unicode filename gate.

## T03.1 — Spreadsheet structure and provenance

The parser mapped 74 source cells across the 18 scope-banded native order
workbooks. In M32-r1, logic B8 retained its two lines, field heading B7 and
scope band A6:C6. Pins B6, D6 and E6 retained current DIAL-A, historical
DIAL-B and planned spare input respectively. The samples below record the
parser's complete output, including the mapping diagnostics.

| Files changed | Purpose |
| --- | --- |
| `src/busconfig/domain/contracts.py` | Add the missing `LayoutProfile` input contract and reuse the existing three statement-scope literals. |
| `config/layouts/mica-{logic,pins,switches,trim}-v1.yaml` | Declare the role, sheet, preamble and required scoped headers for the banded Mica order sources. |
| `src/busconfig/ingest/{__init__,xlsx_parser}.py` | Implement `parse_xlsx(source, profile) -> ParseResult` with the schema 1.0 block-ID, locator, issue and completeness contracts. |
| `tests/integration/test_xlsx_parser.py` | Exercise the public parser against native workbooks, including changes of column order, damaged mappings, blank cells and inert links. |
| `tests/fixtures/xlsx/{reordered,partial}/pins.xlsx` and adjacent `pins.normalized.json` | Two synthetic derivatives of the M32 pin workbook. Each JSON contains the source hash, native cell evidence, issues and completeness report. |
| `docs/{decisions,progress}.md` | Record the mapping rules, verification and handoff. |

**Parser issue report.** The [reordered sample](../tests/fixtures/xlsx/reordered/pins.normalized.json)
has five blocks and zero issues. Its planned and historical columns have exchanged
positions. The [partial sample](../tests/fixtures/xlsx/partial/pins.normalized.json)
has five blocks and seven blocking `PARSE_INCOMPLETE` issues. B5 and C5 lost
their merged scope, D5 sits under an incorrect scope, three required pairs are
therefore missing, and one worksheet has no mapping. The values in B6:D6 remain
available at their original addresses with unresolved status.

### Commands and observed results

The uv commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`. The local task branch
starts at `556b6a9`. The pre-existing change to `.DS_Store` was excluded.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch --untracked-files=all`, `git log -5 --oneline --decorate`, `git switch -c codex/t03-1-xlsx-structure` | Inspected main and created the local branch. Baseline `uv run pytest -q` passed all 171 tests. |
| `.venv/bin/python -` with openpyxl on the original Mica workbooks | Inspected native sheet names, scope merges, headers, cells and multiline text. The same logic profile has field headers on different rows across orders. |
| `uv run pytest tests/integration/test_xlsx_parser.py -q --tb=short` before parser code | Both named tests collected and failed at the missing `busconfig.ingest` import. With the rest of the initial cases, `-q --tb=line` reported eight failures. The first implementation passed all eight. |
| `uv run pytest tests/integration/test_xlsx_parser.py -q --tb=short` during review | Three failures exposed missing data-region reporting, a header-only success and a second table inheriting the first table's scopes. Another three exposed coarse region reporting and a field header merged into data that was accepted as mapped. |
| Same test file with `-k 'scope_word or hidden_rows' -q --tb=short` and later `-k second_table -q --tb=short` | Reproduced a literal scope word truncating valid data, then a separated second band with an unfamiliar field heading being accepted. The final cases preserve the literal and report the second section as unsupported. |
| Same test file with `-k link_target -q --tb=short` | The first setup omitted the blank link when saved. A native B9:B10 hyperlink range exposed the real failure: openpyxl supplied the external target as B9's cell text. The final parser retains blank B9 and the authored identical target text in B10. |
| `uv run python -` with the existing synthetic `save_native` renderer, then native reload | Wrote and reopened the two fixture variants. A separate `uv run python -` parsed all 18 banded manifest entries using their pinned revisions and SHA-256 values, checked the cells and scope anchors against the workbooks, and round-tripped the results. |
| `uv run python -` using `ParseResult.model_validate_json` and `parse_xlsx` | Reloaded both committed-format JSON examples and compared each entire report to a fresh parse of its workbook. Both matched. |
| `uv run pytest tests/integration/test_xlsx_parser.py -q` | Final named suite passed all 15 cases. |
| `uv run pytest tests/unit -q`, `uv run pytest tests/integration -q`, `uv run pytest tests/acceptance/test_anchor_integrity.py -q` | 115 unit tests, 15 integration cases and 56 anchor regressions passed. |
| `uv run pytest -q`, `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests` | Final full suite passed all 186 tests. Lint and formatting passed. |
| `git diff --cached --stat`, scoped `git diff --cached`, `git diff --cached --check`, `git diff --name-only` | Reviewed the 14 staged files locally. The whitespace check passed. Only `.DS_Store` had an unstaged change. The local commit containing this record is titled `feat: extract T03.1 spreadsheet structure with provenance`. |

**Handoff.** No T03.1 blockers. This parser produces structural blocks for the
four declared order layouts. Assertions are empty at this stage. Formulas
retain their expressions and require review. T03.2 owns typed values, blank
markers and cached formula values. T03.3 owns the shared archive guard, limits
and cross-import checks. The unbanded knowledge, submission and parent-decision
tables require their own mappings.

## M0 review repairs

The review reopened the [foundation gate](Bus_Config_AI_Implementation_Plan_EN_v1.md#8-stage-gates-and-verification-commands)
after the original 137 tests passed. A stale order context survived JSON reload,
and the acceptance suite admitted bad fixture variants even after their digests
were updated. The repair branch starts at clean `main` commit `2d5dfeb`.

| Files changed | Repair and observable result |
| --- | --- |
| `src/busconfig/domain/{contracts,invariants}.py`, `tests/unit/test_identity_contracts.py`, `docs/contracts.md` | Constructors and JSON reload reject facts or requirements from another order. A stable configuration has one owner across its revisions. A generated source ID must match its document revision and locator. Assertions, facts and attributes distinguish false from zero in sets, including nested values. Model assertions require a span for each cited block. Nonempty requirement and link proposals require spans. |
| `synthetic/inputs.py`, `evals/types.py` | Reject explicit answer headers and duplicate YAML keys before rendering. A second case cannot move an order into a different family by relabelling it. Mutating a yielded catalog cannot affect the next order. |
| `synthetic/renderers/fixtures.py` | Reject two orders sharing one directory, a pinned order without any native sources, and text that Excel would truncate. An existing-pack retry compares real bytes and checks for file or directory changes across the entire read. |
| `tests/acceptance/test_anchor_integrity.py`, `docs/synthetic-data.md`, `docs/progress.md` | Cross-check native order coverage against the input manifest. Read field/value tables under their DOCX owners and revisions. Check the typed E08 bench samples against the hand-reviewed pulse, count, lamp and ACK timeline. Record the fixture and gate contracts. |

### Commands and evidence

Commands below used `UV_CACHE_DIR=/tmp/busconfig-uv-cache` for uv. The authored
world, 12 evaluator references, family assignments and committed native files
have a clean diff against the base.

| Command or experiment | Observed result |
| --- | --- |
| `uv run pytest -q` before edits | 137 passed. |
| `uv run pytest tests/unit/test_identity_contracts.py -q -k 'stale_members or one_owner or still_identify or distinct_in_sets or each_cited_block' --tb=line` | All 16 new checks failed against the old contracts. Invalid records validated and false compared equal to zero. After the first repair, all 111 then-current unit tests passed. |
| `uv run pytest tests/unit/test_identity_contracts.py -k 'readable_suffix or omit_its_spans' -q --tb=line` | Four failures exposed an overbroad generated-ID check and spanless requirement/link proposals. All four passed after correction. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k 'correct_answer_header or relabelled or raw_duplicate or share_mutable or own_native or never_truncates or changed_during_comparison' -q --tb=line` | Eight input, split and renderer checks failed on the intended behaviors. The first race test used different-sized edits and stopped before the byte reads. Repeating `-k changed_during_comparison` with same-size edits reproduced the false success on a pack that was inconsistent throughout the comparison. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k raw_duplicate -q --tb=line`, then `-k correct_answer_header` | A duplicate inside a merged YAML mapping and two further explicit answer labels initially passed through. Final tests reject them and continue to accept the engineering header “Expected input voltage”. |
| In separate temporary copies, ran `python -m pytest tests/acceptance/test_anchor_integrity.py -k e08_native_trace -q --tb=short` and the same command with `-k native_revision_fields` | Changing only the 72 ms lamp sample to on failed at that sample. Changing only the DOCX writer to emit DIAL-B for LEVEL-A.1 failed against DIAL-A. Both tests passed on the authored inputs and renderer. |
| `uv run pytest tests/unit/test_selection_contracts.py tests/unit/test_settings.py tests/unit/test_identity_contracts.py -q` and `uv run pytest tests/acceptance/test_anchor_integrity.py -q` | 115 unit tests and 56 anchor acceptance tests passed. |
| `uv run pytest -q` and final `uv run pytest tests/unit tests/acceptance/test_anchor_integrity.py -q` | 171 passed in each run, with zero skips. Integration tests begin at T03. |
| `uv run python -m synthetic.renderers.fixtures --suite anchors --output runtime/anchors`, repeated with a fresh temporary destination, then `diff -qr` against `tests/fixtures/anchors` | Both the retry and fresh render matched the committed pack. An independent SHA-256 read verified all 23 manifest entries. |
| `soffice --headless --convert-to pdf` for M32-r1 pins and the function library, followed by `pdftoppm` first-page inspection | Calc showed DIAL-A under current, DIAL-B under historical and spare input under planned. Writer showed F-LEVEL → LEVEL-A.1 with DIAL-A, momentary and 0/2/5/0. Font-cache warnings did not prevent either page from rendering. |
| `uv run busconfig doctor`, `uv run python -c 'import busconfig'`, `uv build --offline --out-dir /tmp/busconfig-m0-verification.MO6RCd/dist` | Doctor reported disabled model mode and writable data. Import and both builds passed. Archive inspection found no fixture or evaluator paths in the 15 wheel members or 16 source distribution members. |
| `uv run ruff check .`, `uv run ruff format --check src synthetic evals tests`, `git diff --check` | Passed. Reviewed the scoped diff locally. |

**Handoff.** All reproduced M0 findings have regression coverage. The local M0
gate passes. Four public development families cover the authored anchors.
Independent holdout families, parser-level source lookup and database concurrency
remain later milestone work. Cumulative M0 focused hours were not recorded.
Next is **T03.1**, extracting merged headers and multiline cells with native
provenance while preserving current, historical and planned column scopes.

## T02.3 — Native anchor fixtures

The [input-only native manifest](../tests/fixtures/anchors/manifest.json) inventories
22 XLSX files and one DOCX, totalling 159,118 native-file bytes. Twelve order
revisions share one MICA-K1 catalog. The 12 independent references still specify
five selections, five required abstentions, one resolved exclusion and one
rejected submission. The public `orders/E01` directory implements the §5.5 demo
path for business revision M31-r1.

| Files changed | Purpose |
| --- | --- |
| `synthetic/{__init__,inputs}.py`, `synthetic/renderers/{__init__,fixtures}.py` | Verify the input snapshot once, render its catalog and scoped orders, and publish a complete directory with hashes, revisions, roles, layout profiles and source row locators. An intact output is reusable. |
| `synthetic/worlds/{core.yaml,manifest.json}` | Give the sleep exception in M32-r1 L32.B its own line in the same cell and repin the world. A parsed comparison with the base identified this single whitespace change. |
| `tests/fixtures/anchors/`, `tests/acceptance/test_anchor_integrity.py` | Commit the inspectable native pack. Compare two fresh renders with it, check every file digest, and read native cells, merged scope bands, revision ownership and decision history. |
| `docs/{synthetic-data,progress}.md` | Add the fixture command, navigation, visual review and verification record. |

### Commands and observed results

All `uv` commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command or check | Observed result |
| --- | --- |
| `git status --short --branch --untracked-files=all`, `git log -3 --oneline`, `git switch -c codex/t02-3-native-fixtures` | Clean main at `6034698`. Created the local task branch there. |
| `uv run pytest -q` before edits | 128 passed. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py::test_fixture_manifest_hashes -q --tb=short` before implementation | RED. The real CLI produced no native manifest. Its renderer module was missing. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k 'fixture_manifest_hashes or order_cells_headers or native_knowledge or render_reuses' -q --tb=short` | Initial renderer passed all four behaviors. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k 'multiline_parent or empty_order_inventory' -q --tb=short` | Both failed. L32.B was single-line and an empty inventory could publish a manifest. Added the authored line break and shared the validated loader with the suite iterator. Both passed in the six-test rerun. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k 'fixture_manifest_hashes or render_uses_native or untraceable_rows' -q --tb=short` | Four failures exposed the missing canonical pack, a scope band dependent on YAML key order, overlapping source rows, and a cell with no defined column. Generated the pack, grouped scopes by physical column and rejected untraceable cells before publication. |
| `uv run python -m synthetic.renderers.fixtures --suite anchors --output tests/fixtures/anchors`, then the same command with `--output runtime/anchors` | Both produced the input manifest and 23 native files. `diff -qr runtime/anchors tests/fixtures/anchors` passed. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py::test_fixture_manifest_hashes -q` | 1 passed. Every declared SHA-256 matched its file. Reopened workbooks and documents agreed semantically across both fresh renders and the canonical pack. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -q` | First full run flagged the existing input loader's forbidden-path literal as an evaluator dependency. Scoped that static check to the renderer and exercised the command from a fixture-only checkout. Final run: 42 passed. |
| `uv run pytest tests/unit -q`, `uv run pytest -q` | 95 unit tests passed. All 137 repository tests passed. Integration tests begin at T03. |
| `uv run ruff check .`, `uv run ruff format --check synthetic tests/acceptance`, `git diff --check` | Passed. |
| `uv run python -I -` isolation smoke | Rendered the pack with only the synthetic package and installed dependencies available. Confirmed `evals` was unavailable. The manifest matched the runtime copy. An offline scan checked ZIP CRCs and all XML parts for evaluator labels and reference notes. |
| `uv run python -` source and Markdown checks, `git diff --exit-code HEAD -- src evals` | The authored world differs only by the L32.B line break. All 11 guide links resolve. Runtime sources, answers and family assignments match the base. |

**Viewer comparison.** Opened all three M32-r1 workbooks in LibreOffice Calc
using `soffice --headless --convert-to pdf`, rasterized the pages with
`pdftoppm` and inspected the visible text. B6 showed current DIAL-A, D6
historical DIAL-B and E6 planned spare input. Logic B8 retained the awake-only
0/2/5/0 sequence and the sleep exception. Switches B5/D5 showed momentary/PETAL.
The bundled `render_docx.py --emit_pdf` opened the library in LibreOffice
Writer. Its five rendered pages showed all five function headings and thirteen
revision headings under their respective owners. macOS Quick Look also displayed
the current pin and the F-LEVEL heading with its four revisions. An additional
Numbers import displayed a blank sheet and exposed no table to the UI check.
The Calc and Writer page inspections supplied the required viewer evidence.

**Original T02.3 handoff.** The T01 contract tests, T02 anchor integrity and native
fixture gate passed locally at that revision. The subsequent M0 review and repair
record above supersedes its sign-off. Reproducibility evidence covers the pinned local tools and the native
content checked by the tests. The independent families for validation and test,
parser behavior and matching metrics belong to later work. Cumulative focused
hours for M0 were not measured. Next is **T03.1**, extraction of merged headers,
multiline cells and column scope with native provenance.

## T02.2 — Input isolation and family splits

The input manifest pins the authored world and all 12 order revisions. The
fixture loader returns the catalog and one order. The offline evaluator checks
each anchor's input pointer and family split. The 12 hand-authored outcomes
and their reasoning match the pulled baseline, including all five abstentions.

| Files changed | Purpose |
| --- | --- |
| `synthetic/worlds/manifest.json`, `synthetic/inputs.py` | Input-only inventory, digest verification, order scoping and rejection of evaluator material. |
| `evals/splits.json`, `evals/types.py`, `evals/gold/anchors.json` | Family assignments and consistency checks. Only the 12 input pointers changed in the answers. |
| `tests/acceptance/test_anchor_integrity.py` | Check actual bundles and case families, then inject contaminants and split errors into temporary copies. Check runtime Python imports and literal evaluator references. |
| `docs/synthetic-data.md`, `docs/decisions.md`, `docs/progress.md` | Loader usage, partition policy and verification record. |

### Verification

All `uv` commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Actual command or check | Observed result |
| --- | --- |
| `git status --short --branch --untracked-files=all`, `git switch main`, `git pull --ff-only origin main`, `git switch -c codex/t02-2-fixture-isolation` | Started on clean T02.1 at `f11c2b5`. Local main fast-forwarded from `29c7fee` to `f729251`. Created the local task branch there. |
| `uv run pytest -q` before edits | 106 passed. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k 'gold_is_not_application_input or near_duplicates_share_split' -q --tb=short` before implementation | Both named tests failed on their missing manifests. With additional negative cases, the acceptance file initially had 12 failures and 15 passes. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k 'nested_gold_path or answer_header or direct_application' -q --tb=short` | Three new cases failed because nested gold paths, answer headers and an evaluator redirect were accepted. All three passed after closing those paths. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k engineering_expectation -q --tb=line` | RED on the legitimate “Expected input voltage” header. Narrowed the label check to evaluation terms. |
| Final named test command with `-q`, then `uv run pytest tests/acceptance/test_anchor_integrity.py -q` | 2 named tests passed. All 33 acceptance tests passed. |
| `uv run pytest tests/unit -q` and `uv run pytest -q` | 95 unit tests passed and 128 passed in the full suite. The integration directory does not exist yet. |
| `uv run ruff check .`, `uv run ruff format --check evals synthetic tests/acceptance`, `git diff --check` | Passed. |
| `uv build --out-dir /tmp/busconfig-t022-dist.udFCUK` and `uv run python -I -` artifact smoke | Built the source distribution and wheel. Inspected archive members. With only the wheel, fixture loader and input directory available as project inputs, loaded M34-r1 and round-tripped its scoped payload through the model request data contract. The slash cell survived and the evaluator was unavailable. |
| `python3 -` comparing gold to `git show f729251:evals/gold/anchors.json`, checking world/runtime diffs and guide links | Only the input path changed in each of the 12 cases. The authored world and runtime sources match the base. All four local guide links resolve. |

**Review and limits.** Scoped self-review against T02 and design §§18 and 22.
All four public families remain in development. Validation and test are empty.
The isolation checks cover the authored bundle, package artifacts, ordinary
runtime imports and literal references. Review is still needed for the meaning
of new free-text engineering evidence. Live inference and container image
verification belong to their owning tasks. No implementation blockers.

**Next subtask — T02.3.** Render the native XLSX and DOCX fixtures from the
scoped inputs, verify file hashes and semantic content, and compare one order
in spreadsheet and document viewers. M0 remains open.

## T02.1 — Synthetic engineering world and reference outcomes

The Mica release covers five configurable functions and thirteen fixed revisions.
Twelve independent order cases cover E01–E10 plus the two comparison variants.
Their hand-authored references specify five selections, five required abstentions,
one resolved exclusion and one rejected submission. The evidence links retain
the order revision, source cells and statement scope.

| Files changed | Purpose |
| --- | --- |
| `synthetic/worlds/core.yaml` | Invented catalog, controllers, pins, signals, switches, reviewed rules, composition trace and versioned order inputs. |
| `evals/__init__.py`, `evals/types.py`, `evals/gold/anchors.json` | Offline `build_anchor_suite()`, explicit outcome types, source relationships, required issues, reference reasoning and evaluation-only ranks/scores. |
| `tests/acceptance/test_anchor_integrity.py`, `pyproject.toml` | Acceptance checks. Pytest can import the repository-local evaluator through its console entry point. |
| `docs/synthetic-data.md`, `docs/decisions.md`, `docs/progress.md` | Case guide, fixture representation and verification record. |

### Commands and observed results

All `uv` commands below used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`.

| Command or check | Result |
| --- | --- |
| `git status --short --branch`, `git log -1 --oneline`, `git worktree list` | Started on clean `main` at `29c7fee`. |
| `uv run pytest -q` before edits | 95 passed. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -q` with only the named test written | RED. One assertion failed with “missing hand-authored E01–E10 reference outcomes”. |
| Same test file with `--tb=line` | Before fixtures, one failure and six missing-evaluator setup errors. After adding the world, gold and loader, the cardinality test passed but console pytest still could not import `evals`. |
| `uv run python -m pytest tests/acceptance/test_anchor_integrity.py -q --tb=short` | 7 passed. Setting pytest's repository-root import path in `pyproject.toml` then gave 7 passed with the plan's exact console command. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -q --tb=short` after adding the E08 timing check | RED. 1 failed, 7 passed. The sender lacked `emit_delay_ms`. Added the fixed sender/receiver timing values supporting the reviewed trace. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -q` final | 10 passed, including independent cardinality/ownership checks for every acceptable map, source scopes, both comparison variants and the E08 timing budget. |
| `uv run pytest tests/unit -q` and `uv run pytest -q` final | 95 unit tests passed. The complete suite passed all 105 tests. No integration directory exists yet. |
| `uv run ruff format evals tests/acceptance`, `uv run ruff check .`, `uv run ruff format --check evals tests/acceptance` | One test file formatted. Final lint and format checks passed. |
| `uv run python -` inspecting M32 and trying malformed answers in memory | Loaded all 12 cases. M32's current DIAL-A, awake-only cycle and momentary switch jointly require LEVEL-A.1. Its rank is 2 on all three rows at cutoff 1. Duplicate function key and list-valued selection mutations were both rejected. |
| `uv build --wheel --out-dir /tmp/busconfig-t021-wheel.vHRJzL` and `python3 -` inspecting its ZIP members | The wheel contained only `busconfig/` and distribution metadata. It contains no fixtures or evaluator. |
| `git diff`, `git diff --no-index` for new files, `git diff --check`, local Markdown link smoke with `python3 -` | Reviewed the scoped diff, including untracked files. Both links in the new guide resolve. |

**Review and limitations.** Self-reviewed against design §§18 and 22 using the
executing-plans, test-driven-development and verification-before-completion skills.
The public examples use the development split. E04.positive's GLINT revision
scores +2, ahead of SHADE at 0, but misses the mandatory reset. Both remain
unselected. The ranks, scores and trace are fixture-level evidence. Runtime
retrieval, planning and model packet construction belong to later tasks.

**Initial handoff.** The first attempt to create the task branch stopped at the
automatic approval review's usage limit. The user chose to leave the changes
uncommitted on `main` at that point.

**Pre-push review.** Compared the pending files with `29c7fee` and the T02.1
business rules. In E08, raising ACK and releasing BUTTON at 60 ms violated
M40's minimum spacing between input edges. Moved the button release to 100 ms.
The input edges now occur at 20, 60 and 100 ms. The expected lamp activation
at 28 ms and reset at 72 ms still hold.

| Review command | Observed result |
| --- | --- |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -k e08_review_trace -q --tb=short` before correction | New regression failed on the simultaneous edges. |
| `uv run pytest tests/acceptance/test_anchor_integrity.py -q` after correction | 11 passed. |
| `uv run pytest tests/unit -q` and final `uv run pytest -q` | 95 unit tests passed. The full suite passed all 106 tests. |
| `uv run ruff check .`, `uv run ruff format --check evals tests/acceptance`, `git diff --check` | Passed. |
| `git switch -c codex/t02-1-synthetic-anchors` | Created the task branch from `29c7fee` after the user requested a commit and push. |

**Next subtask — T02.2.** Add the input-only manifest and family splits, with
`test_gold_is_not_application_input` and `test_near_duplicates_share_split`.
T02.3 owns the native fixture command and viewer check. M0 remains open.

# Historical record — T01.3 and matching-comparison planning

## Matching comparison design and plan — 2026-11-18

Reviewed the T01.3 contracts, selection/source invariants, settings, CLI and available tests on local `main`. Updated design §§5, 10, 13, 18, 20 and the T15 summary, and updated the plan's task contracts and M1/M4 gates. The design specifies three discovery policies and a separate same-hit, fixed-pool replay of the proposed signed-score and deduplication method. Plan §2.1 maps the additions to the existing implementation sequence and lists the schema 1.0 compatibility checks.

| Local verification | Outcome |
|---|---|
| `UV_CACHE_DIR=/tmp/busconfig-uv-cache uv run pytest tests/unit/test_identity_contracts.py tests/unit/test_selection_contracts.py -q` | 71 passed |
| `UV_CACHE_DIR=/tmp/busconfig-uv-cache uv run pytest tests/unit -q` | 95 passed |
| `UV_CACHE_DIR=/tmp/busconfig-uv-cache uv run ruff check .` | Passed |
| `python3 /tmp/check_busconfig_doc_links.py` and `git diff --check` | 111 local Markdown links in eight files, zero errors. Diff whitespace check passed. |

Verification covers the existing code and document links. The retrieval engines, score replay, token measurements and paired results are future deliverables. The repository currently contains unit tests only. Next subtask: **T02.1**, including independent E01/E04 variants for a missed single-row hit and a misleading positive score. The first runnable comparison is due at T09.3.

## Documentation follow-up — GitHub navigation (2026-11-18)

- Branch: `codex/t01-3-identity-contracts`; initial working tree was clean at
  `97722fc`. Kept the same branch.
- Changed files: `docs/Bus_Config_AI_Detailed_Design_EN_v3.md`,
  `docs/Bus_Config_AI_Implementation_Plan_EN_v1.md`, `docs/progress.md`.
- Converted 99 Obsidian wiki links (41 design, 58 plan) to standard Markdown
  relative file/heading links. Updated navigation guidance for GitHub.
  Link labels, heading text, business rules and implementation scope are preserved.
- `python3 /tmp/check_busconfig_doc_links.py` (temporary documentation smoke
  checker): before edits, exit 1 with 41 + 58 unsupported wiki links; after edits,
  exit 0 with 105 local Markdown links checked across all 8 tracked Markdown files
  and no missing files, heading anchors, or remaining wiki links. The checker
  excludes fenced code when indexing headings and handles duplicate anchors.
- `git diff --check`: passed. Reviewed the complete design/plan diff; changes
  are limited to link syntax and navigation guidance. No runtime tests were
  needed for this documentation-only change.
- Blockers: none. Verification is local against GitHub's documented section and
  relative-link rules; no live GitHub click-through or push was performed.
- Next implementation subtask remains **T02.1**; T01.3 stays verified.

## Last verified unit — T01.3

- Local commit: `97722fc`, titled
  `feat: freeze T01.3 identity and serialization contracts`.
- Branch: `codex/t01-3-identity-contracts`, based on `9ef891d`.
- Initial inspection: clean working tree on `codex/t01-2-selection-contracts`.
  The existing 68 tests passed. No unrelated changes were present.
- Changed files: `src/busconfig/domain/{contracts,invariants,immutable,serialization}.py`,
  `tests/unit/{test_identity_contracts,test_selection_contracts}.py`,
  `docs/{contracts,decisions,progress}.md`, `README.md`.
- Result: schema 1.0 source identities/locators, issues and typed result records;
  immutable nested decision content; canonical payload/report hashes; source reuse
  and stale report rejection. Selection cardinality and evidence-only instances
  remain intact. Supplied design/plan, Python baseline and dependencies unchanged.

## T01.3 verification evidence

All `uv` commands used `UV_CACHE_DIR=/tmp/busconfig-uv-cache`. Tests and examples
use synthetic values only. No database, model endpoint or network was needed.

| Actual command/check | Observed result |
| --- | --- |
| `git status --short --untracked-files=all`; `git branch --show-current`; `git log -3 --oneline` | Clean T01.2 branch at `9ef891d`; created local T01.3 branch from it. |
| `uv run pytest -q` before edits | 68 passed. |
| `uv run pytest tests/unit/test_identity_contracts.py -q --tb=short` after writing tests | RED: 10 failed. Nested fact mutation did not raise; remaining new identity/hash types/functions were missing. |
| Same identity command after initial implementation | 7 failed, 3 passed. Pydantic treated generic dataclass `FrozenMap` as a dataclass instead of using its validator. Replaced that helper with an immutable Mapping class. |
| Same identity command after mapping repair | 9 passed, 1 failed: the test's new report copied a stale supplied hash. Fixed the fixture to omit the old hash when constructing a new report, retaining rejection of mismatched supplied hashes. |
| Same identity command with boundary regressions | RED: 5 failed, 11 passed. Duplicate JSON keys were overwritten before hash validation, public copy updates bypassed validation, and ParseResult/report-binding/advisory types were not yet implemented. |
| Same identity command after boundary implementation | GREEN: all 16 identity cases passed (with the 44 selection cases: 60 passed). |
| Same identity command with reference/proposal tests | RED: 2 failed, 20 passed; assertion-reference order changed the hash and extraction proposals accepted human-confirmed assertions. Both corrected. |
| `uv run pytest tests/unit/test_identity_contracts.py -k 'report_check_reference or model_response' -q --tb=short` | RED: 2 failed, 22 deselected; report-check reference order affected hashing and ModelResponse was missing. Both corrected. |
| `uv run pytest tests/unit/test_identity_contracts.py -k 'reused_as_block or itself_as_parent' -q --tb=short` | RED: 2 failed, 24 deselected; cross-type source-ID aliasing and self-parent revisions were accepted. Both corrected. |
| `uv run pytest tests/unit/test_identity_contracts.py -k configuration_attributes -q --tb=short` | RED: 1 failed, 26 deselected; configuration attributes accepted a bare boolean without a value state. Introduced explicit AttributeValue and updated the new test caller. |
| `uv run pytest tests/unit/test_identity_contracts.py -q` after attribute tightening | 26 passed, 1 failed: a custom mapping before-validator lost JSON-mode tuple conversion. Compared direct AttributeValue, dict and FrozenMap validation; isolated JSON/Python schema paths to retain strict validation and JSON-array support. |
| `uv run pytest tests/unit/test_identity_contracts.py -q` final | GREEN: 27 passed. |
| `uv run pytest tests/unit/test_selection_contracts.py tests/unit/test_settings.py -q` | GREEN: 68 passed; named T01 parent verification. |
| `uv run pytest tests/unit -q` | GREEN: 95 passed. |
| `uv run pytest -q` | GREEN: 95 passed. |
| `uv run ruff format ...`; `uv run ruff check --fix ...`; `uv run ruff check .` | Formatting/import findings corrected in task files; lint passed. |
| `uv run ruff format --check src/busconfig/domain tests/unit/test_identity_contracts.py tests/unit/test_selection_contracts.py` | Initial final-check found one wrapping change in immutable.py; formatted that file, then all 7 checked files passed. |
| `uv run python -` documentation/schema smoke | All 4 JSON examples in docs/contracts.md validated; decision/report hashes and source references matched; JSON Schema generated for all 57 contract models. |
| `git diff --check` and scoped source/doc review | No whitespace errors; reviewed canonicalization, immutable boundaries, source registries, typed result fields and compatibility changes. |
| `git diff --cached --check`; `git diff --cached --stat`; scoped staged diff; `git diff --name-only` | All staged checks passed; 10 scoped files, no unstaged edits. |

New tests include the three named T01.3 behaviors:
`test_revision_hash_is_order_independent`, `test_source_id_collision_is_rejected`,
and `test_report_does_not_mutate_payload_hash`. They also cover changed facts and
semantic sequences, false versus zero, snapshot/generation/parent binding, immutable
nested values and detached serialization, stale/forged hashes, reused source IDs,
native locators, Unicode, issue severity, parser completeness, advisory/model
separation and preservation of complete candidate descriptions.

Integration tests still do not exist; no integration test run is claimed. The
documentation examples demonstrate contracts, not a released order dataset.

## T01.3 review, rulings and limitations

- Used executing-plans, test-driven-development, verification-before-completion
  and systematic debugging for the observed Pydantic failures. Final review is
  scoped self-review; delegation was explicitly prohibited.
- Ruling: repair T01.2 nested mutability as a prerequisite to immutable payloads.
  Cost: Python callers see tuples/FrozenMap; JSON stays arrays/objects, and public
  copy updates now validate. Updated the existing affected test caller.
- Ruling: define §20.2 result containers and supporting records as data-only
  contracts. Cost: algorithmic eligibility, restricted expression compilation,
  approval, durable identity registration and persistence are still later tasks;
  constructing a record does not prove its engineering claims.
- Ruling: use a versioned project canonical encoding with exact source strings and
  finite JSON numeric types. Cost: future normalization/encoding changes require
  explicit producer/schema changes; hashes must not be silently migrated. No
  implicit unit-equivalence or arbitrary Decimal-object support is claimed.
- Ruling: source reuse checks compare all supplied records. Cost: callers must
  include prior registrations to detect cross-import reuse until T11 persistence.
- Ruling: self-review on a new local branch with this file as the execution ledger.
  Cost: no independent reviewer; no other-platform/clean-machine qualification.
- Blockers: none. No database, model client, deployment, push, merge or messaging.
  No outstanding scoped review findings.

## Next action — T02.1

Define the invented engineering world and hand-write E01–E10 reference outcomes
before planner implementation. Start `test_anchor_selection_cardinality`, keeping
E04's complementary same-function alternatives unselected and including E07
ambiguity and E08 reviewed cross-function composition. Keep reference answers out
of runtime inputs. No services required; synthetic data only.

T01's three subtasks are now locally verified; M0 is not complete until T02 and
its independent-anchor gate pass. Hashing/schema tests are not database,
whole-order validation, model-client or deployment qualification.

# Historical record — T01.2

Design: Bus_Config_AI_Detailed_Design_EN_v3.md
Plan: Bus_Config_AI_Implementation_Plan_EN_v1.md
Current milestone: M0
Current subtask: T01.2
Status: verified
Verified date: 2026-11-17 (Asia/Shanghai)

## Last verified unit — T01.2

- Local commit: the commit containing this entry, titled
  `feat: enforce T01.2 selection and value contracts`.
  Resolve it with `git log -1 --format=%H -- docs/progress.md`.
- Branch: `codex/t01-2-selection-contracts`, based on `b75febb`.
- Initial inspection: clean `main`; T01.1 had been merged as PR #1 since the
  preceding session. No domain package or selection test file existed. No
  unrelated changes needed preservation or prerequisite repair.
- Files changed: `src/busconfig/domain/{__init__,contracts,invariants}.py`,
  `tests/unit/test_selection_contracts.py`, `README.md`, `docs/decisions.md`,
  `docs/progress.md`. Python version, package/dependency configuration, doctor,
  supplied design and implementation plan remain unchanged.
- Result: one scalar configuration revision per function in a validated selection
  map; duplicate rows fail before map construction; instance scopes add no slots;
  explicit value states preserve false, zero and missing/blank distinctions.

## T01.2 verification evidence

All `uv` commands below used `UV_CACHE_DIR=/tmp/busconfig-uv-cache` in the sandbox.
All inputs were synthetic. Tests required no database, model or external service.

| Command/check | Actual result |
| --- | --- |
| `git status --short --untracked-files=all`; `git log -2 --oneline`; `git branch --show-current` | Clean main at `b75febb`; T01.1 implementation commit `3143aaa` followed by merge. |
| `uv run pytest -q` before changes | 24 passed; existing settings/doctor baseline. |
| `uv run pytest tests/unit/test_selection_contracts.py -q` after writing tests | Collection error: domain package absent. Recorded as a setup dependency, not proof of duplicate behavior. |
| `uv run pytest tests/unit/test_selection_contracts.py -q --tb=short` with contract shell and explicit unimplemented validator | RED: 9 failed, 15 passed. Duplicate-row, instance-scope, empty-draft and boundary tests reached `NotImplementedError` instead of their expected results. |
| `uv run pytest tests/unit/test_selection_contracts.py -q` after row validation | GREEN: 24 passed, including identical rows, distinct configs, distinct revisions, separate instances, scalar IDs and explicit clear requests. |
| `uv run pytest tests/unit/test_selection_contracts.py -k 'false_zero_missing or known_requires' -q --tb=short` | RED: 2 failed, 42 deselected; value-state type not yet defined. |
| `uv run pytest tests/unit/test_selection_contracts.py -q --tb=short` with value types but no state consistency validator | RED: 13 failed, 31 passed; invalid state/value pairs did not raise. |
| `uv run ruff check --fix src/busconfig/domain tests/unit/test_selection_contracts.py` | Fixed one import-order finding; reported one long test line, subsequently resolved by formatter. |
| `uv run ruff format src/busconfig/domain tests/unit/test_selection_contracts.py`; `uv run ruff check .` | Two files formatted; lint passed. |
| `uv run pytest tests/unit/test_selection_contracts.py tests/unit/test_settings.py -q` | GREEN: 68 passed (44 domain cases, 24 existing settings cases). |
| `uv run pytest tests/unit -q` | GREEN: 68 passed. |
| `uv run pytest -q` | GREEN: 68 passed. |
| Isolated mutation check via `uv run python -` and a temporary copy of `busconfig/domain`; removed only the pre-map duplicate guard; ran `pytest ... -k duplicate_function_rows_are_rejected -q --tb=short` in that copy | All 3 duplicate cases failed with `DID NOT RAISE SelectionInvariantError`, proving dictionary overwriting cannot silently satisfy the tests. Repository implementation was not modified by this check; temporary copy removed. |
| `uv run ruff format --check src/busconfig/domain tests/unit/test_selection_contracts.py`; `uv run ruff check .` | Four files already formatted; all lint checks passed. |
| `git diff --cached --check`; `git diff --cached --stat`; scoped staged source/test diff | Passed whitespace checks; inspected all seven staged files and confirmed only T01.2 scope. |

Additional assertions cover non-null persisted selections, explicit null clear
requests, omitted request-field rejection, array/comma-string/type rejection,
unmapped instances, rejecting pre-collapsed dictionaries, revalidating untrusted
constructed rows, independent decision revision scopes, contradictory value states,
finite numbers, structured bindings, raw source text, source block IDs, and
current/historical/planned scope through JSON round trips.

## T01.2 review and rulings

- Used the available executing-plans, test-driven-development and
  verification-before-completion skills. Executed locally, without delegation.
- Final review: scoped self-review of contracts, validator, tests and docs. Checked
  list-before-map validation, duplicate-before-construction ordering, absence of
  instance slots, explicit null semantics, no truthiness coercion, and runtime
  independence from planner/model/evaluation code. No outstanding findings.
- Ruling: define only the source assertion fields needed for T01.2 value semantics,
  using design §8.1 and its four states — do not create a replacement matching
  schema or prematurely build decision/report objects. Cost: source versions,
  locators, collision detection and immutable payload serialization remain T01.3.
- Ruling: represent observed blank/absent text through retained `raw_text`, while
  an unresolved fact remains `MISSING` — no fifth value state is invented. Cost:
  T03 must preserve that raw evidence and implement the standalone-slash rule;
  these contracts do not infer missingness by inspecting arbitrary text.
- Ruling: work on a local feature branch with this file as the ledger, retaining
  the existing Python baseline — the user requested one scoped subtask and local
  commit, with no delegation. Cost: review is by the author, not an independent
  reviewer; no interpreter compatibility claim beyond the tested environment.
- Blockers: none. No prerequisite repair, deployment, push, merge or messaging.

## Next action — T01.3

Freeze identity and canonical serialization. Begin with
`test_revision_hash_is_order_independent`, `test_source_id_collision_is_rejected`
and `test_report_does_not_mutate_payload_hash`. Complete stable source identity,
locators/version scope, issues and typed result contracts; keep validation reports
outside the immutable decision payload; deliver `docs/contracts.md` examples and
schema version. No services required; use synthetic inputs only.

Limits: T01.2 validates input representation and selection cardinality for one
revision. It does not prove configuration ownership/existence in pinned knowledge,
candidate suitability, source identity integrity, approval eligibility, deep
decision immutability or persistence. The typed map is an ordinary Python mapping;
later consumers still need independent whole-order validation. Integration tests
do not exist yet and were not claimed as run. M0 remains incomplete until its
remaining tasks/gates pass.

# Historical record — T01.1

Design: Bus_Config_AI_Detailed_Design_EN_v3.md
Plan: Bus_Config_AI_Implementation_Plan_EN_v1.md
Current milestone: M0
Current subtask: T01.1
Status: verified
Verified date: 2026-11-17 (Asia/Shanghai)

## Last verified unit

- Subtask: T01.1 — reproducible shell, `busconfig` package and local doctor.
- Commit: the local commit containing this record, titled
  `feat: establish T01.1 package and local doctor`; resolve its ID with
  `git log -1 --format=%H -- docs/progress.md`.
- Branch: `codex/t01-1-package-doctor`, based on `107c8c9`.
- Changed files: `.env.example`, `.gitignore`, `.python-version`, `pyproject.toml`,
  `uv.lock`, `README.md`, `src/busconfig/{__init__,cli,settings}.py`,
  `tests/unit/test_settings.py`, `docs/{environment,decisions,progress}.md`.
- Existing task-required files adopted unchanged into version control:
  `AGENTS.md`, `docs/Bus_Config_AI_Detailed_Design_EN_v3.md`, and
  `docs/Bus_Config_AI_Implementation_Plan_EN_v1.md`.
- Artifacts: `docs/environment.md`; locked environment; package sources/tests;
  source distribution and wheel in `/tmp/busconfig-t011-dist/` (temporary,
  rebuildable, not committed); ignored `runtime/data/` created by doctor.

## Verification evidence

For sandbox commands below, the actual prefix was
`UV_CACHE_DIR=/tmp/busconfig-uv-cache` unless explicitly stated otherwise.
Tests use invented values and local temporary directories only.

| Command/check | Actual result |
| --- | --- |
| `git status --short`, `git ls-files`, `git log -3 --oneline` before edits | Existing dirty main; only two `.DS_Store` files and old architecture document tracked. Scaffold, current design/plan, tests and progress untracked; progress and all settings/domain/test stubs empty. |
| `.venv/bin/python -m pytest tests/unit/test_settings.py::test_doctor_redacts_credentials -q` (initial Python 3.15 environment, no cache prefix) | RED: 1 failed; command could not find `busconfig`. Test collected normally and asserted the subprocess result. |
| `.venv/bin/python -m pytest tests/unit/test_settings.py -q --tb=no` (initial environment) | 19 failed because the command module did not exist. |
| `uv sync` (first with sandbox cache prefix) | Failed DNS fetching PyYAML under sandbox; no dependency incompatibility established. |
| `uv sync` (approved outside sandbox, default cache) | Success: Python 3.12.1, 26 packages resolved, 25 installed; lockfile updated. |
| `uv run pytest tests/unit/test_settings.py::test_doctor_redacts_credentials -q` (package shell only) | RED: empty doctor output. Refined the assertion to explicitly require a diagnostic report. |
| `uv run pytest tests/unit/test_settings.py -q --tb=short` (package shell only) | RED: 19 failed; named test specifically failed `doctor must emit its diagnostic report`; validation cases returned 0 instead of 2/3. |
| `uv run pytest tests/unit/test_settings.py -q` (first implementation) | GREEN: 19 passed. |
| `uv run ruff check .` (first pass) | Three import-order findings; fixed only the task's three Python files. |
| `uv run pytest tests/unit/test_settings.py -q --tb=short` (diagnostic-path regression) | RED: 1 failed, 22 passed; quoted synthetic credential leaked through the data path. Fixed by redacting before JSON serialization. |
| `uv run pytest tests/unit/test_settings.py -k http_settings -q --tb=short` (whitespace placeholder regression) | RED: 1 failed, 3 passed, 20 deselected; padded `replace-with-...` model name accepted. Fixed placeholder detection without changing the configured value. |
| `uv run pytest tests/unit/test_selection_contracts.py tests/unit/test_settings.py -q` (final named parent command) | GREEN: 24 passed. The pre-existing selection test file is empty and contributed no tests; this does not verify T01.2. |
| `uv run pytest tests/unit -q` (final affected regression) | GREEN: 24 passed. |
| `uv run pytest -q` (final full existing suite) | GREEN: 24 passed. |
| `uv run ruff format src/busconfig tests/unit/test_settings.py`; `uv run ruff check .` | Formatting applied to task files; final lint passed. Project-local Ruff settings prevent reliance on parent-directory configuration. |
| `uv run busconfig doctor` | Exit 0; Python 3.12.1/application and library versions, `development`, `disabled`, `runtime/data`, `writable: true`. |
| `uv run python -c 'import busconfig; print(busconfig.__file__)'` | Exit 0; imports `src/busconfig/__init__.py`. |
| `uv sync --locked` | Exit 0; resolved 26 packages, checked 25; no lockfile drift. |
| `uv build --out-dir /tmp/busconfig-t011-dist` (approved outside sandbox, repeated after final code/docs changes) | Source distribution and `ai_func_config-0.1.0-py3-none-any.whl` built successfully. |
| Wheel ZIP inspection using `uv run python -` | Verified three `busconfig` modules and console entry point; old `ai_func_config/` package absent. |
| Wheel smoke using the project interpreter from `/tmp`, `PYTHONPATH=/tmp/busconfig-t011-dist/ai_func_config-0.1.0-py3-none-any.whl`, `BUSCONFIG_DATA_DIR=/tmp/busconfig-t011-wheel-data` | Asserted module imported from the wheel, inspected entry point, ran `main(['doctor'])`: exit 0 and writable true; dependencies reused from the verified venv, not a clean-machine install. |
| `uv run pytest tests/integration -q` | Not run: this directory/suite does not exist yet. Plan §1 says unavailable future commands are not business-test failures. |
| `git diff --cached --check` | Reported only three pre-existing Markdown hard-break lines in the supplied design (lines 3–5). Kept that input unchanged. The same check excluding that supplied file passed. |
| `git diff --cached --stat`, scoped source/test/config diff, `git status --short`, `git check-ignore`, Python TOML/document smoke | Inspected staged scope and code; verified secret/runtime/weight/trace ignores and matching Python baseline/lock/document basenames. |

Coverage includes disabled mode without endpoint/name/key, omitted credentials and
credential-bearing URL/query values, sensitive invalid values in safe diagnostics,
quoted secrets in paths, actual temporary write/cleanup, an unusable data path,
invalid mode/budgets, finite positive timeouts, allowed zero optional counts, and
enabled endpoint/name/placeholder validation without network connections.

## Current work and scope review

- Completed: read guidance, parent T01, T01.1, design §§2/5/8/20 and environment
  guidance; checked existing code; established Python 3.12 packaging and settings;
  observed RED→GREEN behavior; ran named and affected/full tests; built and
  inspected package; recorded environment and implementation choices.
- Final review: scoped self-review; user explicitly prohibited delegation.
  Checked output/error paths for secrets, temporary-probe cleanup, exit codes,
  lock/package alignment, and absence of database/model/evaluation dependencies
  in runtime code. Reviewed whitespace-placeholder and path-secret findings with
  failing regressions and fixes. No outstanding review findings.
- Blockers: none for T01.1. Default uv-cache writes, network resolution and Git
  ref writes were sandbox restrictions, resolved with the temporary cache and
  approved local setup commands. CPU inventory restrictions remain documented.
- Unrelated state preserved: modified root/docs `.DS_Store`, pre-existing deletion
  of `docs/design/architecture-v3.md`, untracked original `src/ai_func_config/`
  scaffold and empty `tests/unit/test_selection_contracts.py`; excluded from commit.
  Final inspection found the old source scaffold absent after setup; restored its
  original 60-byte greeting and four empty stubs from the pre-edit read. These
  restored files remain untracked and outside the packaged module/commit.
- No delegation, external messaging, deployment, push or merge performed.

## Next action

T01.2 — freeze selection and value semantics. Start by writing
`test_duplicate_function_rows_are_rejected`, rejecting both `(F,C1),(F,C2)` and
repeated `(F,C1)` with `MULTIPLE_CONFIGS_FOR_FUNCTION` before map construction.
Then add instance-scope, scalar-ID and false/zero/missing cases against the design
§20.2 types. Device instances must remain evidence scope, with one function slot
per decision revision. T01.3 later defines identity/hashes and separate reports.

Required services: none. Data: synthetic only; no order/knowledge snapshots exist.
T01.2/T01.3 and the M0 gate remain unverified and incomplete.

## Rulings and limitations

- Ruling: keep execution limited to T01.1 — the generic parent prompt's domain
  obligations belong to T01.2/T01.3 in the explicit plan. Cost: no selection,
  source-identity or immutable-payload correctness claim is available yet.
- Ruling: adapt the existing checkout on a new local branch and use this file as
  the task ledger — the required inputs were untracked and the user requested
  preservation, a local commit and no delegation. No worktree or generic skill
  script changed those inputs. Cost: unrelated dirt remains visible and staging
  must stay explicit; self-review is not independent review.
- Ruling: retain distribution name, choose diagnostic mode/environment vocabulary
  and process-environment-only loading as detailed in `docs/decisions.md`.
  Cost: future T10 consumers must use or deliberately evolve these settings;
  `.env` users must supply variables through a reviewed loader/environment.
- No design or plan content was amended. Existing documents/guidance are adopted
  unchanged as T01.1 inputs/deliverables.
- Final review: minor (preserved input formatting): three existing Markdown
  hard-break lines trigger Git's trailing-whitespace check in the supplied design.
  They are intentional display formatting and were not normalized in this task.
- Verified on this macOS/Python 3.12.1 machine only; no clean-machine/Windows/Linux
  reproduction or real model/database test. Doctor validates local setup, not
  service availability or engineering behavior. Hardware details have the
  restrictions recorded in `docs/environment.md`.
