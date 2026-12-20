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
| M4 | EG-01–06 after T14, before T15 freeze | MERGED_LOCAL | 661951b, dual approval and 803 checks on main. Integrated on the T15 branch. |
| M0 | M0-01–04 · T01 and T02 after 40ef44c | MERGED_LOCAL | T01 identity and T02 isolation repairs independently verified. See the local main checks below. |
| M1 | T07 retrieval after T05–T06 | MERGED_LOCAL | 3afb549, R01–14 closed, 175 checks after integration. |
| M1 | T08 checks after T05–T07 | MERGED_LOCAL | 6df2fd4, R01–21 closed, 206 checks after integration. |
| M1 | T09 planning after T01–T08 | MERGED_LOCAL | fe5552a, two reviews approved, 87 checks and artifact replay on main. |
| M4 | VB-01 · T09/T12–14 after the first T15 attempt | MERGED_LOCAL | 802ce45 approved. 46 checks and artifact replay on main. Use this application for the new registration. |
| M2 | T10 semantic assistance after M1 | MERGED_LOCAL | ee40219, two approvals, three real measurements, 232 checks and artifact replay on main. |
| M3 | T11 persistence after T09 | MERGED_LOCAL | 245046b, R01–04 and C01–06 closed. 78 checks and migration replay on main. |
| M3 | T12 review after T09/T11 | MERGED_LOCAL | fac20a2, R01–05 and C01–03 closed. 68 checks on main. |
| M3 | T13 application after T10–T12 | MERGED_LOCAL | 288816f + 48211ad, 52 feature findings and S08 closed. Migration and 63 checks on main. |
| M3 | T14 export after T11–T13 | MERGED_LOCAL | 452cc2a, dual approval, 1475 checks and artifacts. Migrations, 29 checks and artifacts repeated on main. |
| M4 | T15 evaluation after application and T02 | IN_REVIEW | Frozen results through dd43192. Recheck all acceptance tests and review T15.1–3, including the report and CLI. |
| M4 | T16 operations after M3 and T15 gate | TODO | T16.1 isolated packaging |
| Final | Integrated system after T16 | TODO | Independent review, regression and readiness report |

## Current execution

### VB-01 · Reconcile order values and joint requirements

2026-12-20 UTC. From verified main `cf0b87a30fda4dc7c8ef106461e6113fe0ae042d`
I used a separate worktree on `codex/fix-allocation-clarification`
with the locked offline environment. The first validation on T15
had failed. Its read-only investigations produced
[VB-01 and T15-VC03](reviews/findings.md#vb-01--current-fields-against-a-joint-requirement).
No validation or test case was executed here. All new controls use
the independent synthetic demo, new native workbooks and ordinary
application paths.

```sh
uv sync --locked --offline
export PYTHONDONTWRITEBYTECODE=1 BUSCONFIG_MODEL_MODE=disabled PYTHONPATH="$PWD/src:$PWD"
.venv/bin/python -BPu "$work/vb-direct.py"
uv run --offline --frozen pytest -q --tb=short \
  tests/integration/test_allocation_clarification.py
uv run --offline --frozen pytest -q --tb=short \
  tests/browser/test_allocation_clarification_ui.py
uv run --offline --frozen pytest -q --tb=short \
  tests/integration/test_worker_versions.py -k 'old_assessment and workflow-v4'
uv run --offline --frozen pytest -q --tb=short \
  tests/integration/test_allocation_clarification.py \
  tests/browser/test_allocation_clarification_ui.py -k 'joint_field_questions or issued_draft or reconcile_allocated'
```

The private six-case probe confirmed zero visits when the original
exclusion could no longer be established after allocation. A single
contradictory steady supply field allowed one visit. Both outcomes
were unresolved with generic guidance. Matching inputs produced
SEND.1 with PULSE.1. A native dispute kept its own source issue.

Before the repair, five tests failed and four passed in 28.63 s.
After linking checked fields to the obligation, preparation and
planner questions, all nine passed in 28.71 s. I also corrected the
test lookup to use the actual `record_id` heading. The first browser
case passed in 45.85 s. A v4 run could still be claimed by the new
worker. This test failed in 6.04 s and passed in 6.91 s after the
worker version changed. Five stronger tests failed in 52.14 s
because different lines of the same cell had only a cell locator.

```sh
uv run --offline --frozen ruff format \
  tests/integration/test_allocation_clarification.py \
  tests/browser/test_allocation_clarification_ui.py \
  tests/integration/test_worker_versions.py src/busconfig/retrieval/evidence.py \
  src/busconfig/retrieval/preparation.py src/busconfig/validation/composition.py \
  tests/unit/test_preparation.py
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
uv run --offline --frozen pytest -q --tb=short \
  tests/integration/test_allocation_clarification.py \
  tests/browser/test_allocation_clarification_ui.py \
  tests/integration/test_worker_versions.py tests/unit/test_preparation.py \
  --junitxml=$work/vb-focus.xml
git diff --check
```

I added the cited current clauses, reviewed answer references and
direct links to the field questions on both participant pages.
All 35 checks passed in 97.57 s with lint and formatting clean.
Real Chromium checked the full order and both mobile views,
three current rows, separate character ranges and a two-step
correction through the API. Resolving the input alone kept approval
blocked. Correcting the boolean to false restored the joint choice
and permitted a separate signature. Both blockers remained on the
superseded draft. Older queues stopped before ASSESS, PLAN and
VALIDATE, preserving the earlier attempts.

```sh
uv run --offline --frozen pytest -q --tb=short \
  tests/integration/test_allocation_clarification.py -k new_reviewed
```

The reverse case passed in 15.94 s. A reviewed true value on an
approved synthetic order invalidated its current approval. The
signed revision survived. Its successor retained the correction
hash, source fact and exact references in the reopened workbook.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/unit/test_preparation.py \
  tests/unit/test_candidate_validation.py tests/unit/test_composition.py \
  tests/unit/test_planner.py tests/unit/test_order_validation.py \
  tests/unit/test_retrieval.py tests/acceptance/test_m1_pipeline.py \
  tests/integration/test_negative_activation.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/integration/test_review_service.py tests/integration/test_workbook_export.py \
  tests/integration/test_workflow_api.py tests/integration/test_workflow_consistency.py \
  tests/integration/test_workflow_evidence.py tests/integration/test_worker_versions.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_allocation_clarification.py \
  tests/browser/test_allocation_clarification_ui.py \
  tests/browser/test_rejected_dependency_ui.py --junitxml=$work/vb-affected.xml
uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
```

All 430 tests passed in 1,043.76 s with zero skips, including
six real Chromium cases and the PostgreSQL transaction paths.
The native draft, paired scores and offline controls reproduced
with all three existing model captures. Lint, formatting for 314
files and the diff check passed.

Obtain an independent read-only recheck of VB-01. Only after
review and local application integration, reconcile the observed
issues and questions before a new T15 registration. Keep the
original failure and all quality losses visible.

### VB-01 · Identify the device and distinguish the prefilter

2026-12-20 UTC. Independent review approved
`1b3526641abeecd05f134c35a5a99465b3ae5d2c` and identified two
[readability improvements](reviews/findings.md#vb-01--application-recheck-at-1b35266).
I reproduced both with native workbooks, real Chromium and
PostgreSQL in the same feature worktree.

```sh
uv run --offline --frozen ruff format tests/integration/test_allocation_clarification.py \
  tests/browser/test_allocation_clarification_ui.py
git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_allocation_clarification.py \
  tests/browser/test_allocation_clarification_ui.py -k 'similar_questions or issued_draft' --junitxml=$work/vb1-red.xml
```

Both targeted checks failed in 40.99 s. The issue card lacked
the short device ID, and the reopened workbook said that a
required condition failed. The combined checks were inconclusive.

```sh
uv run --offline --frozen ruff format tests/integration/test_allocation_clarification.py src/busconfig/ui/presentation.py src/busconfig/ui/routes.py src/busconfig/export/report.py \
  tests/browser/test_allocation_clarification_ui.py
uv run --offline --frozen ruff check --no-cache tests/integration/test_allocation_clarification.py src/busconfig/ui/presentation.py src/busconfig/ui/routes.py src/busconfig/export/report.py \
  tests/browser/test_allocation_clarification_ui.py
git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_allocation_clarification.py \
  tests/browser/test_allocation_clarification_ui.py -k 'similar_questions or issued_draft' --junitxml=$work/vb1-green.xml
```

Both passed in 34.46 s after changes to presentation only.
I also corrected the assertion for `HARD_PREFILTER` to use
the scope column. Chromium at 390 × 844 checked the same
device in the question link, finding and correction menu,
including the order and both participant pages. Four successive
API corrections on two devices removed only their own findings
and left one selection per function when both were resolved.
The earlier draft remained unapprovable. The reopened workbook
preserved both the prefilter failure and the unknown comparison.

The new explanation is keyed to an actual check cited by the new
field finding. Earlier workers never emitted this finding. The
change leaves older exports and stored questions alone. There is
no new check, projection column or workflow stage.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/unit/test_export_text.py \
  tests/integration/test_allocation_clarification.py \
  tests/integration/test_workbook*.py \
  tests/integration/test_declared_export.py \
  tests/integration/test_export*.py \
  tests/acceptance/test_workbook_examples.py --junitxml=$work/vb1-books.xml || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
uv run --offline --frozen pytest -q --tb=short tests/unit/test_ui_values.py \
  tests/browser --junitxml=$work/vb1-ui.xml || exit $?
git diff --check
```

The export group passed 111 checks in 871.57 s (two unit,
108 integration and one acceptance). The UI group passed 113
in 968.93 s (2 unit and 111 browser). Neither suite had
skipped tests, errors or failures. Each group included its
own targeted check above. The artifact check reproduced the draft and
paired scores, then verified all three model captures offline.
Ruff passed. All 314 files were formatted and the diff was clean.

Independently recheck the two presentation improvements. After
local integration, verify the actual main and supply that build
to T15 before registering the next measurement.

### VB-01 · Share the device label across functions

2026-12-20 UTC. Independent review of `a266039` requested an
additional correction. See [VB-R2-01 and the workbook boundary](reviews/findings.md#vb-01--corrections-and-workbook-recheck-at-a266039).
The first correction identified both lamps on one function.
The same field on two different functions produced a different
set of visible menu options.

```sh
uv run --offline --frozen ruff format tests/browser/test_allocation_clarification_ui.py
uv run --offline --frozen ruff check --no-cache tests/browser/test_allocation_clarification_ui.py
git diff --check
test "$(git rev-parse HEAD)" = a266039fcaf9bad601b4de833b1307aed4cea97c
test -z "$(git diff --cached --name-only)"
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/browser/test_allocation_clarification_ui.py -k same_field_on_another_function --junitxml=$work/vb2-red.xml
```

The new Chromium check failed in 33.72 s, with the earlier two
cases deselected. I found `input · supply` instead of the same
label with the short instance ID shown in the question. Carry
the labelled fact IDs into the correction menu. Keep the earlier
disambiguation for local editable facts and the full ID as the
submitted value.

```sh
uv run --offline --frozen ruff format src/busconfig/ui/presentation.py src/busconfig/ui/routes.py \
  tests/browser/test_allocation_clarification_ui.py
uv run --offline --frozen ruff check --no-cache src/busconfig/ui/presentation.py src/busconfig/ui/routes.py \
  tests/browser/test_allocation_clarification_ui.py
git diff --check
test "$(git rev-parse HEAD)" = a266039fcaf9bad601b4de833b1307aed4cea97c
test -z "$(git diff --cached --name-only)"
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/browser/test_allocation_clarification_ui.py --junitxml=$work/vb2-green.xml
git diff --name-only cf0b87a..1b35266 -- tests/fixtures '*.xlsx' deploy evals/reports
git ls-tree -r cf0b87a tests/fixtures/exports
git ls-tree -r 1b35266 tests/fixtures/exports
```

All three browser cases passed in 48.63 s. The new case followed
the problem on three pages at 390 × 844, selected the lamp using
its displayed label and verified the ID. The other function's
fact was absent from the lamp menu. The same workbook blobs
and reload record remained in Git. The earlier feature draft was
created at `tmp_path / "joint.xlsx"` with a disposable database
schema. No supported export format was retired or relaxed.

```sh
test "$(git rev-parse HEAD)" = a266039fcaf9bad601b4de833b1307aed4cea97c
test -z "$(git diff --cached --name-only)"
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/unit/test_ui_values.py \
  tests/browser --junitxml=$work/vb2-ui.xml || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
test "$(git rev-parse HEAD)" = a266039fcaf9bad601b4de833b1307aed4cea97c
```

All 114 passed in 1001.96 s including 112 Chromium tests
and two unit checks. The JUnit IDs were distinct and there
were no errors, failures or skips. This group includes the
three focused cases. The artifact check reproduced the draft,
paired scores and offline controls and verified all three
model captures. Ruff and the diff checks passed. All 314
files were formatted.

Independently recheck the cross-function label. After
local integration, verify the actual main and supply that build
to T15 before registering the next measurement.

### VB-01 · Independent approval of the display corrections

The reviewer approved `ca34ae035cf44e9e662098c04251fea68c6df11a`
after [checking the additional menu case and workbook history](reviews/findings.md#vb-01--label-recheck-at-ca34ae0).
All three readability findings are verified. The compatibility
observation concerns only an intermediate feature checkout.
The cumulative change is ready for local integration. Recheck
the resulting main before updating T15.

### VB-01 · Verify the integrated application

Local main advanced from `cf0b87a30fda4dc7c8ef106461e6113fe0ae042d`
to `802ce45b6fc5907dac765328416f3c56d519ee2b`. I checked the
reviewed branch, ancestry, cumulative diff and both clean working
trees before the fast-forward. PostgreSQL and Chromium ran locally.

```sh
git merge --ff-only --no-edit --no-stat 802ce45b6fc5907dac765328416f3c56d519ee2b
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/integration/test_worker_versions.py \
  tests/integration/test_allocation_clarification.py \
  tests/browser/test_allocation_clarification_ui.py \
  tests/unit/test_preparation.py \
  tests/unit/test_ui_values.py \
  tests/integration/test_export_versions.py --junitxml=$work/vb-main.xml || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
```

All 46 tests passed with zero skipped (13 unit, 30 integration,
3 browser). Pytest reported 247.41 s. The native draft, paired
cases, signed scores and all three offline model archives
reproduced. Ruff reported no findings and 314 formatted files.
The working tree remained clean at the verified commit.

Bring this exact application into T15. Check the previously
recorded observations and the new joint questions. Independently
review the combination before preregistration.

### M4 prerequisites · Earlier gate audit

On local main `452cc2a` after the M3 fast-forward, an independent trace
of T01–T14 found five gaps relevant to the release. See the
[review record](reviews/findings.md#earlier-gate-audit-before-the-m4-freeze).
Branch `codex/fix-source-and-review-evidence` starts at that exact tree.
Preserve the separate T15 work through `724a81f`. Do not open validation
or test until the prerequisite and evaluator findings are closed and
the experiment is registered. The exposures concern ingestion,
diagnostics and measurement. They do not authorize changes to gold.

### EG-02 · Visibility of knowledge inputs

The reviewed native markers must block compilation for release, retain the
source and target and leave the clean example unchanged. Transferred only
the five reviewed files from the isolated implementation into this branch.
Ran these commands here with the offline frozen environment below.

```sh
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py tests/integration/test_knowledge_release.py tests/integration/test_xlsx_parser.py -q --tb=short
uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output "$work/eg02-reference" --publish
(cd "$work/eg02-reference" && shasum -a 256 -c snapshot.sha256)
cmp "$work/eg02-reference/snapshot.json" docs/examples/mica-knowledge/snapshot.json
```

`$work` denotes a private temporary parent. Before the change 30 failed
and 5 passed, including six silent acceptances across rules, attribute
definitions and configuration rows. Afterward 35 focused and 199 combined
checks passed. The snapshot matched the original bytes and checksum.
Ruff check, format check and `git diff --check` passed. No old receipt
or released snapshot is rewritten. Next EG-04 user-facing diagnostics,
including blocked imports and replay across a compiler change.

### EG-04 · Corrective diagnostics

Following `e34a09e`, preserve detailed reasons alongside stable public
categories and expose safe, actionable targets on knowledge receipts.
The release transaction still requires the original inputs and a fresh
verification. Scope and contracts are in [diagnostics](contracts.md#diagnostic-categories-and-detailed-reasons)
and [native knowledge](api.md#native-knowledge-and-order-data).

```sh
uv run --offline --frozen pytest tests/unit/test_model_contracts.py -k 'invalid_json_gets_one_schema_repair or source_instruction_has_no_tool_authority or hallucinated_evidence_id_rejected' -q --tb=short
uv run --offline --frozen pytest tests/browser/test_knowledge_diagnostics.py tests/browser/test_other_review_paths.py::test_manual_requires_the_displayed_check_and_scope -q --tb=short
uv run --offline --frozen pytest tests/browser/test_model_diagnostics.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py tests/integration/test_knowledge_release.py tests/unit/test_model_contracts.py tests/unit/test_model_sources.py tests/unit/test_model_comparison.py tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_http_api.py tests/integration/test_review_http.py tests/integration/test_workbook_policy.py tests/browser/test_knowledge_diagnostics.py tests/browser/test_knowledge_history.py tests/browser/test_other_review_paths.py tests/browser/test_workbook_policy_ui.py tests/browser/test_receipt_guidance.py -q --tb=short
```

Nine focused model checks failed on the absent property, then passed.
The first UI fixture addressed the mechanism cell. Correcting it to
the actual Boolean at G3 exposed the missing field for E22 alongside
hidden and malformed rule rows. Six focused Chromium checks passed
against a local server and PostgreSQL, including a legacy receipt,
changed publication policy and a manual check. Four additional native
header and empty/missing table controls failed before correction and
passed afterward. Desktop and 390 px captures showed the actual native
target, source and corrective action with no publish button.

A second pair of browser probes originally assumed E01 could be
approved. E01 legitimately retains four questions. With the complete
fit schedule both probes reproduced the absent run guidance. The final
tests passed on both approval states using a substituted model transport
and the real worker and server. There was no live inference in this
unit. The broader commands passed 382 checks and 58 HTTP, browser
and storage checks respectively. Removed one unused test import.
Uncached Ruff, format and diff checks passed. Next EG-03 private
attempt recovery including a separate live measurement.

### EG-03 · Recover private attempts and compare after a process restart

Base `e0e0792`. Rechecked the six isolated files and added a PostgreSQL
lease-recovery regression and an opt-in live exercise. These commands
used the marked local PostgreSQL 16.16 test database and the frozen
environment. Only the last two used the [real loopback server](model-endpoint.md#reproduce-the-local-endpoint).

```sh
uv run --offline --frozen pytest tests/unit/test_advice_telemetry.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_worker_advice.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_advice_telemetry.py tests/unit/test_model_contracts.py tests/unit/test_model_sources.py tests/unit/test_model_comparison.py tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_worker_advice.py tests/integration/test_worker_versions.py tests/integration/test_workflow_api.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/browser/test_model_diagnostics.py -q --tb=short
uv run --offline --frozen python -m busconfig.models.probe --exercise-failures
uv run --offline --frozen python -m scripts.check_worker_advice
```

The old reader failed 18 of 20 unit cases and 3 of 5 database cases.
It accepted an expired comparison inside a new attempt envelope. After
repair all 20 and 5 passed. The wider runs passed 252 and 69 checks,
including actual PostgreSQL recovery, cancellation and both model refusal
views in Chromium. Those automated model responses used substitutes.

A separate temporary `eg03-cross.py` driver used `git archive e0e0792`
and two marked disposable schemas. The old process stopped after INGEST
or ASSESS. The new worker completed both. The former made zero calls
with `MODEL_PROFILE_MISMATCH`. The latter retained one prior substituted
call and `INVALID_SCHEMA`. No new model request occurred. Canonical
checkpoint bytes survived reopening and each selected `LEVEL-A.1`.

With pinned CPU Qwen, the real probe and rejection and timeout controls
passed. The `complete` worker called once, rejected `INVALID_CANDIDATE_ID`,
counted 2,375 input tokens locally and received provider counts 2,375
and 317. Client time was 19,745.595 ms. The private report digest was
`sha256:a1a274826f4a5faead6d82e49ff243190a3a83686217a73597ef7a59644da463`.
A model-free CLI process resumed PLAN and VALIDATE. A separate deterministic
run using the same revision ID reproduced both decision and report bytes.
The temporary files and schema were removed by the exercise and the model
stopped. This measures one committed attempt without demonstrating benefit.

The independent review of EG-02 and EG-04 at `e0e0792` requested
changes V1–V6. Next fix structured rule errors and unambiguous document
identity, integrate native marker repairs, then recheck published-history
compatibility and the original negative probes.

### EG-02 and EG-04 · Corrective recheck V1–V6

See [findings](reviews/findings.md#eg-02-and-eg-04--native-sources-and-blocked-imports).
Applied the rule and filename corrections here. Reviewed and transferred
the isolated native marker changes in three files. Extended the tests
for ambiguous native values. The first command had 13 failures before
the rule fix. It then passed, as did four real browser checks and 163
affected checks. On this branch 25 of 76 visibility tests initially
failed, then all passed with 253 combined checks. Four additional
ambiguous cell cases failed before repair. At the final candidate
14 coordinate, 80 visibility and 257 affected checks passed. Recompiled
snapshot and issue bytes matched the recorded Mica example.

```sh
uv run --offline --frozen pytest tests/integration/test_knowledge_release.py -k "rule_set_failures or bad_profile_cites" -q --tb=short
uv run --offline --frozen pytest tests/browser/test_knowledge_diagnostics.py -k semantic_diagnostics -q --tb=short
uv run --offline --frozen pytest tests/unit/test_rules.py tests/unit/test_knowledge_compiler.py tests/integration/test_knowledge_release.py tests/unit/test_knowledge_visibility.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py -k native_coordinates -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_rules.py tests/unit/test_knowledge_compiler.py tests/integration/test_knowledge_release.py tests/unit/test_knowledge_visibility.py tests/integration/test_xlsx_parser.py -q --tb=short
uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output "$work"/egv4-reference --publish && (cd "$work"/egv4-reference && shasum -a 256 -c snapshot.sha256) && cmp "$work"/egv4-reference/snapshot.json docs/examples/mica-knowledge/snapshot.json && cmp "$work"/egv4-reference/issues.json docs/examples/mica-knowledge/issues.json
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/egv-probes/test_visibility_review_probes.py "$work"/egv-probes/test_visibility_review_http.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_workbook_policy.py tests/browser/test_knowledge_diagnostics.py tests/browser/test_knowledge_history.py tests/browser/test_workbook_policy_ui.py -q --tb=short
```

For the maintainer replay, `$work/egv-probes` held the reviewer's two
temporary tests with the sibling import adjusted. The first invocation
with `-p tests.browser.conftest` passed 34 checks but had eight setup
errors looking for a bundled browser. Using the project's browser
conftest next to those tests selected installed Chrome. All 42 probes
and 19 PostgreSQL/browser checks passed, repeated after the additional
cell fix. Uncached Ruff, format and diff checks passed. Independent
recheck pending. EG-03 review at `ff3d726` requested R1 and R2.
Next correct pre-dispatch timeouts and bound response decoding.

### EG-03 · Deadline and private usage recheck

Repaired R1 and R2 and covered N1 from the [review](reviews/findings.md#eg-03--worker-comparison-evidence).
The client now counts dispatch at HTTP handoff. The M2 reader also
validates measured but unsent attempts for the later T15 comparison.
No stored record or protocol was regenerated. Kept invalid envelopes
out of provider totals and changed the exercise to identify failed
dispatch. Used the same isolated PostgreSQL, browser and model
conditions as for EG-03 above.

```sh
uv run --offline --frozen pytest tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py -k "preflight_timeout or response_decode or http_fails_closed or measured_without_dispatch" -q --tb=short
uv run --offline --frozen pytest tests/unit/test_advice_telemetry.py tests/unit/test_model_contracts.py tests/unit/test_model_sources.py tests/unit/test_model_comparison.py tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_worker_advice.py -k measurement_requires_dispatch -q --tb=short
uv run --offline --frozen pytest tests/integration/test_worker_advice.py tests/integration/test_worker_versions.py tests/integration/test_workflow_api.py tests/integration/test_workflow_consistency.py tests/integration/test_workflow_evidence.py tests/browser/test_model_diagnostics.py -q --tb=short
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B "$work"/eg03-cross.py
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/ega-probes/test_eg03_review.py -k "not cross_version" -q --tb=short
uv run --offline --frozen python -m busconfig.models.probe --exercise-failures
uv run --offline --frozen python -m scripts.check_worker_advice
```

Before correction, four failures exposed false charging, response
acceptance at and after the limit, and archive rejection of valid
measurements. All 18 focused and 258 affected checks passed.
The operator's dispatch control passed. The external reviewer test
copy ran ten additional probes including the isolated worker and
HTTP paths (one Starlette TestClient deprecation warning). Its three
cross-version checks require the reviewer's archived tree and were
excluded here. The separate two-version driver above checked both
resume points again.

A fresh real probe succeeded, the schema control rejected two
attempts, and all three deliberate timeouts were sent with provider
usage unknown. The `complete` order used 2,375 input and 317 output
tokens in one dispatch at 22,979.754 ms. The model returned
`INVALID_CANDIDATE_ID`. The resumed decision and validation bytes
matched the independent deterministic result. Private attempt digest
`sha256:8704bf761c4b616fa9d7b085af58c4e5d025944f0a64ecf22459e9ff4f8fcf4d`.
Stopped the local endpoint and verified its port closed. The 70 database,
workflow and browser regressions passed, along with uncached Ruff,
formatting and diff checks. Independent recheck pending. V1–V6 at
`e462c1b` passed independent recheck, which added V1b, V6b and V7.
Next recheck ambiguous native text, dimensions and header types.

### EG-02/04 · V1b, V6b, V7 and V8

Reviewed and transferred the two isolated files, extending tests and
diagnostics here. The first two commands replayed the additional
review probes against the uncorrected knowledge reader in `a96d058`.
The private temporary directory held all four original test modules
with sibling imports and project browser settings as in V1–V6.

```sh
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/egvb-probes/test_visibility_recheck.py -q --tb=short
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/egvb-probes/test_visibility_recheck_http.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py -k "native_text_representation or nested_scalar or dimension_values or header_uses_literal or rich_text_never" -q --tb=short
uv run --offline --frozen pytest tests/browser/test_knowledge_diagnostics.py -k header-error -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py -k raw_cell_cannot -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_rules.py tests/unit/test_knowledge_compiler.py tests/integration/test_knowledge_release.py tests/unit/test_knowledge_visibility.py tests/integration/test_xlsx_parser.py -q --tb=short
uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output "$work"/egvb-reference --publish && (cd "$work"/egvb-reference && shasum -a 256 -c snapshot.sha256) && cmp "$work"/egvb-reference/snapshot.json docs/examples/mica-knowledge/snapshot.json && cmp "$work"/egvb-reference/issues.json docs/examples/mica-knowledge/issues.json && cmp "$work"/egvb-reference/snapshot.sha256 docs/examples/mica-knowledge/snapshot.sha256
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/egvb-probes -q --tb=short
uv run --offline --frozen pytest tests/integration/test_workbook_policy.py tests/browser/test_knowledge_diagnostics.py tests/browser/test_knowledge_history.py tests/browser/test_workbook_policy_ui.py -q --tb=short
```

Reproduced nine CLI/unit and six browser failures, 34 failures in
the 41 new native checks and a releasable error header in the real
app. The transferred changes passed 41 focused checks. All five
additional raw-cell tests failed on that version before the type
and payload corrections. The final branch passed those five, 126
visibility and 303 combined checks. The new error-header UI check,
all 67 reviewer probes and 20 affected database and browser checks
passed. Clean digest, snapshot and issue bytes matched. Uncached
Ruff, format and diff checks passed. Pending independent recheck.

EG-03 review at `a96d058` confirmed R1/R2/N1 but requested R3 and
R4 on the measurement reader. Next address those before freezing
the experiments.

### EG-06 · Order workbook policy after the native reader findings

The same ambiguity can affect order facts. In a private temporary
copy of M32-r1 pins, changing B6 to a repeated or mismatched cell,
two text nodes, zero width or height, or a potential conditional
strike left the parse complete. In one case DIAL-B disappeared
behind DIAL-A. Check these inputs on the order path before and
after EG-01. Preserve traceable unresolved evidence where possible.
Reject ambiguous native values that cannot be represented faithfully.
Check completed history, approval, queued work, current intake and
clean example bytes under an explicit version policy. Depends on
T03/T13 and EG-02, due before T15 protocol registration.

### EG-03 · New capture integrity R3/R4

Independent recheck at `a96d058` closed R1/R2/N1. See the
[review](reviews/findings.md#eg-03--worker-comparison-evidence).
Retained all pinned M2 measurement files. The current capture reader
and the T15 checker share the per-attempt checks. Tested tampered
in-memory copies with the current code hash, rehashed rows and a
recomputed summary.

```sh
uv run --offline --frozen pytest tests/integration/test_model_comparison_report.py -k "capture_enforces_client_deadline or invalid_transport_cannot" -q --tb=short
uv run --offline --frozen pytest tests/unit/test_advice_telemetry.py tests/unit/test_model_contracts.py tests/unit/test_model_sources.py tests/unit/test_model_comparison.py tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py -q --tb=short
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/ega-probes/test_eg03_archive_review.py -k 'not current_capture' -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
```

Before correction, the reviewer's two negative archive assertions
failed and six controls passed. Excluded two demonstration functions
that intentionally admit the bad captures. Permanent tests reproduced
13 false acceptances with seven controls. After repair, 21 focused
tests including a reported timeout before the deadline, 279 model
checks and all eight external assertions passed. An exploratory call
to the current three-file reader on the historical m2-v1 folder was
rejected as expected for its additional observation file. Used the
project verifier for the original byte pins and both v2 replays.
No new live inference or business split acquisition was needed here.
Artifact verification, uncached Ruff and diff checks passed. Pending
independent R3/R4 recheck. Next prevent the shared-string decoder
from silently changing effective review text (V9), then EG-01/06.

### EG-02/04 · V9 shared text fidelity

The original reviewer independently closed V1b, V6b, V7 and V8 on
`671aed2`. V9 showed a difference between shared and inline strings.
Compare native text at the shared-string index with the actual pinned
decoder. Block an altered value only at a referencing cell, regardless
of whether it is an identifier, a review state, a header or free text.
Keep phonetic annotations outside that comparison.

```sh
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/egv9-probes/test_visibility_text_equivalence.py -q --tb=short
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/egv9-probes/test_visibility_text_http.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py -k shared_strings_must -q --tb=short
uv run --offline --frozen pytest tests/unit/test_rules.py tests/unit/test_knowledge_compiler.py tests/integration/test_knowledge_release.py tests/unit/test_knowledge_visibility.py tests/integration/test_xlsx_parser.py -q --tb=short
uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output "$work"/egv9-reference --publish && (cd "$work"/egv9-reference && shasum -a 256 -c snapshot.sha256) && cmp "$work"/egv9-reference/snapshot.json docs/examples/mica-knowledge/snapshot.json && cmp "$work"/egv9-reference/issues.json docs/examples/mica-knowledge/issues.json && cmp "$work"/egv9-reference/snapshot.sha256 docs/examples/mica-knowledge/snapshot.sha256
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/egv9-probes -q --tb=short
uv run --offline --frozen pytest tests/integration/test_workbook_policy.py tests/browser/test_knowledge_diagnostics.py tests/browser/test_knowledge_history.py tests/browser/test_workbook_policy_ui.py -q --tb=short
```

Before repair, the last two new reviewer modules in the six-module
private suite reproduced five failures among 18 and three among six
respectively. Five of six permanent checks failed. Afterward six
focused and all 18 CLI/unit checks passed. Also passed 309 affected checks,
91 reviewer probes (including the earlier two mixed-text observations)
and 20 database/browser checks. Rebuilt snapshot, issue and digest
files matched byte for byte. Uncached Ruff, format and diff checks
passed. Independent recheck pending. At `0bd8171`, the independent
model reviewer confirmed R3 and R4, and reported R5/R6 in connection
cleanup and terminal timing. Correct the producer before EG-01/06.

### EG-03 · Align terminal events and report checks (R5/R6)

Accept an HTTP reply only after successful connection teardown.
Use the same monotonic reading to decide and record a terminal
response error. Do not relax the R3/R4 admission rules.

```sh
uv run --offline --frozen pytest tests/integration/test_model_adapter.py -k "close_failure or terminal_clock" -q --tb=short
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/ega-probes/test_eg03_producer_ledger.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_advice_telemetry.py tests/unit/test_model_contracts.py tests/unit/test_model_sources.py tests/unit/test_model_comparison.py tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py -q --tb=short && PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/ega-probes/test_eg03_archive_review.py -k 'not current_capture' -q --tb=short && uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen pytest tests/integration/test_worker_advice.py tests/browser/test_model_diagnostics.py tests/integration/test_worker_versions.py -q --tb=short
PYTHONPATH=$PWD/src:$PWD uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest "$work"/ega-probes/test_eg03_review.py -k "not cross_version" -q --tb=short
uv run --offline --frozen python -m busconfig.models.probe --exercise-failures > "$work"/ega3-probe.json && uv run --offline --frozen python -m scripts.check_worker_advice
```

Four of six independent joint probes and eight new permanent cases
failed before this correction. All 14 passed afterward. The 287 model
checks, eight archive probes, artifact verifier and 16 PostgreSQL and
browser checks passed. Repeated the ten external checks with a single
Starlette deprecation warning. The external tests and exclusions use
the same temporary files and scope as above. Uncached Ruff, format and
diff checks passed.

The real CPU service returned the Boolean control, rejected both schema
attempts and timed out on all three forced attempts. One fresh worker
call for `complete` used 2,375 input tokens, 317 output tokens and
26,983.650 ms. It rejected `INVALID_CANDIDATE_ID` and the model-free
CLI resumed PLAN and VALIDATE with the same decision and report bytes
as the deterministic control. The attempt digest was
`sha256:266244ca7d0629749243519fa2369d3f874a211c7518d41b45fb8b30c913c532`.
Stopped the server and checked that its port closed. Independent R5/R6
recheck pending. EG-02/04 was independently approved at `8385381`.
Next EG-01, followed by the EG-06 intake correction and EG-05.

### EG-01 · Native profiles from intake through replay

EG-03 was independently approved at `a8ca331` (94 independent checks
and 287 model regressions). EG-01a–c extend the explicit layouts and
controlled language under §§6.2–6.4. Reviewed and integrated an
isolated implementation, added the three authoring profiles, protected
condition indentation and Mica behavior continuation lines, and tested
partial replacement. Added a separate, reproducible Pebble example.

```sh
uv run --offline --frozen pytest tests/integration/test_native_profiles.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles_http.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles.py -k "declared_layout or nested_action" -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles.py -q --tb=short && uv run --offline --frozen pytest tests/integration/test_native_demo.py tests/integration/test_xlsx_parser.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_candidate_validation.py tests/unit/test_retrieval.py tests/unit/test_preparation.py tests/unit/test_order_validation.py tests/integration/test_reader_upgrade.py::test_layout_version_is_part_of_native_source_identity tests/integration/test_reader_upgrade.py::test_native_file_identity_tracks_reader_even_if_bytes_are_identical tests/unit/test_ui_values.py -q --tb=short
node --input-type=module --check < src/busconfig/ui/assets/inputs.js
export BUSCONFIG_UI_EVIDENCE_DIR="$work"/eg01-ui
uv run --offline --frozen pytest tests/browser/test_native_profiles_ui.py -q --tb=short && uv run --offline --frozen pytest tests/integration/test_http_api.py tests/integration/test_reader_upgrade.py tests/integration/test_workbook_policy.py tests/browser/test_native_profiles_ui.py tests/browser/test_workbook_policy_ui.py tests/browser/test_receipt_guidance.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles.py -k "rendered_profile" -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles.py -q --tb=short
example=$(mktemp -d)
uv run --offline --frozen python -m synthetic.renderers.pebble --output "$example/source"
uv run --offline --frozen busconfig run --order "$example/source/orders/pebble" \
  --knowledge docs/examples/mica-knowledge \
  --knowledge-id sha256:aee46323567681d062a860dff5686fe4f05e731adf41eb1dc7b8f90960ec764a \
  --model disabled --output "$example/result"
export BUSCONFIG_UI_EVIDENCE_DIR="$work"/eg01-rendered
uv run --offline --frozen pytest tests/integration/test_native_profiles_http.py -q --tb=short && uv run --offline --frozen pytest tests/browser/test_native_profiles_ui.py -q --tb=short
```

Initially 62 of 63 profile tests failed, with only the E01 byte replay
passing. HTTP did not accept the requested layout. The seven added
layout and nesting cases failed before correction. Then 70 focused and
301 affected checks passed. The browser pair and 36 database and browser
regressions passed. Inspected the template controls on desktop and at
390 px, and the mobile review with disabled approval. A missing example
module failed the last new test before implementation. On the final code
71 passed, with identical output bytes on two fixture generations.
The real CLI returned a draft, disabled model and no calls. Repeated
the HTTP check and both Chromium workflows using the rendered Pebble
files in v2. The three sources link to one instance. A complete parse
does not allow approval with unreviewed fields. JavaScript syntax,
uncached Ruff, formatting and whitespace checks passed. Independent
review pending. Next EG-06 and EG-05.

### EG-06 · Enforce native evidence and retain review history

Compared the isolated order reader with the current tree and integrated
the original V9 shared-string check into the common marker code.
The package version advances to v2. Updated the intake, worker,
approval checks and browser recovery text. See the
[decision](decisions.md#eg-06--order-evidence-across-workbook-policy-changes--2026-12-15).

```sh
uv run --offline --frozen pytest tests/integration/test_native_order_markers.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_order_policy.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_knowledge_visibility.py -k 'native_text_representation or shared_strings_must' -q --tb=short
uv run --offline --frozen pytest tests/browser/test_workbook_policy_ui.py -k "policy_visible or retired_workbook" -q --tb=short && uv run --offline --frozen pytest tests/integration/test_native_order_policy.py tests/integration/test_workbook_policy.py tests/integration/test_reader_upgrade.py tests/integration/test_native_profiles_http.py tests/integration/test_worker_versions.py tests/browser/test_workbook_policy_ui.py tests/browser/test_native_profiles_ui.py tests/browser/test_knowledge_diagnostics.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_order_markers.py tests/unit/test_knowledge_visibility.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py tests/integration/test_knowledge_release.py tests/integration/test_xlsx_parser.py tests/integration/test_native_profiles.py tests/integration/test_native_demo.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py -q --tb=short && uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output "$work"/eg06-reference --publish && (cd "$work"/eg06-reference && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp "$work"/eg06-reference/$f docs/examples/mica-knowledge/$f || exit 1; done
node --input-type=module --check < src/busconfig/ui/assets/app.js
mkdir "$work"/eg06-old
git archive 8935b72d91a76b4de88d31eb00cf10a00805d40a | tar -x -C "$work"/eg06-old
PYTHONPATH="$PWD/src:$PWD" uv run --offline --frozen python -B "$work"/eg06-cross.py
```

At `8935b72`, 59 of 61 original and all seven new policy checks
failed. After repair all 68 passed. The hand probe on M32-r1 B6
returned three rejections, three incomplete readings with the original
value retained and one unchanged control. First combined check had
528 passes and two failures. Preserved the diagnostic priority for
ambiguous shared text in addition to V9 loss detection. Repeated the
20 affected checks. Both UI guidance cases went from red to green.
Final regression results were 530 local and 42 database/browser passes.
One openpyxl warning on the unsupported x14 extension was expected.
Its conditional deletion mark blocked the cell before projection.
Ruff, formatting, JS syntax, whitespace, M1/M2 artifact verification
and the three byte comparisons for the original knowledge release passed.

The temporary cross-version driver used an archived `8935b72`
process and the current process with the same private object store
per isolated PostgreSQL schema. Five scenarios used the test forms
in `tests/integration/test_native_order_policy.py`. The original signed
hidden statement retained its receipt. The old unsigned struck statement
returned 409 on first signature and a visible policy warning. Both
INGEST and ASSESS pending work stopped with `VERSION_MISMATCH` on
three older orders. A new run reported `WORKBOOK_POLICY_CHANGED`
for newly detected hidden text and `INVALID_DOCUMENT` for duplicate
values. The clean control and both replacement generations succeeded.
The driver and captured logs are temporary. The permanent tests cover
the new HTTP boundaries plus simulated policy transitions.

Next obtain the independent EG-06 verdict and address EG-01 findings
at `8935b72` including an approval with an unhandled current function.
EG-05 and the cumulative review remain open.

### EG-01 R2–R5 · Current function, location, document and group identity

On `02c58ab` the new local suite failed 13 of 17 checks. Four of five
new HTTP checks failed. The first draft over-cited multiple clause IDs
for a single residual, triggering the ledger invariant in two cases.
One owner clause now anchors the question with the original row cells
and assertions. A detached owner on replay reproduced a KeyError.
It now yields a typed validation failure.

```sh
export UV_CACHE_DIR=/private/tmp/busconfig-uv-cache
uv run --offline --frozen pytest tests/integration/test_native_intent.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles_http.py -k "unknown_current_function" -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_demo.py tests/integration/test_xlsx_parser.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_candidate_validation.py tests/unit/test_retrieval.py tests/unit/test_preparation.py tests/unit/test_order_validation.py tests/integration/test_reader_upgrade.py::test_layout_version_is_part_of_native_source_identity tests/integration/test_reader_upgrade.py::test_native_file_identity_tracks_reader_even_if_bytes_are_identical tests/unit/test_ui_values.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles_http.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_reader_upgrade.py tests/integration/test_native_order_policy.py tests/browser/test_native_profiles_ui.py -q --tb=short
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
```

The first 17, original 71 and 301 affected checks passed. All six
profile HTTP checks and 15 reader, worker and browser checks passed
on the private test PostgreSQL instance and local Chromium. The
additional malformed replay raised the focused total to 18 passes.
Ruff, format and whitespace checks passed. See the independent
[findings](reviews/findings.md#eg-01--extended-native-profiles).
Next handle R1 and R6. The first EG-06 review produced new reproductions
before interruption. Repeat its probes and obtain a fresh full verdict.

### EG-01 R1 · Description operands and device-scoped signals

At `4d4a666` new tests reproduced approval with matching invalid
operands and a hardwired switch plus CAN facts. Initial scalar tests
used structured JSON where the grammar only accepts arrays and
objects. Replacing them with real scalar clauses yielded 33 failures
in 39 tests. The fix checks typed assignments in extraction and replay
and checks CAN context after identity resolution. Keep the v1-only
interpretation and frozen evidence unchanged.

```sh
uv run --offline --frozen pytest tests/integration/test_native_assignments.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_demo.py tests/integration/test_xlsx_parser.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_candidate_validation.py tests/unit/test_retrieval.py tests/unit/test_preparation.py tests/unit/test_order_validation.py tests/integration/test_reader_upgrade.py::test_layout_version_is_part_of_native_source_identity tests/integration/test_reader_upgrade.py::test_native_file_identity_tracks_reader_even_if_bytes_are_identical tests/unit/test_ui_values.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_intent.py -q --tb=short
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
```

All 39 passed, as did 71 profile and 301 affected checks. Added two
controls for a linked legacy assignment and a blank native decoding
with an otherwise matching description. The rerun passed all 41 and
18 identity checks. Ruff, format and whitespace passed. R6's separate
real HTTP reproduction is in progress. Next test equivalent and
possibly overlapping conditions independently of individual manual
verifications, then obtain full independent review.

### EG-01 R6 · Cross-clause behavior before a fresh signature

Reproduced on `d483d3e` using a private schema, HTTP sessions and the
synthetic shelf light. Two manual passes led to a committed approval on
v1 and v2 for opposing outputs under double negation, and on v2 for a
possible overlap with no finite domain. The complementary control
signed correctly. Three negatives failed and one control passed after
comparing the receipt only on fields present in the command response.

```sh
uv run --offline --frozen pytest tests/unit/test_condition_overlap.py tests/unit/test_source_behavior.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_condition_overlap.py tests/unit/test_source_behavior.py tests/unit/test_behavior.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_candidate_validation.py tests/unit/test_order_validation.py tests/unit/test_planner.py tests/integration/test_native_assignments.py tests/integration/test_native_intent.py tests/integration/test_native_profiles.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_source_behavior_http.py -q --tb=short
```

Before the repair the missing comparison helper failed collection.
The isolated comparison passed 33 checks and agreed with the scalar
interpreter on 1,536 controlled comparisons. The order tests failed
17 of 28 then passed all 28. The four HTTP checks passed in 108.32 s.
After a host restart, verified the retained branch, base, recovery
files and private workspace. Repeated all 393 affected checks in
113.97 s. The previous disposable PostgreSQL and parts of a
cross-process trial were lost. Recreate them and repeat from scratch.
Follow-up probes found a mixed missing/known device sort error and an
overlong domain witness list. Both failed after applying the missing
scope before linking. The new focused run passed 63 checks and all
395 affected checks passed in 75.43 s. No validation or held-out study
has run.

Restored Lima 2.3.1 and Ubuntu 24.04. Recombined interrupted downloads
from the same release and verified the original SHA-256 before use.
The virtual machine has no host mounts or automatic port forwarding.
After a partial apt download, verified five Ubuntu packages against
the signed index. The local apt invocation using `--no-download` did
not find its archives. `dpkg --install ./*.deb` and `apt-get check`
succeeded. Docker 29.1.3, Compose 2.40.3 and Buildx 0.30.1.
The first PostgreSQL volume could not read the bootstrap SQL after a
restrictive transfer. Kept the private environment file at 0600,
made only `deploy/init-dev.sql` readable in the guest and used a new
Compose project and empty volume. The database is healthy. Only
loopback 15432 forwards to the guest's loopback 5432. Repeated
`uv run --offline --frozen busconfig db migrate`. All six applied once
and all six were current on the second command. Test processes use
the separate marked database and disposable schemas. Next finish the
worker checkpoint and upgrade runs and obtain independent re-review.

### EG-01 R6 · Repeated HTTP, worker and history checks

```sh
uv run --offline --frozen pytest tests/integration/test_source_behavior_http.py -q --tb=short && uv run --offline --frozen pytest tests/integration/test_manual_versions.py tests/integration/test_review_approval.py tests/integration/test_worker_versions.py tests/integration/test_export_versions.py tests/integration/test_native_profiles_http.py -q --tb=short
PYTHONPATH="$PWD/src:$PWD" uv run --offline --frozen python -B "$work/egr6-cross.py"
uv run --offline --frozen pytest tests/unit/test_source_behavior.py -q --tb=short -k typed_values
uv run --offline --frozen pytest tests/integration/test_source_behavior_http.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_condition_overlap.py tests/unit/test_source_behavior.py tests/unit/test_behavior.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_candidate_validation.py tests/unit/test_order_validation.py tests/unit/test_planner.py tests/integration/test_native_assignments.py tests/integration/test_native_intent.py tests/integration/test_native_profiles.py -q --tb=short && uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check && uv run --offline --frozen python -m scripts.check_artifacts
```

The four initial HTTP checks passed in 61.30 s and the 44 related
worker, manual, approval, export and profile checks in 445.23 s.
The temporary driver used two processes, the old `d483d3e` source
tree, a shared private file store per trial and four isolated schemas.
The v1 and v2 unsigned receipts retained the original eligible report
but refused a new approval with HTTP 409 `REPORT_REPLAY_MISMATCH`.
Both previously signed receipts replayed unchanged. Each new run
reported `SOURCE_CONFLICT`, cleared current approval and kept the prior
history. No historical row was rewritten.

A final typed check found Python equates Boolean false with integer
zero inside a reset predicate. Two of ten unit cases failed, as did
both added v1 and v2 HTTP eligibility controls in an isolated copy
before correcting the comparison. The typed encoding fixed both
directions. All ten passed. The six final HTTP cases passed in 76.02 s
including denial and absence of an approval. The final regression
passed all 397 checks in 78.00 s. Ruff, formatting, whitespace,
M1 outputs and all three M2 capture checks passed. Next request
cumulative review over `a8ca331` and finish the EG-06 repairs.

### EG-06 W1–6 · Native formatting, worksheet inventory and formula ownership

See [the original probes and dispositions](reviews/findings.md#eg-06--visibility-worksheet-inventory-and-native-formulas).
Original review base `8935b72`, first candidate `02c58ab`. Recovered the
26-case probe and the three-file style and formula patches in separate
scratch archives. All six patch files matched their original SHA-256
digests. The pre-repair run on the retained order reader had 16 failures
and 10 passes, including five unexpected persisted approvals. This also
reproduced after the host restart. Two independent sets of focused tests
failed 27/33 and 47/53 on the uncorrected code. Running them together
on the current branch reproduced 74 failures and 12 passes.

```sh
uv run --offline --frozen pytest tests/integration/test_native_format.py tests/integration/test_native_formulas.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_format.py -q --tb=short -k 'zero_hidden or normal_numbers'
uv run --offline --frozen pytest tests/integration/test_native_format.py tests/integration/test_native_formulas.py -q --tb=short -k 'duplicate-list or duplicate-workbook or view_may'
soffice -env:UserInstallation=file://$PWD/office --headless --convert-to pdf --outdir . values.xlsx
pdftoppm -scale-to 920 -singlefile -png values.pdf rendered
```

The first combined correction passed 86 checks in the scratch archive.
In a synthetic Calc rendering the same stored string appeared as a
different identifier, and `#`, `?` and `@` in the zero section
could leave zero blank. A mandatory zero remained visible. Thirteen
of 24 additional format checks failed, then all passed. The sheet-view
flag is separately declared by the workbook. It is conservative to
flag numeric zero even when a printed PDF still shows the number.
The four missing controls for view flags and competing main or sheet
lists failed, then all seven passed. The isolated candidate passed
115 focused and 645 related checks. Six new HTTP cases and five
upgrades from v2 passed there. Next run the same checks after integrating
the two patches with the final EG-01 changes, plus v1 upgrades and
the original 26-case review probe. The release splits remain sealed.

### EG-06 W1–6 · Integrated regression on 760642d plus the candidate

Used the dedicated loopback PostgreSQL 16.16 service, separate test
schemas, the system Chrome and a private scratch directory `$work`.
The earlier service was rebuilt locally after a restart. Its first
replacement failed to initialize because a bind-mounted SQL file was
not readable by PostgreSQL. Recreated the disposable Compose project
with readable SQL and private credentials. Migration applied all six
versions and recognized all six on repeat.

```sh
uv run --offline --frozen pytest tests/integration/test_native_format.py tests/integration/test_native_formulas.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_formulas.py tests/integration/test_native_format.py tests/integration/test_native_order_markers.py tests/unit/test_knowledge_visibility.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py tests/integration/test_knowledge_release.py tests/integration/test_xlsx_parser.py tests/integration/test_native_profiles.py tests/integration/test_native_demo.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py -q --tb=short
PYTHONPATH="$PWD/src:$PWD" uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest $work/egr6-probes/test_eg06_review.py -q -s --tb=short
uv run --offline --frozen pytest tests/integration/test_native_order_policy.py tests/integration/test_workbook_policy.py tests/integration/test_reader_upgrade.py tests/integration/test_native_profiles_http.py tests/integration/test_worker_versions.py tests/browser/test_workbook_policy_ui.py tests/browser/test_native_profiles_ui.py tests/browser/test_knowledge_diagnostics.py -q --tb=short
export BUSCONFIG_UI_EVIDENCE_DIR="$work/eg06-ui-final"
uv run --offline --frozen pytest tests/browser/test_workbook_policy_ui.py tests/browser/test_knowledge_diagnostics.py tests/browser/test_native_profiles_ui.py -q --tb=short
PYTHONPATH="$PWD/src:$PWD" uv run --offline --frozen python -B "$work/v1-v3.py"
PYTHONPATH="$PWD/src:$PWD" uv run --offline --frozen python -B "$work/v2-v3.py"
uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output $work/eg06-reference-v3 --publish && (cd $work/eg06-reference-v3 && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp $work/eg06-reference-v3/$f docs/examples/mica-knowledge/$f || exit 1; done
node --input-type=module --check < src/busconfig/ui/assets/app.js
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check . && git diff --check
```

115 focused checks and 645 related checks passed. The openpyxl
warnings about extension removal are expected. The native reader
checks these declarations before relying on a library projection.
All 26 independent synthetic probes passed on the corrected code.
The hidden, literal, repeated-strike and extended conditional formats
now retain a blocked draft. A missing declared sheet fails intake.
An ordinary workbook signed successfully.

Ten cross-version trials used temporary scripts and separate source
archives at `8935b72` and `d483d3e` against the same private schema
within each trial. Old previews and committed signatures replayed.
First signatures on the changed strike and literal-format sources
failed with `WORKBOOK_POLICY_CHANGED`. Both unfinished stages rejected
the old worker version. New runs rejected ambiguous documents or
exposed hidden evidence. Clean originals and replacements succeeded.

The three browser assertions for the additional diagnostics failed
before the message change and passed in isolation after it. On the
integrated tree all 16 affected browser tests passed. Inspected the
narrow-screen knowledge diagnostic for `Rules!O2`, including its
corrective text and source identifier. The checked CLI examples, M1/M2
artifact replay, snapshot digest and byte comparisons for the three
published knowledge files passed. JavaScript syntax, lint, formatting
and whitespace checks passed. The combined PostgreSQL,
upgrade and browser run passed 54 tests with two expected warnings.
The separate 16-test rerun includes the revised messages.

Next submit the cumulative reader for independent review. EG-01
re-review raised fresh issues at `760642d`. I reproduced the signed
connection exclusion and the manual override at that revision.
Track these separately while the release evaluation remains sealed.

### EG-05 · Verify local guide commands in a new checkout

See [EG-05](reviews/findings.md#eg-05--local-commands). At `d483d3e`
the former T09 commands failed on duplicate output (exit 3) or an
unpublished draft (exit 2). T10 with the existing report destination
exited 3. The authoring examples also failed a standalone Ruff check.
Reviewed the four-file documentation change in isolation. Repeated
the corrected steps from a new `git archive 760642d` with the EG-06
reader and the EG-05 documentation overlaid. Seeded the local cache
for a new virtual environment first. One initial dependency download
failed and succeeded on retry. The rehearsal itself ran offline.

```sh
export UV_OFFLINE=1 BUSCONFIG_MODEL_MODE=disabled
uv sync --locked
uv run python --version
uv run python -c 'import busconfig'
uv run busconfig doctor
uv run pytest tests/unit/test_selection_contracts.py tests/unit/test_settings.py -q
uv run ruff check --no-cache .
uv run ruff format --no-cache --check .
uv run python -m synthetic.renderers.fixtures --suite anchors --output runtime/anchors
uv run busconfig knowledge compile --input runtime/anchors/knowledge --output runtime/knowledge
uv run busconfig knowledge compile --input runtime/anchors/knowledge --output runtime/knowledge-release --publish
uv run python -m synthetic.renderers.demo --output runtime/demo
uv run busconfig knowledge compile --input runtime/demo/knowledge --output runtime/demo-release --publish
(cd runtime/knowledge-release && shasum -a 256 -c snapshot.sha256)
(cd runtime/demo-release && shasum -a 256 -c snapshot.sha256)
uv run busconfig run --order runtime/anchors/orders/E01 --knowledge runtime/demo-release --model disabled --output runtime/runs/E01
diff -qr docs/examples/m1/E01 runtime/runs/E01
# Run both reviewed Python snippets from docs/knowledge-authoring.md
uv run pytest tests/unit/test_model_contracts.py tests/integration/test_model_adapter.py -q
uv run python -m evals.runners.compare_models --split dev --offline --output runtime/model-controls
uv run pytest tests/acceptance/test_anchor_integrity.py tests/unit/test_knowledge_compiler.py tests/integration/test_knowledge_release.py -q
```

Doctor, import, lint and formatting passed. The three test groups
passed 68, 77 and 141 checks. Both knowledge checksums verified.
All eight E01 output files matched the retained example. Both
reviewed authoring snippets ran successfully. Offline disabled and
scripted controls each retained all nine decisions. Only `complete`
was eligible for approval. Seven scripted responses passed their
checks and two were blocked before dispatch. No live requests were made. This
rehearsal does not replace T10's local endpoint evidence. The fresh
live destination is documented separately. Include these paths in
the cumulative review.

### EG-01 C01–05 · New independent probes against 760642d

**CHANGES_REQUESTED.** The original recheck and reproduction are
independent of the release study. In a separate archive I copied
the two synthetic probe modules and ran

```sh
PYTHONPATH="$PWD/src:$PWD" "$repo"/.venv/bin/python -B -m pytest -p no:cacheprovider tests/test_review_extra.py::test_exclusions tests/test_review_release.py::test_reviewed_value tests/test_review_release.py::test_published_group -q -s --tb=short
```

Seven failures and two controls. Four connected exclusions and two
invalid corrections produced real, repeatable signatures. The other
failure lost a supported group of bindings after knowledge compilation.
The controls covered a positive demand and a correctly matched ordinary
set. New permanent tests in `test_connection_reviews.py` first failed
3/3 checks of the excluded root. Next reproduce equivalent reset and
disputed domain evidence findings. Repair the source and clarification
paths, including prior reads. Recheck all five on the integrated tree
before approval. No release split has been opened.

### EG-01 C01–05 · Order policies and effective evidence

**FIXED_AND_VERIFIED locally.** Repaired the [five findings](reviews/findings.md#eg-01--effective-evidence-on-760642d)
on top of `3aa5826`. See the [policy decision](decisions.md#earlier-gate-audit--versioned-order-links-and-reviewed-fields--2026-12-15).
Added tests before each repair. Four HTTP exclusions failed. Two initial
correction fixtures lacked a directory, then both invalid requests
actually returned 200 after fixing setup. Thirteen field and signal
rebuild checks failed alongside three controls. Five of nine reset and
domain checks failed. The unsigned upgrade initially omitted the reason
for requiring a new upload. For C02 the isolated author saw three
failures in seven tests and later reproduced a placeholder regression.
Reviewed the separate patch, integrated the native field code by hand
alongside C03 and repeated the binding tests here.

```sh
uv run --offline --frozen pytest tests/integration/test_connection_reviews.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_source_behavior_http.py -k "equivalent_reset" -q --tb=short
uv run --offline --frozen pytest tests/unit/test_condition_overlap.py tests/unit/test_source_behavior.py tests/integration/test_native_assignments.py tests/integration/test_native_intent.py tests/integration/test_native_profiles.py tests/unit/test_behavior.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_candidate_validation.py tests/unit/test_order_validation.py tests/unit/test_planner.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_published_bindings.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_candidate_validation.py tests/unit/test_behavior.py tests/unit/test_composition.py tests/unit/test_retrieval.py tests/unit/test_preparation.py tests/unit/test_order_validation.py tests/unit/test_knowledge_compiler.py tests/integration/test_knowledge_release.py tests/integration/test_native_profiles.py tests/integration/test_native_assignments.py tests/integration/test_native_intent.py tests/integration/test_native_demo.py tests/unit/test_planner.py tests/unit/test_entity_linking.py tests/unit/test_order_interpretation.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_connection_reviews.py tests/integration/test_source_behavior_http.py tests/integration/test_native_profiles_http.py tests/integration/test_worker_versions.py tests/integration/test_reader_upgrade.py tests/integration/test_review_approval.py tests/integration/test_review_evidence.py tests/integration/test_review_preconditions.py tests/integration/test_review_service.py tests/integration/test_review_http.py tests/integration/test_review_reads.py tests/integration/test_resume_clarification.py tests/integration/test_workflow_api.py tests/browser/test_native_profiles_ui.py tests/browser/test_workbook_policy_ui.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
```

The first two checks passed 26 and 2. The third passed 406. The
binding and related suites passed 11 and 543. The final combined
HTTP, database, worker and Chromium regression passed 170 in
1,198.64 s, including the two later identical-upload tests. These
suites overlap. M1 output and all three M2 model captures replayed.
Two separate tests also confirmed that corrected evidence cannot
establish a disputed restriction.

Replayed the original independent probes and the upgrades against
an isolated source tree. Its source and test changes match this
candidate byte for byte. The following are local investigation
commands using temporary scripts, separate from the permanent suite.

```sh
(cd "$work/order-policy-a" && PYTHONPATH="$PWD/src:$PWD" "$repo"/.venv/bin/python -B -m pytest -p no:cacheprovider tests/test_review_extra.py::test_exclusions tests/test_review_release.py::test_reviewed_value tests/test_review_release.py::test_published_group tests/test_review_behavior.py tests/test_review_scope.py -q -s --tb=short)
bash runtime/m4-local/native-upgrade/run.sh verify new "$work/order-policy-a"
python3 runtime/m4-local/native-upgrade/audit_records.py probe.i3idjx4z
```

All 19 probes passed. Eight upgrades from `3aa5826` passed in
545.79 s. Checked 14 original order records and six immutable
signatures independently of the running application. The six old
eligible drafts could no longer get a first signature, and the
two original reset drafts stayed intact. An explicit full upload
created the new generation. Both equivalent-reset cases then
accepted the two manual checks and a fresh signature. Next obtain
a full independent EG-01 review. Resolve EG-06 workbook part,
worksheet, date and display findings before the cumulative review.
No validation or test business run occurred.

### EG-06 W7–10 · Workbook identity and authoring

**FIXED_AND_VERIFIED locally.** Base `dcc92d9`, integrated after
`7259c16`. [Findings and fixes](reviews/findings.md#eg-06--workbook-identity-authoring-and-display-on-dcc92d9)
cover the consistency of a source cell across the package, the
reader and the authoring display. A separate implementation supplied
the part checks. Reviewed its three files and merged the preflight
with the grid and worksheet changes here. The original 23 part cases
had 22 failures. On the final set of 33, 30 failed on the baseline.
The merge, date and grid cases first failed 11 of 13, and the format
checks failed five of eight. The isolated corrections passed all
three groups. Rendered Calc output showed the changed identifier,
the white text disappearing and the red control remaining visible.

In an isolated copy of the combined sources 71 focused tests passed.
Then 645 related tests passed with 13 expected openpyxl extension
warnings. Repeated the focused tests in the working checkout. Also
ran the following local commands, using the temporary review scripts
only for the extra probes and cross-version checks.

```sh
(cd "$work/w-full" && PYTHONPATH="$PWD/src:$PWD" "$repo"/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_formulas.py tests/integration/test_native_format.py tests/integration/test_native_order_markers.py tests/unit/test_knowledge_visibility.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py tests/integration/test_knowledge_release.py tests/integration/test_xlsx_parser.py tests/integration/test_native_profiles.py tests/integration/test_native_demo.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py)
uv run --offline --frozen pytest tests/integration/test_xlsx_parts.py tests/integration/test_authoring_cells.py tests/integration/test_native_order_policy.py -q --tb=short
PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red" uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest $work/eg06-w7-red/{adjudicate,knowledge_checks,format_checks}.py -q -s --tb=short
PYTHONPATH="$PWD/src:$PWD" uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest $work/egr6-probes/test_eg06_review.py -q -s --tb=short
uv run --offline --frozen pytest tests/integration/test_native_order_policy.py tests/integration/test_workbook_policy.py tests/integration/test_reader_upgrade.py tests/integration/test_native_profiles_http.py tests/integration/test_worker_versions.py tests/browser/test_workbook_policy_ui.py tests/browser/test_native_profiles_ui.py tests/browser/test_knowledge_diagnostics.py -q --tb=short
(cd "$work/w-full" && export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red"
for v in 3 2 1; do echo "v$v → v4"; "$repo"/.venv/bin/python -B "$work/v$v-v4.py" || exit 1; done)
uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output $work/eg06-reference-v4 --publish && (cd $work/eg06-reference-v4 && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp $work/eg06-reference-v4/$f docs/examples/mica-knowledge/$f || exit 1; done
```

The 71 focused, 17 new probes, 26 prior probes and 55 database,
migration and browser checks passed. The 13-case first probe had
12 failures on the old version. All five inconsistent orders now
return 422 at generation zero. Seven invalid releases return 409
without publication and the clean date returns 201. In four format
trials the two former invalid signatures now return 409, as does the
literal control. The red control still signs. The original behavior
and findings were reproduced with synthetic data.

In 15 upgrades from `8935b72`, `d483d3e` and `dcc92d9` the original
previews and committed approvals replayed. Unsigned changed reports
could not be signed. Queued and partly processed runs failed with
`VERSION_MISMATCH`. New runs on the retained sources returned the
expected document or visibility issue. Corrected uploads and clean
controls reached approval eligibility. M1/M2 replay succeeded. The
published example snapshot, issues and digest were byte-identical.

```sh
uv run --offline --frozen pytest tests/browser/test_knowledge_diagnostics.py tests/integration/test_authoring_cells.py -k "merge or web_release" -q --tb=short
uv run --offline --frozen pytest tests/integration/test_xlsx_parser.py -k 'value_report_replay or pinned_structure' -q --tb=short
uv run --offline --frozen pytest tests/browser/test_knowledge_diagnostics.py tests/integration/test_authoring_cells.py tests/integration/test_xlsx_parser.py -q --tb=short
```

Added guidance for the original merged range and native date.
Two missing diagnostics reproduced, then 11 checks passed. The four
sample replays passed after correcting a test-only JSON/tuple mismatch.
Kept the T03 reports as recorded. `bb5c650` added the optional
`Indicator fitted` controller to E4–E6 of the switches sample.
Every other field still matches the original after path relocation.
All 92 tests passed together, including the mobile diagnostic.
Next verify W1–10 independently and resolve EG-01's fresh review
findings. The evaluation protocol remains unregistered.

### EG-01 D01–04 · Device evidence and input generations

**FIXED_AND_VERIFIED locally.** Independent review of `7259c16`
reopened EG-01 for [four new cases](reviews/findings.md#eg-01--device-evidence-and-input-generations-on-7259c16).
Reproduced six failures with seven controls on the old implementation
and two failures alongside two controls using older unmarked uploads.
The browser test failed with a real 409. Eight of thirteen device
tests failed, including three successful signatures where the test
required rejection. Added a failing version check. The isolated
intake implementation first failed four of eight checks, then three
of five additional cases and a reviewed alias case. Inspected its
two files and tested all changes together on top of `0aefb36`.

The [decision record](decisions.md#earlier-gate-audit--device-evidence-and-generation-upgrades--2026-12-15)
explains scope and compatibility. Used a compiled and reloaded synthetic
library, the actual local service, isolated PostgreSQL schemas and
Chromium. Fixed two browser assertions that read a response body
after navigation. Check the saved decision on success. An older
control for the original latching mechanism also needed to allow the
matching alternate configuration. A shell used a read-only variable
after one successful test command. Repeated the remaining commands
separately and checked each result.

```sh
uv run --offline --frozen pytest tests/browser/test_position_review.py -q --tb=short
uv run --offline --frozen pytest tests/browser/test_typed_answers.py tests/browser/test_native_profiles_ui.py tests/integration/test_connection_reviews.py tests/integration/test_review_http.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_domain_evidence.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_link_policy_intake.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_condition_overlap.py tests/unit/test_source_behavior.py tests/unit/test_composition.py tests/integration/test_native_assignments.py tests/integration/test_published_bindings.py tests/integration/test_native_intent.py tests/integration/test_native_profiles.py tests/unit/test_behavior.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py tests/unit/test_candidate_validation.py tests/unit/test_order_validation.py tests/unit/test_planner.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_connection_reviews.py::test_identical_upload_can_refresh_a_retired_link_policy tests/integration/test_native_profiles_http.py::test_partial_replacement_preserves_pinned_layout_and_idempotency tests/integration/test_reader_upgrade.py tests/integration/test_http_api.py tests/integration/test_legacy_context.py tests/integration/test_workflow_consistency.py::test_same_inputs_do_not_clear_reviewed_facts tests/integration/test_workflow_consistency.py::test_rebind_does_not_displace_pending_clarification tests/integration/test_resume_clarification.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_manual_versions.py tests/integration/test_worker_versions.py tests/integration/test_source_behavior_http.py tests/integration/test_review_approval.py tests/integration/test_review_evidence.py -q --tb=short
(cd $work/eg01-d-green && PYTHONPATH="$PWD/src:$PWD" "$repo"/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_review_c.py tests/test_review_policy_c.py tests/test_review_scope_c.py tests/test_review_prior_c.py -s)
(cd $work/eg01-d-green && PYTHONPATH="$PWD/src:$PWD" "$repo"/.venv/bin/python -B $work/eg01-d-cross.py)
node --input-type=module --check < src/busconfig/ui/assets/inputs.js
uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
```

The final focus checks passed for browser correction (1), domain
support (14) and partial intake (14). Passed 53 related UI and review
checks, 453 domain and pipeline checks, 42 intake and reader checks
and 53 workflow and signature checks. All 17 additional
probes passed. The four restarts read two signed and two unsigned
records with their original hashes intact. A committed signature
replayed exactly. A first signature on an obsolete report returned
409. All four new runs stopped for review without a selection.
The probe copy differs only in line wrapping in one Python file
with the same parsed syntax tree. Artifact checks, JavaScript syntax,
Ruff and whitespace checks passed.

Next repeat independent EG-01 review. Resolve W11–14 from EG-06,
then recheck the combined prerequisite changes before integration.
No release validation or held-out case has run.

### EG-06 W11–14 · Displayed values and chart sheets

2026-12-16, local candidate on ab862de. The independent review of
8935b72..0aefb36 verified W1–10 and requested four changes. See the
[findings](reviews/findings.md#eg-06--displayed-values-and-chart-sheets-on-0aefb36).
The reviewer checked 247 focused, 311 feature and 65 live tests.
19 of 31 new cases failed. Independent reproduction included 8 failures
with 4 controls for graphics, 7 with 5 controls for charts and 9 with
6 controls for date and text displays. A chart named Rules made the
compiler raise AttributeError. After the fix the CLI returned 2
with INVALID_SHEET, a draft and issues. No snapshot was published.

I reviewed the isolated worksheet and style changes, added the sheet
type checks in both paths and repeated the tests on the combined tree.
The isolated display tests first showed 21 failures with 9 controls,
then another 7 failures with 4 controls. 53 focused, 594 related
and 13 earlier cases passed in that copy. 12 chart tests passed
separately. I corrected a test that expected a single token for an
entire description. Four checks then exposed the missing blockers.
In the first combined run, 143 passed and 4 failed. The controls
had retained a zero height or the wrong mixed fixture.

I checked the rendered synthetic sheets in Calc, including visible
red text, black on black, near-white and conditional changes to only
one color. Seven further failures and four controls exposed the
missing combinations. Two more failures with two controls separated
inherited ink from explicit rich text colors. Compare each possible
solid pair against the local 3:1 review rule. Bound visits to affected
cells and runs. The first wider run lacked a test database for four
cases. All 342 passed with the dedicated test schema. I inspected both
desktop and mobile results for Rules!O2. They identified the cell and
repair and did not offer release. The worksheet rule applies to saved
evidence. It cannot emulate every spreadsheet renderer.

The final local runs used this checkout as `$repo` and the private
scratch directory as `$work`. Use the dedicated loopback test database
and the frozen environment. The temporary reviewer probes and earlier
archives are local evidence. Permanent test files cover the same defects.
The duplicate marker argument below reflects the actual invocation.

```sh
BUSCONFIG_UI_EVIDENCE_DIR=$work/w5-ui uv run --offline --frozen pytest tests/integration/test_visible_values.py tests/integration/test_chart_roles.py tests/integration/test_native_order_policy.py tests/browser/test_knowledge_diagnostics.py tests/integration/test_xlsx_parts.py tests/integration/test_authoring_cells.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_order_markers.py tests/integration/test_native_formulas.py tests/integration/test_native_format.py tests/integration/test_native_order_markers.py tests/unit/test_knowledge_visibility.py tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py tests/integration/test_knowledge_release.py tests/integration/test_xlsx_parser.py tests/integration/test_native_profiles.py tests/integration/test_native_demo.py tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_order_policy.py tests/integration/test_workbook_policy.py tests/integration/test_reader_upgrade.py tests/integration/test_native_profiles_http.py tests/integration/test_worker_versions.py tests/browser/test_workbook_policy_ui.py tests/browser/test_native_profiles_ui.py tests/browser/test_knowledge_diagnostics.py -q --tb=short
PYTHONPATH="$PWD/src:$PWD:$work/eg06-w-red-b" uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest $work/eg06-w-red-b/test_read_live.py $work/eg06-w-red-b/test_chart_role.py $work/eg06-w-red-b/test_date_display.py $work/eg06-w-red-b/test_visual_controls.py $work/eg06-w-red-b/test_count_receipts.py -q -s --tb=short
PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red" uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest $work/eg06-w7-red/{adjudicate,knowledge_checks,format_checks}.py -q -s --tb=short
PYTHONPATH="$PWD/src:$PWD" uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest $work/egr6-probes/test_eg06_review.py -q -s --tb=short
cd $repo && export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b"
for v in 4 3 2 1; do echo "v$v → v5"; $repo/.venv/bin/python -B "$work/v$v-v5.py" || exit 1; done
uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output $work/eg06-reference-v5 --publish && (cd $work/eg06-reference-v5 && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp $work/eg06-reference-v5/$f docs/examples/mica-knowledge/$f || exit 1; done
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
```

The three primary groups passed 162, 647 and 59 tests (4, 13 and 2
expected reader warnings). The archived probe sets passed 31, 17 and
26 checks. Five upgrade paths per reader generation, v1 through v4,
preserved existing decisions and receipts. A new signature rechecked
the sources. Both queued states detected version changes. Clean inputs
still ran. M1 and M2 replay passed. All three reference files matched
byte for byte, and Ruff checked all 263 files. A combined verification
is running on a sealed inventory of this source and test tree.

Next, independently review W1–14. The parallel EG-01 review verified
the R, C and D examples and reported E01–04 on ab862de. Resolve
those before joint review or release measurement.

### EG-01 E01–04 · Scope and corrected statements

The cumulative review on `ab862de` verified the earlier paths and
returned CHANGES_REQUESTED. See the [four findings](reviews/findings.md#eg-01--scope-and-corrected-statements-on-ab862de).
Use all supported Mica versions for subordinate action detection and
unknown scalar markers. Keep corrected statements on the same device
and scope. Check both sides of each correction, including the independent
statement on a different line and the retired claims on the same line.

The original description probe failed 4 of 12 cases. The new permanent
suite initially failed 15 of 17. Signal correction, domain evidence
and literal unknown bindings reproduced separately. The combined
candidate passed 100 focused cases including the 32 reviewer examples.
The first related HTTP run passed 141 and failed two assertions expecting
the distinction between reviewed and native values. Restored the explicit
reviewed-value message and repeated 17 field checks. No assertion was
removed. In a temporary checkout the new service opened the actual
`ab862de` database state, with a separate PostgreSQL schema per scenario.

A later artifact replay detected a change in the M2 long-tail case.
Only its input, packet and report hashes differed. The last unparsed
exception cannot govern a subsequent line when there is none.
Preserve the unparsed blocker and the old version in that case. Both
line orders are permanent controls. The new test first failed one of two.
All 14 non-HTTP description checks and the original artifact pins
then passed in isolation. No reference, policy threshold or previously
recorded measurement changed.

Repeated in the linked worktree based on `9702bbd`. PostgreSQL 16.16,
an isolated schema per test, a private temporary filesystem and local
headless Chrome for browser paths.

```sh
uv run --offline --frozen pytest \
  tests/integration/test_description_scope.py \
  tests/integration/test_effective_signal_review.py \
  tests/integration/test_domain_evidence.py \
  tests/integration/test_binding_placeholders.py \
  tests/integration/test_connection_reviews.py -q --tb=short
uv run --offline --frozen pytest \
  tests/unit/test_condition_overlap.py \
  tests/unit/test_source_behavior.py \
  tests/unit/test_composition.py \
  tests/integration/test_native_assignments.py \
  tests/integration/test_published_bindings.py \
  tests/integration/test_native_intent.py \
  tests/integration/test_native_profiles.py \
  tests/unit/test_behavior.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_entity_linking.py \
  tests/unit/test_candidate_validation.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_planner.py \
  tests/integration/test_native_demo.py \
  tests/acceptance/test_m1_pipeline.py -q --tb=short && \
  uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen pytest \
  tests/browser/test_position_review.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_http_api.py \
  tests/integration/test_legacy_context.py \
  tests/integration/test_workflow_consistency.py::test_same_inputs_do_not_clear_reviewed_facts \
  tests/integration/test_workflow_consistency.py::test_rebind_does_not_displace_pending_clarification \
  tests/integration/test_resume_clarification.py \
  tests/integration/test_manual_versions.py \
  tests/integration/test_worker_versions.py \
  tests/integration/test_source_behavior_http.py \
  tests/integration/test_review_approval.py \
  tests/integration/test_review_evidence.py \
  tests/integration/test_native_profiles_http.py \
  tests/browser/test_native_profiles_ui.py -q --tb=short
uv run --offline --frozen pytest \
  tests/integration/test_description_scope.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
```

The two service groups passed 98 and 115 tests. The affected group
passed 531 tests and the extra description replay passed 19.
Both artifact checks reproduced the native draft, paired smoke run,
all three model captures and offline controls. The earlier host
restart interrupted the second service group. The counts above use
the repeated commands on the final files.

The temporary old-generation check used the following commands with
the project test database. Each case has its own schema. After the
restart I resumed at index 8, the first unfinished case.

```sh
cd "$work/e-final2"
export PYTHONPATH="$PWD/src:$PWD"
"$repo/.venv/bin/python" -B "$work/eg01-e-cross.py"
"$repo/.venv/bin/python" -B "$work/eg01-e-cross.py" 8
```

All nine passed. Three historical approvals and the prior source
bytes remained readable. Three unsigned drafts, two unstarted
orders and one reviewed order retained their old generations. A
partial replacement returned 409 with WORKBOOK_READER_CHANGED.
A fresh generation replayed the sources, refused unresolved
signatures and allowed the corrected connection to be signed after
review. The permanent tests cover both source revisions and mixed
orders. These checks used local synthetic workbooks only.

The source-only checks and version rehearsal are local evidence.
Next obtain an independent cumulative EG-01 review. Keep the workbook
follow-up and the complete prerequisite integration review open.

### EG-06 W15–18 · Formats, rich text and tints

2026-12-16. The [independent review](reviews/findings.md#eg-06--section-formats-rich-text-and-tints-on-9702bbd)
of `8935b72..9702bbd` reproduced three new classes of visibility
failure. The integrating author repeated all 23 probes. The originals
had 13 failures. In an isolated copy the display implementation
first had 63 failures and 33 passes, then all 96 passed. I reviewed
the format parser and added the release, intake, retry and upgrade
controls. Seven of nine checks initially failed. I corrected the
two assertions on the type of version conflict and reran all nine
with 27 other cases excluded. An extra test reproduced a missing
guided correction for authors before the message change.

The first combined version passed 266 focused tests. A separate
rendering check exposed a remaining problem with a saved font tint.
At both lightness extremes an explicit color can disappear into
its background. The reader first failed 16 of 22 targeted checks.
Two web checks failed. Two synthetic order signatures succeeded
and two knowledge releases returned 201 when they should have
stopped. Verify each run after tint, retain the ambiguous location,
and reject an unsupported background. The corrected reader group
passed 186 tests with two extension warnings. All four live
requests returned 409 and all 27 reviewer and tint probes passed.
The affected group passed 647 invocations with 13 warnings, including
a repeated file in that command. Counts from overlapping suites are
reported separately.

I inspected the desktop and mobile renders including the tint cases.
The knowledge review shows 阻止发布, Rules!O2, the import failure and
the corrective text. This is a check of supported saved styles,
not a guarantee about every office suite, font set or display.

After a host restart I repeated the interrupted database and browser
checks from a fresh process with the corrected E01–04 code present.
The old processes give no completion credit. Each scenario uses
synthetic data and an isolated PostgreSQL schema.

```sh
cd "$work/w6-final"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -q -p no:cacheprovider --tb=short tests/integration/test_native_order_policy.py tests/integration/test_workbook_policy.py tests/integration/test_reader_upgrade.py tests/integration/test_native_profiles_http.py tests/integration/test_worker_versions.py tests/browser/test_workbook_policy_ui.py tests/browser/test_native_profiles_ui.py tests/browser/test_knowledge_diagnostics.py
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b"
for i in 5 4 3 2 1; do
  $p -u -B "$work/v$i-v6.py" || exit 1
done
```

69 passed with two expected openpyxl warnings for the unsupported
conditional extension. All 25 upgrades passed. Each real older
reader created a signed record, a draft, two queued sources and a
clean source. The new reader retained the historical approval, blocked
the affected draft and stopped attempts prepared on another version.
Re-uploading clean originals succeeded. The disposable scripts are
diagnostic aids. The permanent regression suite covers the upgrade
contract and the display and authoring examples.

On the linked worktree at `6ecc33b` I repeated the focused,
regression and service suites. The reference compilation used a
new output directory.

```sh
set -e
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/integration/test_visible_values.py \
  tests/integration/test_chart_roles.py \
  tests/integration/test_native_order_policy.py \
  tests/browser/test_knowledge_diagnostics.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_authoring_cells.py \
  tests/integration/test_number_display.py -q --tb=short
PYTHONPATH="$PWD/src:$PWD:$work/eg06-w-red-b" uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest $work/eg06-w-red-b/test_read_live.py $work/eg06-w-red-b/test_chart_role.py $work/eg06-w-red-b/test_date_display.py $work/eg06-w-red-b/test_visual_controls.py $work/eg06-w-red-b/test_count_receipts.py -q -s --tb=short
uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output $work/eg06-reference-v6 --publish && (cd $work/eg06-reference-v6 && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp $work/eg06-reference-v6/$f docs/examples/mica-knowledge/$f || exit 1; done
uv run --offline --frozen pytest tests/integration/test_native_order_markers.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_format.py \
  tests/unit/test_knowledge_visibility.py \
  tests/unit/test_knowledge_compiler.py \
  tests/unit/test_rules.py \
  tests/integration/test_knowledge_release.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_demo.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_entity_linking.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_order_policy.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_worker_versions.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/browser/test_native_profiles_ui.py \
  tests/browser/test_knowledge_diagnostics.py -q --tb=short
```

Ruff passed and 267 files already met the format check. The focused suite
passed 290 with four warnings, followed by 31 independent probes.
The related suite passed 647 with 13 warnings and the PostgreSQL
and Chrome suite passed 69 with two warnings. The warnings describe
unsupported workbook extensions on the negative controls. M1 and M2
artifacts replayed. The compiled snapshot was
`sha256:aee46323567681d062a860dff5686fe4f05e731adf41eb1dc7b8f90960ec764a`.
All three published example files matched byte for byte.

Next request a fresh full EG-06 review, resolve the new EG-01 F01–04 findings
and check the integrated fixes against the M3 base. No model results
or frozen application measurements have been changed.

### EG-01 F01–04 · Current facts and corrected frames

2026-12-16. The [independent review](reviews/findings.md#eg-01--current-facts-and-corrected-frames-on-6ecc33b)
returned CHANGES_REQUESTED on the cumulative feature. I repeated
all 18 new business checks on `6ecc33b` after fixing the isolated
fixture path. Eleven failed and seven passed. In the isolated
development tree 24 of 36 initial checks failed. Six of eight
additional label and nested marker controls failed. All 44 then
passed with seven HTTP cases deselected. The frame correction in a
separate copy went from two failures and two passes to 11 passes.
I inspected the diff and combined the two repairs. A third group
reproduced three failures in upgrade and first catalog assignment.

The first combined pass using PostgreSQL passed 77 of 81 cases.
Two historical fixtures called the policy lookup with an obsolete
signature. Two repeat uploads omitted their actual parent and
correctly failed the stale revision check. I reproduced the latter
once more before fixing both fixtures. The retest of 16 scenarios
included four real upgrades from an older service. The former
review alone can require a new generation even when all original
workbooks still parse unchanged.

These temporary diagnostics used isolated schemas and the indicated
application sources. Their copies and commands remain local to this
run. The permanent regressions are in the repository.

```sh
cd "$work/eg01-f-combined"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_retired_review.py \
  tests/integration/test_frame_review.py tests/test_older.py \
  --basetemp="$work/eg01-f-history/replay1" -s
$p -Bu "$work/eg01-f-cross.py"
```

All eleven transfers from the real `6ecc33b` service passed. They
covered a retained approval, a draft or a queued source for the
label, assignment, condition and reset paths, plus a corrected CAN
frame. The old input snapshots, receipts and decision hashes were
unchanged. Partial upgrades returned 409. Complete replacements
advanced the generation, deactivated the old decision and retained
the original import preview. The corrected frame could be approved.

The linked tree at `dd8cc81` passed 161 focused tests. Three of 531
related cases showed an extra mapping question when an explicit
catalog demand already existed on a row with an incomplete identity.
Retain that identity blocker. Suppress the duplicate question only
for the covered row. No current fact on a different row is excused.
The focused correction passed 18 tests with 70 deselected.

```sh
cd "$work/eg01-f-combined"
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_native_profiles.py \
  tests/integration/test_unassigned_rows.py \
  -k 'incomplete_identity or repeated_unknown or (not signature and unassigned_rows)'
```

From the linked prerequisite worktree, with offline dependencies
and the isolated local database, I used these commands.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest \
  tests/integration/test_binding_placeholders.py \
  tests/integration/test_description_scope.py \
  tests/integration/test_unassigned_rows.py \
  tests/integration/test_action_placeholders.py \
  tests/integration/test_connection_reviews.py \
  tests/integration/test_retired_review.py \
  tests/integration/test_frame_review.py \
  tests/integration/test_effective_signal_review.py \
  tests/integration/test_domain_evidence.py -q --tb=short
uv run --offline --frozen pytest \
  tests/unit/test_condition_overlap.py \
  tests/unit/test_source_behavior.py \
  tests/unit/test_composition.py \
  tests/integration/test_native_assignments.py \
  tests/integration/test_published_bindings.py \
  tests/integration/test_native_intent.py \
  tests/integration/test_native_profiles.py \
  tests/unit/test_behavior.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_entity_linking.py \
  tests/unit/test_candidate_validation.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_planner.py \
  tests/integration/test_native_demo.py \
  tests/acceptance/test_m1_pipeline.py -q --tb=short && \
  uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen pytest \
  tests/browser/test_position_review.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_http_api.py \
  tests/integration/test_legacy_context.py \
  tests/integration/test_workflow_consistency.py::test_same_inputs_do_not_clear_reviewed_facts \
  tests/integration/test_workflow_consistency.py::test_rebind_does_not_displace_pending_clarification \
  tests/integration/test_resume_clarification.py \
  tests/integration/test_manual_versions.py \
  tests/integration/test_worker_versions.py \
  tests/integration/test_source_behavior_http.py \
  tests/integration/test_review_approval.py \
  tests/integration/test_review_evidence.py \
  tests/integration/test_native_profiles_http.py \
  tests/browser/test_native_profiles_ui.py -q --tb=short
```

The service and browser regression passed all 115 cases. In the
isolated copy with the additional identity fix and the preceding
workbook reader I repeated the 531 tests and artifact checks. Both
the related tests and the reviewer's 22 new
business and historical examples passed in those respective runs.

```sh
cd "$work/eg01-f-combined"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/test_first.py \
  tests/test_older.py -s --basetemp="$work/eg01-f-history/replay2"
```

On the linked branch I compared all 18 application and test files
with the evaluated copy, then repeated the 531 related cases and
the two earlier milestone artifact checks. I also ran this targeted
regression, including the full native profile service path.

```sh
uv run --offline --frozen pytest tests/integration/test_native_profiles.py \
  tests/integration/test_unassigned_rows.py \
  tests/integration/test_native_profiles_http.py -q --tb=short
```

All 94 targeted and 531 related cases passed. Both artifact checks,
lint, format on 271 files and the diff check passed.

Next obtain an independent review of the complete EG-01 range,
recheck the workbook repairs and run the joint gate. The registered
comparison is still pending.

### EG-06 W19–22 · Reconcile rendered fields and native values

2026-12-16. The [independent review](reviews/findings.md#eg-06--display-and-scalar-agreement-on-dd8cc81)
returned CHANGES_REQUESTED on `8935b72..dd8cc81`. The new examples
could pass through intake and approval or knowledge release. Work
started in two separate archives of the exact reviewed commit.
One author addressed the calendar and time controls. I handled
graphics, theme resolution and decimal fidelity. I inspected the
seven-file date change, resolved overlapping style and workbook
checks and kept both groups of controls.

For these local diagnostics `repo` is the main checkout. Each
`work` directory below is a private, disposable test directory.
The PostgreSQL tests used isolated schemas on the loopback instance.

```sh
cd "$work/eg06-w19-dev"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_graphic_visibility.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xlsx_parts.py -k theme
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xlsx_parts.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_precision.py
cd "$work/eg06-w20-dev"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_date_visibility.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_format.py \
  tests/integration/test_visible_values.py tests/integration/test_native_formulas.py \
  tests/integration/test_number_display.py tests/integration/test_authoring_cells.py \
  -k 'not native_authority_rechecked_on_web_release'
```

- W19 started with 16 failures and nine passes. All 25 passed with
  four openpyxl warnings about unsupported conditional extensions.
  The reader checks original XML including the last target range.
- W21 had nine failures and one pass, with 33 deselected. All 43
  package cases passed after reconciling theme identity.
- W22 had eleven failures and 14 passes. All 25 passed including
  conflicting authoring values which agree after rounding.
- W20 started with 39 failures and 36 passes. The isolated author
  rendered five formula-free synthetic workbooks, 222 rows, with
  `soffice --headless --convert-to pdf` and inspected PDF text and
  PNGs from `pdftoppm -r 125 -singlefile -png`. Calendar and text
  placeholders in one section displayed 45846. A separate text
  section retained the date. ISO date-times lost nonzero milliseconds
  where the serial control preserved them. These observations changed
  the General ISO and mixed-section expectations. The final date
  controls passed 113, excluding two graphics examples. The five-file
  regression passed 325 with five HTTP cases deselected and 14
  openpyxl warnings. This is bounded static verification. Other
  office versions, fonts, locales and column widths remain unmeasured.

The first combined interface check had four failures, seven passes and
59 deselections. Fix the version and the reviewer actions. It then
passed 16 with 80 deselections. Reading the small-screen result showed
one generic 152-character instruction for eight different defects.
Separate their actions. All eight now take 30–46 characters. I inspected
the wide and narrow browser captures. The second focused run passed
14 with 82 deselections. The earlier reviewer's 28 examples then passed
on the combined branch preview.

```sh
cd $work/eg06-w7-combined
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$work/w7-ui"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_knowledge_diagnostics.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_authoring_cells.py -k 'authority_rechecked or partial_date or scale or rounded_excel or run_version_separates or ink or bar or light or precision] or theme]'
cd $work/eg06-v7-with-f
export PYTHONPATH="$PWD/src:$PWD"
p=$repo/.venv/bin/python
$p -B $work/w7-brief.py
cd $work/eg06-v7-with-f
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$work/w7-ui-new"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_knowledge_diagnostics.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_authoring_cells.py -k 'partial_date or scale or rounded_excel or review_target_and_original_evidence'
cd $work/eg06-v7-with-f
export PYTHONPATH="$PWD/src:$PWD:$work/w7-recheck-probes"
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -p tests.conftest -q --tb=short -s $work/w7-recheck-probes/test_display_review.py $work/w7-recheck-probes/test_numeric_review.py $work/w7-recheck-probes/test_precision_release.py $work/w7-recheck-probes/test_theme_review.py
```

The real upgrade probes covered the previous six readers. The first
loop passed all four v6 cases then stopped because a temporary display
helper was absent on the v5 import path. With that path added, all 25
older upgrades passed. Approved decisions and command receipts remained
available. Draft and pending work could not silently adopt a different
reader. Clean replacements completed. Invalid themes failed intake.

```sh
cd $work/eg06-v7-with-f
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b"
p=$repo/.venv/bin/python
for i in 6 5 4 3 2 1; do
 echo "v$i to v7"
 $p -u -B $work/v$i-v7.py || exit 1
done
cd $work/eg06-v7-with-f
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b:$work/w7-display-controls"
p=$repo/.venv/bin/python
for i in 5 4 3 2 1; do
 echo "v$i to v7"
 $p -u -B $work/v$i-v7.py || exit 1
done
cd $work/eg06-v7-with-f
export PYTHONPATH="$PWD/src:$PWD"
p=$repo/.venv/bin/python
$p -Bu $work/v6-v7-knowledge.py
```

A separate knowledge upgrade ran all ten combinations of four defects
plus a clean control, each as a draft and published snapshot. Original
command keys returned the original receipts. Re-reading or publishing
a questionable original under a new key returned 409
`KNOWLEDGE_CONTENT_CONFLICT`. New imports blocked publication and
identified the compromised field or invalid package. Both clean
controls remained releasable.

I compared the 15 changed implementation and regression files against
the preview. On the linked prerequisite tree based on `3c92b41` I used
these commands with offline dependencies.

```sh
set -e
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/integration/test_native_precision.py \
  tests/integration/test_date_visibility.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_chart_roles.py \
  tests/integration/test_native_order_policy.py \
  tests/browser/test_knowledge_diagnostics.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_authoring_cells.py \
  tests/integration/test_number_display.py -q --tb=short
PYTHONPATH="$PWD/src:$PWD:$work/eg06-w-red-b" uv run --offline --frozen python -B -m pytest -p no:cacheprovider -p tests.conftest $work/eg06-w-red-b/test_read_live.py $work/eg06-w-red-b/test_chart_role.py $work/eg06-w-red-b/test_date_display.py $work/eg06-w-red-b/test_visual_controls.py $work/eg06-w-red-b/test_count_receipts.py -q -s --tb=short
uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output $work/eg06-reference-v7 --publish && (cd $work/eg06-reference-v7 && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp $work/eg06-reference-v7/$f docs/examples/mica-knowledge/$f || exit 1; done
uv run --offline --frozen pytest tests/integration/test_native_order_markers.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_format.py \
  tests/unit/test_knowledge_visibility.py \
  tests/unit/test_knowledge_compiler.py \
  tests/unit/test_rules.py \
  tests/integration/test_knowledge_release.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_demo.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_entity_linking.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_order_policy.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_worker_versions.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/browser/test_native_profiles_ui.py \
  tests/browser/test_knowledge_diagnostics.py -q --tb=short
```

Lint, formatting on 274 files and whitespace checks passed. The
focused run passed 452 cases with eight warnings. The related
regression passed 649 with 13 warnings. The service and browser
regression passed 76 with two warnings. The artifact check and
fresh compilation ran separately after the old probe below. The
snapshot digest verified and all three published example files
matched byte for byte.

The older disposable controls passed 30 and failed one. The old
`bar-visible` probe expected publication whenever the bar allowed
the value to be drawn. In the actual synthetic G6 cell the saved
foreground was 185B78, the base fill EFF6F5 and the bar 459621.
The ratios were 6.83 against the fill and **2.01 against the bar**.
I preserved that failure and rendered a copy with a limited print
range. Calc drew a short bar at the left and a readable zero on
the right. The new 3:1 rule checks all possible paints and can
block this particular rendering. It does not predict bar geometry.
Two permanent release checks distinguish the original from a black
foreground with ratio 5.64. Only the latter published. The resulting
27 graphics tests passed with four openpyxl extension warnings.

```sh
cd "$work/bar-check"
PYTHONPATH="$input_tree/src:$input_tree:$work/eg06-w-red-b" "$repo/.venv/bin/python" -B check.py
soffice "-env:UserInstallation=file://$PWD/office" --headless --convert-to pdf --outdir "$PWD" "$PWD"/zero.xlsx
pdftoppm -r 125 -singlefile -W 1030 -H 520 -png zero.pdf zero
pdftoppm -f 2 -l 3 -r 125 -W 1030 -H 490 -png zero.pdf review
cd "$input_tree"
uv run --offline --frozen pytest tests/integration/test_graphic_visibility.py -q --tb=short
```

Next obtain a fresh EG-06 review, reconcile EG-01 and verify the
combined application before registering the experiment.

### EG-01 G01–05 · Scoped claims and corrections

2026-12-16. The [independent review](reviews/findings.md#eg-01--scoped-claims-and-corrections-on-3c92b41)
of `a8ca331..3c92b41` requested changes. The reviewer reported 189
focused, 600 related and three browser passes, plus eight positive
controls. Of 25 exploratory cases, 14 failed their initial expectations.
Twelve concerned G01–04 and one G05. The remaining probe tried to
substitute a manual answer for absent native decoding. Rejection with
409 conforms to the signal contract. Keep that negative control. Four
synthetic decisions were signed in spite of current conflicting evidence.

I used two disposable archives, the first from `3c92b41` and the
second from `7bc2090` with the scoped changes applied. The commands
below use the root interpreter, the archive on PYTHONPATH and the
marked loopback PostgreSQL instance with a schema per service case.

```sh
cd "$work/eg01-g-source"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_scoped_claims.py -k 'not prevents_an_approval'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_signal_edits.py -k 'not two_reviews'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_signal_edits.py -k 'three_disagreements'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_signal_edits.py tests/integration/test_scoped_claims.py tests/integration/test_link_policy_intake.py
$p -Bu "$work/eg01-g-cross.py"

cd "$work/eg01-g-with-v7"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_missing_fields_review.py -k 'not offered'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_missing_fields_review.py -k 'offered'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_signal_edits.py -k 'native_width_problem'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_signal_edits.py -k 'not two_reviews'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_scoped_claims.py tests/integration/test_signal_edits.py -k 'two_reviews or adding_a_native_switch'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_source_behavior.py -k 'empty_reset_sets'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_condition_overlap.py tests/unit/test_source_behavior.py tests/unit/test_behavior.py tests/unit/test_order_validation.py
```

- Scope probes went from 10 failures and 12 passes to 22 passes.
  Reproduced four failed frame edits and a separate three-dispute
  failure. All nine passed after fixing the pending field checks.
  The first combined service and interpreter run passed 55 cases.
- A separate diagnostic ran the real previous worker and the new
  worker with the same workbook policy. All ten upgrade cases passed.
  Check three affected sources at draft, signed and uploaded-only
  stages, plus one draft with network details. Read the original
  receipt, require full reimport and confirm the new blocked revision.
- One missing-field test initially used an invalid field name. After
  correcting the fixture all three edits still left their original
  gaps open. All three then passed, followed by nine expanded controls
  and two actual approvals through the service.
- The reverse edit order reproduced eight failures. Require the exact
  retained width issue or an independently blocked native disagreement.
  This preserves the message ID bound and still rejects a confirmed
  STANDARD answer for 0x800. All 17 interpreter controls and five
  service cases passed, including the mixed-layout owner dispute.
- One of four reset cases failed before the comparison fix. All four
  and all 131 related cases passed afterwards.

The first linked-worktree run passed 193 focused and 260 related
cases, including Chrome. After the additional edit-order, mixed
layout and reset cases I compared all 16 implementation and test
files against the combined archive and repeated the affected checks.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest \
  tests/integration/test_missing_fields_review.py \
  tests/integration/test_scoped_claims.py \
  tests/integration/test_signal_edits.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_connection_reviews.py \
  tests/integration/test_effective_signal_review.py \
  tests/integration/test_frame_review.py \
  tests/integration/test_description_scope.py \
  tests/integration/test_binding_placeholders.py \
  tests/integration/test_retired_review.py \
  tests/integration/test_native_assignments.py -q --tb=short
uv run --offline --frozen pytest \
  tests/unit/test_entity_linking.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_source_behavior.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_review_values.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_source_behavior_http.py \
  tests/integration/test_review_http.py \
  tests/integration/test_review_evidence.py \
  tests/integration/test_resume_clarification.py \
  tests/integration/test_worker_versions.py \
  tests/browser/test_native_profiles_ui.py \
  tests/browser/test_position_review.py \
  tests/browser/test_review_eligibility.py -q --tb=short
uv run --offline --frozen pytest \
  tests/unit/test_condition_overlap.py \
  tests/unit/test_source_behavior.py \
  tests/unit/test_behavior.py \
  tests/unit/test_order_validation.py \
  tests/integration/test_scoped_claims.py \
  tests/integration/test_signal_edits.py \
  tests/integration/test_frame_review.py \
  tests/integration/test_connection_reviews.py \
  tests/integration/test_effective_signal_review.py \
  tests/integration/test_source_behavior_http.py -q --tb=short
```

All 233 final cases passed in 856.08 seconds. Lint, formatting on
277 files and the diff check passed. Local disposition for G01–05
is FIXED_AND_VERIFIED. Independent acceptance remains pending.

Next obtain a fresh cumulative EG-01 review. Resolve the workbook
review and verify the complete prerequisite branch before integration.
The release experiment remains unregistered.

### EG-06 W23–26 · Verify original text and conditional colors

2026-12-16. The [independent review](reviews/findings.md#eg-06--literal-titles-and-conditional-backgrounds-on-7bc2090)
of `8935b72..7bc2090` requested changes. The reviewer reported 417
passes with seven reader warnings, three synthetic load runs with
180 rows and 900 blocks, and byte-for-byte snapshot reproduction.
Seven of nine independent probes then passed the service's gates
when they should have failed. Two controls behaved correctly. I
checked the Calc renderings against the supplied values. The two
counts were invisible. The escaped location, scope and reviewer
displayed as UNKNOWN, mica and a blank.

A separate author worked in an archive of the reviewed commit on
literal strings and links. I checked the three-file change, including
merged links, long targets, the handling of unused strings and title
binding. I combined it with the display fixes, streamed verification
of all linked values, package version and reviewer diagnostics.
All cases used synthetic data. The following development directories
were disposable. Service tests used isolated local PostgreSQL schemas.

```sh
cd "$work/eg06-w23-dev"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short --basetemp="$PWD/.pytest-private" tests/integration/test_native_strings.py
$p -B -m pytest -p no:cacheprovider -q --tb=short --basetemp="$PWD/.pytest-private" \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_xlsx_parts.py \
  tests/unit/test_knowledge_visibility.py \
  tests/integration/test_native_order_policy.py::test_error_typed_revision_cannot_pin_an_order_even_if_the_text_matches
cd "$work/eg06-w25-dev"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_conditional_fill.py -k 'not original'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_knowledge_diagnostics.py -k 'zero or escape'
cd $work/eg06-w25-dev
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$work/w8-ui"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_conditional_fill.py \
  tests/integration/test_native_order_policy.py \
  tests/browser/test_knowledge_diagnostics.py -k 'zero or escape or dark-fill or pale-fill or displayed_count or original_delay or run_version_separates'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_order_policy.py -k 'escaped-location or linked-title'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_conditional_fill.py -k 'every_run'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_order_policy.py -k 'escaped_location'
```

- After fixing fixture setup the literal and link probes showed 40
  failures and 17 passes. A supposedly plain underscore control
  still contained a complete uppercase escape. Keep that as a
  negative case and add an actually ordinary identifier. All 60
  passed and all 347 related tests passed with one reader warning.
- The fill probes initially failed nine times, including a fixture
  that expected APPROVED in a CONFIRMED field. After correcting
  that assumption eight failures remained. All 20 passed after the
  fix. In the separate old-reader archive `w8-recheck` I reproduced
  one invisible rich run accepted alongside a visible control and
  four invalid uploads accepted with 201. All six passed on the
  new reader. Literal UNKNOWN remains a reviewable identity gap.
- Both browser probes failed initially. The combined desktop, 390 px
  and HTTP run passed 17 cases. I inspected all four viewport
  captures. The two blocked imports now show the correct native
  target, a zero display or literal text remedy and the need to
  import corrected evidence.

The following private drivers launched older application processes
against separate schemas and reused those schemas only with the
new application. The repository tests cover the same critical
contracts with source fixtures and version controls.

```sh
cd $work/eg06-w25-dev
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b"
p=$repo/.venv/bin/python
$p -u -B $work/v7-v8-knowledge.py
cd $work/eg06-w25-dev
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b"
p=$repo/.venv/bin/python
for i in 7 6 5 4 3 2 1; do
 echo "v$i to v8"
 $p -u -B $work/v$i-v8.py || exit 1
done
set -e
cd $work/eg06-w25-dev
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b"
p=$repo/.venv/bin/python
$p -u -B $work/v7-v8.py escaped-location None
cd $work/eg06-w25-dev
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b"
p=$repo/.venv/bin/python
for i in 6 5 4 3 2 1; do
 echo "v$i to v8"
 $p -u -B $work/v$i-v8.py || exit 1
done
cd $work/eg06-w25-dev
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b:$work/w7-display-controls"
p=$repo/.venv/bin/python
for i in 5 4 3 2 1; do
 echo "v$i to v8"
 $p -u -B $work/v$i-v8.py || exit 1
done
cd $work/eg06-w25-dev
export PYTHONPATH="$PWD/src:$PWD:$work/eg06-w7-red:$work/eg06-w-red-b"
p=$repo/.venv/bin/python
$p -u -B $work/v7-v8-fill.py
```

- All eight v7 knowledge transitions passed for the escaped reviewer,
  scope, invisible delay and readable control, both as drafts and
  releases. Original receipts and idempotent release replays stayed
  available. The three ambiguous inputs failed a new release and a
  fresh import stayed blocked. The clear original could still publish.
- The v7 order driver passed three linked-title cases. A synthetic
  multiline location in free text was already incomplete under v7,
  so I used the original v2 location field from the review instead.
  Both the three escaped-location cases and the clean control passed.
  All three conditional-count transitions also passed. Existing
  signatures and original previews remained readable. Stale drafts
  could not be signed. Both queued and partially executed old jobs
  failed with VERSION_MISMATCH. The corrected replacements succeeded.
- The v6 cases passed. A v5 diagnostic needed its earlier display
  helper on PYTHONPATH. With that path restored,
  all 25 v1 to v5 cases passed.

From the linked prerequisite worktree, after reconciling the order
changes, I ran the following commands.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest \
  tests/integration/test_native_strings.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_date_visibility.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_chart_roles.py \
  tests/integration/test_native_order_policy.py \
  tests/browser/test_knowledge_diagnostics.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_authoring_cells.py \
  tests/integration/test_number_display.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input \
  tests/fixtures/anchors/knowledge --output $work/eg06-reference-v8 --publish && (cd $work/eg06-reference-v8 && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp $work/eg06-reference-v8/$f docs/examples/mica-knowledge/$f || exit 1; done
uv run --offline --frozen pytest \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_format.py \
  tests/unit/test_knowledge_visibility.py \
  tests/unit/test_knowledge_compiler.py \
  tests/unit/test_rules.py \
  tests/integration/test_knowledge_release.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_demo.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_entity_linking.py \
  tests/integration/test_native_intent.py -q --tb=short
uv run --offline --frozen pytest \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_worker_versions.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/browser/test_native_profiles_ui.py -q --tb=short
```

All 546 focused cases passed in 854.51 seconds with eight openpyxl
extension warnings. The regressions passed 667 cases in 293.37 seconds
with 13 warnings, then 31 integration and browser cases in 408.69
seconds. The draft, comparison reports and three local model captures
reproduced. A fresh local compile matched all three example files
byte for byte, including the verified snapshot checksum. Lint and
formatting passed for 279 files. W23–26 FIXED_AND_VERIFIED locally.
Independent acceptance pending.

Next obtain cumulative independent review and clear all outstanding
findings before the joint prerequisite gate.

### EG-01 H01–04 · Terminal evidence and scalar answers

2026-12-16. The [independent review](reviews/findings.md#eg-01--terminal-evidence-and-scalar-answers-on-8605f25)
of `a8ca331..8605f25` requested changes after 141 focused and three
browser passes. The reviewer confirmed G01–05 and obtained approved
synthetic exports with current terminal evidence against an exclusion.
The same review found two unanswerable disputes and an incorrect
overlap result. Keep all four as regression cases.

I reproduced the failures in a private archive of `8605f25`. The
commands below used the root interpreter, loopback PostgreSQL and
a separate schema for each service case.

```sh
cd "$work/eg01-h-dev"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_source_behavior.py tests/integration/test_scoped_claims.py -k "inactive_trigger or endpoint_detail or exclusion_of_a_wired" --show-capture=no
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_scoped_claims.py tests/integration/test_source_behavior_http.py -k "wired_device or unreachable" --show-capture=no
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_scalar_review.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_scoped_claims.py tests/integration/test_source_behavior_http.py tests/integration/test_native_scalar_review.py -k "wired_device or unreachable or actionable_correction" --show-capture=no
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_scalar_review.py tests/integration/test_scoped_claims.py -k 'three_native_rows or old_signature or (actionable_correction and connection)'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_preconditions.py::test_review_cannot_override_current_direction
```

The first two probes failed 17 and six times before repair. The
initial eight scalar cases had seven failures. After the changes
all 17 scope probes and all 25 combined scope and scalar probes
passed. The HTTP checks passed nine cases and the extensions passed
five. The corrected review direction suite passed all four cases.

`order-link-v6` now checks endpoint groups and explicit interfaces.
Only exact projections of the same cells can share a scalar answer.
A blank still needs a review even if the description offers a value.
The predicate comparison needs a reachable input before finding a
direct conflict. Keep earlier versions for historical replay.

Seven real upgrade probes used `757c75e` in a separate process
and the candidate worktree in the parent. The private test driver
ran the service on the same isolated schema before and after the
change. It covered unversioned v1 groups, v5 extended sheets and
a v1 call interface. Verify old inputs, drafts and signatures, block
partial replacement and sign-off, accept a full replacement once,
and require review under v6. All seven passed.

```sh
cd "$inputs_worktree"
export PYTHONPATH="$PWD/src:$PWD"
$p -Bu "$work/eg01-h-cross.py"
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/integration/test_native_scalar_review.py \
  tests/integration/test_scoped_claims.py \
  tests/unit/test_source_behavior.py \
  tests/integration/test_source_behavior_http.py \
  tests/unit/test_condition_overlap.py \
  tests/integration/test_description_scope.py \
  tests/integration/test_binding_placeholders.py \
  tests/integration/test_missing_fields_review.py \
  tests/integration/test_signal_edits.py \
  tests/integration/test_frame_review.py \
  tests/integration/test_connection_reviews.py \
  tests/integration/test_effective_signal_review.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_entity_linking.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_behavior.py \
  tests/unit/test_review_values.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_published_bindings.py \
  tests/integration/test_input_bindings.py \
  tests/integration/test_review_evidence.py \
  tests/integration/test_review_preconditions.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_retired_review.py \
  tests/integration/test_legacy_context.py \
  tests/browser/test_native_profiles_ui.py \
  tests/browser/test_position_review.py -q --tb=short
```

The focused suite passed all 278 cases in 1291.15 seconds. The
initial related run passed 310 and failed one old expectation in
`test_review_preconditions.py`. The Shelf light row declared
F-TAG absent. Under G02 that is a conflict for both functions.
Test both yes and no for each owner, the unchanged ledger after
rejection, and the same-direction success on a matching row.
The full related rerun passed all 312 cases in 758.22 seconds,
including real service and browser cases. Lint, formatting of 280
files, byte comparison and the whitespace check all passed.
H01–04 FIXED_AND_VERIFIED locally. Independent review pending.

Next re-review the full EG-01 changes and complete EG-06 W27–28
before the joint prerequisite gate.

### EG-06 W27–28 · Native tables and link colors

2026-12-16. The [independent review](reviews/findings.md#eg-06--native-table-and-link-visibility-on-757c75e)
of `8935b72..757c75e` confirmed two ways to approve or release
unreadable cells. The reviewer reported 286 passes, including reruns
with a disposable database and Chrome, and a 120 by 16 synthetic
sheet. Four table and two hyperlink probes failed the intended
visibility checks. The corresponding controls passed. I checked the
rendered examples and the native cell values.

A separate author worked in a disposable archive on W27. I reviewed
the table reader, its integration at both entry points and the tests,
then combined these changes with W28, affected range diagnostics and
the service and browser checks. The joint changes preserve both table
parts and link references for each sheet. A five-case Calc control
distinguished a named style from a default and stripe flags alone.
The table or hyperlink now has a specific remedy on the knowledge
page, checked on wide and mobile screenshots. The controls used
synthetic workbooks, a private office profile and isolated test schemas.

```sh
cd "$work/eg06-table-author"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider --basetemp="$PWD/temp-check" -q --tb=short tests/integration/test_native_tables.py
$p -B -m pytest -p no:cacheprovider --basetemp="$PWD/temp-check" -q --tb=short tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_strings.py \
  tests/unit/test_knowledge_visibility.py \
  tests/integration/test_authoring_cells.py -k 'not test_native_authority_rechecked_on_web_release'
cd $work/w9-display
soffice -env:UserInstallation=file://$PWD/office --headless --convert-to pdf --outdir . workbook.xlsx && pdftoppm -singlefile -r 92 -scale-to 910 -png workbook.pdf table-view && ls -lh table-view.png
cd "$work/eg06-w28-dev"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_link_colors.py -k 'not signature and not publish'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py \
  tests/browser/test_knowledge_diagnostics.py -k 'table_fill_can or styled_table'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py -k 'not signature and not publish'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_link_colors.py -k 'link_ink_follows or visited_ink'
cd $work/eg06-w28-dev && export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$work/w9-ui"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_link_colors.py \
  tests/browser/test_knowledge_diagnostics.py -k 'signature_requires_a_legible or publish_checks_the_review or hyperlink_ink or styled_table'
cd $work/eg06-w28-dev && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v8-v9.py
cd $work/eg06-w28-dev && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v8-v9-knowledge.py
```

The author reported 20 failing cases and two controls before repair,
then 53 passes plus 372 regression passes with five deselected,
one expected failure and 14 warnings. My initial link checks had
11 failures and six passes, then 17 passes. Before combining the
fixes, four of seven table checks failed. After combining them
70 reader tests and four link-state checks passed. One service
fixture reused a filename before upload. Uploading the first version
before editing it fixed that control. All 12 service and UI checks
then passed. Seven order and eight knowledge upgrade runs on the
same database across v8 and v9 retained old receipts, caught stale
work and distinguished clean, linked and styled replacements.

In the linked application checkout with the marked database and
browser configured, I ran these checks. Each compile used a new
local directory.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/integration/test_native_link_colors.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_date_visibility.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_chart_roles.py \
  tests/integration/test_native_order_policy.py \
  tests/browser/test_knowledge_diagnostics.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_authoring_cells.py \
  tests/integration/test_number_display.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output $work/eg06-reference-v9 --publish && (cd $work/eg06-reference-v9 && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp $work/eg06-reference-v9/$f docs/examples/mica-knowledge/$f || exit 1; done
uv run --offline --frozen pytest tests/integration/test_native_order_markers.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_format.py \
  tests/unit/test_knowledge_visibility.py \
  tests/unit/test_knowledge_compiler.py \
  tests/unit/test_rules.py \
  tests/integration/test_knowledge_release.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_demo.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_entity_linking.py \
  tests/integration/test_native_intent.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_workbook_policy.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_worker_versions.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/browser/test_native_profiles_ui.py -q --tb=short
```

The first focused run had 631 passes and one old version expectation.
I reproduced it alone, transferred the missing version assertion,
repeated the case and reran the whole group. All 632 passed in 622.06
seconds with eight extension warnings. The regressions passed 667
cases in 219.99 seconds with 13 warnings and 31 service and browser
cases in 170.12 seconds. The native draft, paired cases, signed scores
and three model captures reproduced. The new snapshot, digest and
issues matched the example byte for byte. Lint and format checks
passed on 283 files. W27 and W28 are FIXED_AND_VERIFIED locally.

Next obtain independent cumulative review and resolve the separate
applicability and correction findings before the joint gate.

### EG-01 I01–04 · Negative claims and native blank fields

2026-12-16. Independent [review of 3c3d6cc](reviews/findings.md#eg-01--negative-claims-and-native-blank-fields-on-3c3d6cc)
requested changes. The reviewer ran 130 tests in 616.50 seconds,
checked 1,400 predicate combinations and demonstrated a signed and
reopened order with both `F-LAMP ABSENT` and `PULSE.1`. Three HTTP
probes failed in 90.05 seconds and a fourth in 27.48 seconds.
They also isolated an activated dependency, a hard rule and a
partially covered signed schedule.

On a synthetic copy of the candidate code, add focused cases before
each correction. Here `$repo` is the primary checkout, `$work` its private
`runtime/m4-local` directory. Use the isolated PostgreSQL test service
with a fresh schema per case and the local Chrome binary.

```sh
cd "$work/eg01-i-dev"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_scalar_review.py \
  tests/integration/test_missing_fields_review.py -k 'corroborating_text or whitespace_uses'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_scalar_review.py -k 'actionable_correction and space'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py -k 'not service'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py -k 'lamp_exclusion or metadata or required_participant'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py -k 'inactive_negative or two_trim or legacy_participant'
cd $work/eg01-i-dev && export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$work/i-ui"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_negative_activation_ui.py \
  tests/integration/test_negative_activation.py -k "service or contradictory_demand"
```

Whitespace initially failed in 12 of 14 field cases and both
service probes. All 14 and an expanded 19 passed after keeping
the literal cell and settling its own answer. Negative demand failed
11 of 14 cases and a real approval probe. Two iterations exposed
three further failures in nine controls and one in four additional
scope checks. A signed false row plus a second negative row without
its own policy still left the function undetermined. Include both
when deriving the reader version. All 25 non-service cases passed.
Where both a template and a rule require the participant, check
both sources instead of requiring a single issue. The service also
refused the conflicting preview, before the write. Both returned
409 without changing the parent. The browser initially offered an
impossible demand answer. After routing the reviewer to sources,
the three service and one browser checks passed in 85.17 seconds.
Inspected `demand-conflict.png` and its mobile counterpart in
`$work/i-ui` and checked the link back to the original files.

The following checks run from the linked input branch, with the
15 implementation and test files compared byte for byte to the
probe copy. The upgrade driver first uses a separate process on
the v6 reader archived from `9b6f53b` with synthetic fixture helpers,
then opens the same database from the proposed build.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/integration/test_negative_activation.py \
  tests/browser/test_negative_activation_ui.py \
  tests/integration/test_native_scalar_review.py \
  tests/integration/test_scoped_claims.py \
  tests/unit/test_source_behavior.py \
  tests/integration/test_source_behavior_http.py \
  tests/unit/test_condition_overlap.py \
  tests/integration/test_description_scope.py \
  tests/integration/test_binding_placeholders.py \
  tests/integration/test_missing_fields_review.py \
  tests/integration/test_signal_edits.py \
  tests/integration/test_frame_review.py \
  tests/integration/test_connection_reviews.py \
  tests/integration/test_effective_signal_review.py -q --tb=short
uv run --offline --frozen pytest tests/unit/test_composition.py \
  tests/unit/test_planner.py \
  tests/integration/test_review_service.py \
  tests/integration/test_review_http.py \
  tests/browser/test_other_review_paths.py \
  tests/unit/test_entity_linking.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_behavior.py \
  tests/unit/test_review_values.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_published_bindings.py \
  tests/integration/test_input_bindings.py \
  tests/integration/test_review_evidence.py \
  tests/integration/test_review_preconditions.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_retired_review.py \
  tests/integration/test_legacy_context.py \
  tests/browser/test_native_profiles_ui.py \
  tests/browser/test_position_review.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/acceptance/test_interlock.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
cd $inputs && export PYTHONPATH="$PWD/src:$PWD"
$inputs/.venv/bin/python -Bu $work/eg01-i-cross.py
```

The first linked run passed 324 focused tests in 1,356.13 seconds.
The initial nine v6-to-v7 migrations passed. 405 further tests passed in
1,073.14 seconds. The next command exited 4 before collecting
tests because `test_interlock.py` belongs to T15. I reran
the existing targets below. The extra file stays in the T15
and combined branch checks. Lint, format and diff checks passed.

A combined rehearsal exposed one additional issue, I05. The row
`Route tag` plus `FUNCTION F-LEVEL ABSENT` added a false missing
context to the two genuine disputes. The catalog instance was
known but its comparison family was absent. I retained that
family without treating the conflicting declaration as a positive
demand or assigning the row a resolved owner for scoring. Both
ABSENT and REQUIRED failed on each of the three policies before
the change. The six tests passed in 15.18 seconds afterwards.

```sh
cd "$work/eg01-i-dev"
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_scoped_claims.py -k disputed_row_keeps_native_family
cd "$inputs"
unset PYTHONPATH
uv run --offline --frozen pytest tests/integration/test_scoped_claims.py \
  tests/unit/test_retrieval.py \
  tests/unit/test_planner.py \
  tests/acceptance/test_m1_pipeline.py \
  tests/integration/test_native_demo.py -q --tb=short
uv run --offline --frozen pytest tests/acceptance/test_m1_pipeline.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/integration/test_model_comparison_report.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
cd $inputs && export PYTHONPATH="$PWD/src:$PWD"
$inputs/.venv/bin/python -Bu $work/eg01-i-cross.py
```

In the linked worktree 193 tests passed in 305.53 seconds and
the corrected regression command passed 181 in 147.73 seconds.
The native draft and paired summary reproduced. The three M2
records and deterministic controls passed. The nine v6-to-v7
transitions passed again. I01–05 are FIXED_AND_VERIFIED locally.
Independent acceptance is pending.

Next rerun independent review of the complete EG-01 repair and
resolve the outstanding EG-06 review before the joint gate.

### EG-06 W29 · Conditional text on the original background

2026-12-16. Independent [review of 9b6f53b](reviews/findings.md#eg-06--conditional-text-over-an-inherited-fill-on-9b6f53b)
requested changes. The reviewer ran 90 focused and nine browser,
older-reader and history cases. The independent verification
probe reported six failures and five passes. A conditional
foreground alone could conceal a readable value after the writer
omitted a default paint. Both a roof location and a count of two
could be signed. A rule status and a zero attribute could be
published. Strict selection reads also accepted unreadable choices.

I checked the saved originals against the isolated Calc examples.
The two 16-row controls contain 160 data cells. The new check marked
all 35 conditionally obscured and 40 statically obscured fields.
It also marked five other fields in the same conditional row. A
white background with no saved solid foreground remained legible
in this viewer but has another possible black background. Keep
that uncertainty for review. This conservative visibility check cannot predict every renderer
or glyph.

```sh
cd "$work/eg06-w10-dev"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_conditional_ink.py -k 'not checked_at'
cd $work/eg06-w10-dev && export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$work/w10-ui"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_conditional_ink.py \
  tests/browser/test_knowledge_diagnostics.py -k 'checked_at or conditional_ink'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_conditional_ink.py -k signed_choices
cd $work/eg06-w10-dev && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v9-v10.py && $repo/.venv/bin/python -Bu $work/v9-v10-knowledge.py
```

The native tests had 19 failures and 18 passes before the repair.
All 37 passed afterwards. Two of the first 44 cases stopped at the
old helper's complete-import assertion. The HTTP fixture now uploads
and starts a run directly, checks WAITING_REVIEW and tests the
refused signature and original address. The full 44 passed in 72.76
seconds. Six additional submitted and historical selection tests
passed in 5.49 seconds. I inspected the desktop and mobile captures
under `$work/w10-ui`. Both identify `Rules!O2` and give an actionable
color correction before reimport.

The separate v9 and v10 processes shared an isolated schema per
upgrade. Seven order and eight knowledge trials passed. They covered
signed and draft evidence, both unfinished states, clean originals,
new approval attempts, old releases and explicit and rich-text controls.
Previous receipts remained readable. Unfinished attempts stopped at
the version boundary. Rechecks of obscured originals blocked.

From a clean archive with the combined input changes, run the
following with local synthetic PostgreSQL schemas and Chrome.
Compare all 21 implementation and test files with the linked
candidate before committing.

```sh
set -e
cd $work/eg06-w10-joint
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider tests/integration/test_conditional_ink.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_date_visibility.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_chart_roles.py \
  tests/integration/test_native_order_policy.py \
  tests/browser/test_knowledge_diagnostics.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_authoring_cells.py \
  tests/integration/test_number_display.py -q --tb=short
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider tests/integration/test_native_order_markers.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_format.py \
  tests/unit/test_knowledge_visibility.py \
  tests/unit/test_knowledge_compiler.py \
  tests/unit/test_rules.py \
  tests/integration/test_knowledge_release.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_demo.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_entity_linking.py \
  tests/integration/test_native_intent.py -q --tb=short
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider tests/integration/test_workbook_policy.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_worker_versions.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/browser/test_native_profiles_ui.py -q --tb=short
```

The combined archive contained all five files in this change
and the sixteen EG-01 files, including I05. 682 focused tests
passed in 814.98 seconds with eight warnings. Another 667 passed
in 196.81 seconds with thirteen warnings. The openpyxl warnings
refer to ignored conditional formatting extensions. The reader
checks the original parts independently. The 31 PostgreSQL, HTTP,
worker and browser tests passed in 251.52 seconds.

```sh
cd "$inputs"
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen python -m scripts.check_artifacts && uv run --offline --frozen busconfig knowledge compile --input tests/fixtures/anchors/knowledge --output $work/eg06-reference-v10 --publish && (cd $work/eg06-reference-v10 && shasum -a 256 -c snapshot.sha256) && for f in snapshot.json snapshot.sha256 issues.json; do cmp $work/eg06-reference-v10/$f docs/examples/mica-knowledge/$f || exit 1; done
cd $inputs && export PYTHONPATH="$PWD/src:$PWD"
$inputs/.venv/bin/python -Bu $work/v9-v10.py && $inputs/.venv/bin/python -Bu $work/v9-v10-knowledge.py
```

The linked files matched the combined rehearsal. Ruff passed and
286 files were formatted. The old paired artifacts and three M2
captures verified. The independently compiled knowledge snapshot
`sha256:aee46323567681d062a860dff5686fe4f05e731adf41eb1dc7b8f90960ec764a`
and both sidecars matched the repository examples.

Seven order checks and eight knowledge checks passed across the
v9/v10 upgrade. Existing approvals and releases remained readable.
Old queued work stopped on version mismatch. New intake blocked
the two obscured cases, retained both legible controls and allowed
clean inputs to complete. W29 is FIXED_AND_VERIFIED locally.
Independent acceptance is pending.

Next obtain an independent cumulative review before joint verification.

### EG-01 J02 · Reopen exports with an unassigned instance

2026-12-16. [Independent review](reviews/findings.md#eg-01--native-ownership-and-exports-on-e0ace95)
requested changes on `a8ca331..e0ace95`. The reviewer observed a
failed approved job, including a blank label and an unknown label in
logic!A5. The declaration in B5 requires F-LEVEL. I reproduced both
failures at the first draft export. The named control passed.
A null owner is not a function. Skip it when indexing instances,
leaving the declaration and its evidence intact. There is no change
to successful rows, serialized columns, policy or workbook version.

```sh
cd "$work/eg01-j-dev"
export PYTHONPATH="$PWD/src:$PWD"
"$repo/.venv/bin/python" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_declared_export.py
cd "$work/eg01-j-export"
export PYTHONPATH="$PWD/src:$PWD"
"$repo/.venv/bin/python" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_declared_export.py
```

Isolated archives of `2421d70`, local PostgreSQL and synthetic
documents only. Two failed, one passed in 54.88 seconds, then
all three passed in 88.84 seconds. In the linked repair checkout
I checked both files against the second archive and ran

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/integration/test_declared_export.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_workbook_export.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_worker.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_limits.py \
  tests/acceptance/test_workbook_examples.py -q --tb=short
```

Lint, format (287 files) and whitespace passed. Three focused
cases passed in 106.02 seconds and 43 export regressions in
618.05 seconds. The HTTP client downloaded both labels for all
three instances as viewer. Each reopened file retained LEVEL-A.1,
the original B5 declaration and its evidence key. J02 is locally
verified. Next address J01 and J03–05, improve guidance on partial
updates and repeat independent review before integration.

### EG-06 V10-N1 · Recover a rejected partial upload

2026-12-16. [Independent v10 review](reviews/findings.md#eg-06--package-v10-at-2421d70)
approved `8935b72..2421d70` with one recovery suggestion after
157 checks. The reviewer used an isolated archive, a local PostgreSQL
schema, Chromium and Calc, including `tests/test_eg06_independent.py`,
`tests/test_policy_upgrade_eg06.py`, `evidence_batch.py`,
`soffice --headless --convert-to pdf` and `pdftoppm`.

I kept the refusal when replay differs and made the recovery step
explicit on the decision, run and upload screens. The first test
used a prohibited template, which correctly failed with
`INVALID_DOCUMENT` before the ledger comparison. A changed alias
registry isolated the intended HTTP 409 with valid workbook bytes.

```sh
cd "$work/eg06-recovery"
export PYTHONPATH="$PWD/src:$PWD"
"$repo/.venv/bin/python" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_workbook_policy_ui.py -k partial_update
"$repo/.venv/bin/python" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_workbook_policy_ui.py
```

The new case failed on missing instructions in 16.19 seconds.
After the change all four passed in 46.70 seconds. In the linked
repair checkout, with the same local database and new test schemas,
I checked the files against the archive and ran

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/browser/test_workbook_policy_ui.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_workbook_policy.py \
  tests/browser/test_receipt_recovery.py \
  tests/browser/test_receipt_guidance.py -q --tb=short
```

Lint, format (287 files) and whitespace passed. Four browser
cases passed in 40.27 seconds. All 17 related policy and recovery
regressions passed in 172.10 seconds.
The second submission created IN-2 and kept IN-1 readable after
the failed partial upload left generation 1 unchanged. The user
can still contact an administrator if a full upload fails.
Next verify J01 and J03–05 and include V10-N1 in joint review.

### EG-01 J01 and J03–05 · Original row ownership

2026-12-16. See [the independent findings](reviews/findings.md#eg-01--native-ownership-and-exports-on-e0ace95).
I reproduced all four on the reviewed behavior using a synthetic
archive of `2421d70`. The reviewer demonstrated acceptance of
a contradictory application after a derived attribute overwrote
the native label in the coverage test. I also compiled a release
with a display-only Component field. Its snapshot was
`sha256:dbdde5da458a4ac911dc26fba3c58c1a8634505f6af1161ae37f5787b397dc9c`.
Before the fix a signed lamp absence could coexist with a verified
joint selection. Normal execution now returns a dependency conflict
and rejects approval.

- J01 and J03. Contradictory v2 labels and declarations produced
  six initial failures. Declare the dispute for both catalog owners
  and show the original opposing block without moving its requirement.
  Verify the API response and that neither answer advances the input.
- J04. Check the complete set of original owners before filtering
  by catalog membership. A mixed row keeps its native family for
  preparation. It cannot confer an exact hit. Exercise row, hybrid
  and function discovery with F-WATER in either position.
- J05. Identify a schedule row by its original column and profile,
  independent of derived fields. Exercise an actual knowledge
  compilation, hard rule on and off, composition, proposal and
  an attempted manual selection. Preserve old signatures.

```sh
cd "$work/eg01-j-dev"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_extended_demands.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py -k required_participant_retains
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_owner_authority.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_extended_demands.py tests/integration/test_negative_activation.py -k 'original_owners or derived_component'
```

In the second batch of 20 owner cases, 16 failed and four passed.
After the correction all 22 local and four HTTP cases passed.
Four of ten activation cases failed and the published-library case
failed separately. All eleven then passed in 59.78 seconds.
With both activation branches and all ranking policies covered,
the old reader in `eg01-j-export` failed 13 of 14 comparisons.
The new reader passed all 14 in 19.43 seconds.

In the repair checkout following `09c728c` and `c69a145`, I compared
the source and test files with the scratch copies. Local PostgreSQL
and Chromium used isolated synthetic inputs.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/integration/test_extended_demands.py \
  tests/integration/test_negative_activation.py \
  tests/integration/test_native_owner_authority.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_description_scope.py \
  tests/integration/test_scoped_claims.py \
  tests/integration/test_native_scalar_review.py \
  tests/integration/test_binding_placeholders.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_unassigned_rows.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_review_approval.py \
  tests/integration/test_declared_export.py \
  tests/unit/test_entity_linking.py \
  tests/unit/test_order_interpretation.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_planner.py \
  tests/unit/test_retrieval.py \
  tests/browser/test_native_profiles_ui.py \
  tests/browser/test_negative_activation_ui.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
export PYTHONPATH="$PWD/src:$PWD"
"$repo/.venv/bin/python" -Bu "$work/eg01-j-cross-linked.py"
```

Lint, format (289 files) and whitespace passed. The 62 focused
checks passed in 216.23 seconds. The first expanded run had two
failures and 385 passes in 1104.28 seconds. The artifact check
did not run until the repeat.

The larger regression exposed two cases in `test_native_profiles.py`.
One expected the former single row dispute. I retained its exact
two-cell check and required the same references in both owner
issues. The other was a real false conflict. A text marker such
as UNKNOWN matched the lexical grammar of a function ID. Exclude
the placeholder when reading identity under v8. Preserve its
original cell, incomplete status and any independent declaration.
The upper- and mixed-case examples both failed before repair.
All 31 targeted ownership cases passed in 31.77 seconds after it.
An extra HTTP check with a declaration and an unmapped zero on
the same source row passed in 27.44 seconds. Approval remained
blocked. The draft retained distinct F-LEVEL coverage and an
unassigned residual.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest tests/integration/test_native_profiles.py \
  tests/integration/test_extended_demands.py -k 'conflicting_description or incomplete_identity or explicit_function_dispute or original_owners or both_owners or repeated_unknown' -q --tb=short
uv run --offline --frozen pytest tests/integration/test_declared_export.py -k unmapped_facts -q --tb=short
uv run --offline --frozen pytest tests/integration/test_extended_demands.py \
  tests/integration/test_negative_activation.py \
  tests/integration/test_native_owner_authority.py -q --tb=short
uv run --offline --frozen pytest tests/integration/test_native_profiles.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_declared_export.py \
  tests/unit/test_entity_linking.py \
  tests/unit/test_retrieval.py -q --tb=short
uv run --offline --frozen python -m scripts.check_artifacts
```

After J06 the 31 targeted checks passed in 22.01 seconds, the
extra export in 23.04 seconds and all 62 focused checks in 199.09
seconds. The 150 affected profile, migration, export and retrieval
checks passed in 243.96 seconds. Lint, format, whitespace and
offline artifact reproduction passed. I also reran the seven
migration checks below against this final source.

A local two-process migration harness used `2421d70` as the old reader.
Seven cases passed, using fresh schemas and file stores. Both an
unmarked schedule with a derived Component and a normal v7 order
each covered an unsigned decision, a signed decision and a pending
first run. The seventh had a current F-TAG and F-LEVEL conflict.
The first rehearsal expected the replay error even for an already
blocked report. I verified the earlier `APPROVAL_BLOCKED` check,
corrected the expectation, repeated the case and ran all seven in
the linked checkout. No product change was needed for that error.

The new process kept prior snapshots, upload receipts, validation
hashes and signed replies intact. A partial replacement failed.
Submitting all originals created one new v8 generation even on
retry. The former lamp case stopped with DEPENDENCY_CONFLICT and
the mixed case retained both SOURCE_CONFLICT targets. Each clean
reimport remained eligible. J01–06 are FIXED_AND_VERIFIED locally.
Next obtain independent cumulative and joint review and run the
complete regression before integration.

### EG-01 K01–K03-R · Original claims and upgrades

2026-12-16. See [the two reviews of 7de6d37](reviews/findings.md#eg-01--original-claims-and-upgrade-checks-on-7de6d37).
The mixed label and dedicated ID reached a signed, downloadable
workbook. The second reviewer also checked the generated anchors,
reproduced the demo and individual E01 example and inspected real
spreadsheet displays. On the joint baseline all seven independent
failure probes exposed a problem. The reviewer passed 40 related
source, ownership and export cases, the browser recovery case and
34 checks on telemetry, restart and rules.

I archived `7de6d37` in the private scratch area. All service tests
used the local PostgreSQL fixture, with a separate schema per test.
The first commands below give the focused cases, including the
filters used to select the initial failing calls.

```sh
cd "$work/eg01-k"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_missing_fields_review.py -k matching_exclusion
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_missing_fields_review.py -k signed_and_reviewed
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_function_labels.py -k 'not signed_negative'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_function_labels.py -k signed_negative
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_function_labels.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_policy_intake.py -k 'reinterpret_same_inventory or rebind_after_old_demand'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_policy_intake.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/integration/test_workflow_consistency.py \
  tests/integration/test_missing_fields_review.py -k 'prior_alias_refresh or partial_update_explains or same_inputs_do_not or matching_exclusion or signed_and_reviewed'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_policy_intake.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/integration/test_workflow_consistency.py \
  tests/integration/test_missing_fields_review.py -k 'prior_alias_refresh or replace_rename'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_policy_intake.py -k prior_alias_refresh
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_missing_fields_review.py \
  tests/integration/test_native_scalar_review.py \
  tests/integration/test_description_scope.py \
  tests/integration/test_binding_placeholders.py \
  tests/integration/test_scoped_claims.py \
  tests/integration/test_function_labels.py \
  tests/integration/test_link_policy_intake.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/integration/test_workflow_consistency.py \
  tests/integration/test_retired_review.py \
  tests/integration/test_legacy_context.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_connection_reviews.py \
  tests/integration/test_extended_demands.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_review_evidence.py \
  tests/integration/test_negative_activation.py \
  tests/integration/test_native_owner_authority.py \
  tests/integration/test_frame_review.py
```

- K01 initially returned 409 in 35.31 s. After the change the
  approval and retries passed in 48.48 s. Four additional source
  combinations passed in 9.74 s.
- K02 produced 13 failures and six passes without HTTP. The
  signature test also failed. All 20 passed in 53.55 s after
  comparing the owners before filtering. Origin labels, active
  fields, residuals, false, unknown and unavailable data stay distinct.
- The two alias cases failed. With the rebind case three failed in
  45.36 s and then three passed in 47.07 s. The expanded tests
  had two failures and eleven passes in 187.45 s. Restoring only
  the display names left the wrong derived snapshot ID on rename.
  Recomputing it restored the 409. The prior-signature fixture
  itself had an uncovered requirement. I used a fully covered
  signed order with the old registry bound in both readers.
  That case passed in 20.75 s.
- The 20-file regression passed 416 cases in 2,078.09 s and
  failed only the older frame assertion below.

An existing test assumed a frame correction left exactly the raw
row dispute. The original assertion now failed in 9.21 s. In a
second copy I checked for all three unchanged blockers, including
F-LEVEL and F-TAG, and checked the exact unresolved IDs. Eight
frame cases passed in 13.82 s before running the HTTP case.

```sh
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_frame_review.py::test_review_does_not_clear_an_unrelated_conflict_on_the_same_row
cd "$work/eg01-k2"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_frame_review.py -k 'not http'
```

The full verification at `7de6d37` was still reading that checkout.
I continued the same fix on a local descendant so those checks
could finish on the old bytes. The new checkout used CPython 3.12.1
and the same locked offline cache.

```sh
cd "$repo"
git worktree add -b codex/fix-input-policy-upgrade "$replay" 7de6d37d3cfb27ae56ebdadd2a3287e0f8f3cfbd
cd "$replay"
unset PYTHONPATH
uv sync --locked --offline
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_function_labels.py \
  tests/integration/test_frame_review.py \
  tests/integration/test_link_policy_intake.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/integration/test_workflow_consistency.py \
  tests/integration/test_missing_fields_review.py -k "function_label or native_frame or frame_review or prior_alias_refresh or reinterpret_same_inventory or rebind_after_old_demand or partial_update_explains or same_inputs_do_not or matching_exclusion or signed_and_reviewed"
```

All 45 selected tests passed in 375.82 s with 54 deselected.
This included the strengthened frame test and its HTTP companion.
Ruff checks, formatting for 290 files and the diff check passed.

For the version check I ran a disposable two-process harness
on seven separate database schemas. The old process imported
the original synthetic workbooks with `order-link-v8` at
`7de6d37`. The second process reopened the same files and state.
I verified that each process imported its own checkout.

```sh
cd $work/eg01-k && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/eg01-k-cross.py
```

All seven upgrades passed. Each of two inputs exercised an unrun,
draft and signed order. A third input started with a blocked
mismatch. The old receipts, validation hashes and signed replies
survived. The contradictory sources failed approval after the
complete refresh. The clean source could still be approved.

The original claims, source and label repairs are locally verified.
The next step is to apply the workbook correction, exercise both
upgrades on the combined tree and repeat the independent reviews.
Keep T15 unregistered until those checks and integration pass.

### EG-06 W30 · Saved color sources

2026-12-16. See [W30](reviews/findings.md#eg-06--conflicting-saved-colors-at-7de6d37).
The independent reviewer confirmed two false approvals and two
incorrect releases on synthetic inputs. I reviewed the worker's
five-file change against `7de6d37` and checked the SHA-256 digest of
each file before transfer. The author used this isolated archive
and its own synthetic workbooks. These are the focused and adjacent
commands, with no database or external viewer involved.

```sh
cd "$work/eg06-w30"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo"/.venv/bin/python
r="$repo"/.venv/bin/ruff
"$p" -B -m pytest -p no:cacheprovider --basetemp="$PWD/check-w30" -q --tb=short \
  tests/integration/test_competing_colors.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity -k 'not service'
"$p" -B -m pytest -p no:cacheprovider --basetemp="$PWD/check-w30" -q --tb=short \
  tests/integration/test_competing_colors.py -k 'paint_sources or style_indexes or both_orders or end_of_review'
"$p" -B -m pytest -p no:cacheprovider --basetemp="$PWD/check-w30" -q --tb=short \
  tests/integration/test_competing_colors.py -k 'static_pattern_requires or unused_static_paints'
"$p" -B -m pytest -p no:cacheprovider --basetemp="$PWD/check-w30" -q --tb=short \
  tests/integration/test_conditional_ink.py tests/integration/test_conditional_fill.py \
  tests/integration/test_native_link_colors.py tests/integration/test_visible_values.py \
  tests/integration/test_number_display.py::test_saved_tint_can_hide_a_value_or_its_last_characters \
  tests/integration/test_xlsx_parts.py::test_literal_colors_need_no_theme \
  tests/integration/test_native_format.py::test_authoring_style_without_a_reference_does_not_block_publication \
  -k 'not checked_at and not original_delay_must and not signature_requires_a_legible and not publish_checks_the_review_status'
```

After fixing fixture setup 35 failed and nine passed. The first
repair passed all 44. Additional style and rich-run cases left nine
failures and 16 passes before the fix. Six of twelve static controls
identified a remaining ambiguity on an unused field. On the final
candidate 76 focused cases passed in 18.37 s, with two deferred
service cases. All 178 selected adjacent checks passed in 61.97 s.
The warnings concern an editable reader dropping x14 formatting.
The caller checks the native XML. Separate author probes blocked
duplicates on Rules!O2 and ConfigAttributes!G6. A single unused
indexed background succeeded on both.

I ran the service cases against real local PostgreSQL, then ran
two disposable upgrade probes using the earlier process on an
unchanged `7de6d37` and v11 on the worker copy. Each case used
a separate test schema and store.

```sh
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_competing_colors.py \
  tests/integration/test_native_order_policy.py -k 'test_service_ or duplicate-font or duplicate-fill'
cd $work/eg06-w30 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v10-v11-knowledge.py
cd $work/eg06-w30 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v10-v11.py
```

All 16 selected tests passed in 58.03 s. Six knowledge upgrades
passed. Draft and released inputs preserved the old receipts.
New imports rejected both hidden versions of the review status
with PARSE_INCOMPLETE. Existing valid inputs were still releasable.
Seven order upgrades passed. Committed signatures remained readable
and exactly replayable. New signature attempts returned
WORKBOOK_POLICY_CHANGED. Resuming either pending stage stopped
with VERSION_MISMATCH. Fresh runs on the ambiguous inputs stopped
on the workbook policy. Each corrected upload produced an
approvable revision, as did the unchanged readable control.

The existing joint review probe for the v2 Location cell stopped
at the helper's former `preview.complete` assumption after the fix.
In the combined copy its unedited mixed-owner and both knowledge
checks passed. Both order probes failed inside that helper before
checking the signature. I left the probe untouched and wrote an
additional service test on logic!D4. It exercises the actual POST
for an incomplete draft as well as the readable, signed control.

```sh
cd "$work/joint-upgrade"
export PYTHONPATH="$PWD/src:$PWD"
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/probe_joint.py -k 'competing or literal_label' -s
cd "$work/w30-signature-red"
export PYTHONPATH="$PWD/src:$PWD"
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_competing_colors.py -k original_location_before_signature
cd "$work/joint-upgrade"
export PYTHONPATH="$PWD/src:$PWD"
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_competing_colors.py -k original_location_before_signature
```

On the old commit two failed and the readable control passed in
45.39 s. All three passed on the combined implementation in 54.36 s.
Both affected orders retained the location text and unresolved
locator, waited for review and returned HTTP 409 on signature.
The control returned the original validation hash on approval.

On the combined branch I repeated the checks with the owner and
replay changes.

```sh
cd "$replay"
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_competing_colors.py \
  tests/integration/test_native_order_policy.py
uv run --offline --frozen pytest -q --tb=short tests/integration/test_conditional_ink.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_number_display.py \
  tests/unit/test_knowledge_visibility.py
uv run --offline --frozen python -m scripts.check_artifacts
```

All 115 focused tests passed in 610.98 s. Six warnings came from
openpyxl dropping conditional extensions in its editable view.
The native checks still read the original XML. All 466 related tests passed in 374.30 s with two more warnings
of the same kind. The artifact checker reproduced the draft, paired
scores and summaries and checked the three model observations and
offline controls.
Ruff, formatting on 291 files and the diff check passed.

I ran all three upgrade probes again using the linked checkout for
the new process, with a separate store and schema per case.

```sh
cd "$replay"
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/eg01-k-cross.py &&
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v10-v11-knowledge.py &&
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v10-v11.py
```

All 20 passed. The first seven covered order-link v8 to v9.
The next six used knowledge drafts and published releases, where
the new parser kept the previous import receipts and allowed
only the clean knowledge control to be published again.
In seven package v10 to v11 order tests, old signed decisions
remained historical evidence, unsigned decisions with ambiguous
colors returned `WORKBOOK_POLICY_CHANGED`, and queued and partly
processed jobs stopped with `VERSION_MISMATCH`. After replacing
both ambiguous workbooks in their respective runs, fresh jobs
succeeded. Unchanged readable originals still ran successfully.

I also examined the joint reviewer's stored LibreOffice renderings.
In one logic workbook, D4 looks empty on a white background.
In the other the cell is solid black. The two corresponding Rules
sheets hide the first review status, while the original displays
CONFIRMED. I used those original workbook bytes again, without
saving them through a spreadsheet reader. Their SHA-256 prefixes
are `7b7cdf5e`, `e06f2810`, `5d8da2d8` and `7c28acb3`. The control
was byte-identical to the anchor's reviewed experience workbook.

```sh
cd "$work/replay-w30-visual"
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/probe_visual.py -s
```

The private probe reused the service tests with the saved inputs
in place of fixture construction. Five passed in 51.75 s. Both D4
values retained `roof` as unresolved evidence with a refused
signature. Both Rules!O2 imports failed publication. The clean
control passed in its own disposable schema. The corresponding
fixture builders and checks are in `test_competing_colors.py`.

W30 is locally verified. Next check the combined candidate
independently and run the complete local regression. Do not
register the T15 experiment until the source gate closes.

### EG-05 · Reconcile decision eligibility and advice counts

2026-12-16. A separate documentation audit at `6643288` found that
the rehearsal notes confused scripted proposal status with eligibility
for approval. I checked the original 18 offline observations against
all 27 [M2 records](../evals/reports/m2/records.json). The command
below reads the original rehearsal folder and the committed capture.

```sh
python3 -B - "$work/eg05-cli.JXHGizFL/runtime/model-controls" evals/reports/m2 <<'PY'
import json, sys
from collections import Counter
from pathlib import Path
for root in map(Path, sys.argv[1:]):
    data=json.loads((root/"records.json").read_bytes())
    print(root.name,len(data))
    for mode in sorted({r["mode"] for r in data}):
        rows=[r for r in data if r["mode"]==mode]
        print(mode, [r["case"] for r in rows if r["decision"]["eligible"]],Counter(r["validity"] for r in rows), sum(r["telemetry"]["calls"] for r in rows))
        assert len(rows)==9 and [r["case"] for r in rows if r["decision"]["eligible"]]==["complete"]
        assert sum(r["telemetry"]["calls"] for r in rows)==(0 if mode=="disabled" else 7)
        if mode=="fake":
            assert Counter(r["validity"] for r in rows)=={"VALID":7,"BLOCKED":2}
PY
```

Only `complete` was eligible in each arm. All nine decisions were
unchanged. The scripted client had seven valid responses and two
blocked requests. The disabled arm made zero calls. In the separate
M2 live arm all seven dispatched replies were invalid or incomplete
and two requests were blocked. There was no measured live benefit.
I corrected the rehearsal notes, preserving all measured records.
The audit also found a missing distinction in the design. With a
changed registry, the same bytes can require a complete new import.
I checked the source form, the partial update alert and the signed
order recovery tests against the service contract. They are covered
by `prior_alias_refresh`, `reinterpret_same_inventory` and
`partial_update_explains` in the [45-test replay](#eg-01-k01k03-r--original-claims-and-upgrades).
The same reviewer flagged an incompatible served name in the plan.
I reproduced the failure offline and checked the loopback, server
identity, template, context, tokenizer and launcher cases.

```sh
uv run --offline --frozen python - <<'PY'
from busconfig.models.client import ModelClient, ModelFailure
from busconfig.settings import Settings
try:
    ModelClient(Settings(model_mode="http", model_name="busconfig-qwen",
                         model_base_url="http://127.0.0.1:8001/v1"))
except ModelFailure as failure:
    assert failure.code=="ENDPOINT_UNSUPPORTED"
    print(failure.code)
else:
    raise AssertionError("Unexpected backend accepted")
PY
uv run --offline --frozen pytest -q tests/integration/test_model_adapter.py -k 'endpoint_drift or only_explicit_loopback or launcher_refuses'
```

The constructor returned `ENDPOINT_UNSUPPORTED` before dispatch.
All 12 selected controls passed in 2.28 s with 30 deselected. Use
the [tested local service](model-endpoint.md#reproduce-the-local-endpoint)
for model experiments. Repeat the guide checks during joint review.

### M3 · Repeat the migration and export checks on 452cc2a

2026-12-16. The original post-integration ledger gives a 29-test
total without the command details. I ran a fresh broader check
in a clean archive of the same local main. This supplements the
historical count. It does not reconstruct that earlier command.
The database fixtures used temporary schemas in the dedicated
PostgreSQL environment and browser checks used local Chromium.

```sh
set -eo pipefail
test "$(git rev-parse main)" = "452cc2a5ee7c019894a19951d3fcc38e4274b442"
mkdir $work/m3-evidence-repeat-452cc2a
git archive 452cc2a5ee7c019894a19951d3fcc38e4274b442 -- . ':!tests/training_set' ':!docs/.DS_Store' | tar -x -f - -C $work/m3-evidence-repeat-452cc2a
cd $work/m3-evidence-repeat-452cc2a && export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
$p -B -c 'from pathlib import Path;import busconfig;assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_revision_repository.py \
  tests/integration/test_workbook_export.py \
  tests/browser/test_export_flow.py &&
$p -B -m scripts.check_artifacts
```

The 46 tests passed in 344.22 s. They included checksum and repeat
migration, concurrent migration, transaction rollback, source and
revision binding, approved and draft exports, historical downloads
and retries. The original draft, paired scores and report were reproduced.
All three model captures and the offline controls passed readback.

### EG-06 W31 · Saved and inherited styles

2026-12-16. [EG06-V11-01](reviews/findings.md#eg-06--style-inheritance-at-234bf45)
confirmed three incorrect approvals and three incorrect releases.
The reviewer also checked the earlier corrections with 28 focused
cases, two Chromium cases and five lifecycle cases. The tests used
synthetic inputs, local PostgreSQL and disposable schemas.

I reviewed the isolated six-file change against `234bf45`. It keeps
each complete reading with its own colors and number format.
An explicit cell style of zero overrides the row. The parser
also rejects a child that could overwrite a format field.
The package is now v12. Value identity stays at v2.

```sh
cd "$work/eg06-w31"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xf_visibility.py -k 'not test_service_'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xf_visibility.py \
  tests/integration/test_competing_colors.py \
  tests/integration/test_native_order_policy.py -k 'test_service_rechecks_saved_style or xf-font or xf-fill or xf-dark or xf-suffix'
```

The author first observed 29 failures with eight passing controls
and three service cases excluded. Four more failures confirmed
row overrides and the version boundary. Three concerned competing
fields in the number format table and conditional formats. The
final focused run passed 50 cases with three service cases excluded.
A separate run on the intermediate implementation passed 1,136
adjacent cases with 31 deselected and 23 extension warnings. I ran
the seven HTTP cases during the repair. They passed in 99.51 s,
158 deselected. The linked branch rerun below includes the final
format checks.

I inspected the nine-row LibreOffice render from the author's
synthetic workbook. Seven cells were obscured or changed, including
2 displayed as 21, 0 as 01 and roof as roo. The readable color
pair and the explicit zero control remained legible. The markers
matched all nine. I also inspected the reviewer's render of the
actual order D4. Only the positive control showed roof. For the
following private probe I checked that all four rendered workbooks
were byte-identical to those sent to the old service. I reused
those inputs and the reviewer's stored knowledge files directly,
without a round trip through a spreadsheet writer.

```sh
cd "$work/replay-w31-visual"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/probe_visual.py -s
cd $work/eg06-w31 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v11-v12-knowledge.py
cd $work/eg06-w31 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v11-v12.py
```

Eight passed in 96.35 s. D4 retained roof as unresolved on the
three affected workbooks (SHA-256 prefixes `4f408f50`, `d5be230f`
and `db948ffd`). Signing failed. The control `1e3a95e4` was signed.
The two Rules!O2 inputs and the ConfigAttributes!G6 input failed
release. The clear control was released in its test schema.

The two private scripts started the real v11 code in a child
process and reopened each schema and file store with v12.
All 20 upgrade cases passed. Ten covered previously released
and uncommitted knowledge imports. Identical requests returned
their original receipts. A new release of obscured content was
refused with `KNOWLEDGE_CONTENT_CONFLICT`. A new import flagged
`PARSE_INCOMPLETE`. The readable pair remained releasable.
Ten covered signed orders, unsigned decisions, queued jobs and
a clean control. Previously signed decisions stayed approved.
A new signature on unreadable evidence failed with
`WORKBOOK_POLICY_CHANGED`. Queued and partly processed runs
stopped with `VERSION_MISMATCH`. Fresh runs on affected inputs
required a corrected upload. The clean control ran successfully.

I compared all six files on the linked branch with the tested
copy and ran the following under the local test database setup.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_xf_visibility.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_competing_colors.py
uv run --offline --frozen pytest -q --tb=short tests/integration/test_conditional_ink.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_number_display.py \
  tests/unit/test_knowledge_visibility.py && uv run --offline --frozen python -m scripts.check_artifacts
```

Ruff and formatting passed on 292 files. The 168 primary cases
passed in 777.63 s, followed by 466 related cases in 368.12 s.
There were six and two openpyxl extension warnings respectively.
The native check reads the original XML. The artifact checker
reproduced the native draft, paired results and offline model
controls and checked the three previous model captures. W31 is
FIXED_AND_VERIFIED locally.

Complete the review corrections and repeat cumulative and joint
independent review before integration.

### EG-01 L01–L02 · Actions and unassigned rows

2026-12-16. Independent review on `234bf45` reproduced
[an obsolete edit and an inaccessible row](reviews/findings.md#eg-01--review-authority-and-residual-rows-at-234bf45).
A new signature already failed on the stale reading. The actual
draft workbook contained all four cells but no ordinary review
page showed the label. I reviewed the 14 files from the isolated
implementation, including the authorization checks, shared source
lookup, response fields, template escaping and browser assertions.

Under the disposable PostgreSQL and local Chromium setup, I ran
these commands in the isolated copy.

```sh
cd "$work/eg01-l1"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_source_context.py \
  tests/browser/test_review_source_context_ui.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_source_context.py -k 'multiline_residuals or residuals_reveal'
cd $work/eg01-l1 && export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$PWD/checks/render"
mkdir -p "$BUSCONFIG_UI_EVIDENCE_DIR"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_source_context.py \
  tests/browser/test_review_source_context_ui.py
```

The original 10 failed in 168.57 s. The preview and stale correction
returned 200. The correction advanced the generation. A viewer had
no way to identify the unresolved cells. Four grouping checks
failed in 67.92 s, five deselected. The last run passed all nine
HTTP and two Chromium checks in 186.96 s. The author separately
ran `tests/unit/test_ui_values.py` and `tests/unit/test_review_values.py`
with the same interpreter and pytest options. All ten passed.
I checked the 1440 × 980 screenshot with disabled changes, original
evidence and the full replacement path, and the 390 × 844 view of
the distinct pins!A4/B4 and A5/B5 entries. The HTML-like label
was shown literally. Three clauses on a single row kept their spans
and issue references without duplicating their original cells.

The following checks used a combined scratch copy with the same
application sources. None performed a registered experiment.

```sh
cd $work/release-preflight-15 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/eg01-l-cross.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_ui_values.py \
  tests/unit/test_review_values.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_retired_review.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_legacy_context.py \
  tests/integration/test_unassigned_rows.py \
  tests/integration/test_function_labels.py \
  tests/browser/test_reader_upgrade_ui.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/browser/test_review_eligibility.py \
  tests/browser/test_review_flow.py \
  tests/browser/test_typed_answers.py \
  tests/browser/test_exclusion_trace.py
```

The private script simulated a previous synthetic reviewer name
in the real v11 subprocess. The v12 process used the installed
registry. Both used the same link policy. All four combinations
of draft and signed, marked and unmarked inputs passed. The new
process refused a stale edit, an initial stale signature and a
partial update. A committed signature replayed before and after
full replacement. The previous upload was unchanged. Repeating
the identical complete inventory with explicit replacement and a
new key produced a new eligible decision. Repeating that same key
returned its first receipt.

The combined input, upgrade and review regression included real
Chromium interactions and isolated PostgreSQL schemas. All 114
passed in 1,221.22 s.

The earlier isolated checkout `7de6d37` finished its run of
`UV_OFFLINE=1 bash scripts/verify.sh`. Lint and formatting passed
on 289 files. The 927 unit cases passed in 363.64 s. Integration
failed on the old single-issue expectation at `test_frame_review.py:72`.
There were 2,042 passes, one failure and 21 extension warnings in
6,724.24 s. The script stopped before browser, acceptance and
artifact checks. The outer shell then checked its clean checkout
successfully. That last status does not count as a pass for the
script. The K correction described above checks all three unrelated
blockers including both owners. I repeated that test on the combined
copy and it passed in 14.29 s.

```sh
cd "$work/release-preflight-15"
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_frame_review.py::test_review_does_not_clear_an_unrelated_conflict_on_the_same_row
```

I compared the tested files against the linked checkout and ran
the following before independent review.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
node --input-type=module --check < src/busconfig/ui/assets/app.js
uv run --offline --frozen pytest -q --tb=short tests/integration/test_review_source_context.py \
  tests/browser/test_review_source_context_ui.py && uv run --offline --frozen python -m scripts.check_artifacts
```

All 11 checks passed in 208.40 s. The artifact checks reproduced
the M1 draft, comparison and offline controls and verified three
model captures. Ruff passed with 294 formatted files and the
JavaScript module parsed successfully. L01 and L02 are
FIXED_AND_VERIFIED locally.

Next run independent feature and joint reviews and complete the
regression on the combined application candidate.

### EG-06 W34 · Row defaults and named styles

2026-12-16. The [review of v12](reviews/findings.md#eg-06--row-defaults-and-named-styles-at-9e9297b)
identified three defects. The reviewer reopened the approved download
with SHA-256 prefix `0a2046415e39` for the hidden location in
`b2e5e8f18634`. Separately, resetting a fill with the ordinary
openpyxl API hid the location (`47dfa45b8405`), two switch
positions (`b6d81b3b7ac2`) and a rule confirmation (`bcf6f43de57a`).
All three affected inputs could advance. I inspected the rendered
D4 and O2 cells and compared the reviewer's original workbook bytes.
All data were synthetic.

#### Resolve defaults before inspecting overlays

The isolated W32 author ran the following on a copy of `9e9297b`.
The first two commands were run before and after the fix. The next two add
boundary checks and the adjacent tests without service calls.

```sh
cd "$work/eg06-w32"
set -o pipefail
PYTHONPATH="$PWD/src:$PWD" $repo/.venv/bin/python -B -m pytest -p no:cacheprovider \
  --basetemp=checks/red -q --tb=short \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity -k 'not test_service_' 2>&1 | tee checks/red.log
PYTHONPATH="$PWD/src:$PWD" $repo/.venv/bin/python -B -m pytest -p no:cacheprovider \
  --basetemp=checks/green -q --tb=short \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity -k 'not test_service_' 2>&1 | tee checks/green.log
PYTHONPATH="$PWD/src:$PWD" $repo/.venv/bin/python -B -m pytest -p no:cacheprovider \
  --basetemp=checks/boundary -q --tb=short \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity -k 'not test_service_' 2>&1 | tee checks/boundary.log
PYTHONPATH="$PWD/src:$PWD" $repo/.venv/bin/python -B -m pytest -p no:cacheprovider \
  --basetemp=checks/affected -q --tb=short \
  tests/integration/test_xf_visibility.py \
  tests/integration/test_competing_colors.py \
  tests/integration/test_conditional_ink.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_number_display.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_native_format.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_date_visibility.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_native_precision.py \
  tests/unit/test_knowledge_visibility.py -k 'not test_service_ and not test_original_paper_checked_at_ and not test_original_delay_must_be_readable_before_publication and not test_signature_requires_a_legible_source_location and not test_publish_checks_the_review_status_at_its_original_cell and not test_publication_checks_saved_ink_even_when_the_bar_shows_the_zero and not test_rounded_excel_agreement_does_not_authorize_a_release' 2>&1 | tee checks/affected.log
PYTHONPATH="$PWD/src:$PWD" $repo/.venv/bin/python -B checks/verify_review.py
```

The initial 17 failures and 14 passes in 11.08 s became 31 passes
in 17.83 s. The expanded selection passed 60, deselected nine in
21.56 s. The adjacent checks passed 1,056 and deselected 33 in
354.29 s with 23 openpyxl extension warnings. Twelve original
workbooks were blocked and six readable originals accepted. I ran
the service tests in a copy with the old implementation. Eight
failed, one passed and 30 were deselected in 51.98 s.

```sh
cd "$work/eg06-v12-native" && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_dimension_styles.py -k test_service_
cd $work/eg06-dim-trial && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v12-v13.py row-disabled row-missing column column-disabled row
cd $work/eg06-dim-trial && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v12-v13-knowledge.py row-disabled row-missing column column-disabled row
```

Those last two scripts used disposable local schemas and separate
old and new processes. The new process used the W32 dimension fix.
All eleven order cases and ten knowledge cases passed. For each
of the three hidden defaults, the old signature remained readable,
a new signature on an old draft failed with `WORKBOOK_POLICY_CHANGED`
and both unfinished runs failed with `VERSION_MISMATCH`. The fresh
run on the same input required correction. A replacement and both
clean controls succeeded. Prior knowledge receipts replayed. Only
the readable sources permitted publication on a new key.

#### Compare complete readings against the displayed source

I used a second isolated copy for W33. The named style tests
cover strings, zero and two, absent indexes, application flags,
unbound base styles and transparent or solid fills. Here
`pdfpython` is the local document runtime with pdfplumber and
`candidate` is the linked application checkout. The private probes
read only the retained synthetic material.

```sh
cd "$work/eg06-w33" && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_named_styles.py
cd $work
"$pdfpython" -B v12-paper.py
cd $work/eg06-v12-native && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v12-paper-check.py 146
cd $work/eg06-w33 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v12-paper-check.py 0
```

The first selection had 21 failures and three passes in 10.75 s.
Fourteen were a name collision in the test XML builder. After
fixing the builder, 15 failed and nine passed in 16.57 s. After
fixing the renderer interpretation all 24 passed in 15.99 s.
The comparison used the reviewer's six Calc PDFs. For every
`roof` label in a numbered row I checked its foreground against
the covering rectangle or page. This checks exact disappearance,
not the entire contrast policy.

| Saved matrices | Cells | Hidden | Missed before | Missed after | Other cells held for review |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unbound, with and without parent flags | 512 | 220 | 16 | 0 | 140 |
| Named, with and without parent flags | 512 | 256 | 8 | 0 | 96 |
| Extended unbound | 1,296 | 310 | 8 | 0 | 446 |
| Extended named | 1,296 | 648 | 114 | 0 | 214 |

The other 896 cells were legible in this rendering but ambiguous in
another reading. These constructed stress cases give no population
estimate. An explicit, contrasting solid override is a useful control.
Desktop Excel was not tested.

#### Combine and replay

I reviewed the W32 diff, verified all five SHA-256 entries and
combined both changes on `d6463f2`. Compared with W32, the shared
native reader adds only the `cellStyles` table to the scan.
I compared the three-way merge output and each remaining file
against the originals. Ruff and formatting passed on the combined
copy. I used the following checks with the same local test service.

```sh
cd "$work/eg06-v13" && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_dimension_styles.py \
  tests/integration/test_named_styles.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_xf_visibility.py
cd "$work/eg06-v13" && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/probe_v13.py -s
cd $work/eg06-v13 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v12-v13-xf.py xf-ink xf-paper xf-orphan-ink xf-orphan-paper xf-reset xf-missing xf-named xf-readable xf-white
cd $work/eg06-v13 && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v12-v13-xf-knowledge.py xf-ink xf-paper xf-orphan-ink xf-orphan-paper xf-reset xf-missing xf-named xf-readable xf-white
```

The first command passed 177 cases in 670.38 s with two openpyxl
extension warnings. The second passed 38 real HTTP cases in 343.62 s.
All nine hidden locations and the unreadable switch count retained
their original text as unresolved. Both signing and requesting an
approved export returned 409. All six readable locations and the
readable integer were signed. I reopened the five-sheet approved
download (`f71a4a2aaf67`) and verified the selection against the
signature. Nine hidden confirmations returned 409 on publication.
The other eight, including two explicit overrides, returned 201.
Both kinds of C2 choice, with either hidden style, returned 422
without changing generation. The original workbook digests agreed.

The upgrade checks passed all 19 order and 18 knowledge cases. Five
concealment patterns and four readable controls preserved the same
receipt, refusal and recheck distinctions as the dimension trial.

I compared the seven files with the linked branch and repeated
the matrix check, both new test files and adjacent regression tests.

```sh
cd "$candidate"
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
cd "$candidate" && export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/v12-paper-check.py 0
unset PYTHONPATH
uv run --offline --frozen pytest -q --tb=short tests/integration/test_dimension_styles.py \
  tests/integration/test_named_styles.py && uv run --offline --frozen pytest -q --tb=short tests/integration/test_conditional_ink.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_competing_colors.py \
  tests/integration/test_number_display.py \
  tests/unit/test_knowledge_visibility.py && uv run --offline --frozen python -m scripts.check_artifacts
```

Ruff, formatting on 296 files and whitespace checks passed. The
linked reader also missed zero of the 1,434 hidden cells in the
matrix. All 92 new cases passed in 123.14 s. The 549 related cases
passed in 381.16 s with six openpyxl extension warnings. The native
XML check still reads the extension. The artifact check reproduced
the native draft, paired controls and recorded model evidence.
EG06-V12-01 through EG06-V12-03 are FIXED_AND_VERIFIED locally.
Independent acceptance of the combined changes is still required.

Next resolve M01 and M02 and repeat independent reviews before
local integration. No evaluation split was acquired here.

### EG-01 M01–M02 · Worker authority and row issues

2026-12-16. The [review of d6463f2](reviews/findings.md#eg-01--checkpoint-authority-and-non-demand-rows-at-d6463f2)
passed the original L01 and L02 paths but reproduced two problems.
The original tests and my checks below use synthetic inputs,
separate schemas in the project test database and local clients.

#### Worker recovery

I reproduced M01 on an isolated copy. Commands here and below
span the failing and corrected versions.

```sh
cd "$work/eg01-m"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/eg01_independent.py::test_registry_change_after_checkpoint
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_source_context.py -k test_worker_cannot_replace
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_source_context.py \
  tests/eg01_independent.py -k 'test_worker_cannot_replace or test_registry_change_after_checkpoint or test_full_refresh_signed_reviewer'
```

The independent probe failed in 34.88 s. After a change to the
registered alias owner, a blocked draft displaced the approved
decision. Five new cases failed in 129.36 s with nine deselected.
Before ingestion, the old worker stopped with `INPUT_MISMATCH`.
At three later checkpoints it replaced the current decision.
After computation it accepted the attachment. Adding the registry
hash to the existing worker version protected all five paths,
including the write inside the publication transaction. Seven
checks passed in 168.50 s with eleven deselected.

#### Original rows and repeated references

The M02 author used a separate copy of the same commit for the
HTTP and Chromium checks. The private reviewer tests are in
`tests/eg01_independent.py` in these copies only.

```sh
cd "$work/eg01-m2"
export PYTHONPATH="$PWD/src:$PWD" TMPDIR="$PWD/checks" BUSCONFIG_UI_EVIDENCE_DIR="$PWD/checks/render"
$p -B -m pytest -p no:cacheprovider --basetemp=checks/audit-red -q --tb=short tests/eg01_independent.py::test_residual_multiline_unreachable
$p -B -m pytest -p no:cacheprovider --basetemp=checks/focused-red -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py
$p -B -m pytest -p no:cacheprovider --basetemp=checks/focus-green-1 -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py
$p -B -m pytest -p no:cacheprovider --basetemp=checks/span-red -q --tb=short tests/browser/test_row_issue_evidence_ui.py::test_repeated_baseline_spans_from_function_review
$p -B -m pytest -p no:cacheprovider --basetemp=checks/span-green -q --tb=short tests/browser/test_row_issue_evidence_ui.py::test_repeated_baseline_spans_from_function_review
$p -B -m pytest -p no:cacheprovider --basetemp=checks/focus-final -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/eg01_independent.py::test_residual_multiline_unreachable tests/eg01_independent.py::test_residual_multiple_duplicate_clauses
```

The missing row probe failed in 39.96 s. The first four new
cases failed in 77.87 s, then passed in 81.99 s. A separate
function-page link check failed in 29.07 s and passed in 34.93 s.
The final batch passed all seven checks in 159.61 s. A separate
in-memory probe on intentionally inconsistent objects exposed a
wrong join and an exception. The corrected view isolates a block
with conflicting subjects and ignores references to absent blocks.
This was a display check outside the accepted ledger contract.

I reviewed the API, template and test diffs, verified the eight
file hashes, and checked the desktop and narrow Chromium captures.
The rows with the same name showed WATER-1 at under-seat and
WATER-2 at ceiling, with the markup-like label shown literally.
The function page displayed separate one-based ranges 3–11 and
13–21 for repeated baseline references in E4. Links focused the
original row. There were six located problems without a positive
demand on the two out-of-catalog rows.

#### Combined verification

The private application copy included the seven W34 files plus
both review changes. I first passed three HTML files explicitly
to Ruff in error. I corrected the invocation to use the Python
directories and parsed all 14 templates separately with Jinja.
Lint, formatting across 290 Python files and the script syntax
check passed.

```sh
cd "$work/eg01-m-review"
export PYTHONPATH="$PWD/src:$PWD"
unset TMPDIR BUSCONFIG_UI_EVIDENCE_DIR
r="$repo/.venv/bin/ruff"
$r check --no-cache src synthetic tests/{unit,integration,browser,acceptance} evals scripts
$r format --check src synthetic tests/{unit,integration,browser,acceptance} evals scripts
node --input-type=module --check < src/busconfig/ui/assets/app.js
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/eg01_independent.py -s
$p -Bu $work/eg01-m-cross.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_ui_values.py \
  tests/unit/test_review_values.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_retired_review.py \
  tests/integration/test_reader_upgrade.py \
  tests/integration/test_legacy_context.py \
  tests/integration/test_unassigned_rows.py \
  tests/integration/test_function_labels.py \
  tests/browser/test_reader_upgrade_ui.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/browser/test_review_eligibility.py \
  tests/browser/test_review_flow.py \
  tests/browser/test_typed_answers.py \
  tests/browser/test_exclusion_trace.py \
  tests/integration/test_worker_versions.py \
  tests/integration/test_workflow_api.py \
  tests/integration/test_workbook_policy.py \
  tests/browser/test_recovery.py::test_no_packet_keeps_an_independent_evidence_scope
```

All six original reviewer probes passed in 115.20 s. They included
a refreshed signature and a reopened download. The cross-process
check kept the package and link versions fixed. A different
reviewer on restart stopped the ASSESS and VALIDATE continuations
with `VERSION_MISMATCH` and no new attempt or change to either
pointer. The same reviewer resumed successfully. Original run and
approval retries worked in all three cases. Both changed cases
also completed after a full replacement.

All 155 adjacent regression tests passed in 1,557.29 s. These
included review eligibility and recovery in Chromium, revision
handling on historical orders, worker compatibility and the
PostgreSQL workflow API.

I compared the ten reviewed files in the linked branch with the
tested copy. I ran the following with the linked environment.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
node --input-type=module --check < src/busconfig/ui/assets/app.js
uv run --offline --frozen pytest -q --tb=short tests/integration/test_review_source_context.py \
  tests/integration/test_row_issue_evidence.py \
  tests/browser/test_review_source_context_ui.py \
  tests/browser/test_row_issue_evidence_ui.py && uv run --offline --frozen python -m scripts.check_artifacts
```

All 21 PostgreSQL and Chromium tests passed in 377.67 s. The
artifact checker reproduced the native draft, paired cases and
recorded model controls. Ruff, formatting on 298 files, JavaScript
syntax and the whitespace check passed. M01 and M02 are
FIXED_AND_VERIFIED locally.

Seek independent EG-01 acceptance. The separate reader review has
requested changes on `0ac772e` (EG06-V13-01 through EG06-V13-03).
Verify the built-in style and conditional corrections, repeat the
reader and joint reviews and check the exact integrated version
before local integration or T15 registration.

### EG-06 W35–37 · Built-in defaults

2026-12-16. I checked the [independent review of 0ac772e](reviews/findings.md#eg-06--default-format-and-the-first-cell-style-at-0ac772e).
All 367 retained review inputs, observations and checksums agreed.
In a separate archive of that commit the native detector left the
hidden positions, counts and both external choices unmarked. The
order request and the PDF used identical original bytes. The reviewer
reopened the approved export beginning `f39b098b2642` and confirmed
the signed selection and manifest.

#### Independent display checks

I inspected the font and paper at the rendered words. In an
isolated local profile I also converted two new sets of invented
workbooks. One varied Normal, numeric and text sections, paper,
strike, rule kind and the presence of differential formatting. The
other varied built-in identity, named indexes, cell indexes, row
activation and column defaults. No macro, link or field expression
was evaluated by the importer.

```sh
(cd "$work/reviews/eg06_v13_review" && shasum -a 256 -c local/sha256sums.txt)
cd "$work/reviews/eg06_v13_review"
"$pdfpython" -B local/check-bare.py
set -eo pipefail
cd $work/v13-colors
$repo/.venv/bin/python -B make.py
soffice -env:UserInstallation=file://$PWD/office --headless --convert-to pdf --outdir . *.xlsx
ls -1 *.pdf|wc -l
"$pdfpython" -Bu measure.py
set -eo pipefail
cd $work/v13-defaults
$repo/.venv/bin/python -B make.py
soffice -env:UserInstallation=file://$PWD/office --headless --convert-to pdf --outdir . standard.xlsx noid.xlsx renamed.xlsx alternate.xlsx noalias.xlsx
ls -1 *.pdf|wc -l
"$pdfpython" -Bu measure.py
```

`$pdfpython` uses the local PDF tooling. Fontconfig warned about
cache paths. All 13 PDFs were created. The first extraction joined
adjacent numbers and words, failing the coordinate count. Reducing
the word tolerance to 0.75 points separated the columns. I checked
the expected coordinates before comparing colors and displayed
values. The inspector failed on the old default handling, missing
all 108 substituted values in the 2,430-cell set.

#### Failure and correction

```sh
cd "$work/eg06-v14"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_conditional_ink.py \
  tests/integration/test_native_order_policy.py -k 'default_format_of_a_condition or implicit or separates_order_marker_policy'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_normal_style.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_conditional_ink.py \
  tests/integration/test_normal_style.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_named_styles.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_xf_visibility.py \
  tests/integration/test_native_order_policy.py
$p -Bu $work/v13-matrix.py 0
$p -Bu $work/v13-defaults-read.py 0
$p -Bu $work/v12-paper-check.py 0
$p -Bu $work/v13-replay.py
```

The condition checks initially failed in 32 cases with 15 passing
and 84 deselected (26.17 s). After the first repair all 47 passed
in 45.60 s with 84 deselected. The default fixture originally lost
two merged bands, invalidating 15 readable controls (35 failed, 10
passed in 16.46 s). I preserved the original bands and added the
unused-zero controls before testing again. Now 30 failed and 25
passed in 15.67 s. Eighteen misread fields were current and two
knowledge fields were accepted. An unused cell style blocked six
readable orders and four valid knowledge releases.

Resolve the built-in style by its identifier, including after a
rename or relocation. Apply it when the cell and dimensions have
no active format or a condition can use the built-in style. Keep
explicit and implicit zero separate. Preserve the existing check
of applicable sections, visibility of every run and worksheet work
limit. Keep the value parser unchanged and increment the package
policy to `xlsx-package-v14`. The 55 cases passed in 19.41 s.
The combined tests passed (351 in 998.97 s). The two openpyxl
warnings concern ignored conditional extensions. The original XML
is inspected separately. I compared each original native coordinate
against the local rendering, including the prior reviewer's matrices.

| Local display evidence | Coordinates | Hidden or altered | Missed | Additional review |
| --- | ---: | ---: | ---: | ---: |
| Eight conditional workbooks | 640 | 90 same color and 40 omitted | 0 | 110 |
| Five cell, row and column combinations | 2,430 | 108 altered | 0 | 0 |
| Six prior style combinations | 3,616 | 1,434 same color | 0 | 896 |
| Twenty-eight independent review sheets | 11,712 | 3,679 same color and 16 other changed values | 0 | 3,044 |

These are separate synthetic probes, including deliberately poor
contrast. Additional review includes colors below the required 3:1
ratio and other plausible readings. The comparison did not use
desktop Excel. It does not estimate any field rate.

#### Original receipts and current behavior

```sh
cd "$work/eg06-v14"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/probe_v14.py -s
$p -Bu $work/v13-knowledge.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/probe_v14_reasons.py -s
$p -Bu $work/v13-v14-defaults.py
$p -Bu $work/v13-v14-defaults-knowledge.py
```

The initial HTTP replay had 43 passes and three incorrect probe
expectations (612.69 s). I compiled all 20 knowledge variations.
Two dark-background inputs had no built-in ID and no differential
style. The alternative default can leave black text on black.
Neither proves that a reviewer can read the field across readers.
The paired case obscured multiple cells on the row. The original
probe demanded O2 but the documented row diagnostic named Q2.
Five follow-up checks passed in 30.95 s. They confirmed the XML
preconditions, both O2 and Q2 marked, the reported address, and
two readable controls with explicit differential styles.

```sh
cd "$work/eg06-w37-combined"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/probe_w37.py -s
```

All 48 passed in 578.73 s on the combined sources with the
corrected expectations and the two added controls. These were 21
orders, 21 knowledge imports and six selection cases using original
synthetic workbook bytes and PostgreSQL. Six obscured locations
and four altered counts retained their original hash and text,
required review and could not get an approved export. All eleven
readable orders signed and replayed. Three approved workbooks
reopened with five sheets, the recorded hash and `LEVEL-A.1`.
A rejected upload did not advance the generation. Retried visible
choices retained submitted versus historical scope.

The separate-process upgrade checks used `0ac772e` and the new
reader. The 14 order paths covered four signed and four unsigned
decisions and six queued cases. Retained approvals and exact retries
survived. The four changed drafts could not be signed. In both
pending states each prior worker version failed with
`VERSION_MISMATCH`. A fresh run flagged all four obscured inputs
with `WORKBOOK_POLICY_CHANGED`. Clean replacements succeeded and
the two readable controls remained usable. All 14 knowledge
receipts, including draft and released versions of seven inputs,
remained readable. A new release was refused for each of five
unsafe variants. Explicit zero and a readable condition still
allowed release.

#### Combined application

I compared the seven changed files with the tested copies and ran
the following on top of the review changes at `fe8ef0e`.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_normal_style.py \
  tests/integration/test_conditional_ink.py \
  tests/integration/test_review_source_context.py \
  tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py
uv run --offline --frozen pytest -q --tb=short tests/unit/test_knowledge_visibility.py \
  tests/integration/test_native_format.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_competing_colors.py \
  tests/integration/test_number_display.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_xlsx_parser.py && uv run --offline --frozen python -m scripts.check_artifacts
git diff --check
printf '%s\n' 'v14 linked checks completed'
```

The first five test files passed (169 in 597.74 s). The next
group had one failure, 680 passes and 23 warnings in 415.22 s.
An `&&` list inside a shell group masked the failure with a later
successful print. I used the test result and reran with explicit
exit checks. No artifact check had run in that failed group.

```sh
cd "$work/eg06-w37-combined"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  'tests/unit/test_knowledge_visibility.py::test_header_and_dimension_review[row-2:2-strike]' -vv
cd "$work/eg06-v14-loc"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_knowledge_visibility.py \
  tests/integration/test_normal_style.py -x
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/probe_w37.py -s -k test_release
```

The single test failed in 2.56 s. The inherited strike correctly
blocked publication, but named G2 instead of the original row
`Rules!2:2`. I retained the dimension locator when a row marker
also applies to an individual cell. All 187 checks passed in
98.11 s. The 21 HTTP knowledge cases passed again in 60.88 s
(27 deselected). I transferred and compared the corrected files,
then reran the following on the branch.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check || exit 1
uv run --offline --frozen pytest -q --tb=short tests/integration/test_normal_style.py \
  tests/integration/test_conditional_ink.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_knowledge_visibility.py \
  tests/integration/test_native_format.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_competing_colors.py \
  tests/integration/test_number_display.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_xlsx_parser.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check || exit $?
printf '%s\n' 'v14 reviewed row locator and regression passed'
```

Ruff and formatting passed (299 files). All 150 focused cases
passed in 104.33 s. The complete second group passed (681 in
434.51 s). The same 23 openpyxl warnings referred to unsupported
conditional extensions. Artifact verification reproduced the native
draft, paired cases, signed scores and summary, checked all three
model captures and replayed the offline controls. The diff check
and explicit final marker both passed.

Next, repeat independent review of the reader, verify the remaining
validation source links, repeat the combined review and verify the
candidate before integration. The evaluation is still unregistered.

### EG-01 N01 · Locate validation evidence

2026-12-16. The [review of fe8ef0e](reviews/findings.md#eg-01--validation-evidence-at-fe8ef0e)
verified both M fixes but reproduced three missing links. The
reviewer used the disposable database and the local Chromium
fixture. The final publication probe covered both a queued
pre-upgrade job and a change after writing the provisional pointer.
Both returned `VERSION_MISMATCH` and preserved the last approval.

The reviewer ran these selectors in an isolated archive with
`-B -m pytest -p no:cacheprovider -q --tb=short` and separate
temporary directories. The source probes used original XLSX inputs. The additional K01 and K03 checks passed.

```sh
cd "$work/reviews/eg01_m_review"
p="$repo/.venv/bin/python"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_function_labels.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_review_source_context.py -k 'function_label or baseline or stale_alias or (worker_cannot_replace and (ASSESS or ATTACH))'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_source_context.py -k 'unsignable_alias_change or alias_change_blocks_preview'
$p -B -m pytest -p no:cacheprovider -q --tb=short -s tests/browser/eg01_independent_m.py
$p -B -m pytest -p no:cacheprovider -q --tb=short -s tests/browser/eg01_independent_extra.py \
  tests/integration/test_missing_fields_review.py::test_matching_exclusion_survives_correction_of_an_unrelated_field tests/integration/test_link_policy_intake.py::test_rebind_after_old_demand_is_a_reader_conflict
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/eg01_commit_gate.py
```

#### Reproduce and repair

I copied the two browser probes into a separate archive of the
reviewed commit, added independent regression cases, and verified
that the intake ledger itself had no issue to explain the conflict.

```sh
cd "$work/eg01-n1"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/eg01_independent_m.py::test_source_action_readback -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py -k 'validator or dependency_conflict'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py -k direct_assertions
```

The original browser probe failed in 55.31 s with no links or
ranges. Three new tests failed in 88.89 s (five deselected), and
the assertion-only case failed in 10.33 s (five deselected).
The view joined decision and validation issues but built the index
from intake issues only. I indexed the full displayed set against
the recorded source blocks, clauses and assertions. Only direct
clause references identify spans. A pure planning reference cannot
create a native row. The change affects readback only.

```sh
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$PWD/screens"
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py -k 'validator or dependency_conflict or direct_assertions'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/eg01_independent_m.py::test_source_action_readback tests/browser/eg01_independent_extra.py -s
```

Four passed in 55.08 s (five deselected). All three reviewer
probes passed in 65.87 s. I inspected the desktop and narrow
screens. The two spans were visible but in reverse order. A second
run on combined changes included historical replay. Its
browser check happened to pass in that process. Evidence IDs
are a set, so I also forced a reversed permutation.

```sh
cd "$work/combined-n2"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py -k validator
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py -k evidence_is_reversed
```

Two passed in 43.68 s (seven deselected). The explicit permutation
failed in 8.19 s (six deselected). I ordered the spans by recorded
position within each cell and repeated the checks.

```sh
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$PWD/screens"
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py -k 'validator or dependency_conflict or direct_assertions or evidence_is_reversed'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/eg01_independent_m.py::test_source_action_readback tests/browser/eg01_independent_extra.py -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_review_source_context.py \
  tests/browser/test_review_source_context_ui.py \
  tests/integration/test_negative_activation.py \
  tests/browser/test_negative_activation_ui.py \
  tests/integration/test_source_behavior_http.py \
  tests/integration/test_unassigned_rows.py \
  tests/browser/test_exclusion_trace.py \
  tests/integration/test_legacy_context.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py::test_row_blockers_share_a_residual_without_importing_other_scopes -vv
```

Five passed in 47.01 s (five deselected). All three independent
cases passed in 57.90 s. The larger group had 101 passes and one failure
in 1,100.44 s. I repeated that case alone (failed in 25.22 s).
The validation replay of an unresolved demand already linked to
its clause. It now appeared a second time in the issue index.
I kept the existing clause link for both the demand and
`RESIDUAL_DEMAND`, leaving additional issues on their own rows.

#### Verification with the current workbook reader

```sh
cd $work/eg01-n3
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_UI_EVIDENCE_DIR="$PWD/screens"
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/eg01_independent_m.py::test_source_action_readback tests/browser/eg01_independent_extra.py -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_source_context.py \
  tests/browser/test_review_source_context_ui.py -k 'residual'
```

All ten new and existing issue tests passed in 159.02 s and
the three independent probes passed in 63.81 s. Five adjacent
residual tests passed in 78.17 s (eleven deselected). The two
actions shared E4 with one keyboard link to the correct decision
and the two display ranges 90–127 and 129–177 in that order, both
at desktop width and in the 390-pixel function view. Separate
English and Chinese actions kept their respective E4 and E5
links. Both dependency cards identified two source rows. A full
replacement preserved the recorded evidence on the superseded
revision. Approval was refused on all three conflicts.

I checked the files byte for byte before running on the linked
branch with the same database guard and the model disabled.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check || exit 1
uv run --offline --frozen pytest -q --tb=short tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_review_source_context.py \
  tests/browser/test_review_source_context_ui.py \
  tests/integration/test_negative_activation.py \
  tests/browser/test_negative_activation_ui.py \
  tests/integration/test_source_behavior_http.py \
  tests/integration/test_unassigned_rows.py \
  tests/browser/test_exclusion_trace.py \
  tests/integration/test_legacy_context.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check || exit $?
printf '%s\n' 'source projection checks passed'
```

Ruff and formatting passed (299 files). The ten focused checks passed
in 162.65 s. The other 92 passed in 840.44 s. Artifacts reproduced,
including the three model captures and offline controls. Both diff
checks passed.

Next, repeat EG-01 and combined independent review and verify the
exact candidate. Keep registration, validation and the reserved test
separate from the application review.

### EG-06 W38–39 · Palette and document identity

2026-12-16. Follow-up to [the independent review of 1ba5322](reviews/findings.md#eg-06--indexed-colors-and-source-identity-at-1ba5322).
I verified all 246 files against the retained review checksums
after correcting the working directory of the first check. The
manifest SHA-256 begins `0b7854c5e537`. The original approved
counterexample begins `a7820095765e`. The PDF showed black on
black for the problematic palette entry. The order still had
`LEVEL-A.1` and zero issues.

#### Palette and original-file checks

The commands below use private synthetic test directories under
`$work`, the repository as `$repo`, its locked Python as `$p`
and an isolated, marked PostgreSQL test database. The temporary
scripts are additional probes. The maintained regression files
below run without these scripts. Each archive used
`PYTHONPATH="$PWD/src:$PWD"` after changing directories.
The model was disabled.

```sh
(cd "$work/reviews/eg06_v14_review" && shasum -a 256 -c local/sha256sums.txt)
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py \
  tests/integration/test_native_order_policy.py -k 'indexed_colors or separates_order_marker_policy'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py -k tints_runs
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/probe_palette_receipts.py -s
```

On v14 the first version had 18 failures and 18 passes in
26.53 s. The expanded version had 21 failures and 20 passes
in 23.32 s. These included real HTTP 201 responses for hidden
choices where 422 was required. On v15 all 41 passed in 21.32 s
(35 deselected). Eight supplemental checks of tints, rich text,
bars and scales passed in 3.83 s (40 deselected).

I replayed the independent originals on the patched v14 archive.
All 29 checks passed in 357.20 s. Eight of 17 order cases required
review. The other nine passed with the expected scalar selection.
I checked the hashes and reopened three approved workbooks.
Three out of eight knowledge cases blocked publication. Four tests
covered both external decision roles, each with two blocked
attempts followed by an accepted control at generation one.

```sh
# Separate profiles and output directories for each matrix.
$repo/.venv/bin/python -B make.py
soffice -env:UserInstallation=file://$PWD/office --headless --convert-to pdf --outdir . *.xlsx
$pdf_python -Bu measure.py
# From the corresponding application archive
$p -Bu "$work/v14-indexed/check.py" 0
$p -Bu "$work/v15-indexed-runs/check.py" 0
```

Each matrix used 16 generated workbooks, four colors, 256 high
bytes and 12 channels. The PDF check compared text color with
the filled rectangle at each word. In the first 12,288 positions,
v14 missed 768 of 3,584 same-color samples (256 each for indexed
ink, fill and conditional ink). I replaced an initial diagnostic
sentinel with the actual zero-miss assertion and reproduced that
failure. V15 missed zero, including all pairs below 3:1. There
were 1,536 additional reviews against this rendering, up from
1,280. The second 12,288 positions included multi-run text, tinted
ink and conditional fills. V15 missed none of the 2,688 same-color
cases or other pairs below 3:1. It required 3,328 additional reviews.
The high-bit rich colors could switch to white against dark paper.
The fallback on a single viewer does not establish that all
readings preserve every run. Desktop Excel was not tested.

#### Upgrade checks

```sh
$p -B local/upgrade_shared.py local/red
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py -x
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py -k 'cross_order or conflicting_registration'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py -k one_display_change
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_review_flow.py::test_browser_from_empty_through_release_upload_clarification_and_export tests/browser/test_receipt_recovery.py::test_import_before_web_receipts_has_a_recovery_path
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py \
  tests/integration/test_indexed_colors.py \
  tests/integration/test_native_order_policy.py -k 'visibility_upgrade or indexed_colors or separates_order_marker_policy'
$p -Bu local/upgrade.py local/v13 13
$p -Bu local/upgrade.py local/v14 14
```

I used separate interpreter processes for v13 (`0ac772e`)
and v14 (`6a28fb2`) with one fresh PostgreSQL schema. The raw
documents and names agreed. The real v14 API accepted a complete
replacement of the earlier blocked reading. It failed at VALIDATE
with `IDENTITY_CONFLICT`. A second order and the converse change
from an approved reading failed at the same stage. The old signed
receipt remained replayable.

All four new same-byte regression cases failed at that stage
in 121.78 s. All four passed after the first change (126.17 s).
Three more checks passed in 56.53 s (four deselected), covering
concurrent orders, a third reading, restoration of the original
IDs and two unexplained registry conflicts. A separate probe
combined a changed D4 marker and a modified A4 assertion. The
first implementation missed that mismatch in the direct history
check (one failed in 11.23 s, seven deselected). I restricted
eligible assertions to those dependent on an affected block,
preserved their text, and bounded the registry comparisons.

Both association reminder tests failed on Chromium before the
change (62.78 s). Both passed after it (45.26 s). They check the
accessible description in order creation and the visible notice
at reassignment. Existing releases still require operator review
after an upgrade. Their historical authority remains intact.

All 57 focused checks passed in 182.00 s (35 deselected).
I repeated the two-process checks against the final identity code.
From v13, the corrected display of `roof` passed and could be
signed. From v13 and v14 the now obscured text entered
`WAITING_REVIEW` and new signing returned `WORKBOOK_POLICY_CHANGED`.
Second orders reproduced all three readings. Unaffected roles,
old signed receipts and the original imports survived unchanged.
The replays also checked that an identical new request does not
remove a review.

#### Linked branch regression

On the intermediate `234bf45`, `UV_OFFLINE=1 bash scripts/verify.sh`
completed with 927 unit, 2,155 integration, 98 browser and 93
acceptance passes (385.04, 7,971.35, 1,315.47 and 112.00 seconds).
There were 25 openpyxl conditional extension warnings. The artifact
checks reproduced the signed examples and offline captures.
I verified the log to the end and the clean worktree at that SHA.
Later fixes require another full check.

On `codex/fix-review-context-and-xf` over `6a28fb2`, I compared
all 14 code, template and test files against the final isolated
copy and ran the following with explicit failure propagation.

```sh
unset PYTHONPATH
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_visibility_upgrade.py \
  tests/integration/test_indexed_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/browser/test_review_flow.py::test_browser_from_empty_through_release_upload_clarification_and_export tests/browser/test_receipt_recovery.py::test_import_before_web_receipts_has_a_recovery_path || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_reader_upgrade.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_persistent_identity.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_link_policy_intake.py \
  tests/browser/test_knowledge_history.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_knowledge_visibility.py \
  tests/integration/test_native_format.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_competing_colors.py \
  tests/integration/test_number_display.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_normal_style.py \
  tests/integration/test_conditional_ink.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W38 and W39 linked checks completed'
```

All 14 tested files matched the scratch originals. Ruff passed,
all 301 files were formatted and the three groups passed 94 tests
in 718.30 s, 125 in 322.85 s and 831 in 372.70 s. The 25 warnings
came from openpyxl reading conditional formatting extensions.
These cases exercise the original XML before the library can
discard that evidence. The M1 and M2 artifacts and whitespace
checks passed.

Next, complete the mixed ownership fix, repeat both feature reviews
and the combined review and verify the exact candidate. Keep
evaluation registration separate from the development rehearsals.

### EG-01 O01 and S01 · Disputed retrieval and exclusion evidence

2026-12-16. [Independent review of 6a28fb2](reviews/findings.md#eg-01--incomplete-identity-and-signed-exclusions-at-6a28fb2)
verified N01 but identified a label conflict when a dedicated ID
was incomplete. I reproduced the seven cases on an archive of
that commit. The F-TAG example retained both conflicts but gave
F-LEVEL four exact-owner matches. The hybrid policy dropped the
query altogether. There was no packet for F-TAG. Approval failed.

```sh
cd $work/eg06-upgrade-test
cp $work/reviews/eg01_n_review/eg01_mixed_identity.py .
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu eg01_mixed_identity.py
```

The isolated implementation worker reported nine failing tests
(13.39 s), then nine passes (7.60 s), 78 related passes (38.17 s)
and nine final passes (7.79 s). I checked both file digests and
reviewed the changes to the evidence index and native tests.
On a second archive I ran the seven-case probe, the reviewer's
HTTP test and a signed negative activation test in Chrome.

```sh
cd "$work/eg01-o1"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -Bu eg01_mixed_identity.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/eg01_registry_and_mixed.py::test_mixed_valid_label_and_unknown_id -s tests/browser/eg01_independent_n.py::test_signed_negative_activation
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py -k excluded_composition
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_row_issue_evidence.py::test_excluded_composition_links_source_of_exclusion_and_request tests/browser/eg01_independent_n.py::test_signed_negative_activation -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_worker_versions.py -k disputed_ownership
```

Both independent probes passed in 41.66 s. Row and hybrid traces
showed no exact-owner hit. All three strategies included the three
F-TAG candidates and blocked approval. The composition issue still
linked only to the request. A new regression failed on the missing
negative clause in 12.04 s. After retaining the participant's
recorded evidence both the test and the browser probe passed in
39.97 s. A new worker regression then failed in 7.35 s. A v2 job
could continue under the revised interpretation.

I advanced the worker version, combined all six files with the
v15 workbook changes in a third archive and reran the checks.

```sh
cd "$work/eg01-o2"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_disputed_owner.py \
  tests/integration/test_row_issue_evidence.py::test_excluded_composition_links_source_of_exclusion_and_request tests/integration/test_worker_versions.py::test_disputed_ownership_upgrade_does_not_resume_a_previous_assessment
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/eg01_registry_and_mixed.py::test_mixed_valid_label_and_unknown_id -s tests/browser/eg01_independent_n.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_retrieval.py \
  tests/integration/test_scoped_claims.py \
  tests/integration/test_extended_demands.py \
  tests/integration/test_function_labels.py \
  tests/integration/test_negative_activation.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_preparation.py \
  tests/integration/test_worker_versions.py
$p -Bu ../owner-upgrade.py ../owner-stream-1
$p -Bu ../owner-upgrade2.py ../owner-stream-2
cd "$work/eg-final-visual"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/probe_releases.py -s
```

Eleven focused tests passed in 25.99 s, four independent probes
in 91.95 s and 218 related checks in 597.77 s. The upgrade exercise
used two Python processes on the same isolated PostgreSQL schema
for each case. Its first knowledge fixture reproduced the ownership
case but lacked the composition. I inspected the failure reason,
switched to the rendered demo release (`3af2c1ee1951…`) and
required the exact excluded-participant reason. Both cases passed.
The old drafts retained zero F-TAG candidates and one cited row
respectively. Resuming a pending ASSESS stage failed with
`VERSION_MISMATCH` without moving the original pointer. Fresh
runs produced three candidates and three source rows respectively.
Both remained in review and ineligible for approval.

The Chrome check passed in 38.57 s. I inspected the knowledge
notice and keyboard focus at 1280 and 390 pixels. At 390 pixels
each of the four links on both pages led by Enter to the focused
original row. The targets covered logic E4 and E5 and trim B7
with the signed false value. No page errors or horizontal overflow
were observed. The probes, screenshots, schemas and archives are
local test materials. The permanent tests use synthetic inputs.

#### Linked worktree verification

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_disputed_owner.py \
  tests/integration/test_row_issue_evidence.py \
  tests/integration/test_worker_versions.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_retrieval.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_preparation.py \
  tests/integration/test_function_labels.py \
  tests/integration/test_negative_activation.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/browser/test_negative_activation_ui.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'O01 and S01 linked checks completed'
```

The six tested files matched the scratch originals. Ruff passed
and 302 files were formatted. The first group passed 27 checks
in 110.58 s. The related group passed 135 checks in 256.45 s.
The native draft, paired results, signed scores, all three model
captures and deterministic controls verified. Whitespace passed.

Next, obtain independent EG-01, EG-06 and cross-feature reviews
of the combined commit, check the complete local verification
run and disposition every finding before integrating.

### EG-01 S02 and S03 · Signed exclusions in conflict records

2026-12-16. [Two independent reviews](reviews/findings.md#eg-01--further-citation-checks-at-a23f44b)
of `a23f44b` confirmed the active-rule omission. The EG-01
reviewer also found a standalone diagnostic without its source.
The original branch remained on the reviewed commit for a full
verification run. Created `codex/fix-source-readback` from that
commit. The shell variables below refer to the repository and
its private, ignored verification directory. All examples are
synthetic. The browser and HTTP tests use isolated schemas.

```sh
cd "$work/eg01-signed-rule"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py tests/integration/test_row_issue_evidence.py -k 'rule_demand_cites or signed_exclusion_against or signed_exclusion_and_rule'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py -k signed_exclusion_is_cited_in_standalone
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py tests/integration/test_row_issue_evidence.py -k 'rule_demand_cites or signed_exclusion_against or signed_exclusion_and_rule or signed_exclusion_is_cited_in_standalone'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/eg01_independent_o.py::test_rule_facing_a_signed_exclusion tests/browser/eg01_independent_o.py::test_direct_replay_of_signed_composition_exclusion -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py tests/integration/test_row_issue_evidence.py tests/unit/test_composition.py tests/unit/test_order_validation.py tests/unit/test_candidate_validation.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_worker_versions.py -k source_evidence_upgrade
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_worker_versions.py joint_o_probe.py::test_already_excluded_activated -s -k 'source_evidence_upgrade or already_excluded_activated'
```

The active-rule tests first had three failures and one passing
control (38.77 s). Both standalone checks failed (10.35 s).
The combined group passed all six (34.36 s) after the change.
Both original reviewer probes passed (28.10 s). Chrome showed
three links per issue on both pages. The diagnostic retained
six of six exclusion references. The related suite passed
188 checks in 359.96 s, including versioned trace replay.

The two unfinished-run controls failed before changing the
worker version (16.17 s). Both and an adapted joint-review
probe passed in 46.88 s. The downloaded draft resolved eight
keys to exactly the owner, rule, exclusion and activation
references. The old approval path still denied the conflict.
The probe files stay in the private verification directory.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_negative_activation.py \
  tests/integration/test_row_issue_evidence.py \
  tests/integration/test_worker_versions.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_composition.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_preparation.py \
  tests/integration/test_workbook_export.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/browser/test_negative_activation_ui.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'S02 and S03 linked checks completed'
```

All six tested files matched the reviewed edits. Ruff passed
and all 302 files were formatted. The two groups passed 60 tests
in 306.64 s and 93 in 329.50 s. The M1 native and paired replay,
the three M2 capture checks, offline controls and whitespace
checks passed.

Next, resolve W40 and W41 and have independent reviewers check
the combined behavior before integration.

### EG-06 W40 and W41 · Native title positions and alternate readings

2026-12-16. The [v15 review](reviews/findings.md#eg-06--preamble-and-alternate-identity-at-a23f44b)
identified two P2 defects. I reproduced both in detached archives
of `a23f44b`. The reviewer's first script compared three styles
on a blank B1. The indexed version had a complete HTTP preview
with zero issues. VALIDATE then failed with
`WORKBOOK_POLICY_CHANGED`. Direct white succeeded and selected
LEVEL-A.1. An unrelated fingerprint on a replacement source block
or assertion let the import create generation 2.

```sh
p="$repo/.venv/bin/python"
cd "$work/eg06-v15-blank"
export PYTHONPATH="$PWD/src:$PWD"
$p -Bu safe_blanks.py ../w40-before live
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py -k unrelated_identity_at_alternate
cd "$work/eg06-w40-baseline"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py -k preamble_decoration
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py -k flat_title
```

The first alternate-ID fixture used the display label as a
filesystem path. After fixing the fixture, both cases reproduced
the incorrect 201 (49.35 s). The pins fixture originally had a
merged title. I removed the merge only in the test of free space
and kept a separate merged control. Against the old code, five
decorations and the merged control failed and seven checks passed
(8.84 s). The old checkpoint continued under the old package,
failing the upgrade check (16.55 s).

```sh
cd "$work/eg06-v15-blank"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py tests/integration/test_visibility_upgrade.py -k 'preamble_decoration or unrelated_identity_at_alternate'
$p -Bu local/check_blank_modes.py ../w40-modes
$p -Bu safe_blanks.py ../w40-after live
$p -Bu local/conflict.py ../w41-collision
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py -k flat_title
```

With package v16 all 15 cases passed in 45.67 s. Five decorations
passed both checks. The merged B2, real D4 and A1 controls stayed
blocked. Both live style variants succeeded with LEVEL-A.1.
The simulated v15 checkpoint was rejected. A fresh request on
those originals succeeded and the approval replayed (24.54 s).

I reused the reviewed synthetic original in separate v14 and
v16 processes with a private PostgreSQL schema. The v14 service
(`6a28fb2`) published a synthetic knowledge document deliberately
named for the future D4 block and signed the order. In the new
process, both upload attempts returned 409 `IDENTITY_CONFLICT`.
Generation 1 and its current approval, decision evidence hash,
receipt and original signature survived. Each process checked
its import path. Only the v16 assertions and version selection
in the private probe changed. The application uses the same
bounded comparison for previously registered and alternate IDs.

```sh
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check || exit $?
for f in tests/integration/test_indexed_colors.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_review_source_context.py \
  tests/browser/test_workbook_policy_ui.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_conditional_ink.py \
  tests/integration/test_graphic_visibility.py;do test -f "$f"; done
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_order_policy.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_workbook_policy.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_review_source_context.py \
  tests/browser/test_workbook_policy_ui.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_conditional_ink.py \
  tests/integration/test_graphic_visibility.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W40 and W41 linked checks completed'
```

In the linked checkout, Ruff passed and all 302 files matched
the formatter. The three suites passed 108 checks (720.40 s),
50 (447.32 s) and 472 (238.41 s), including live Chrome and
PostgreSQL. The first and last groups logged two and seven
openpyxl warnings on unsupported conditional-format extensions
in the synthetic fixtures. The retained input and blocking
assertions passed. M1 reproduced the native draft, paired
cases, scores and summary. M2 checked three model captures and
reproduced the offline controls. The final diff check passed.

Next, verify the independent readback and combined reviews.
Record the cumulative disposition and check the local merge
before registering the evaluation.

### EG-01 Q01 · Fixed-pool allocation

2026-12-16. The T15 development check rejected one extra visit
on a disputed participant. I reproduced the defect with a call
request, a valid interface and an unsigned absence for the lamp.
The row trace covered all four family members. The fixed path
visited one node and reported uncovered requirements after
preparation refused the allocation. Row, function and hybrid
discovery stopped at zero. No path could authorize approval.

```sh
cd "$work/release-preflight-24"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py \
  tests/acceptance/test_m1_pipeline.py -k 'fixed_pool_requires_resolved or frozen_row_pool'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_negative_activation.py -s -k fixed_pool_requires_resolved
$p -Bu ../p24-matrix.py full missing negative opposed repeated domain unallocated unexplained ambiguous
```

The first reproducer passed five checks (17.71 s). Tracing two
cases (10.79 s) showed that unrelated trim exclusions had stopped
search first with MISSING_ASSESSMENT_CONTEXT. Using only pins
and logic, both v1 and v2 failed at the one-node assertion and
three controls passed (13.36 s). After guarding allocation, all
five passed (13.99 s). Each of nine development probes passed
the score and four checked paths, including the omitted-family
control. See the T15 integration entry for the isolated
measurement code. The application tests below use no T15 imports.

```sh
set -eo pipefail
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_negative_activation.py \
  tests/acceptance/test_m1_pipeline.py -k 'fixed_pool_requires_resolved or frozen_row_pool' || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_negative_activation.py \
  tests/acceptance/test_m1_pipeline.py \
  tests/unit/test_composition.py \
  tests/unit/test_preparation.py \
  tests/unit/test_planner.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_selection_contracts.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'Q01 linked checks completed'
```

In the linked checkout, Ruff passed with 302 files formatted.
The five focused cases passed in 15.17 s. All 218 related
tests passed in 304.18 s. M1 reproduced the draft, paired data
and scores. M2 checked the three saved model captures and
offline controls. No coefficient or approval logic changed.

Next, verify P01 on the same branch and request independent review.

### EG-01 P01 · Rejected dependencies

2026-12-16. At `c931f41` the reviewer traced a hidden answer to a
call-lamp conflict from a rejected INK.2 choice. The search stopped
at two nodes before testing WAX.1. No active edge or lamp requirement
survived. The first negative answer started generation two over HTTP.
The contrary answer returned 409. The UI still offered only source
replacement. Keep the failed branch, the original blocking issue
and its evidence. Use the stored preparation and active plan to
distinguish the remedy and label on each page and in the workbook.
The real participant conflict still requires source repair.

Local reproductions used a private copy at `4b0f022`, the marked test
database with separate schemas and headless Chrome. Commands below
identify the scratch probes. The checked-in tests in the following
block are the repeatable entry points.

```sh
cd "$work/eg01-branch-display"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/eg01_signed_branch_action.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py
$p -Bu ../p01-versions.py ../p01-cycle
cd "$work/eg01-compatible-view"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_rejected_dependency.py -k original_draft
```

The reviewer probe failed in 33.60 s. Three new cases failed and
one passed in 88.88 s. The five together passed in 95.18 s after
the change. A separate compatibility check then failed in 26.56 s.
Reconstructing a larger v2 file hit `WORKBOOK_LIMIT` although the
approved size policy allowed the actual v1 draft. Checking each
canonical format against the budget separately passed in 25.17 s.
No version from uploaded content directs that choice.

I also ran two processes per schema, with the original v1 exporter
from `c931f41`
and the v2 reader. I verified the receipts, downloaded bytes, SHA-256,
five tables and original report and decision identities. In all three
cases the READY file and original idempotency key stayed valid.
A queued v1 request failed with `VERSION_MISMATCH`. A new key created
a different v2 digest. The approved decision stayed current.

| Source case | Results | Evidence | Issues | Selected |
| --- | ---: | ---: | ---: | --- |
| Unsigned absence | 13 | 337 | 7 | 0 |
| Signed exclusion | 13 | 354 | 5 | 0 |
| Approved choice | 13 | 354 | 0 | 1, WAX.1 |

```sh
cd "$work/p01-cycle"
export FONTCONFIG_FILE=$PWD/zh/font.conf
export XDG_CACHE_HOME=$PWD/zh/cache
soffice -env:UserInstallation=file://$PWD/zh/office --headless --convert-to pdf --outdir zh unsigned/v2-DRAFT.xlsx approved/v2-APPROVED.xlsx
```

The initial local PDF conversion lacked readable CJK fonts and
the first inspection environment lacked fitz. A private font
configuration used the system fonts. With pypdf I verified the
status and continuation notice on all 11 pages of each v2 PDF.
I checked the raster of draft page 6 for the rejected INK.2
explanation, seven references and clipping. I used
LibreOffice. Desktop Excel remains unverified.

```sh
set -eo pipefail
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/browser/test_negative_activation_ui.py \
  tests/browser/test_review_source_context_ui.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/browser/test_other_review_paths.py \
  tests/browser/test_export_flow.py \
  tests/browser/test_review_flow.py \
  tests/browser/test_review_eligibility.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_review_reads.py \
  tests/integration/test_row_issue_evidence.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_limits.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_worker.py \
  tests/integration/test_workbook_explanations.py \
  tests/integration/test_workbook_export.py \
  tests/integration/test_workbook_integrity.py \
  tests/integration/test_workbook_proof.py \
  tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'P01 linked checks completed'
```

The linked checkout passed lint and formatting for 305 files.
Five focused tests passed in 103.78 s. The seven related browser
modules passed 27 checks in 561.40 s. All 103 checks of HTTP
reads, review evidence, export lifecycle, integrity, limits and
the two existing workbook examples passed in 1,297.97 s.
The M1 draft, original pairs and scores reproduced. M2 verified
the three archived model captures and offline controls. No new
model measurement ran here.

Next, review P01 and Q01 independently, then finish the new
source-reader checks before requesting joint approval.

### EG-06 W42–44 · Title and blank cells

2026-12-16. The reviewer accepted W40 and W41 at `8daaf89` and
reported an approval discrepancy. I reproduced it with separate
processes for packages v15 and v16 in a marked test schema.
On the seven-field sheet with a merged A1:K1 and hidden K, v16
reported K1 as obscured on a new import. It passed the strict
check of the older bytes and granted a first signature (200).
The reviewer also signed new orders with an inherited dark
background and a conditional strike. See the
[review](reviews/findings.md#eg-06--title-extent-at-8daaf89).

```sh
set -eo pipefail
cd $work/eg06-w42-before
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu local/merge_orchestrate.py ../w42-old
cd "$work/eg06-v16-title-grid"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py -k 'extended_title or title_grid_can_extend'
$p -Bu local/w42_defaults.py ../w43-before
$p -Bu local/w42_tables.py ../w44-before
cd "$work/eg06-v17-defaults"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_normal_style.py \
  tests/integration/test_native_tables.py -k 'style_on_blank or named_table_beside'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_link_colors.py -k link_colors_require_actual
```

The initial linked-cell fixture omitted the hyperlink on save.
I used an empty string and checked the actual saved link. The
15-case run then had eight failures (6.18 s), followed by 15
passes (5.66 s). The enlarged v16 suite failed 11 of 25 (23.46 s).
The title extent change passed all 25 (26.80 s) and separately
passed all 44 reviewer cases (13.38 s).

The reviewer's 18 default/conditional examples and eight named
table probes exposed W43 and W44. The first positive contrast
control actually had dark text on black. After correcting the
control there were 17 failures and 15 passes (7.64 s). The first
repair detected all affected cells, but four failures (7.87 s)
showed that the B2 messages still pointed to A2 and B3 only.
Adding the follower coordinate passed 32 cases (7.77 s). The
reviewer's linked control then caught a new false positive in
one of 44 probes. I reproduced it on a mapped blank beside a
populated control (one failed, one passed in 4.43 s). Check link
ink only on actual content. Keep inherited and conditional checks
on the blank. Preserve its empty text, source hash and value state.

```sh
set -eo pipefail
cd $work/eg06-v17-full-readback
export PYTHONPATH="$PWD/src:$PWD"
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_normal_style.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py -k 'style_on_blank or named_table_beside or link_colors_require_actual' || exit $?
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py -k 'extended_title or title_grid_can_extend' || exit $?
$p -B -m pytest -p no:cacheprovider -q --tb=short local/w42_probe.py || exit $?
$p -Bu local/w42_defaults.py ../w43-after
$p -Bu local/w42_tables.py ../w44-after
$p -Bu local/w42_public.py ../w43-public
set -eo pipefail
cd $work/eg06-v17-full-readback
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu local/compare_titles.py ../w43-new
set -eo pipefail
cd $work/eg06-v17-full-readback
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu ../w43-reopen.py ../w43-new ../w43-check.log
```

In a private archive including Q01 and P01 I passed 34, 25
and 44 checks (9.60 s, 20.28 s and 11.73 s). All 18 unreadable
positions now failed both checks. The two unrelated empty tables
passed. The six affected tables failed both checks. The two new
order runs identified K1, produced no selections and refused the
first signature with 409 `WORKBOOK_POLICY_CHANGED`.

The four two-process exercises used separate PostgreSQL schemas.
I compared v15 (hidden K, `a23f44b`) and v16 (inherited K
background, `8daaf89`) with v17. Both unsigned decisions lost eligibility before signature.
Both completed approvals retained their exact receipts and evidence.
Partial replacement returned 409. A full upload created generation
two with a new reading ID and unchanged original hash. The old
approval became historical. On each signed path, correcting the
source produced generation three with a fresh signature. I checked
each download against its manifest and reopened all ten v2 workbooks
again. The six approved exports had one LEVEL-A.1 and matching
decision and validation signatures. Four drafts had zero choices,
24 issues each and the K1 locator. All five tables, the original
source hash, run version, generation and knowledge pin matched.
These local probes supplement the permanent regression cases below.

```sh
set -eo pipefail
cd $work/eg06-v17-regression
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
$p -B -c 'import busconfig, tests, pathlib; d=pathlib.Path.cwd();assert pathlib.Path(busconfig.__file__).is_relative_to(d/"src") and pathlib.Path(tests.__file__).is_relative_to(d)'
$p -B -m ruff check --no-cache .
$p -B -m ruff format --no-cache --check src synthetic evals tests scripts
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_normal_style.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py || exit $?
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_review_source_context.py \
  tests/browser/test_workbook_policy_ui.py || exit $?
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_conditional_ink.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_named_styles.py \
  tests/integration/test_xf_visibility.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_date_visibility.py \
  tests/unit/test_knowledge_visibility.py || exit $?
$p -B -m scripts.check_artifacts || exit $?
printf '%s\n' 'W42 through W44 isolated checks completed'
```

The aggregate run used a fresh Git archive of `4b0f022` plus the
tested P01 and W42–44 files. The first development copy also
contained older notes and a standalone reviewer test. I excluded
those by starting from the archive. The 477 expected paths matched,
including the two symbolic links. No extra application or test
file was present. Ruff passed with 305 files formatted.

The first two sets passed (296 in 701.87 s with two warnings from
openpyxl for x14 conditional formatting, 60 in 759.74 s). In the
third, 873 passed and one failed with seven extension warnings
in 368.47 s. The color check still blocked the value, but the
populated B6 in `test_inherited_style_and_explicit_override` lost
the word "inherited" on the source block. I reproduced that
assertion in isolation in 3.09 s. The existing test also requires
the explicitly formatted C6 to retain its value. I restored the
origin on saved default styles without changing the conditions
for rejection or suppressing an explicit override.

Before that diagnostic fix, I checked the combined branch in
the linked checkout with the following commands.

```sh
set -eo pipefail
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_normal_style.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py -k 'extended_title or title_grid_can_extend or style_on_blank or named_table_beside or link_colors_require_actual or run_version_separates' || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/integration/test_negative_activation.py::test_fixed_pool_requires_resolved_composition_before_search tests/integration/test_row_issue_evidence.py::test_signed_exclusion_and_rule_trigger_have_original_rows tests/integration/test_worker_versions.py::test_source_evidence_upgrade_does_not_resume_an_old_assessment tests/integration/test_visibility_upgrade.py::test_unrelated_identity_at_alternate_reading_preserves_approval || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'Combined reader, replay, approval and export checks completed'
```

All 60 focused cases passed in 31.44 s. Another twelve passed
in 178.54 s including the browser, claimed worker, rule citations,
P01 and Q01. M1 reproduction and M2 offline verification passed.

For the corrected run I used a fresh archive of `0d310e3` plus
the seven reader and test changes. The inventory contained exactly
477 expected paths after excluding the desktop metadata. I checked
every executable source and test in this copy against the linked
checkout.

```sh
set -eo pipefail
cd $work/eg06-v17-annotated
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
$p -B -c 'import busconfig, tests, pathlib; d=pathlib.Path.cwd();assert pathlib.Path(busconfig.__file__).is_relative_to(d/"src") and pathlib.Path(tests.__file__).is_relative_to(d)'
$p -B -m ruff check --no-cache .
$p -B -m ruff format --no-cache --check src synthetic evals tests scripts
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visible_values.py::test_inherited_style_and_explicit_override || exit $?
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_conditional_ink.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_named_styles.py \
  tests/integration/test_xf_visibility.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_date_visibility.py \
  tests/unit/test_knowledge_visibility.py || exit $?
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_normal_style.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py || exit $?
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_review_source_context.py \
  tests/browser/test_workbook_policy_ui.py || exit $?
$p -B -m scripts.check_artifacts || exit $?
printf '%s\n' 'Annotated W42 through W44 isolated checks completed'
```

The original test passed in 2.32 s, and the full set of 874
passed in 382.18 s (seven extension warnings). Another 296 passed in 693.05 s
(two x14 warnings) and 60 passed in 836.42 s. M1 reproduction and M2
offline controls passed. No case was skipped.

In a packaging check on the initial source and README I built the
wheel twice in separate directories. The first setup copy omitted
`.python-version`. The installer selected 3.15 and could not find
the matching psycopg binary offline. I copied the repository's
3.12 pin and rebuilt both from scratch with uv 0.13.8.

```sh
# Within each clean input folder for the first command, then the second folder.
uv build --offline --wheel --out-dir artifact
cmp "$out/one/artifact/"*.whl "$out/two/artifact/"*.whl
UV_PROJECT_ENVIRONMENT="$out/env" uv sync --offline --frozen --no-dev --no-install-project
uv pip install --offline --python "$out/env/bin/python" --no-deps "$out/one/artifact/"*.whl
uv pip check --offline --python "$out/env/bin/python"
cd "$out/empty"
BUSCONFIG_DATA_DIR="$out/data" BUSCONFIG_MODEL_MODE=disabled "$out/env/bin/busconfig" doctor
```

Both copies had SHA-256
`41d349557c926dae148ecbb5ea845275ccf4b24b5a10e6ead6048e204544a595`.
All 33 packages were compatible on Python 3.12.1. I used the
installed interpreter with `-IB` outside the checkout to compare
150 application files in the source, ZIP and installation, load
14 templates and six migrations, and import both the API and
branch explanation. No tests, evals, scripts or synthetic package
were importable. The same two older originals failed the strict
check and their repaired copies passed. Doctor confirmed writable
storage and disabled inference. This exercise covered local
installation. T16 owns the container and recovery checks.

After the diagnostic fix I repeated both builds, the comparison,
offline installation, installed imports and strict controls in
`$work/eg06-v17-wheel-inherited`. The two wheels matched at
`590977c80e2aafdccd9af91268779d331af279d0aec5aea43bae8aece9c0ed37`.
All 33 packages, 150 application files, 14 templates and six
migrations passed the same checks. The workbook writer here was
v2. P02 requires another compatibility check.

I also ran the installed command from the empty directory. Here
`$repo` points to the matching checkout and `$work` to the local
scratch folder. The only publication was a private directory.

```sh
set -eo pipefail
out="$work/eg06-v17-wheel-inherited"
cd "$out/empty"
export BUSCONFIG_DATA_DIR="$out/data" BUSCONFIG_MODEL_MODE=disabled PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH
input="$work/w43-new/signed15/bundle"
"$out/env/bin/busconfig" knowledge compile --input "$input/knowledge" --output "$out/demo-release" --publish
"$out/env/bin/busconfig" run --order "$input/orders/E01" --knowledge "$out/demo-release" --model disabled --output "$out/demo-run"
diff -qr "$out/demo-run" "$repo"/docs/examples/m1/E01
```

All eight files matched byte for byte. The disabled-model E01
run proposed LEVEL-A.1, left four applicability questions open
and made zero calls.

I checked the corrected linked checkout separately.

```sh
set -eo pipefail
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_visible_values.py \
  tests/integration/test_indexed_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_normal_style.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py -k 'inherited_style_and_explicit_override or extended_title or title_grid_can_extend or style_on_blank or named_table_beside or link_colors_require_actual or run_version_separates' || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
```

Ruff and formatting passed for 305 files. The 61 selections passed in
29.28 s and the M1 and M2 artifact checks passed. The earlier
P01 review accepted Q01 and requested a further check of a
required lamp under an inactive rule. Next, obtain W42–44 re-review,
complete P02 and repeat the combined review before integration.

### EG-01 P02 · Independent child demand

2026-12-16. The independent [P01 review](reviews/findings.md#eg-01--independently-required-lamp-at-0d310e3)
accepted Q01 and reproduced a labeling defect. I used an isolated
archive of `0d310e3` with the corrected W42–44 files and the new
tests. A three-node search retained an INK.2 constraint on the lamp
after that choice was rejected. The order still required the lamp.
A two-node control had no independent demand. Both failures cited
the rule's source rather than its identifier.

```sh
cd "$work/eg01-p02-guard"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py -k 'guard_source_explains or independent_lamp_stays'
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/browser/test_rejected_dependency_ui.py -k independent_lamp_stays
```

The two workbooks lacked either the parent or the entire explanation.
The first browser test used a CSS ID with an unescaped colon. I
corrected the selector and the test failed on the actual generic
message in 27.74 s. The application fix resolves cited rule rows
from the saved packets. It checks the inactive guard against the
rejected choices and retains the current demand. The v3 writer
and both pages share this lookup. Older files retain their original
bytes and receipts.

```sh
$p -B -m ruff format --no-cache src/busconfig/review/branch_history.py \
  src/busconfig/export/report.py \
  src/busconfig/export/workbook.py \
  src/busconfig/persistence/exports.py \
  tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py
$p -B -m ruff check --no-cache src/busconfig/review/branch_history.py \
  src/busconfig/export/report.py \
  src/busconfig/export/workbook.py \
  src/busconfig/persistence/exports.py \
  tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py
```

Nine passed in 177.69 s. One test checks an exact v2 size limit.
The detailed card showed INK.2, the current positive demand, the
original message and links to logic B4 and B5. A conflicting preview
returned 409. A change to WAX.1 retained generation 1 and yielded
an eligible pair with PULSE.1. The approvals still require a separate
signature. I also ran copies of the independent probes against the
new writer and adapted the queue checks to exercise two earlier
writer versions. Those local tests used isolated schemas and
switched the writer modules within the same process.

```sh
set -eo pipefail
cd $work/eg01-guard-readback
p=$repo/.venv/bin/python
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1 BUSCONFIG_MODEL_MODE=disabled
$p -B -c 'import busconfig, tests, pathlib; d=pathlib.Path.cwd();assert pathlib.Path(busconfig.__file__).is_relative_to(d/"src") and pathlib.Path(tests.__file__).is_relative_to(d)'
$p -B -m pytest -p no:cacheprovider -q --tb=short -s tests/integration/eg01_other_required.py \
  tests/browser/eg01_required_branch.py \
  tests/integration/guard_versions.py || exit $?
printf '%s\n' 'Previous reader controls complete'
```

All eight probes passed in 275.75 s, including the four P02
counterexamples. The two original formats and v3 had 13 result
rows per file. The negative control had 337 evidence rows and
seven issues. The signed WAX.1 order had 354 evidence rows and
no issue. Both older versions retained READY downloads and keys,
including on historical readback. Queued and expired requests
failed with VERSION_MISMATCH. New requests produced v3.
Modified bytes failed even under a recalculated local manifest.

I separately retained the three-node drafts and the replacement
pair in local scratch. The display check used a private LibreOffice
profile, a font cache for the system CJK fonts and copies whose
sheets had no formulas, hyperlinks, external relationships or macros.

```sh
cd "$work/eg01-p02-print"
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/print_guard.py -s
export FONTCONFIG_FILE=$PWD/zh/font.conf XDG_CACHE_HOME=$PWD/zh/cache
soffice -env:UserInstallation=file://$PWD/zh/office --headless --convert-to pdf --outdir zh v3-DRAFT.xlsx v3-APPROVED.xlsx
cd zh
pdftoppm -f 7 -l 7 -singlefile -scale-to 1310 -png v3-DRAFT.pdf p7
pdftoppm -f 1 -l 1 -singlefile -scale-to 1000 -png v3-APPROVED.pdf approved-one
```

The lifecycle check passed in 85.27 s. Both drafts had 13 results,
343 evidence rows, seven open issues and no selections. All eleven
references to the lamp constraint resolved. Download and verification
succeeded before and after changing the parent. The signed result had
13 rows, 345 evidence rows, two selections and no issue. The hashes
were unchanged for both older downloads after replacement.

| Local synthetic copy | SHA-256 |
| --- | --- |
| v2 draft | `d88d0f2a1ec1f1c8a50991c75306c1382149a91803547e8cf18657626ee95caf` |
| v3 draft | `df56e8f849ccf636ff7adcb3ce6f368e1918b72d7b9bb976ae15fe734fd5a580` |
| v3 approved | `22f6b8a427f38d82684fb2a027bb52899310e88f8360a797ac31dc75bba2a8b6` |

I checked the labels and footer text with pypdf on all 12 draft
and 11 approved pages. The draft issue page showed the Chinese
note, original text, BLOCKING and eleven evidence keys. The approval
page showed PULSE.1 and WAX.1. I inspected these two rendered pages
and the browser issue card visually. Desktop Excel remains untested.

I repeated the W42–44 wheel and E01 commands with this source in
`$work/eg01-guard-wheel`. Two builds matched at
`24e10cf3a6e8efc7e76817e37847e5d734be786b4e2f33f72ceaf5517c4c8aaa`.
The offline installation passed dependency, distribution, doctor,
template, migration and prior source checks with workbook-v3.
All eight draft files still matched the recorded example.

```sh
set -eo pipefail
cd $work/eg01-p02-guard
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
$p -B -c 'import busconfig, tests, pathlib; d=pathlib.Path.cwd();assert pathlib.Path(busconfig.__file__).is_relative_to(d/"src") and pathlib.Path(tests.__file__).is_relative_to(d)'
$p -B -m ruff check --no-cache .
$p -B -m ruff format --no-cache --check src synthetic evals tests scripts
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_negative_activation_ui.py \
  tests/browser/test_review_source_context_ui.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/browser/test_other_review_paths.py \
  tests/browser/test_export_flow.py \
  tests/browser/test_review_flow.py \
  tests/browser/test_review_eligibility.py || exit $?
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_reads.py \
  tests/integration/test_row_issue_evidence.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_limits.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_worker.py \
  tests/integration/test_workbook_explanations.py \
  tests/integration/test_workbook_export.py \
  tests/integration/test_workbook_integrity.py \
  tests/integration/test_workbook_proof.py \
  tests/acceptance/test_workbook_examples.py || exit $?
$p -B -m scripts.check_artifacts || exit $?
printf '%s\n' 'P02 related regression checks complete'
```

The 27 browser checks passed in 704.80 s. All 103 related database,
workbook and acceptance checks passed in 1421.07 s. Both offline
artifact checks passed.

For additional upgrade coverage I used pairs of processes on four
private schemas. Each pair used a v15 or v16 reader and then the
v17 reader with the P02 writer. The processes shared the order
store and retained state. The review service ran on loopback.

```sh
set -eo pipefail
cd $work/eg-guard-and-visibility
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu local/compare_titles.py ../guard-visible-outputs 2>&1 | tee ../guard-visible.log
set -eo pipefail
cd $work/eg-guard-and-visibility
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu ../guard-visible-check.py ../guard-visible-outputs ../guard-visible.log
```

Both first signatures on obscured titles returned 409. Both
completed signatures replayed. The current and historical files
retained their selections, hashes and knowledge snapshots through
replacement. The two corrected orders had generation three and
LEVEL-A.1. I reopened all ten workbook-v3 copies independently,
including four drafts with 24 issues each and no selections.

### EG-01 UI01 · Scope of an uncovered requirement

2026-12-16. A longer regression on a clean checkout of
`a23f44b4d9e6617948c09d467cc85e973a35dd86` exposed this defect.

```sh
UV_OFFLINE=1 bash scripts/verify.sh
```

Lint and formatting passed on 302 files. All 927 unit and 2,489
integration tests passed in 419.52 s and 7302.78 s, respectively
(25 integration warnings). The browser suite had 102 passes and one
failure in 1505.97 s. It stopped before acceptance and artifact
checks. The no-packet test at `test_recovery.py:177` found the
tag's logic B4 address on F-LEVEL. I reran that test unchanged
with both W42–44 and P02 in an archive. I added an independent test
for the same finding from both functions and the decision.

```sh
cd "$work/eg-scope-current"
export PYTHONPATH="$PWD/src:$PWD"
p="$repo/.venv/bin/python"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_recovery.py::test_no_packet_keeps_an_independent_evidence_scope
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/test_row_issue_evidence_ui.py::test_uncovered_requirement_keeps_the_order_link_outside_its_function
```

The first command had one pass and the same failure in 78.39 s.
The new test failed in 50.85 s. A local probe found the tag's
address under 全单问题. The F-LEVEL API and excerpt held only trim
A6 through D6. The probe then timed out on an article without an
issue code. I scoped that probe to articles with codes. The view
now identifies the unrelated uncovered demand as 全单需求 and keeps
the link. Linked conflicts involving several functions still retain
their addresses. I kept the regression assertions intact.

```sh
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/browser/test_recovery.py::test_no_packet_keeps_an_independent_evidence_scope \
  tests/browser/test_row_issue_evidence_ui.py::test_uncovered_requirement_keeps_the_order_link_outside_its_function
$p -B -m pytest -p no:cacheprovider -q --tb=short -s tests/browser/scope_example.py
```

All three browser checks passed in 56.91 s. The separate probe
passed in 26.54 s. I inspected both rendered issue cards. F-LEVEL
had the order label and a single link. F-TAG retained the address
in the card and the excerpt. Enter moved focus to the matching
decision row from either page. Neither page overflowed horizontally.

I compared all ten tested source and test files with the linked
checkout and repeated the two wheel builds in `$work/eg01-scope-wheel`.
Both gave SHA-256
`edb147535f2b84b9391d55d1611fcd45ff243213b2472bf6a5a14b6cb85a11b4`.
The installed package had 150 files matching source, 14 working
templates including the updated macro, six migrations and 33 compatible
distributions. Its offline E01 run matched all eight original files.
I ran the following in the linked checkout with the project test
database and local Chromium.

```sh
set -eo pipefail
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_visible_values.py::test_inherited_style_and_explicit_override tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/integration/test_negative_activation.py::test_fixed_pool_requires_resolved_composition_before_search tests/integration/test_row_issue_evidence.py::test_signed_exclusion_and_rule_trigger_have_original_rows tests/integration/test_worker_versions.py::test_source_evidence_upgrade_does_not_resume_an_old_assessment tests/integration/test_visibility_upgrade.py::test_unrelated_identity_at_alternate_reading_preserves_approval || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'Combined reader, replay, approval and export checks completed'
uv run --offline --frozen pytest tests/browser -q --tb=short || exit $?
uv run --offline --frozen pytest tests/acceptance -q --tb=short || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'Combined workflow browser and acceptance checks completed'
```

Ruff and formatting passed on 305 files. The two original style
and signature checks passed in 20.05 s and the next 16 passed
in 256.96 s. Both earlier milestone artifacts reproduced.
All 107 browser tests passed in 1496.04 s, including the
original failure. All 93 acceptance tests passed in 96.50 s.
M1 and M2 artifacts passed again. No case was skipped. The
independent W42–44 review approved the original fixes and
requested changes to three adjacent worksheet cases. Next,
complete those checks, a separate location repair, review of
P02 and UI01 and the combined pre-integration review.

### EG-06 W45–48 · Native worksheet boundaries

2026-12-16. The [review at e245d59](reviews/findings.md#eg-06--three-worksheet-boundaries-at-e245d59)
accepted the title repair but found three adjacent cases and a
location gap. I ran copies of its independent examples in an
isolated archive of that commit with the tested P02 and UI01 files.
All service checks used the project loopback database with fresh
schemas and synthetic Mica workbooks.

```sh
set -eo pipefail
cd $work/eg06-source-extents
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -B -u local/adjacent.py local/before
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_native_grid.py -k "not validation_and_approval"
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_native_grid.py -k validation_and_approval
```

On v17 a shift to B2:H4 exposed a complete preview followed by
strict denial for a conditional, a Normal strike and a dark fill
outside the fields. A named table on unused A4 blocked both reads.
A conditional on real B4 correctly blocked both. All four K2
variants on A2:K2 passed both readers. The D5 link-only row
produced seven additional blocks. The strict reader missed all
three problems there. The new tests had 15 failures and nine
passes in 9.22 s. The HTTP test failed in 14.98 s with no decision.

I separated title membership, the actual table grid and the extra
scope positions. Link-only rows participate without changing their
missing values. Count the projected grid across worksheets before
expanding it. The package version advances to v18.

```sh
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_native_grid.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity
$p -Bu local/adjacent.py local/after
```

All 26 passed in 27.68 s. The extended scope kept seven blocks.
Each of the four affected K2 cases now identifies that member.
Only B4 blocked the shifted table. All three marked link cases
gave incomplete previews and failed the strict read.

I repeated the broader checks on these W45–47 files before
the additional W48 location change below. The clean copy excluded
the private review scripts.

```sh
set -eo pipefail
cd $work/eg06-grid-check
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
$p -B -c 'import busconfig, tests, pathlib; d=pathlib.Path.cwd();assert pathlib.Path(busconfig.__file__).is_relative_to(d/"src") and pathlib.Path(tests.__file__).is_relative_to(d)'
$p -B -m ruff check --no-cache .
$p -B -m ruff format --no-cache --check src synthetic evals tests scripts
nice -n 5 $p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_grid.py \
  tests/integration/test_native_formulas.py || exit $?
nice -n 5 $p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_visible_values.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_conditional_ink.py \
  tests/integration/test_conditional_fill.py \
  tests/integration/test_named_styles.py \
  tests/integration/test_xf_visibility.py \
  tests/integration/test_graphic_visibility.py \
  tests/integration/test_date_visibility.py \
  tests/unit/test_knowledge_visibility.py || exit $?
nice -n 5 $p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_indexed_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_normal_style.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py || exit $?
nice -n 5 $p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_profiles_http.py \
  tests/integration/test_review_source_context.py \
  tests/browser/test_workbook_policy_ui.py || exit $?
$p -B -m scripts.check_artifacts || exit $?
printf '%s\n' 'Grid W45 through W47 isolated checks completed'
```

The 80 grid and formula checks passed in 34.08 s. The next 874
passed with seven warnings in 427.02 s.
For the wider visibility tests 296 passed in 672.35 s with 2 warnings.
For the service and UI cases 60 passed in 671.02 s.
Both offline artifact checks passed.

I added real approval controls for an internal link at trim C8
and a two-caption test. I also checked an obscured scope follower
in a hidden column.

```sh
cd "$work/eg06-source-extents/local/version17"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_native_grid.py -k "signed_trim or only_its_group"
cd "$work/eg06-grid-locations"
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/integration/test_native_grid.py -k hidden_marked_follower
```

Two tests failed and the plain link control passed against v17 in
39.91 s. The separate locator test failed in 8.66 s on W45–47.
Report B2 before the hidden-column check while keeping the B3
header, A2 caption and B4 block. The first 56 checks had 55 passes
in 71.28 s. The trim test used the ordinary domain denial helper.
The approval handler checks the original file first. I used the
existing source denial helper to require HTTP 409 with
WORKBOOK_POLICY_CHANGED, false eligibility and no signature.
A copied review test initially imported the parent checkout's
test configuration. I set the checkout and configuration paths
explicitly before rerunning the probes.

```sh
set -eo pipefail
cd $work/eg06-grid-locations
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -B -m pytest -p no:cacheprovider -q --tb=short -c "$PWD"/pyproject.toml --rootdir="$PWD" --basetemp=../grid-contract/review-run ../grid-contract/test_extent_contract.py
cd $work/eg06-grid-locations
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_grid.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved tests/integration/test_normal_style.py::test_style_on_blank_title_band_and_mapped_cells || exit $?
set -eo pipefail
cd $work/eg06-grid-locations
export PYTHONPATH="$PWD/src:$PWD"
p=$repo/.venv/bin/python
"$p" -Bu ../grid-contract/extended.py ../grid-contract/sparse-v18
```

The reviewer's separate 16 cases all passed in 7.70 s, followed by
56 passes in 56.25 s. The marked C8 remained blank with its original
link and was UNRESOLVED. Its plain control retained MISSING and could
be signed. Only fields under the obscured scope lost their mapping.

After the location change, I ran the parser regression again.
The first run omitted the disposable database environment. It
had 486 passes, one warning and nine setup errors in 95.56 s.
I reran the entire group against the marked test database.

```sh
set -eo pipefail
cd $work/eg06-grid-locations
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_normal_style.py \
  tests/integration/test_native_formulas.py || exit $?
"$p" -B -m ruff check --no-cache .
"$p" -B -m ruff format --check --no-cache src tests synthetic evals scripts
```

All 495 passed in 176.36 s, with one openpyxl warning for the
extension fixture. Lint and format checks passed on 306 files.

I exercised the earlier seven ZZ title budgets, six malformed tables
and 48 additional combinations of column offset, blank gap, title
and scope ranges, original or inherited ink and paper, explicit
overrides, conditional rules, hidden positions and table styles.
Each of the 48 retained seven data blocks and the original digest. With
the scope extended through ZZ, the measured preflight limits were
751 positions or 1,453 with both merges. Both passed at the limit
and failed one below. A linked row intersecting 20 body rows and
21 fields needed 421 positions including the title. Both stored
modes enforced 421 on one sheet and 842 on two.

I exercised two additional upgrade pairs for each case using
different processes with the same private store and PostgreSQL
schema. For K2 I used the W45–47 copy. For C8 I used the final
locator fix. Each input came from the v17 copy with the v3 writer.

```sh
set -eo pipefail
cd $work/eg06-source-extents
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu local/scope_stages.py ../scope-extent-output 2>&1 | tee ../scope-extent.log
set -eo pipefail
cd $work/eg06-source-extents
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu local/check.py ../scope-extent-output ../scope-extent.log
set -eo pipefail
cd $work/eg06-grid-locations
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/linked-trim-stages/probe.py ../trim-extent-output 2>&1 | tee ../trim-extent.log
set -eo pipefail
cd $work/eg06-grid-locations
export PYTHONPATH="$PWD/src:$PWD"
$repo/.venv/bin/python -Bu $work/linked-trim-stages/check.py ../trim-extent-output ../trim-extent.log
```

Both first signatures returned 409 WORKBOOK_POLICY_CHANGED without
creating approvals. Both old signatures and uploads replayed.
Partial replacement returned 409 in the signed flows. Complete replacement gave the
changed reading a new document ID with the original byte hash.
The two K2 drafts had no selection and 38 issues each. The two
C8 drafts retained LEVEL-A.1 and 11 issues each. All four were ineligible
for approval. In both signed flows generation three could approve only
LEVEL-A.1 after correction. Ten independently opened exports
matched the file digests, scopes, generations, original hashes,
execution versions, knowledge pins, report identities and five
worksheet layouts. The current and historical approved copies
retained the signed hashes.

I repeated the two offline builds and the isolated installation
used for UI01 in `$work/eg06-scope-v18-wheel`. Both wheels gave
`29033a772bac76151a5651b8b884123147ca30fbde47030eeaee7bb70ca9bd28`.
The 150 installed application files matched the source. All 14
templates compiled and six migrations loaded. The installed reader
refused the four earlier obscured originals and accepted all four
corrections. The 33 distributions passed the dependency check.
Doctor and the offline CLI passed. The eight E01 files matched the
recorded draft exactly. This was a local check, with no publication.

I ran the following after comparing the four changed application
and test files with the linked checkout.

```sh
set -eo pipefail
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_native_grid.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved tests/integration/test_normal_style.py::test_style_on_blank_title_band_and_mapped_cells tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_indexed_colors.py::test_title_grid_can_extend_beyond_data_columns tests/integration/test_visibility_upgrade.py::test_same_bytes_reimport_preserves_old_reading_and_runs_new_one tests/integration/test_row_issue_evidence.py::test_signed_exclusion_and_rule_trigger_have_original_rows tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_recovery.py::test_no_packet_keeps_an_independent_evidence_scope tests/browser/test_row_issue_evidence_ui.py::test_uncovered_requirement_keeps_the_order_link_outside_its_function tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W45 through W48 current application checks completed'
```

Lint and formatting passed on 306 files. In the first group
57 passed in 49.04 s. In the next, 43 passed in 339.93 s.
M1 and M2 artifacts passed. No case was skipped. Next, request
independent review of the three grid cases and location fix,
resolve EG-01 P03, then complete the joint review and verify
integration before T15.

### EG-01 P03–05 · Distinct rule references

2026-12-16. The [review at a73cd7b](reviews/findings.md#eg-01--rule-and-function-references-at-a73cd7b)
verified P01, P02 and UI01. I replayed its F-LAMP collision in
a disposable copy at 40ef44c. The original probe was outside the
fixture tree and had five setup errors in 4.16 s. Inside the
integration suite three failed and two passed in 29.32 s. Two
failures assumed a full product of parent choices. The reviewer
and I checked the actual rejections including the separate resource
conflict. The remaining failure labelled the WAX.1 rejection with
INK.2 as well.

```sh
cd $work/eg01-namespace
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short local/local_guard.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/local_namespace.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_rule_references.py \
  tests/browser/test_rejected_dependency_ui.py::test_a_function_id_cannot_imply_an_unrelated_guard
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_rule_references.py::test_signed_revision_with_an_inactive_homonymous_rule
```

Six tests failed in 80.39 s, including the Chromium drill-down,
before adding the separate approved case. That case failed in
20.04 s after a successful signature. Repeated strings across the
function, configuration, policy and rule roles were sufficient to
break export. Test data and service schemas were synthetic and
isolated throughout.

For new jobs I changed the guard lookup to require its recorded
source row. In the v4 report, rule references have a distinct
key even when they share an ID with a negative demand. Use the
saved negative and the rule source to restore each established
role. The decision, approval hashes and selection do not change.
Prior requests keep the projection recorded for their version.

I repeated the third command above with both fixes and the
approval regression. All seven passed in 113.71 s. A further
positive control for an active edge initially required the
entire order to have no issues. It failed in 24.69 s because
other functions retained DEMAND_UNDETERMINED. The final test
checks those issues and their links and excludes an erroneous
dependency failure. I also added a v3 readback test.

```sh
set -eo pipefail
cd $work/eg01-typed-rules
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -B -m ruff check --no-cache .
"$p" -B -m ruff format --check --no-cache src tests evals scripts synthetic
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_export_text.py \
  tests/acceptance/test_workbook_examples.py || exit $?

$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py
cd $work/eg01-typed-replay
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/four_versions.py \
  tests/integration/guard_versions.py \
  tests/integration/local_guard.py \
  tests/browser/local_scope.py -s
```

The two longer commands began before a session interruption.
I excluded both partial runs from my counts and ran both from
the start. In the clean copy, lint and formatting passed for
307 files. The three unit and example checks passed in 4.27 s,
then all 18 integration and browser checks passed in 373.26 s.

The 14 readback and boundary cases passed in 573.25 s. With
the same draft and a single isolated schema I loaded each writer
from its source snapshot at 8daaf89, 0d310e3 and 40ef44c, then
the v4 candidate. Each copy had 13 results, 343 evidence entries,
seven issues and 11 links on the checked finding. I verified
the original receipts, changed bytes, late jobs and signed
replacement. The separate paired draft and approval tests for
v1, v2 and v3 each matched their originals. The real decision,
F-TAG and F-LAMP screens all identified WAX.1 alone. Standalone
and queued reports both succeeded. The cross-function controls
reached logic E4.

I checked the seven files against the linked checkout and ran
the broader export regression with the model disabled and a
separate PostgreSQL test schema per service fixture. Its first
invocation ended without a test summary after a session interruption.
I verified the original processes were gone and the project
database still had its test marker. I repeated the whole check
with two threads for the formatter.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/unit/test_export_text.py \
  tests/integration/test_declared_export.py \
  tests/integration/test_export_limits.py \
  tests/integration/test_workbook_integrity.py \
  tests/integration/test_workbook_explanations.py \
  tests/integration/test_workbook_export.py \
  tests/integration/test_workbook_proof.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_worker.py \
  tests/browser/test_export_flow.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'P03 and P04 export and branch regression completed'
```


All 120 cases passed in 1942.61 s. Ruff, formatting for 307 files,
the M1 and M2 artifact checks and `git diff --check` passed.

While those tests ran I tried another native order. An unresolved
hard rule used its own revision as the resolution target. Giving
the rule the name F-CALL linked an unrelated family to the socket
question. The service correctly rejected approval.

```sh
cd $work/eg01-typed-replay
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/unknown_rule_target.py -s
cd $work/eg01-rule-owner
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_rule_references.py::test_unknown_rule_condition_follows_its_effect
```

The probe failed in 30.70 s. All three new tests failed in
60.62 s. I retained the original target in Open Issues and used
the rule's effect for the affected families only when the saved
row confirms the target is a rule. A planner question with the
same code keeps its ordinary function target. A missing rule
context stays with the order. In v4 only, the exporter also
distinguishes rule references before consulting the subject index.

The same three tests passed in 66.75 s, with checked issue keys,
source row, configuration families, candidate messages, original
target and legacy behavior. The projection and tests passed
`ruff check --no-cache` and `ruff format --no-cache`.

I compared the earlier writer modules against Git with
`git show` and `cmp`. A shell substitution in the first
comparison misread the ref. I used a braced revision and all
three sets matched. I repeated the version and display checks
with the P05 files, including the original F-CALL reproduction.

```sh
cd $work/eg01-rule-owner-replay
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/four_versions.py \
  tests/integration/guard_versions.py \
  tests/integration/local_guard.py \
  tests/browser/local_scope.py -s tests/integration/unknown_rule_target.py
```

The 15 cases passed in 679.94 s. I reopened all four draft
formats and compared the issued v1, v2 and v3 receipts with
the v4 results for the same decisions. The paired drafts had
13 configurations, 337 evidence rows and seven issues. The
signed WAX.1 files had 13 configurations, 354 evidence rows
and no issues. I checked the rejected choice, subsequent
replacement, historical signature and preserved downloads.
The separate uncovered-row checks reached logic E4 from both
F-TAG and F-LEVEL. In the original F-CALL reproduction, only
the two F-LAMP results linked to I-004.

After I compared the seven files with their isolated copies
and ran lint and formatting on the linked branch, I ran

```sh
set -eo pipefail
test ! -e $work/eg01-v4-tables && test ! -L $work/eg01-v4-tables || exit 1
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest --basetemp=$work/eg01-v4-tables -q --tb=short tests/unit/test_export_text.py \
  tests/integration/test_declared_export.py \
  tests/integration/test_export_limits.py \
  tests/integration/test_workbook_integrity.py \
  tests/integration/test_workbook_explanations.py \
  tests/integration/test_workbook_export.py \
  tests/integration/test_workbook_proof.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_worker.py \
  tests/browser/test_export_flow.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'P03 through P05 export and branch regression completed'
```

All 123 tests passed in 1575.96 s. Lint, formatting for 307 files,
the M1 and M2 artifact checks and `git diff --check` passed.

I opened the branch's three new v4 synthetic outputs with
openpyxl. Each had five sheets, 13 configuration rows and
unique evidence keys. Every issue's links matched its count
and resolved to entries. I checked the ZIP parts, formulas,
hyperlinks and external references before rendering byte-identical
copies in a private LibreOffice profile.

```sh
cd $work/eg01-v4-display
$repo/.venv/bin/python -B verify.py $work/eg01-v4-tables
shasum -a 256 *.xlsx
export FONTCONFIG_FILE=$PWD/zh/font.conf
export XDG_CACHE_HOME=$PWD/zh/cache
fc-match :lang=zh-cn
soffice -env:UserInstallation=file://$PWD/zh/office --headless --convert-to pdf --outdir zh rejected.xlsx signed.xlsx question.xlsx
set -eo pipefail
cd $work/eg01-v4-display/zh
for pair in question:6 signed:1 rejected:6;do
  name=${pair%%:*}
  n=${pair##*:}
  pdftoppm -f "$n" -l "$n" -singlefile -scale-to 1340 -png "$name.pdf" "$name-page"
done
ls -lh *page*.png
```

The diagnostic scripts and rendered PDFs stay in ignored storage.
The exports used different test orders from the earlier replay.

| Checked print page | Evidence rows | Issues | Visual check |
| --- | ---: | ---: | --- |
| rejected, 6 | 357 | 5 | Two F-LAMP conflicts. I-001 names INK.2, I-002 names WAX.1. Each has 11 links. |
| signed, 1 | 354 | 0 | APPROVED. Only WAX.1 is marked selected. INK.2 retains its failed combination. |
| question, 6 | 337 | 4 | I-004 retains F-CALL as the target, F-LAMP as the affected function and E-293 as the source. |

Each workbook produced 11 pages. I checked status and the full
electronic evidence reminder on all 33 using pypdf, then visually
inspected these three PNGs. The first font lookup reported
LastResort and `pdffonts` was unavailable. The rendered images
showed readable Chinese and English and the relevant rows fit.
This did not test Excel on Windows.

Next, request an independent review of P03–05 and finish the
separate worksheet repairs. No local integration or registration yet.

### EG-06 W49–51 · Scope anchors and redirected links

2026-12-16. I repeated the [two independent findings at
40ef44c](reviews/findings.md#eg-06--scope-anchors-and-redirected-links-at-40ef44c)
on an isolated copy. This work used only invented Mica workbooks
and separate schemas on the marked PostgreSQL test database.

```sh
set -eo pipefail
cd $work/w50-upgrade/version18
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -B -m pytest -p no:cacheprovider --tb=short -q -c "$PWD/pyproject.toml" --rootdir="$PWD" --basetemp="$PWD/../v18-red" ../test_v18_boundaries.py
set -eo pipefail
cd $work/w50-upgrade/version18
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -Bu ../near_public.py ../http-v18 left offset left-a4 left-a2 left-b4
```

Six failed and nine passed in 5.93 s. W49 added a nonexistent
A4 and stopped approval. The otherwise equivalent B2:H2 control
approved LEVEL-A.1. W50 visited 520 positions for each redirected
link example, over the 320 limit. The independent implementer
also confirmed W51 with two link forms and a merged range
past XFD. A preflight test on v18 failed all three invalid cases
and passed the three controls.

In the isolated implementation directory the owner ran the
following. The baseline helper loaded the two original reader
modules from 40ef44c. The comparison scripts and synthetic scratch
files remained outside Git.

```sh
cd $work/eg06-band-anchor
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -B -m pytest -p no:cacheprovider -p local.use_v18 -q --tb=short tests/integration/test_scope_anchors.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_scope_anchors.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity
$p -B -m pytest -p no:cacheprovider -q --tb=short local/test_v18_boundaries.py local/test_anchor_adjacent.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_grid.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_strings.py::test_link_metadata_cannot_introduce_a_value_into_a_blank_cell tests/integration/test_native_strings.py::test_hyperlink_cannot_create_the_revision_title tests/integration/test_native_strings.py::test_link_target_cannot_become_a_truncated_order_value tests/integration/test_native_order_markers.py::test_formula_with_empty_cache_remains_unknown -k 'not validation_and_approval and not signed_trim'
shasum -a 256 -c local/hashes-v19.txt
```

The first tests reproduced 12 failures and 13 passes on v18.
With all added cases the v18 baseline had 16 failures and 18 passes.
On v19 the three groups passed 35, 36 and 151 checks. The last
group excluded three service cases for the database run.
I reviewed the patch and matched all four file digests.

V19 covers the full caption without inventing a column below
an unused anchor. It records the original blanks and absent caches
for effective links and uses those positions in the two views.
Both examples used zero cells in a streaming rectangle. It checks
order links and merges through XFD. The value parser stays at v2.
I tested the four files with the P03 and P04 candidate.

```sh
set -eo pipefail
cd $work/eg06-band-clean
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -B -m ruff check --no-cache .
"$p" -B -m ruff format --check --no-cache src tests evals scripts synthetic
"$p" -B -m pytest -p no:cacheprovider --tb=short -q -c "$PWD/pyproject.toml" --rootdir="$PWD" --basetemp="$PWD/../w50-upgrade/v19-regression" ../w50-upgrade/test_v18_boundaries.py
"$p" -B -m pytest -p no:cacheprovider --tb=short -q tests/integration/test_scope_anchors.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity
set -eo pipefail
cd $work/eg06-band-clean
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -Bu ../w50-upgrade/near19.py ../w50-upgrade/http-v19 left offset left-a4 left-a2 left-b4
```

Ruff passed on 308 files. All 15 independent probes passed in
9.39 s and 35 tests passed in 8.37 s. The two caption positions
and A4 decoration produced seven fields and approved LEVEL-A.1.
A2 and B4 interference blocked approval with HTTP 409
WORKBOOK_POLICY_CHANGED. The former invalidated its own group,
the latter the affected field. No formulas were evaluated.

For an upgrade trial I used v18 and v19 processes on one
private file store and database. The first probes had incorrect
expectations about document and inventory IDs. I repeated the
flow in a fresh schema after checking the registry and input
generation contracts.

```sh
set -eo pipefail
cd $work/eg06-band-clean
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -Bu ../w50-upgrade/run.py ../band-19-readback 2>&1 |tee ../band-19-stage.log
"$p" -Bu ../w50-upgrade/check.py ../band-19-readback ../band-19-stage.log
set -eo pipefail
cd $work/eg06-band-clean
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -Bu ../w50-upgrade/run2.py ../band-19-replay 2>&1 |tee ../band-19-replay-stage.log
"$p" -Bu ../w50-upgrade/check2.py ../band-19-replay ../band-19-replay-stage.log
set -eo pipefail
cd $work/eg06-band-clean
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -Bu ../w50-upgrade/run3.py ../band-19-evidence 2>&1 |tee ../band-19-evidence-stage.log
"$p" -Bu ../w50-upgrade/check2.py ../band-19-evidence ../band-19-evidence-stage.log
```

The v18 input included a conditional format on A4 in the
unused margin. The old preview and upload replayed. The v19
reader denied signature of the old unresolved decision. A partial
retry failed with UNSUPPORTED_ORDER_CONTEXT. A complete explicit
replacement retained the inventory and original hashes. The
seven real blocks compared equal. Only the synthetic A4 block
was absent. Input generations one and two had distinct
`linked_order_v1` hashes. An identical repeat returned
UNCHANGED_INPUT. The writer, API and an independent reopen
verified the historical draft with 17 issues and the new signed
LEVEL-A.1 approval with none. Both had the five expected sheets,
correct scope, original hashes and execution versions.

I built the v19 plus P03–04 wheel twice in
`$work/eg06-scope-v19-wheel` as in the preceding run.
SHA-256 was
`ad411ab7048a2dead280460844842a8b6c3fee8753e58fd76a7138d11fd22f8f`.
The 150 application files, 14 templates, six migrations and 33
installed distributions passed. The earlier four obscured
originals and four repairs had the expected dispositions and
the E01 draft matched the recorded files.

I compared all 11 affected application and test files in the two
isolated copies, combined copy and development preflight with
`cmp` and `shasum -a 256`. I built and installed the combined
wheel again with P05 and v19, using `$work/eg-v19-rule-wheel`
for both builds. Both yielded
`f75e7143338a2148dfac08260080dd1a140895da4e30d177ce29a297cde965b5`.
The same package inventory, compatibility checks, eight file
dispositions, offline doctor and E01 draft passed.

```sh
set -eo pipefail
cd $work/eg-m4-integration-v19
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
nice -n 10 "$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_normal_style.py || exit $?
nice -n 10 "$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_tables.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_native_profiles_http.py || exit $?
nice -n 10 "$p" -B -m scripts.check_artifacts
printf "%s\n" "v19 native regression complete"
```

The two groups passed 558 cases in 215.46 s and 151 cases in
1031.89 s. The three warnings were from openpyxl reading x14
conditional formatting. Both affected cases retained the original
and blocked signature. M1 and M2 artifact checks passed.

I repeated the upgrade with the combined files. I also started
with a signed v18 order whose caption started at B2. I retained
its v3 file and compared the v4 reissue in both current and
historical scope. The following probes used the actual services,
export worker and separate PostgreSQL schemas.

```sh
set -eo pipefail
cd $work/eg-m4-integration-v19
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -Bu ../w50-upgrade/run3.py ../band-19-owner 2>&1 |tee ../band-19-owner-stage.log
"$p" -Bu ../w50-upgrade/check2.py ../band-19-owner ../band-19-owner-stage.log
"$p" -Bu ../w50-upgrade/run4.py ../band-19-signed 2>&1 |tee ../band-19-signed-stage.log
"$p" -Bu ../w50-upgrade/run5.py ../band-19-approved 2>&1 |tee ../band-19-approved-stage.log
"$p" -Bu ../w50-upgrade/run6.py ../band-19-both 2>&1 |tee ../band-19-both-stage.log
"$p" -Bu ../w50-upgrade/run7.py ../band-19-retain 2>&1 |tee ../band-19-retain-stage.log
"$p" -Bu ../w50-upgrade/check4.py ../band-19-retain ../band-19-retain-stage.log
```

The old unsigned order again yielded a 17-issue historical draft
and a new approval with no issues. For the signed case I initially
expected STALE_REVISION and then STALE_GENERATION on the stale
current export. Generation takes precedence and the HTTP boundary
returns STALE_INPUT_GENERATION. The next run correctly refused
the original approval key for the second decision with
IDEMPOTENCY_CONFLICT. I retained these refusals as assertions.
With a fresh key, both approvals replayed by their own keys and
only the second was current. The original download remained
byte-identical. I reopened all four signed exports and compared
the first three with openpyxl using `$repo/.venv/bin/python -B`.
All 13 results, 358 evidence rows, zero open issues and one
coverage row agreed. Of 75 manifest entries only the writer
version changed on reissue. Historical scope changed one more.
The new input kept LEVEL-A.1 but changed source, payload
and validation hashes.

I also ran the wheel on Linux x86_64, Python 3.12.16, as UID
10001. The local tool image had the locked dependencies.
I sent a checked archive to a disposable container with network
disabled, a read-only root and a temporary working directory.

```sh
sudo docker run --rm -i --pull never --network none --read-only \
  --cap-drop ALL --tmpfs /tmp:rw,exec,nosuid,size=512m -w /tmp \
  sha256:e4c460bc6f8f8aede5a1411bce400972c3782d842507260858009b8a07fcfe93 \
  /bin/sh -euc 'cat > input.tgz; echo 1804052d5360af1611d2b92999292bb06136b2b16d7bd4a889dde6451aa74408  input.tgz |sha256sum -c -;tar -xzf input.tgz;sh check.sh'
```

Inside it I used `uv pip install --offline --no-index --no-deps`,
`uv pip check --offline`, `python -IB inspect19.py`,
`busconfig doctor`, `busconfig knowledge compile --input
bundle/knowledge --output work/release --publish` and
`busconfig run --order bundle/orders/E01 --knowledge work/release
--model disabled --output work/draft`. The first 21-file archive
omitted the inventory for E01. The command exited 2. In the
22-file archive I retained that refusal on a separate incomplete
directory with no output and included the original
`bundle/manifest.json` in the complete case. All 150 installed
package files, 14 templates, six migrations, 33 distributions
and eight reader decisions passed. I verified SHA-256 for the
five new knowledge files and all eight E01 outputs against macOS.
The two sets matched exactly. This was an offline package check
with development settings. The T16 service exercise still follows
evaluation.

On the linked branch after a8bd753 I checked the four files
against the isolated copy and ran both groups again.

```sh
set -eo pipefail
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved tests/integration/test_normal_style.py::test_style_on_blank_title_band_and_mapped_cells tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_indexed_colors.py::test_title_grid_can_extend_beyond_data_columns tests/integration/test_visibility_upgrade.py::test_same_bytes_reimport_preserves_old_reading_and_runs_new_one tests/integration/test_row_issue_evidence.py::test_signed_exclusion_and_rule_trigger_have_original_rows tests/integration/test_rule_references.py \
  tests/browser/test_rejected_dependency_ui.py::test_a_function_id_cannot_imply_an_unrelated_guard tests/browser/test_recovery.py::test_no_packet_keeps_an_independent_evidence_scope tests/browser/test_row_issue_evidence_ui.py::test_uncovered_requirement_keeps_the_order_link_outside_its_function tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W49 through W51 current application checks completed'
```

Both groups passed, 91 in 29.52 s and 45 in 303.47 s.
Ruff checked the repository, 308 files passed formatting and
M1 and M2 reproduced. The working diff passed whitespace checks.
Next, request independent review of W49–51, complete the M0
repairs and repeat the pre-integration review.

### M0-01 · Preserve numeric facts before hashing

2026-12-16. The [independent M0 check](reviews/findings.md#m0--independent-foundation-recheck-at-40ef44c)
found a loss of precision before the decision hash check. At
40ef44c a small Python probe substituted 1e-400 for zero in
serialized decision JSON. The original zero digest still passed.
The same happened with long decimals and their rounded values.
Python Decimal and Fraction objects entered as floats.

In an isolated archive I added four JSON substitutions, five
Python coercions and a control with supported values. In this
record `$work` denotes the private, ignored `runtime/m4-local`
and `$repo` the project checkout. Only the named local synthetic
test database was used.

```sh
cd $work/m0-number-types
export PYTHONPATH="$PWD/src:$PWD"
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_identity_contracts.py -k 'numeric_coercion or json_rounding or numeric_types_keep'
```

Before the change nine failed and the control passed in 1.14 s.
I checked the original Python types recursively and applied
the existing decimal round-trip check when reading JSON,
before conversion. After formatting and lint, all ten passed
in 0.70 s. I also encoded 24,999 finite values in a nested
source assertion and decision using canonical JSON and Pydantic.
With seed 1938115 the probe sampled 25,000 random bit patterns,
kept finite ones and included signed zeros, subnormals and
extremes. Both records read back every float bit in both formats.

```sh
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_selection_contracts.py \
  tests/unit/test_settings.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/integration/test_native_precision.py
cd $work/eg-m4-foundation
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/unit
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_review_http.py::test_fact_false_is_distinct_from_zero_and_missing tests/integration/test_review_http.py::test_clarification_never_rounds_original_numbers tests/integration/test_revision_repository.py \
  tests/integration/test_persistent_identity.py \
  tests/integration/test_workflow_consistency.py \
  tests/integration/test_model_adapter.py \
  tests/integration/test_input_bindings.py \
  tests/integration/test_export_worker.py::test_worker_download_receipt_and_idempotency
```

The first command initially passed 204 with two database setup
errors in 48.25 s. I supplied the test database variable to
the isolated process and repeated the command. All 206 passed
in 60.38 s. I then combined the three changes with the eleven
verified P03–05 and W49–51 files over 40ef44c. All 937 unit cases
passed in 384.43 s. The integration selection passed 121 in
416.22 s with PostgreSQL, application endpoints and local model
doubles. I compared the three files by digest and byte before
running the following on the repair branch.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_selection_contracts.py \
  tests/unit/test_settings.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_review_http.py::test_fact_false_is_distinct_from_zero_and_missing tests/integration/test_review_http.py::test_clarification_never_rounds_original_numbers tests/integration/test_revision_repository.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-01 identity, old artifacts and precision checked'
```

The branch checks passed, 178 in 88.02 s. Ruff, formatting,
artifact replay for M1 and M2, and the Git diff checks passed.

For an installed-package check I repeated the v19 wheel procedure
above from `$work/eg-m4-foundation` into two empty build trees
under `$work/eg-v19-foundation-wheel`. Both offline builds had
SHA-256 `a8acdb1603c3513e73cb2ae63a8a857fac8e201992484f90e4e62a8e6206c475`.
I installed the identical file on macOS Python 3.12.1 and
in the isolated x86_64 Linux test container, Python 3.12.16,
UID 10001 with network disabled. The Linux input contained
22 explicitly inventoried files. The package and dependencies
passed `uv pip check --offline` on each platform. All 150
application files matched, 14 templates loaded, six migrations
and eight worksheet dispositions passed. Neither process
could import synthetic, tests, scripts or evals.

I added this check to each installed-wheel probe.

```python
from hashlib import sha256
from busconfig.domain.contracts import SourceAssertion, ValueState
from busconfig.domain.serialization import canonical_json
from decimal import Decimal
from fractions import Fraction
a=SourceAssertion(assertion_id='DEMO-NUM',subject_id='DEMO-Z',property='cycle',source_block_ids=('DEMO-B2',),statement_scope='CURRENT_ORDER',value_state=ValueState.KNOWN,value={'values':[False,0,-0.0,0.0,"",1.25,5e-324,123456789012345678901234567890]})
raw=canonical_json(a)
assert raw.count(b',0.0,')==1
assert canonical_json(SourceAssertion.model_validate_json(raw))==raw
assert canonical_json(SourceAssertion.model_validate_json(raw.replace(b'1.25',b'125.00e-2')))==raw
for token in [b'1e-400',b'-1e-401',b'0.99999999999999999']:
    try:SourceAssertion.model_validate_json(raw.replace(b',0.0,',b','+token+b','))
    except ValueError:pass
    else:raise AssertionError(token)
for bad in (Decimal('0.1'),Fraction(1,3)):
    try:a.model_copy(update={'value':{'choice':[bad]}})
    except ValueError:pass
    else:raise AssertionError(bad)
print("installed numeric round trips and five refusals verified",sha256(raw).hexdigest())
```

Both reported
`dbce499c52f616638d88fdb576a04a3df8f72d646aaebd6aac7891387990e78a`.
The Linux run refused a missing order inventory and left no output.
With the original inventory the five knowledge files and eight
E01 files matched their macOS digests. These were offline checks
of this repair under development settings. No service deployment
or recovery test was counted here.

Next, complete the native fixture repairs. Recheck both T01
and T02 independently before closing the M0 findings.

### M0-02–04 · Anchor identity and input isolation

2026-12-16. The [foundation review](reviews/findings.md#m0--independent-foundation-recheck-at-40ef44c)
found three additional issues in the synthetic fixture path.
I assigned the repair to an isolated development copy of 40ef44c.
The source author and the reviewer were different agents.
No changes to authored inputs, manifest, reference outcomes,
family assignments or native files were needed.

With freshly pinned inputs, four reserved headings reached
logic D3:G3. The M32 historical alias wrote OLD over DIAL-A,
and on M36 the same heading reclassified BEACON-PAIR. Editing
the family and manifest together moved a known variant. The
developer observed 22 failures and eight passes for labels and
families. The column and row cases initially had eight failures,
including a case-sensitive assertion on the word row. With
the assertion corrected, seven failed and seven passed.
Four additional mixed spelling cases failed during self-review.

The fix checks compact field names, including the original
case-insensitive forms, before rendering. Known near duplicates
remain bound by order. A single mapping controls scope, header
and authored cell position. Separate development checks covered
49 targeted cases and 96 anchor cases. The latter passed in
58.40 s. With no importable `evals` the CLI generated 29 files
identical by SHA-256 to the repository pack. A separate in-memory
reopen verified scope, heading and DIAL-A in XFD2:XFD4.

I read the diff, verified four file digests and copied just the
test to a separate clean archive. On the unmodified source 32
failed and 17 passed in 39.99 s. One mixed-case form was already
caught by the old code. After applying the same three implementation
files I repeated the focused command and checked all 29 native
file hashes again. All 49 tests passed in 29.04 s. All names
and bytes matched the pack.

```sh
set -eo pipefail
cd $work/m0-red-green
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'correct_answer_header or compact_evaluation_key or engineering_expectation or near_duplicate or relabelled or column_alias or noncanonical_native or render_uses_native_columns or untraceable_rows'
$p -PB -m synthetic.renderers.fixtures --suite anchors --output native
$p -PB - <<'PY'
from hashlib import sha256
from pathlib import Path
def inventory(path):
    return {p.relative_to(path):sha256(p.read_bytes()).hexdigest() for p in Path(path).rglob('*') if p.is_file() and not p.is_symlink()}
a,b=inventory('native'),inventory('tests/fixtures/anchors')
assert len(a)==29 and a==b
print("29 native files unchanged")
PY
```

On the local repair branch I combined these changes with M0-01.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/ma-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/ma-linked-anchors
diff -qr tests/fixtures/anchors $work/ma-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-02 through 04 recheck complete'
```

Both groups passed, 96 in 53.69 s and 195 in 68.24 s.
The CLI comparison found no change to the 29 native files.
Lint, formatting, the M1 and M2 artifacts and Git diff checks passed.
Next, ask for independent M0 and cross-feature reviews before
local integration. The validation and test orders remain unused.

### EG-01 RK01–03 · Condition citations

2026-12-16. The [independent review](reviews/findings.md#eg-01--condition-citations-at-a8bd753)
confirmed the earlier fixes and found separate collisions involving
a rule, its operands and unrelated order records. I replayed its
probes on a private archive of 9ae0dd3. The two real operand
cases failed in 32.75 s. One test for duplicate selection failed
and its control passed in 53.66 s. Three HTTP and Chromium
checks failed in 105.49 s.

```sh
cd $work/eg01-typed-conditions
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/key_controls.py::test_active_rule_named_after_triggering_evidence -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/key_controls.py::test_duplicate_selection_must_report_cardinality_first -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/key_http.py tests/browser/key_context.py -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_condition_citations.py tests/browser/test_rejected_dependency_ui.py::test_a_rule_named_like_an_unrelated_assertion_does_not_link_that_row
```

The new regression group initially had eight failures in
172.35 s. The browser test had the wrong locator for the row
caption. I corrected the locator to target its containing line
and reproduced the unwanted trim!B6 link in 34.88 s. A shared
resolver now identifies an active demand by the saved order
conflict, rule source and effect. It preserves the projected
fact and its supporting assertions separately from the rule.
Both review and the v5 writer use those roles. I retained the
v4 interpretation for reads. For changed files the verification
loop stops at the oldest possible projection for the revision.

I transferred the regression tests to a separate archive of
8c67060, then exercised both the repository tests and the reviewer's
private probes with a real local database and browser.

```sh
cd $work/eg01-rule-evidence-v5
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_condition_citations.py tests/browser/test_rejected_dependency_ui.py::test_a_rule_named_like_an_unrelated_assertion_does_not_link_that_row
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/key_controls.py tests/integration/key_http.py tests/browser/key_context.py -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/key_signed_history.py tests/integration/guard_versions.py -s
```

Eight tests passed in 120.70 s, then 12 in 239.90 s. The links
now include E-099 or E-315 alongside E-313. The unrelated source
was absent, the approval stayed blocked and direct and queued
copies matched. Both edits to a signed-selection candidate
retained their own rejection diagnostics.

Nine compatibility cases passed in 767.54 s. The test used the
original report, evidence and branch modules where applicable,
and pinned each earlier queue version. With one superseded
approval the five original downloads verified at 13 results,
354 evidence rows and zero issues. For each of v1 through v4,
the expired and queued instructions were refused while READY
copies survived. The separate capped drafts had 13 results,
337 evidence rows and seven issues. A new request used v5.

I compared all nine application and test files by SHA-256
in the linked fix checkout before running the affected suite.

```sh
set -eo pipefail
test ! -e $work/eg01-v5-tables && test ! -L $work/eg01-v5-tables || exit 1
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest --basetemp=$work/eg01-v5-tables -q --tb=short tests/unit/test_export_text.py \
  tests/integration/test_declared_export.py \
  tests/integration/test_export_limits.py \
  tests/integration/test_workbook_integrity.py \
  tests/integration/test_workbook_explanations.py \
  tests/integration/test_workbook_export.py \
  tests/integration/test_workbook_proof.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_worker.py \
  tests/browser/test_export_flow.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_condition_citations.py \
  tests/integration/test_row_issue_evidence.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'RK01 through RK03 export and branch regression completed'
```

The branch passed all 141 in 2275.01 s. Ruff, formatting,
whitespace and reproduction of the native draft and the three
model records also passed. My additional probe then found a
separate inventory problem. A rule named after an unused fact
can add a RULE_FACT even when its issue correctly cites only
the rule. Keep RK04 open. Next, integrate the linked-cell and
M0 corrections on this branch and fix the inventory before the
independent export review. No integration to main or measurement.

### EG-06 W52–55 · Links and inherited display

2026-12-16. The [independent v19 review](reviews/findings.md#eg-06--linked-native-ranges-at-9ae0dd3)
found an approval error. I held integration and T15 registration.
In an archive of 8c67060 I reproduced W54 with both D4 and D4:D4
links. Only the split merges with a link allowed HTTP signature.
With a single link collection the trim sheet had 20 blocks.
Separate link collections lost four. Marking C8 still yielded
a complete preview, followed by WORKBOOK_POLICY_CHANGED and
no revision. The unmarked copy could be approved. Four linked
missing caches all appeared numeric.

```sh
set -eo pipefail
cd $work/eg06-v20-proof/old
export PYTHONPATH="$PWD/src:$PWD:$PWD/.." BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -PBu ../merge_inventory.py ../merge-native-19
"$p" -PBu ../merge_public.py ../merge-service-19 split single split-range split-no-link combined
"$p" -PBu ../related.py ../links-19
"$p" -PBu ../split_public.py ../split-service-19 split split-marked group group-marked
```

The first inventory run outside the test package failed collection.
Inside the isolated integration package the reviewer's 16 examples
gave eight failures on v19 and all passed on v20. The implementation
agent worked from 9ae0dd3 in a separate archive. Its final new
tests and version check showed 27 failures and 11 passes before
the change, then 38 passes. I reviewed the four file diffs and
matched the hashes before testing the combined candidate.
Package v20 rejects conflicting inventories before the editable
reader can supply text as a value. It retains the original type
when clearing link text from a missing formula result.

In PostgreSQL, a stored v19 cache then prevented a complete
replacement of identical bytes. The new service regression failed
with IDENTITY_CONFLICT in 27.22 s. A first correction tried to
merge a FrozenMap with a dictionary and failed in 23.55 s. After
comparing canonical records with only the cache type restored, the
test passed in 45.35 s. A cache repair cannot justify a changed
assertion, value, formula anchor or hyperlink.

My first cross-version cache script used the prior archive's
relative path from a different directory. After copying the
unmodified probes with their relative paths, all 63 outcomes
were accounted for. Extra tests found two more failures in four
cases. A link record can have an empty target or omit its
location. Check for the record itself. An unlinked cache with
altered metadata still fails. In the final native check all
57 tests passed in 17.20 s. The same 63 files yielded 29 identical
readings, 18 identical refusals and 16 proven type restorations.
Three additional links with ordinary, empty and absent locations
all supported the correction.

```sh
set -eo pipefail
p=$repo/.venv/bin/python
cd $work/eg06-v20-proof/integrated
export PYTHONPATH="$PWD/src:$PWD"
"$p" -PB -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py::test_cache_type_upgrade_requires_an_original_link_record tests/integration/check_inventory.py \
  tests/integration/test_link_groups.py
"$p" -BPu ../cache.py notes/probe-types
```

W55 surfaced during the broader run. Of the first 595 cases,
all passed with one existing x14 warning in 256.48 s. The
second group passed 257 cases with 14 warnings in 1,307.38 s.
The default and column variants of the obscured-cell test failed. I repeated both against 8c67060 and
the isolated v20 checkout. The column expectation already failed
at 8daaf89 and both failed from e245d59 through 40ef44c. The
native XML has merged A1:E1 and A4:C4. An inherited format on
B1 obscures the revision for every field, even when D6 and E6
remain individually legible. I isolated the original B6 test
by assigning readable styles to the relevant title and scope
followers. Its previous assertions remain. Two additional cases
retain the original unmodified inheritance with all five raw
blocks, historical and planned metadata, exact unsupported
positions and no usable assertions. The parser did not change
for this test correction.

```sh
set -eo pipefail
p=$repo/.venv/bin/python
cd $work/eg06-v20-proof/integrated
export PYTHONPATH="$PWD/src:$PWD"
"$p" -PB -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_format.py -k 'merged_revision_title or obscured_native_value'
```

The 14 targeted cases passed with two existing warnings in 5.94 s.
I used two actual service processes in succession with one marked
test schema and content store. For the earlier signature, both
its original receipt and the v4 approved download survived a
complete replacement. Both unsigned orders refused a first
signature. Re-importing malformed originals returned 422 without
a generation change. With corrected sources all three orders
reached generation 2, selected only LEVEL-A.1 and received a
fresh signature. The fourth order retained three missing caches
with their Boolean, string and date types. The new identity had
the same file hash and stayed in WAITING_REVIEW. I compared every
old evidence hash and preview after replacement. I repeated
this exercise on the final candidate before the larger regression.

```sh
set -eo pipefail
cd $work/eg06-v20-proof/integrated
export PYTHONPATH="$PWD/src:$PWD:$PWD/.." BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -PBu ../run20.py ../lifecycle-final
set -eo pipefail
cd $work/eg06-v20-proof/integrated
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_normal_style.py || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_tables.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_native_format.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_native_profiles_http.py || exit $?
"$p" -B -m scripts.check_artifacts
printf "%s\n" "v20 native regression complete"
```

The two groups now passed 595 cases in 289.44 s and 265 in
937.32 s. Openpyxl issued one and 14 warnings respectively about
the unsupported conditional format extension. The new source
checks do not rely on the editable library retaining it. I also
reproduced the draft, paired cases, offline controls and recorded
results. Then I verified the seven code and test files by SHA-256
and tested them with the condition repairs at 3567cbc.

```sh
set -eo pipefail
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_native_format.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved tests/integration/test_normal_style.py::test_style_on_blank_title_band_and_mapped_cells tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_indexed_colors.py::test_title_grid_can_extend_beyond_data_columns tests/integration/test_visibility_upgrade.py \
  tests/integration/test_condition_citations.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_row_issue_evidence.py::test_signed_exclusion_and_rule_trigger_have_original_rows tests/integration/test_rule_references.py \
  tests/browser/test_rejected_dependency_ui.py::test_a_function_id_cannot_imply_an_unrelated_guard tests/browser/test_recovery.py::test_no_packet_keeps_an_independent_evidence_scope tests/browser/test_row_issue_evidence_ui.py::test_uncovered_requirement_keeps_the_order_link_outside_its_function tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W52 through W55 current application checks completed'
```

The linked branch passed 192 in 44.12 s with 12 warnings and
68 in 402.71 s. Lint, formatting, artifact and whitespace checks
passed. Keep integration and registration on hold until the
independent review has cleared the approval defect. Next, review
this commit and verify the M0 heading and sparse-sheet correction.

### M0-02R · Native headings and sparse sheets

2026-12-16. The [independent T01–02 review](reviews/findings.md#m0--input-isolation-at-8c67060)
verified the original repairs. It also found two ways that an
author could inadvertently include the reference outcome in
a generated deliverable and measured excessive sparse allocation.

In an isolated copy of 8c67060 a different agent checked paths in
both mapping keys and values, validated worksheet statement scopes
and covered the dynamic titles. It retained engineering prose.
Fitting a worksheet now uses the written positions directly.
In the development archive, the first red run had 29 failures,
the second had 12, and an over-broad label check failed the
GOLDSTANDARD business identifier control. The final targeted
group had 82 passes. All 145 anchor tests, 45 integration cases,
ten boundary checks and two supplemental tests passed. The last
two included 600 combinations of answer labels and preservation
of an existing destination. IV512 used 262 cells, down from
131,072. XFD1048576 used 16,390. Both saved and reopened correctly.

A test in the smaller input-only copy initially inherited the
parent test configuration and could import the evaluator.
With the original project configuration inside that copy and
an explicit pytest configuration path, the import check passed.
The CLI produced 29 files identical to the committed set both
there and in the unabridged archive. The native manifest digest
was `ef824c5a1beb265d9a33b6d9653957e2222f0230d9e2b732fd1c7d0749067aa7`.

I checked the three implementation and test diffs and digests.
Using the reviewer's original script with the same source YAML,
I reproduced the four leaks and reopened each output on 8c67060.
The repaired loader and renderer refused every affected bundle
without creating a destination. All 81 original reserved names
were still refused. The separate voltage control produced the
same 29 files before and after. These checks cannot detect all
implicit clues in prose. Keep author review.

```sh
set -eo pipefail
cd $work/m0-isolation-proof
mkdir scratch
p=$repo/.venv/bin/python
mkdir synthetic && cp -R $work/eg06-v20-proof/old/synthetic/worlds synthetic/worlds
for version in $work/eg06-v20-proof/old $work/release-preflight-35;do
export PYTHONPATH="$version/src:$version"
if [[ "$version" = *old ]];then
  "$p" -BPu individual.py
else
  "$p" -BPu check.py "$version"
fi
done
```

In the linked checkout I repeated the fixture and affected
regression checks, including both historical artifact suites.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr2-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr2-linked-anchors
diff -qr tests/fixtures/anchors $work/mr2-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-02R and sparse source recheck complete'
```

In the fix checkout, the anchor group passed 145 in 33.82 s.
The other group passed 198 in 59.83 s. The fresh anchor
tree was byte-identical. Both Ruff commands, the historical
artifact checks and whitespace passed. The lexical checks cover
reserved fields and explicit annotations. Author review still has
to catch disguised or free-form information. Next, obtain the
independent M0 recheck and complete RK04 before joint review.

### EG-01 RK04 · Inventory of condition operands

2026-12-16. I extended RK01 with an adjacent case on the private
v5 candidate. A rule used the projected ID of an unused fact.
Only socket was registered but the workbook listed steady_supply
as a rule fact. The issue had 11 correct links. Adding that path
to an `any` group with a negated operand gave 13 correct links
for 12 original IDs and did warrant a rule fact. The first probe
failed and the control passed in 61.01 s. I repeated the pair
in the repository regression before the fix. The same case failed
and the control passed in 59.16 s with seven deselected.

```sh
cd $work/eg01-rule-evidence-v5
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/role_adjacent.py -s
cd $work/eg01-condition-inventory
export PYTHONPATH="$PWD/src:$PWD"
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_condition_citations.py -k 'unused or nested'
```

I now use the predicate paths and complete assertion groups for
the [report-wide inventory](reviews/findings.md#eg-01--inventory-of-condition-operands).
Earlier workbooks retain the original interpretation. No change
to validation, signing, rule evaluation or the saved raw IDs.

```sh
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/role_adjacent.py \
  tests/integration/test_condition_citations.py \
  tests/integration/key_controls.py \
  tests/integration/key_http.py \
  tests/browser/key_context.py -s
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/key_signed_history.py \
  tests/integration/guard_versions.py -s
```

All 23 focused checks passed in 453.93 s. The unused case had
only RULE and 11 links. The nested case had both entries and
13 links. A same-name RELAY.1 composition and rule kept their
own edges. Both HTTP controls and the browser retained the
correct source links and still blocked approval.

The nine history checks passed in 425.06 s. The five signed
workbooks each had 13 results, 354 evidence rows and no issues.
The capped drafts had 337 evidence rows and seven issues.
All earlier pending and expired requests failed with their
original versions. Their READY downloads were preserved.
I compared the 15 historical files with `git show` on 8daaf89,
0d310e3, 40ef44c and 8c67060. These were the real earlier writer
modules loaded in the test service, not four complete deployments.

From `git archive 3567cbc` I prepared an isolated checkout
with all three subsequent repairs. I compared the 13 input
files against the combined T15 rehearsal and recorded SHA-256
for all 428 regular files outside docs. I checked the two
directory links to the prompt and migration packages separately.

```sh
set -eo pipefail
cd $work/eg01-rk4-verified
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -B -P -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd());print(busconfig.__file__)'
test ! -e $work/eg01-v5-final-tables && test ! -L $work/eg01-v5-final-tables || exit 1
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
"$p" -B -m ruff check --no-cache . && "$p" -B -m ruff format --check --no-cache src synthetic evals tests scripts || exit $?
"$p" -B -m pytest -p no:cacheprovider --basetemp=$work/eg01-v5-final-tables -q --tb=short tests/unit/test_export_text.py \
  tests/integration/test_declared_export.py \
  tests/integration/test_export_limits.py \
  tests/integration/test_workbook_integrity.py \
  tests/integration/test_workbook_explanations.py \
  tests/integration/test_workbook_export.py \
  tests/integration/test_workbook_proof.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_worker.py \
  tests/browser/test_export_flow.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_condition_citations.py \
  tests/integration/test_row_issue_evidence.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/acceptance/test_workbook_examples.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
```

All 143 export, worker, browser, reference and example checks
passed in 1,608.67 s. Ruff passed and all 311 files were formatted.
The artifact replay succeeded. A second SHA-256 inventory matched
all 428 files. I checked the same 428 files in the linked feature
worktree, then repeated these integration checks there.

```sh
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_condition_citations.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'RK04 integrated operand check complete'
```

All 33 passed in 505.55 s with Ruff, format, diff and artifact
checks clean. I copied the exact workbook bytes from the first
run after checking all five sheet names, column keys, manifest
versions and membership and uniqueness of every issue's evidence
keys. No formulas, error cells, hyperlinks or external relationships
were present. Each book had 13 results. The same-name rule and
fact used E-315 and E-313 in one case, E-316 and E-313 in the
nested case. Both roles appeared exactly once for I-001. The
question linked F-LAMP to its issue and F-CALL to its resolution
target. The signed copy selected only WAX.1.

| Private copy | Evidence | Issues | SHA-256 |
| --- | ---: | ---: | --- |
| signed | 354 | 0 | `6741909f0708b59d85b736c78d92d39ea516620484b58c527a98b631ce95beb4` |
| rejected | 357 | 5 | `3ec3cbd57561278ea1f20ee06bb5ca55a6fad22ffcdec6e692cb44948bc2d37b` |
| question | 337 | 4 | `aa48990b46982f1e47972cf236de00830f39cf4742912c78e8f7d6ef2427ccc2` |
| operand | 356 | 5 | `69e561b3351da710c008f97b112a9fbeb38e46fbb8972a1ec10fb7c4f20d83ae` |
| nested | 357 | 5 | `de428d05832db65dbcd4cdd555379eecbbebca89b470f5cc5c838e3fc354040a` |

I used a private font cache and Calc profile. The conversion and
inspection commands below used the private copies in the table.

```sh
set -eo pipefail
cd $work/eg01-v5-final-display
$repo/.venv/bin/python -B verify.py $work/eg01-v5-final-tables
shasum -a 256 *.xlsx
export FONTCONFIG_FILE=$PWD/zh/font.conf
export XDG_CACHE_HOME=$PWD/zh/cache
fc-match :lang=zh-cn
soffice -env:UserInstallation=file://$PWD/zh/office --headless --convert-to pdf --outdir zh rejected.xlsx signed.xlsx question.xlsx operand.xlsx nested.xlsx
cd zh
for f in signed question operand nested rejected; do pdfinfo "$f.pdf" | grep 'Pages:'; done
for f in operand nested rejected; do
  pdftoppm -singlefile -f 7 -l 7 -scale-to 1480 -y 90 -H 495 -png "$f.pdf" "$f-issues"
done
```

Calc printed 10 signed pages, 11 question pages and 12 per
remaining draft. The pypdf check found the correct approval
status and electronic-workbook notice on all 57 pages. I used
pypdf for page selection as pdftotext was unavailable. I visually
checked the signed result, the four drafts on page six and the
three further issue tables on page seven. The counts of 11 and
13 and their keys are legible. The two rejected alternatives
have distinct Chinese explanations and the drafts are marked
unresolved. The printout is a summary. The workbooks carry all
links. No Microsoft Excel desktop check was made here.

I also built two wheels from clean source copies of the combined
candidate in the T15 development rehearsal. The private output
directory and test inputs below were new or hash-pinned. The
input bundle has a source inventory, no evaluation labels.

```sh
set -eo pipefail
export UV_CACHE_DIR=$work/uv-cache UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1
base=$work/release-preflight-36
out=$work/eg-v20-rk-wheel
test ! -e "$out" && test ! -L "$out" || exit 1
mkdir "$out"
for build in one two;do
    mkdir "$out/$build"
    ( cd "$base"; tar --exclude='__pycache__' --exclude='.DS_Store' -cf - src pyproject.toml uv.lock README.md .python-version ) |tar -xf - -C "$out/$build"
    cd "$out/$build"
    uv build --offline --wheel --out-dir "$out/$build/artifact"
done
cmp "$out/one/artifact/"*.whl "$out/two/artifact/"*.whl
shasum -a 256 "$out/one/artifact/"*.whl
UV_PROJECT_ENVIRONMENT="$out/env" uv sync --offline --frozen --no-dev --no-install-project
uv pip install --offline --python "$out/env/bin/python" --no-deps "$out/one/artifact/"*.whl
uv pip check --offline --python "$out/env/bin/python"
cd "$out"
mkdir empty
cd empty
export BUSCONFIG_DATA_DIR="$out/data" BUSCONFIG_MODEL_MODE=disabled PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH
input="$work/w43-new/signed15/bundle"
"$out/env/bin/busconfig" knowledge compile --input "$input/knowledge" --output "$out/demo-release" --publish
"$out/env/bin/busconfig" run --order "$input/orders/E01" --knowledge "$out/demo-release" --model disabled --output "$out/demo-run"
ls "$out/demo-run";head -n 20 "$out/demo-run/draft.md"
diff -qr "$out/demo-run" $work/release-preflight-36/docs/examples/m1/E01

```

The SHA-256 for both wheels was
`db670a9b014de97df86f45c893f205e36eff91f1fbd50f2a9cd74fabebe0fba1`.
The local installation and a separate Linux x86_64 installation
each matched 151 runtime files, including 14 templates and six
migrations. Both passed the v15–v17 original and repaired pairs,
numeric controls, the six v19 linked files and all three missing
cache types. On the project VM I verified a 30-file archive
(`c26821b1ef35f6b2eac123427ddfc22ca991a963585eebd3a992aa16443e7ad9`)
before installing the same wheel with `uv pip install --offline
--no-index --no-deps` in an isolated copy of the locked environment.
The local container used `--pull never --network none --read-only
--cap-drop ALL`, UID 10001, Python 3.12.16 and 33 compatible
packages. Removing the order inventory gave exit 2 and no output.
With the inventory, the five knowledge files and eight draft files
matched the macOS run byte for byte. E01 selected LEVEL-A.1 only
and made zero model calls. This check covers the package. The
complete deployment and restore drill still belongs to T16.

Next, have an independent reviewer verify RK01–04. Resolve the
new W56–58 and M0-02R3–5 findings and test isolation before
joint review or registration.

### EG-06 W56–58 · Formula outputs and stored claims

2026-12-16. Follow-up to the
[review at cf36c81](reviews/findings.md#eg-06--formula-outputs-at-cf36c81).
I archived 35f31c7 and reran the reviewer's reproducer, then
added the native and service regressions. As in earlier checks,
`$work` is the private evidence directory and the database
fixture isolates each synthetic service trial on loopback.

```sh
set -eo pipefail
cd $work/eg06-boolean-followers
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short reviewer.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py -k 'owned_empty_boolean or boolean_with_no_owner or boolean_cache_reaches or run_version_separates' tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity
"$p" -B -m pytest -p no:cacheprovider -q --tb=short reviewer.py test_mixed_claim.py -s
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_visibility_upgrade.py::test_linked_missing_formula_type_upgrade_cannot_change_the_assertion
```

W56. Four of 16 private samples failed in 7.64 s. In the new
regression six failed and six passed in 12.03 s. An owned
empty Boolean follower produced HTTP 422. I passed the sheet's
verified formula ownership map through to the native marker
check and advanced the order package version to v21. All 12
then passed in 18.32 s. A missing cache still blocks approval.

W57. The diagnostic group passed 17 in 19.60 s but the trace
printed three successful changes to a saved reading. The
probe reported those results without requiring a refusal.
Omitting the assertion, replacing its ID or adding a secondary
B4 reference during a B4 display change let a corrupted D4
claim through. The new regression failed in 18.24 s with a
missing Conflict. I bound the entire original assertion set for
those restored blocks, including types and source lists.
I repeated the last two commands in reverse order. One passed
in 38.72 s and 17 in 20.36 s. All six mutations produced
IDENTITY_CONFLICT. The unmodified assertion still allowed the
intended mixed repair.

W58. I compared seven XML cell types, five payloads, four
ownership modes and the presence or absence of a link. Separate
generation gave different file hashes in all 280 pairs, with
eight different interpretations. Four were the intended Boolean
repairs. Four missing shared-string indices were also accepted.
The next check used the original v20 bytes for both readers.

```sh
set -eo pipefail
D=$work/eg06-boolean-followers
p=$repo/.venv/bin/python
export PYTHONDONTWRITEBYTECODE=1 BUSCONFIG_MODEL_MODE=disabled
for x in 20 21;do
if test "$x" = 20;then cd $work/eg01-rk4-verified;else cd "$D";fi
export PYTHONPATH="$PWD/src:$PWD:$D"
"$p" -BPu "$D/notes21/typed.py" "$D/notes21/v$x"
done
set -eo pipefail
cd $work/eg06-output-ownership
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py -k 'missing_shared_string_index or owned_empty_boolean or boolean_with_no_owner'
"$p" -B -m ruff check --no-cache src/busconfig/ingest/xlsx_native.py src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py src/busconfig/persistence/history.py \
  tests/integration/test_visibility_upgrade.py
"$p" -B -m ruff format --check --no-cache src/busconfig/ingest/xlsx_native.py src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py src/busconfig/persistence/history.py \
  tests/integration/test_visibility_upgrade.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py -k 'missing_shared_string_index or owned_empty_boolean or boolean_with_no_owner' || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_empty_follower.py test_v19_inventory.py test_mixed_claim.py -s
"$p" -PBu ../eg06-boolean-followers/notes21/replay.py ../eg06-boolean-followers/notes21/shared21
```

Four failures and 14 passes in 8.09 s preceded the final
index check. All 18 passed in 5.87 s afterwards. All 33
independent and diagnostic cases passed in 25.07 s with all six
refusals, including the omitted claim. Ruff and formatting passed
for all six changed files. The second comparison confirmed 276
unchanged readings and exactly four missing Boolean results.
Every shared-string index check retained its earlier behavior.

In a fresh archive with RK04 and these six files, I repeated
the migration trial. The v19 writer in `eg06-v20-proof/old`
is the earlier 8c67060 application and writes workbook v4. Two
Python processes shared a private store and an isolated PostgreSQL
schema. The trial used the HTTP application and worker.

```sh
set -eo pipefail
cd $work/eg06-output-ownership
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -PBu ../eg06-v20-proof/run21.py ../eg06-v20-proof/lifecycle-21-final
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_normal_style.py || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_tables.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_native_format.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_native_profiles_http.py || exit $?
"$p" -B -m scripts.check_artifacts
printf "%s\n" "v21 native regression complete"
```

All four orders advanced to generation two while retaining
generation one. The signed v4 download still matched
`sha256:b0a69c550eb3f307a3e55bf18c02328497e594aac073f0fa20ee146a651d1ab4`.
Both first signatures failed with WORKBOOK_POLICY_CHANGED.
The repaired orders validated. The replacement approval selected
only LEVEL-A.1. CACHE preserved all three missing types and
remained in review.

Before W58, the same upgrade and two regression groups in
`eg06-boolean-followers` used `lifecycle-21` and the earlier
reader without RK04. That run had 606 passes in 189.55 s with 1 warning, then 265 passes in 1453.21 s with 14 warnings.
The final v21 copy had 614 passes in 218.85 s with 1 warning, then 265 passes in 1519.54 s with 14 warnings.
Both artifact replays passed. The openpyxl diagnostics came from
synthetic extension cases. I inspected the warnings separately.

I checked the earlier writer by comparing 427 tracked non-doc
entries, including directory links, with the Git objects at
8c67060. I compared the 430 entries in both the final test copy
and the feature worktree with 53861b2. The only differences were
the same six application or test files in each. In the linked
worktree I executed the following commands.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_indexed_colors.py::test_title_grid_can_extend_beyond_data_columns tests/integration/test_native_grid.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_condition_citations.py \
  tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W56 through W58 integrated checks completed'
```

All 127 and 125 checks passed in 416.37 and 360.00 s.
The draft, paired study controls, signed scores and all three
offline model captures replayed. No new model calls.

I ran the same two-copy offline wheel build and E01 check
as [for RK04](#eg-01-rk04--inventory-of-condition-operands),
with input directory `release-preflight-37`, output directory
`eg-v21-outputs-wheel` and this inspection on a fresh installation.

```sh
cd $work/v21-linux-outputs
mkdir macos && cd macos
tar -xzf ../checked.tgz
$work/eg-v21-outputs-wheel/env/bin/python -IB inspect21.py w43-new ai_func_config-0.1.0-py3-none-any.whl
```

Both wheels had SHA-256
`a0f8319e5cff2c831c3e5c3a80af15fed7d65f09609dfdf884c2c80cef079f32`.
I packaged the same wheel and all 280 source files with their
expected results, older controls and installation fingerprints.
I checked SHA-256
`10258147d4ea0a53d64413949dbc9d1cdc0f19df17b5f214e828fe8e065845b3`
for the 311-file inspection archive outside and inside the
private Linux VM's container. As for RK04, the container used
a local immutable image with pulls disabled, no network, no added
capabilities, read-only root and UID 10001. The offline install
matched 151 files including 14 templates and six migrations.
On both systems I checked all 280 native results and 560 stored
readbacks. They matched, including the four corrections, the
mandatory indices and the older visibility and number controls.
The E01 run without an inventory failed with exit 2 and produced
no draft. With the inventory, the same five knowledge files and
eight draft files appeared on both systems. These wheels precede
the RK05 and RK06 changes. T16 must use the final source.

Next, independently recheck W56–58. Complete M0-02R3–6 and
RK05–06 before joint review. Do not register the study yet.

### M0-02R3–6 · Authored annotation boundaries

2026-12-16. I reviewed the two-file implementation diff against
35f31c7 and reran both programs from the
[independent review](reviews/findings.md#m0--authored-annotation-boundaries-at-35f31c7).
They load the order, render native files, inspect the affected
cell or heading and check that rejected inputs leave no partial
pack. The load and render paths agreed in all 43 trials. The
first repair rejected 34 mutations. Eight earlier positive
controls still matched and the newly allowed planetary ratio
also reopened.

A separate implementation agent used a private archive. Its
first red run had 34 failures. The new interpreter check detected
the outer evaluation package through PYTHONPATH. The first pass
fixed those cases but six more failures exposed false positives
for identifiers and missed full configuration revision names.
The agent's next focused run passed 118, followed by 185 anchors
and 45 related checks. My rerun used the same two files in a
combined scratch copy after inspecting their SHA-256 values.

```sh
cd $work/m0-r3-boundaries
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
"$p" -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py
"$p" -BP -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory \
  tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded
cd $work/release-preflight-37
export PYTHONPATH="$PWD/src:$PWD"
"$p" -BPu scratch/explicit.py
"$p" -BPu scratch/markers.py
```

I added an 18-case probe on the implementation result. A
multi-word qualified name was refused but a one-word field
inside a path or heading could still reach a catalog or order.
I added eight negative and four positive regression cases.
Eight failed and 60 passed in 52.07 s. I applied the same
single-label check at structural boundaries, preserving normal
text including a hyphenated coating and a call timing field.

```sh
cd $work/m0-structured-fields
export PYTHONPATH="$PWD/src:$PWD"
"$p" -BPu scratch/structured.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'correct_answer_header or engineering_expectation or compact_evaluation_key'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py
"$p" -BPu scratch/final.py
"$p" -BPu scratch/explicit.py
"$p" -BPu scratch/markers.py
"$p" -BPu scratch/marker_matrix.py
"$p" -B -m synthetic.renderers.fixtures --suite anchors --output scratch/complete
diff -qr tests/fixtures/anchors scratch/complete
```

All 68 focused checks passed in 34.83 s and all 197 anchors in
123.64 s. A requested lower scheduling priority was unavailable
in the sandbox. The commands ran to completion at normal priority.
The final 61 private probes agreed at both entry points, with 46
refusals and 15 positive controls. A separate name check exercised
504 registered forms, 1,260 qualified forms, 17 ordinary cases,
six paths and text up to 32,767 characters. The pack matched
all 29 files with manifest SHA-256
`ef824c5a1beb265d9a33b6d9653957e2222f0230d9e2b732fd1c7d0749067aa7`.

I copied only the two tested files to the feature worktree and
repeated the checks there with a real database for the precision
controls.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr4-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr4-linked-anchors
diff -qr tests/fixtures/anchors $work/mr4-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-02R3 through R6 integrated source recheck complete'
```

Both groups passed, 197 in 95.73 s and 198 in 101.07 s.
All 29 rendered files matched the checked-in packs byte for byte.
Ruff, formatting, the diff and both artifact replays passed.
There is no change to the packaged runtime or to the gold files.

Next, obtain independent review of the input and renderer
changes. I also reproduced the new W59–60 defects on empty
array output positions (5 failures, 3 controls). Complete those
fixes and RK05–06 verification before integration or registration.

### EG-01 RK05–06 · Eligible rule inputs and partial reports

2026-12-16. I reproduced the
[reviewer's two findings](reviews/findings.md#eg-01--scalar-eligibility-and-legacy-reports-at-53861b2)
on an archive of 53861b2. The probes use invented native
workbooks and pinned knowledge, with PostgreSQL and Chromium
for the public paths. I ran the following groups as separate
checks while adding the regression cases.

```sh
set -eo pipefail
cd $work/eg01-scalar-eligibility
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/operand_ambiguity.py::test_native -s
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_condition_citations.py -k 'ambiguous_operand'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_condition_citations.py -k unambiguous_operand
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_condition_citations.py \
  tests/integration/operand_legacy_review.py -k 'partial_report' -s
```

For RK05 the first native probe gave two failures and one
passing issue-only control in 22.99 s. All three repository
cases failed in 87.85 s. The third one displayed an unrelated
B6 in the service. I added the single-owner case to distinguish
a scope error from a repeated property. This also failed in
13.05 s. All three RK06 cases failed with UNKNOWN_EVIDENCE in
47.00 s. One had no conflict to supply the missing source.
The other two did, including the v4 writer's actual projection.

I reviewed scalar eligibility, added a per-view lookup and
reused the validator's projection on immutable inputs. Each
issue can supply a group independently. The saved-file check
now reaches earlier versions if v5 lacks the required support.
I adapted the private callers to the new internal constructor.
Their expectations stayed unchanged. Ruff caught a missing
Conflict import in the new test before I ran the following
groups. I added it and repeated both code checks.

```sh
set -eo pipefail
cd $work/eg01-scalar-eligibility
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m ruff check --no-cache src/busconfig/validation/constraints.py src/busconfig/review/issue_references.py src/busconfig/export/evidence.py src/busconfig/api/views.py \
  tests/integration/test_condition_citations.py src/busconfig/export/workbook.py
"$p" -B -m ruff format --no-cache --check src/busconfig/validation/constraints.py src/busconfig/review/issue_references.py src/busconfig/export/evidence.py src/busconfig/api/views.py \
  tests/integration/test_condition_citations.py src/busconfig/export/workbook.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/operand_ambiguity.py::test_native tests/integration/operand_scope_review.py -s || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_condition_citations.py \
  tests/integration/operand_legacy_review.py -k 'ambiguous_operand or partial_report' -s || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/browser/operand_ambiguity.py::test_end_to_end -s || exit $?
```

All four native checks passed in 18.62 s, seven eligibility
and workbook checks in 150.57 s and three live service and
browser cases in 122.80 s. HTTP intake and publishing each
returned 201 and approval remained blocked. Direct and queue
files agreed exactly. Two rule names now have 13 distinct
links for 13 IDs. The other cases have 11 each. The signed
exclusion retains E-089 while the unrelated B6 remains absent
from the response and all three browser pages. The old v4 writer
produced an 83,978-byte file which reopened against the bound
report. The tests also rejected new writes with insufficient
support and modifications to old files with a changed digest.

I compared the 15 saved historical Python modules byte for
byte to 8daaf89, 0d310e3, 40ef44c and a8bd753 before repeating
the history and preview probes. These modules use today's test
service. They do not reproduce every earlier installation.

```sh
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/role_adjacent.py \
  tests/integration/key_controls.py \
  tests/integration/key_http.py \
  tests/browser/key_context.py \
  tests/integration/operand_preview_review.py -s || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/key_signed_history.py \
  tests/integration/guard_versions.py -s || exit $?
```

The first group passed 15 in 333.68 s, the second 9 in
763.33 s. I retained a second intact v4 output with
`"$p" -B -m pytest -p no:cacheprovider --basetemp=$work/rk6-intact -q --tb=short tests/integration/operand_legacy_review.py -s`
(one pass, 25.46 s, 83,969 bytes). Digests apply to the
individual runs. Their generated IDs and dates can differ.

I moved the changes onto d8eb549 in a fresh archive and
ran the following regression before checking the branch.

```sh
set -eo pipefail
cd $work/eg01-private-replay-v5
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -B -P -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd());print(busconfig.__file__)'
test ! -e $work/eg01-scalar-replay-tables && test ! -L $work/eg01-scalar-replay-tables || exit 1
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
"$p" -B -m ruff check --no-cache . && "$p" -B -m ruff format --check --no-cache src synthetic evals tests scripts || exit $?
"$p" -B -m pytest -p no:cacheprovider --basetemp=$work/eg01-scalar-replay-tables -q --tb=short tests/unit/test_export_text.py \
  tests/integration/test_declared_export.py \
  tests/integration/test_export_limits.py \
  tests/integration/test_workbook_integrity.py \
  tests/integration/test_workbook_explanations.py \
  tests/integration/test_workbook_export.py \
  tests/integration/test_workbook_proof.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_worker.py \
  tests/browser/test_export_flow.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_condition_citations.py \
  tests/integration/test_row_issue_evidence.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/acceptance/test_workbook_examples.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
```

Ruff passed, 149 passed in 2,563.07 s and the reference
artifacts reproduced. I hashed the 428 regular files outside
docs before and after and verified the two internal aliases.
All matched the linked checkout. There I ran the following.

```sh
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/unit/test_rules.py \
  tests/unit/test_preparation.py \
  tests/unit/test_order_validation.py \
  tests/unit/test_planner.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_condition_citations.py \
  tests/integration/test_row_issue_evidence.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'RK05 and RK06 integrated evidence checks complete'
```

101 passed in 133.83 s and 52 in 1,028.24 s. Both Ruff checks,
the diff check and artifact replay passed. I used openpyxl and
zipfile to reopen five previews and five additional outputs
including the intact v4 and its v5 counterpart. The latter pair
each had 356 evidence rows, five issues and 11 lamp citations.
The other three had 11, 11 and 13 lamp citations with unique
keys, all accounted for. I checked the separate two damaged
copies for the deliberate A6 change. I excluded those from the
ten intact documents.

The five previews had 13 result rows each. Their evidence totals
were 357 rejected, 354 signed, 337 question, 356 operand and 357
nested. A first comparison to the prior previews found changes
in locator order and the raw row carrying the function. I
checked the two SUBJECT records and the accepted entity LINK.
Each linked pair still resolved to one F-LAMP instance. After
following the link and sorting locator lists, all selected
business fields agreed (11 result columns, 13 evidence, 9 issue
and 11 coverage, comparing multisets and masking digests and
whitespace). This is a semantic sample, separate from the exact
download and history checks.

```sh
# Private copies in two separate display directories with fresh office profiles
soffice -env:UserInstallation=file://$PWD/zh/office --headless --convert-to pdf --outdir zh rejected.xlsx signed.xlsx question.xlsx operand.xlsx nested.xlsx
soffice -env:UserInstallation=file://$PWD/zh/office --headless --convert-to pdf --outdir zh counter1.xlsx counter2.xlsx twin.xlsx earlier.xlsx corrected.xlsx
pdftoppm -singlefile -f 7 -l 7 -scale-to 1440 -y 80 -H 501 -png nested.pdf nested-issues
pdftoppm -singlefile -f 6 -l 6 -scale-to 1440 -y 80 -H 501 -png rejected.pdf rejected-p6
```

pypdf checked the draft or approval label and the electronic
workbook notice on 56 plus 60 pages. I inspected the issue
areas on nested, rejected, twin and counter1. I could read
the 11 and 13 references and distinguish the two rejected
branches. This exercised LibreOffice, without an Excel run.

For the private preflight 38 wheel I ran
`uv build --offline --wheel` in two clean inputs, compared
the files with cmp and installed offline with uv. The wheel
SHA-256 was
`3081df9ed75cc524a4b76b4eb12142c457f5b13862049c679c801dce81b0f9b7`.
The Linux transfer included 315 checked files in
`checked.tgz` (SHA-256
`e7e4364a79c7637cc49e8619c4af2dc9021c110cc94fcd7ea000e9e54da84de6`).
On macOS and isolated Linux I ran
`python -IB inspect38.py w43-new ai_func_config-0.1.0-py3-none-any.whl`.
The installed distribution had 151 files. All 280 projections
and 560 readbacks matched the v21 expectations. With the rule
evaluator replaced by a failing sentinel, the three negative
controls kept 11, 13 and 11 links and the valid nested case
kept 13 links for 12 distinct IDs. Knowledge and the E01 draft
agreed across systems. These were private checks of the combined
tree, without freezing T15.

Next, submit RK05–06 for independent review, finish W59–61
and M0-02R7–8 and review the combined branch before integration.

### EG-06 W59–62 · Range outputs and table boundaries

2026-12-16. I reproduced the
[reviewer's two v21 findings](reviews/findings.md#eg-06--range-outputs-and-a-linked-separator-at-8e74525)
in an isolated export of 8e74525 before integrating anything.
I used these separate checks during development.

```sh
set -eo pipefail
cd $work/eg06-output-grid
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_v21_outputs.py -s
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py -k 'merge_cannot_replace or owned_output_defines or hidden_output_without or formula_output_grid'
```

Five of eight independent examples failed in 9.57 s. The
first repository run showed 14 failures in 9.64 s. Two test
expectations incorrectly assumed a compact preflight decided
the merge or workload outcome. After separating those checks,
12 failed and four passed in 12.83 s. I included owned output
positions in both grid accounting and extraction and prevented
a merge from dropping any of them. The corrected group passed
16 tests in 13.93 s, and the output and previous cache probes
passed 24 in 12.46 s.

While checking the second table after an empty output, I found
that a blank link had already been able to bridge the same
gap. I checked that case on a separate, unchanged v21 service
with real PostgreSQL before changing the approval path.

```sh
set -eo pipefail
cd $work/eg06-blank-link-previous
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_prior_link.py -s
set -eo pipefail
cd $work/eg06-output-grid
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -PBu $work/eg06-policy-scope/run22.py $work/eg06-policy-scope/before-check
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_xlsx_parser.py -k 'cannot_attach_a_historical or scope_word_in_data or second_table_cannot'
```

In 24.90 s one test failed after the old service actually
approved a revision that treated D11 as a current signatory
with the text `historical desk`. The receipt digest was
`82f5f9aa6351aafd49ff9d8e602fa4b995f4830d993af63466fe8c43a8af9ed8`.
The first separate-process v21 to v22 rehearsal exited 1
because an unsigned old revision still received its first
approval after upgrade (digest
`c9fab8fe3549752a44c2c3d390c21542f5c72fdb39729511bedd456cdfbf03e6`).
Four of eight boundary tests failed in 9.62 s. All eight then
passed in 7.30 s. Two more cases with whitespace or a slash
failed alongside eight passes in 7.38 s. I separated positions
from actual content and used the same scope check on stored
originals before the first approval. This is a local synthetic
service. No real user or signature was involved.

```sh
set -eo pipefail
cd $work/eg06-protected-band
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m ruff check --no-cache src/busconfig/ingest/xlsx_native.py src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py src/busconfig/orders/native.py src/busconfig/workflow/stages.py
"$p" -B -m ruff format --check --no-cache src/busconfig/ingest/xlsx_native.py src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py src/busconfig/orders/native.py src/busconfig/workflow/stages.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_xlsx_parser.py -k 'cannot_attach_a_historical or scope_word_in_data or second_table_cannot' || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py -k 'merge_cannot_replace or owned_output_defines or hidden_output_without or formula_output_grid' || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_v21_outputs.py test_empty_follower.py -s || exit $?
printf '%s\n' 'Verified formula grid focus'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_xlsx_parser.py -k 'cannot_attach_a_historical or scope_word_in_data or second_table_cannot or false_and_zero_can or link_only_gap_is' || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_prior_link.py test_v21_controls.py test_v21_lifecycle.py -s || exit $?
"$p" -PBu $work/eg06-policy-scope/run22.py $work/eg06-policy-scope/approved-check
```

Ruff and formatting passed. The groups passed 10, 16 and 24
in 8.97, 12.46 and 10.93 s. The expanded group passed 13 in
29.58 s and the private PostgreSQL checks passed eight in
143.26 s. A merge returned HTTP 422 before registration. The
vertical formula kept 14 blocks, including D5, with 22 problems
and no selection in the exported draft. An unlinked missing
output did not become a default. The linked gap left D11
unresolved. A literal false and numeric zero each remained
valid data.

The second two-process rehearsal created three new v21 records.
Two initial signatures under v22 were refused with
`WORKBOOK_POLICY_CHANGED`. The one previous approval and its
v5 receipt were available, digest
`854cc645ce39ceb6b4aa4f6fd9e4bd932941d12b98bd93cbe05073f042bf65b0`.
For each, a conflicting rereading of the same bytes failed
with `IDENTITY_CONFLICT` and preserved the original. All three
corrected submissions reached generation two, selected only
LEVEL-A.1 and received approval. The earlier signed download
remained byte-identical and historical.

```sh
set -eo pipefail
cd $work/eg06-protected-band
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -PBu ../eg06-v20-proof/run22.py ../eg06-v20-proof/lifecycle-22
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_normal_style.py || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_tables.py \
  tests/integration/test_native_precision.py \
  tests/integration/test_native_format.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_link_colors.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_workbook_policy.py \
  tests/integration/test_native_profiles_http.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
printf "%s\n" "v22 native regression complete"
```

The v19 to v22 rehearsal covered four records, including the
old typed cache control. It retained the original signed
v4 download with digest
`0e60254a3ab7ff093b2df5cd181f937b086ce96215664b47399eff8c6b9e95cf`.
All four reached generation two with old evidence intact.
The two regression groups passed 640 in 242.32 s and 265 in
1,150.08 s. All 15 warnings were the expected openpyxl
conditional formatting messages. Artifact replay passed.

I applied only the six tested files to 8e207a7, compared
each before review and ran the following on the branch.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_indexed_colors.py::test_title_grid_can_extend_beyond_data_columns tests/integration/test_native_grid.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_condition_citations.py \
  tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W59 through W61 integrated checks completed'
```

This first pass had 153 tests in 322.80 s and 131 in
422.61 s. Ruff, formatting and artifact checks passed.

The combined offline preflight 39 used two builds with
`uv build --offline --wheel`, a binary comparison and isolated
installation with uv. Wheel SHA-256
`956d3dc884a749355d51318b7d19c5c36a9650946974b681d7e54217d8c39eb3`.
The 335-file transfer digest was
`400065f5d7b79e46972b20c9e8ab758ecdfb08582b5c8c06d38c6e9a400fbd35`. On
macOS and isolated Linux I ran
`python -IB inspect39.py w43-new ai_func_config-0.1.0-py3-none-any.whl`.
The installed package had 151 files. The 280 projections and
560 readbacks matched the expected outcomes, alongside 19
new native checks and 38 stored checks per platform. All four
rule citation controls passed without rerunning rules. The
two platforms agreed on the knowledge artifacts and E01. This
was a private preflight of combined changes. The actual T15
registration remains pending.

### EG-06 W62 · Recheck visible boundaries on the original

Before committing v22 I varied the presentation of the second
caption. A probe outside the archive first failed to import
the intended test package (11.44 s). I created a fresh copy of
8e207a7 and the six files under test and checked both imports.
No result from the failed collection was counted. I also ran
the separate RK07 probe on this same temporary copy.

```sh
set -eo pipefail
cd $work/eg06-scope-separator/copy
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'

"$p" -BP -c 'from pathlib import Path; import tests; assert Path(tests.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_scope_separators.py \
  tests/integration/supplement_review.py -s
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_condition_citations.py -k 'presentation_whitespace or link_only_gap_is or missing_fact_in_summary'
```

The first run had six failures and two passes in 118.40 s.
Four different padded or wrapped scope values still yielded
a current assertion. A new HTTP approval actually succeeded
with a space after the caption (validation digest
`4755b3b0278548e7b765b91321d798208cac5f90f273b9a2eb76590b318ee8fd`).
The sixth failure was RK07. The second run had nine failures
and one pass in 53.80 s. Seven failures covered the later table
and two covered the altered workbook. The unpadded gap control
already worked.

I changed the comparison only for identifying an unsupported
trailing table. I retained the original captions and the exact
requirement for a mapping. v22 was still a private candidate,
so this refinement and W59–61 share one version. I tested both
repairs together in the isolated copy, with separate tests
on each feature branch revision.

```sh
set -eo pipefail
cd $work/eg06-scope-separator/copy
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'

"$p" -B -m ruff check --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py src/busconfig/export/integrity.py src/busconfig/export/workbook.py \
  tests/integration/test_condition_citations.py
"$p" -B -m ruff format --check --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py src/busconfig/export/integrity.py src/busconfig/export/workbook.py \
  tests/integration/test_condition_citations.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_condition_citations.py -k 'presentation_whitespace or link_only_gap_is or missing_fact_in_summary' || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_scope_separators.py \
  tests/integration/supplement_review.py -s || exit $?
"$p" -PBu $work/eg06-scope-separator/upgrade/run22.py $work/eg06-scope-separator/upgrade/new-check
echo 'Scope and missing projection corrections passed'
```

The ten repository checks passed in 63.46 s. The two private
modules passed eight in 81.61 s. The new native service did
not allow approval. In separate v21 and v22 processes, two
unsigned revisions with padded captions were refused before
their first signature. This included a planned table. All
three changed readings conflicted with existing evidence
identities. Corrected files reached generation two and the
signed v5 download stayed intact, digest
`25f460eb7ceaf80e280a8727d827674ddaa8b0dbd484d3e24c59a3177787ad2c`.

I used `"$p" -BP -` with openpyxl and the real M32-r1
synthetic logic file in a separate directory. Eight variants
of the first scope and header left B8 unresolved and preserved
the literal caption. All six ordinary body controls retained
their exact text, statements and following line, including
an adjacent scope word. Strict replay accepted those controls.

```sh
set -eo pipefail
cd $work/eg06-scope-separator/copy
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'

"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_normal_style.py || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_profiles_http.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_visibility_upgrade.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
echo 'Scope presentation checks complete'
```

The original parsing group had 647 passed in 260.50 s with 1 warning.
The related intake group had 138 passed in 965.84 s with 2 warnings.
Artifact replay passed.

I compared the branch with the six ingestion changes, then ran

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_indexed_colors.py::test_title_grid_can_extend_beyond_data_columns tests/integration/test_native_grid.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_xlsx_parser.py::test_second_table_cannot_inherit_first_tables_scopes tests/integration/test_xlsx_parser.py::test_scope_word_in_data_does_not_start_a_header_band tests/integration/test_xlsx_parser.py::test_archived_section_without_scope_token_stays_unresolved tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W59 through W62 integrated checks completed'
```

The two groups passed, 160 in 342.04 s and 120 in 96.14 s.
Ruff, formatting, diff checks and artifact replay passed.

For preflight 40 I repeated the offline wheel build and cmp on
the cumulative code. The two copies had the same digest
`4021d55e37feec8ed098ec8309faa91f78f65787c8c3b4c6d0e2ae135d0dbe64`. On
macOS and offline Linux I ran
`python -IB inspect40.py w43-new ai_func_config-0.1.0-py3-none-any.whl`.
I verified the 347-file Linux transfer digest
`7ddb9f9cdc3a0315699f2646bdc05af0ff1f957b5aab302eb30e02eab292789f`.
Each environment passed the previous installed checks together
with the expanded 31 raw readings and 62 stored checks. E01
and the knowledge artifacts agreed. This included the two
M0 files and the separate RK07 diagnostic change. It did
not acquire validation or held-out observations.

Next, independently review W59–62 and finish M0-02R7–8 and RK07.

### M0-02R7–8 · Qualified names and assignments

2026-12-16. The independent reviewer confirmed the
[earlier fixes and two new gaps](reviews/findings.md#m0--structured-assignments-at-d8eb549).
An isolated implementation worker used a private archive for
the synthetic loader and its test. Its initial run had 21
failures and 105 passes in 41.42 s. A final spaced-dot test
still failed alongside 78 passes in 29.94 s before all 79
passed in 25.64 s. I inspected the two files and independently
repeated the tests against the original loader in a new copy
of d8eb549 with RK05–06 and W59–61 applied.

```sh
set -eo pipefail
cd $work/m0-native-qualifiers
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path;import synthetic.inputs;assert Path(synthetic.inputs.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or (repinning_world and (GoldStandard or Expected)) or ((correct_answer_header or compact_evaluation_key) and (GoldStandard or Expected or Revision)) or engineering_expectation or business_identifiers'
```

28 examples missed the expected ValueError and 51 passed in
39.66 s. I checked the test SHA-256
`8d9f0a42870e97a64a4405111ebb1dca43cabfb5feab40b4c6e0b15583ec0c69`
and then transferred the loader
`a80e3b5f934836ed628f9c5618d3feec1bda4be43c0b0cf2a9d34c5f8e40397a`.
I ran the following in the same private copy.

```sh
set -eo pipefail
cd $work/m0-native-qualifiers
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
nice -n 12 "$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'
nice -n 12 "$p" -B -m ruff check --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
nice -n 12 "$p" -B -m ruff format --no-cache --check synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
nice -n 12 "$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or (repinning_world and (GoldStandard or Expected)) or ((correct_answer_header or compact_evaluation_key) and (GoldStandard or Expected or Revision)) or engineering_expectation or business_identifiers' || exit $?
nice -n 12 "$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
nice -n 12 "$p" -BPu scratch/pairs.py
nice -n 12 "$p" -BPu scratch/final.py
nice -n 12 "$p" -BPu scratch/explicit.py
nice -n 12 "$p" -BPu scratch/markers.py
nice -n 12 "$p" -BPu scratch/marker_matrix.py
test ! -e scratch/complete
nice -n 12 "$p" -B -m synthetic.renderers.fixtures --suite anchors --output scratch/complete
diff -qr tests/fixtures/anchors scratch/complete
shasum -a 256 scratch/complete/manifest.json synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
printf '%s\n' 'M0-02R7 and R8 reproduction and original checks complete'
"$p" -BPu scratch/matrix.py
```

The environment denied the optional lower scheduling priority
and ran the commands at normal priority. Both Ruff checks passed.
The narrow group passed 79 in 29.45 s and the full anchor file
passed 229 in 91.18 s. I compared the output trees with
`diff -qr`. Of the 21 newer samples, six remained rejected, ten
changed to refusal and all five permitted samples retained
identical files. The earlier 26, 17 and 18 probes matched their
previous copies, including three, six and six allowed packs.
All 29 original anchor files matched, with manifest digest
`ef824c5a1beb265d9a33b6d9653957e2222f0230d9e2b732fd1c7d0749067aa7`.

A separate matrix refused 144 keys, 144 headings and five sets
of 132 assignments. It preserved 35 headings plus 12 and 17
cell controls. One proposed positive heading was misclassified
in that private probe. `input[0].Expected: 3 V` is a qualified
reserved name. The rejection was correct. The unqualified
engineering expectation remains usable. The longest measured
32 KiB probe took 221.9 ms. These checks cover the reserved
syntax. Ambiguous punctuation and meaning in free text still
need human inspection.

On 76f0e33 I transferred and compared the two files and ran

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr5-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr5-linked-anchors
diff -qr tests/fixtures/anchors $work/mr5-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-02R7 and R8 integrated source recheck complete'
```

The anchor group passed 229 in 47.15 s and related tests passed
198 in 49.21 s. Ruff, formatting and artifact replay passed. The
branch render matched all 29 files. Next, obtain independent
review of the M0 corrections, finish RK07 and review the whole
branch before integrating.

### EG-01 RK07 · Diagnose altered supplementary workbooks

2026-12-16. I repeated the
[reviewer's probe](reviews/findings.md#eg-01--altered-file-after-a-partial-summary-at-8e207a7)
against 8e207a7 in the private cumulative archive for W62.
The full two-group commands and timings are recorded in the
[scope recheck](#eg-06-w62--recheck-visible-boundaries-on-the-original).
The private module reproduced one failed test across three
supplements. Both new repository cases failed, each reporting
`UNKNOWN_EVIDENCE` in place of the expected file error. I
compared the saved canonical bytes before considering earlier
formats and kept that comparison distinct from a projection
that could never be written. No schema, public call, writer
version or stored file changed.

All three supplements verified intact after the change.
With a fresh digest, changing A6 produced `WORKBOOK_MISMATCH`
for a missing source, a missing fact and an absent group.
Duplicating a selected row produced
`MULTIPLE_CONFIGS_FOR_FUNCTION`. Reusing the original
receipt with changed bytes gave `MANIFEST_MISMATCH`.
The candidate and earlier reader retained separate eligibility
rules. In particular, the new writer still refused to invent a
fact when neither the issue nor the summary could supply it.

```sh
set -eo pipefail
cd $work/eg06-scope-separator/copy
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -B -P -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd());print(busconfig.__file__)'
test ! -e $work/eg01-summary-replay-files && test ! -L $work/eg01-summary-replay-files || exit 1
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
"$p" -B -m pytest -p no:cacheprovider --basetemp=$work/eg01-summary-replay-files -q --tb=short tests/unit/test_export_text.py \
  tests/integration/test_declared_export.py \
  tests/integration/test_export_limits.py \
  tests/integration/test_workbook_integrity.py \
  tests/integration/test_workbook_explanations.py \
  tests/integration/test_workbook_export.py \
  tests/integration/test_workbook_proof.py \
  tests/integration/test_export_versions.py \
  tests/integration/test_export_api.py \
  tests/integration/test_export_worker.py \
  tests/browser/test_export_flow.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_row_issue_evidence_ui.py \
  tests/integration/test_condition_citations.py \
  tests/integration/test_row_issue_evidence.py \
  tests/integration/test_rule_references.py \
  tests/integration/test_rejected_dependency.py \
  tests/acceptance/test_workbook_examples.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
echo 'Evidence mismatch checks complete'
```

The export regression had 151 passed in 1968.60 s. Artifact replay passed.

I checked the queue again in a separate PostgreSQL test copy
with W59–62, M0-02R7–8 and RK07. The four earlier modules
used by the review probes matched the files from
`git archive a8bd753` byte for byte.

```sh
cd $work/eg01-history-after-report
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/legacy_queue_review.py \
  tests/integration/operand_composite_review.py \
  'tests/integration/guard_versions.py::test_queued_and_original_after_update[APPROVED-v4]' -s || exit $?
```

All four private checks passed in 180.00 s. Neither partial
report could be signed. Both v4 files (24/25 and 25/26 evidence
IDs in the reports) still verified and downloaded unchanged
after the new request. Altering either file and updating its
digest gave `WORKBOOK_MISMATCH`. Without issue support, v5
failed with `UNKNOWN_EVIDENCE` and stored no file. With issue
support it succeeded and reproduced the bytes. Seven simultaneous
name collisions expanded 20 raw references to 23 linked rows.
The approved v4 and v5 outputs retained their signed scope and
354 evidence rows apiece.

I transferred the three files from that archive onto 6ae5a3c.
The cumulative preflight 40 checked the installed versions on
both systems, as recorded with W62. I verified the following
on the actual branch.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_condition_citations.py \
  tests/integration/test_rule_references.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_workbook_integrity.py::test_export_duplicate_selected_rows_fails tests/integration/test_export_versions.py::test_signed_connection_replays_at_original_and_historical_scope tests/integration/test_workbook_explanations.py \
  tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'RK07 integrated replay checks complete'
```

The groups passed, 27 in 357.23 s and 11 in 195.92 s.
Ruff, formatting, diff checks and artifact replay passed.

Next, independently review RK07. Two parallel reviews on this
branch have identified a wrapped scope token (EG06-V22-01) and
two synthetic input issues (M0-02R9–10). Close these and check
the cumulative candidate before local integration.

### EG-06 W63 · Recognize wrapped words in later tables

2026-12-16. I reproduced the
[review finding](reviews/findings.md#eg-06--wrapped-tokens-at-76f0e33)
in an isolated copy of 6ae5a3c with the three tested RK07 files.
I used a second identical copy for the old reader, separate
processes and a marked PostgreSQL schema. The initial red
tests included the following commands.

```sh
set -eo pipefail
cd $work/eg06-inner-wrap/candidate
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'

"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py -k 'presentation_whitespace or link_only_gap_is'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_review22.py -s
```

Seven failed and eight passed in 27.45 s. The reviewer's
original probe had four failures and five passes in 14.74 s.
D11 reached the real approval as current evidence. My synthetic
signature's validation digest was
`57e356ff1d6002ef70c3166411e0905c714955ee6702fdbf670451dca04fbfdc`.
I advanced the package policy to v23, compared the full token
without spacing only when checking for a later table, preserved
spans and repeated the check for each profiled original.

```sh
"$p" -B -m ruff check --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py
"$p" -B -m ruff format --check --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py -k 'presentation_whitespace or link_only_gap_is or only_exact_labels or wrapped_body or run_version_separates_order' || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short test_review22_refined.py -s || exit $?
"$p" -PBu $work/eg06-inner-wrap/upgrade/run23.py $work/eg06-inner-wrap/upgrade/first-check
echo 'Verified W63 replay and scope boundaries'
```

All 20 focused tests passed in 33.52 s. The refined review
module checked the real refusal (ten passed in 24.31 s).
Two new requests returned `WORKBOOK_POLICY_CHANGED` and
neither created an approval. The v22 to v23 process replay
also rejected both old pending signatures. The three changed
readings produced identity conflicts before replacement.
After correction all reached generation two. The first
signature still replayed and its v5 download kept hash
`92394f036e077699e03bc82543d31dc7735434b71fe2ef2d4f1cbf3fdd6e6609`.
Ten altered initial labels did not authorize a field in a
separate `"$p" -BP -` M32-r1 probe. All nine body controls
retained the exact value, scope and next line. I then used
`"$p" -BP -` with an in-memory worksheet, all seven supported
profiles and each internal split of every declared caption or
header. For each position I inserted LF, CRLF, a tab, an ideographic
space or a space plus a nonbreaking space and varied case on
both sides. The table boundary stopped all 1,435 scope and 2,800
header cases. All 4,235 longer sentences remained ordinary rows.
This was a direct check of `_table_rows`. The stored document
and HTTP results above are separate.

```sh
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_normal_style.py || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_profiles_http.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_visibility_upgrade.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
echo 'Inner wrap regression checks complete'
```

The parser checks had 658 passed in 222.28 s with 1 warning.
Intake and upgrade had 138 passed in 702.59 s with 2 warnings.
The x14 conditional formatting controls produced the warnings.
Historical artifact checks passed.

I built twice with the offline commands from W59–62. The
source had RK07 and W63, and `cmp` matched both wheels, SHA-256
`a6bc91f97acdef144db2b76a324df719b04c18ef129836cf8e3b67a439ccaeab`.
I checked the 361-file Linux transfer against digest
`0af21fa9743573ad94c005e5fb382164db06ecb4b11632989c9bbb5368db5049`.
On macOS and in Linux with the network disabled I ran
`python -IB inspect41.py w43-new ai_func_config-0.1.0-py3-none-any.whl`.
Both verified the 151 installed sources and assets, 280 input
projections and 560 readbacks, plus 45 additional raw checks
and 90 stored checks. The E01 and knowledge files matched.
An earlier diagnostic line in the first build script still
said v20. Both installed version assertions checked v23.

I compared the three files with the tested copy on 13d4856
and repeated the checks on the branch.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_link_groups.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_indexed_colors.py::test_title_grid_can_extend_beyond_data_columns tests/integration/test_native_grid.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_xlsx_parser.py::test_second_table_cannot_inherit_first_tables_scopes tests/integration/test_xlsx_parser.py::test_scope_word_in_data_does_not_start_a_header_band tests/integration/test_xlsx_parser.py::test_archived_section_without_scope_token_stays_unresolved tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W63 integrated checks completed'
```

The two groups passed, 171 in 234.76 s and 120 in 68.47 s.
Ruff, formatting, staged checks and artifact replay passed.

Next, independently review W63 and finish M0-02R9–10. Require
cumulative review before local integration.

### M0-02R9–10 · Check qualified assignments and units

2026-12-16. I repeated the
[qualified field review](reviews/findings.md#m0--quoted-indexes-and-units-at-6ae5a3c)
in a private copy of 6ae5a3c with the tested W63 and RK07
files. No evaluation observations were acquired here.

```sh
set -eo pipefail
cd $work/m0-index-delimiters
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import synthetic.inputs;assert Path(synthetic.inputs.__file__).resolve().is_relative_to(Path.cwd())'

"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or engineering_expectation or business_identifiers'
"$p" -BPu scratch/adjacent.py
"$p" -BPu scratch/extra.py
```

The first selection had 11 failures and 54 passes in 17.04 s.
Adding nested brackets inside a quoted index, adjacent fields,
additional units and ordinary prose gave 18 failures and 54
passes in 15.46 s. I used the same definition of a qualifier
at the assignment boundary and inside the adjacent path.
I checked both outer and inner assignments. A unit no longer
has to be one word. A real order ID still qualifies a field.

The first repair passed 103 checks in 39.51 s. In the additional
public probe, the second sentence of
`See LOAM/J3.6. Expected: 3 V` still looked like a field.
I repeated `"$p" -B -m pytest -p no:cacheprovider -q --tb=short
tests/acceptance/test_anchor_integrity.py -k 'engineering_units or business_identifiers'`.
The new note failed and the native unit handoff passed in 5.06 s.
I kept the dotted numeric suffix with its preceding text.

```sh
"$p" -B -m ruff check --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -B -m ruff format --check --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or engineering_expectation or business_identifiers or correct_answer_header or engineering_units' || exit $?
"$p" -BPu scratch/validpaths.py
"$p" -BPu scratch/verified.py
"$p" -BPu scratch/extra-verified.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
"$p" -B -m synthetic.renderers.fixtures --suite anchors --output scratch/complete
diff -qr tests/fixtures/anchors scratch/complete
printf 'Completed adjacent path and unit check.\n'
```

The focused group had 104 passes in 35.75 s and the anchor
suite passed all 251 in 62.23 s. Seven path forms at three
lengths through 32,767 characters gave the expected distinctions.
The maximum single measurement on the busy machine was 413 ms.
I compared the two sets of private input directories with
`diff -qr` via `"$p" -BP -`. Of the 23 and six repinned worlds,
eight now rejected the annotation and six retained the legitimate
reading. The others had unchanged admission and outputs. The
same script exercised 405 reserved assignments and 63 engineering
controls with no mismatch. The original 29 files matched,
manifest SHA-256
`ef824c5a1beb265d9a33b6d9653957e2222f0230d9e2b732fd1c7d0749067aa7`.

I transferred the two files onto 9de7e5a and ran the following.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr6-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr6-linked-anchors
diff -qr tests/fixtures/anchors $work/mr6-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-02R9 and R10 integrated source recheck complete'
```

The anchor suite passed 251 in 41.17 s, related checks 198 in 43.18 s.
Both artifact checks and all 29 files matched. Ruff, formatting
and diff checks passed.

Next, confirm both repairs independently and check the combined
branch against the M3 baseline. Keep the experiment unregistered
until its own review.

### M0-02R11–13 · Check enclosed assignments

2026-12-16 tests, reconciled on 2026-12-20. I used a private
archive of cd41456 and the [independent review cases](reviews/findings.md#m0--enclosed-assignments-and-unit-context-at-cd41456).
No evaluation observations or labels changed.

```sh
set -eo pipefail
cd $work/m0-enclosed-paths
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import synthetic.inputs;assert Path(synthetic.inputs.__file__).resolve().is_relative_to(Path.cwd())'


"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or business_identifiers'
"$p" -BPu scratch/enclosed.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'engineering_expectation or business_identifiers or engineering_units'
PYTHONPATH="$PWD/scratch:$PYTHONPATH" "$p" -BPu scratch/units.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or repinning_world'
PYTHONPATH="$PWD/scratch:$PYTHONPATH" "$p" -BPu scratch/qualified_units.py
```

The three selections grew with the new examples. Respectively
10 failed and 45 passed, 7 failed and 29 passed, and 18 failed
and 98 passed. Both entry points reproduced the 9 enclosed
assignment errors, 5 unit errors and six asymmetric paths
(three keys and three assignments). The first change passed
152 checks. A generated cross product still exposed 132 missed
paths. `"$p" -B -m pytest -p no:cacheprovider -q --tb=short
tests/acceptance/test_anchor_integrity.py -k 'tone or cap'`
failed three before I separated opening delimiters from field
names. I kept a whole subscript together before splitting.

```sh
"$p" -B -m ruff format --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -B -m ruff check --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or engineering_expectation or business_identifiers or repinning_world or engineering_units' || exit $?
"$p" -BPu scratch/validpaths.py
mkdir scratch/recheck
for name in enclosed units qualified_units;do
 sed "s@'scratch/@'scratch/recheck/@g" scratch/"$name".py >scratch/recheck/"$name".py
done
PYTHONPATH="$PWD/scratch/recheck:$PYTHONPATH" "$p" -BPu scratch/recheck/enclosed.py
PYTHONPATH="$PWD/scratch/recheck:$PYTHONPATH" "$p" -BPu scratch/recheck/units.py
PYTHONPATH="$PWD/scratch/recheck:$PYTHONPATH" "$p" -BPu scratch/recheck/qualified_units.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
"$p" -B -m synthetic.renderers.fixtures --suite anchors --output scratch/complete
diff -qr tests/fixtures/anchors scratch/complete
printf '%s\n' 'All fixture binaries agree.'

```

In the corrected archive 155 focused checks passed in 20.93 s
and all 287 passed in 51.56 s. The three probes matched 15,
15 and 19 expected outcomes. The 49 input packs and all
successful controls common to both runs were byte identical.
A private `"$p" -BPu -` check over 8 reserved paths, 17
suffixes, 3 delimiters, 3 prefixes and 11 wrappers found zero
escapes among 13,464 combinations. All 993 positive controls
passed. Repeated delimiters through 8,000 pairs took up to
0.022 s in that check. The long path probe through 32,767
characters took at most 82.435 ms per call. These are local
observations only.

After placing the two tested files on the repair branch I ran

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr7-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr7-linked-anchors
diff -qr tests/fixtures/anchors $work/mr7-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-02R11 through R13 integrated source recheck complete'
```

The retained log includes 287 passes in 76.07 s and 198 in
54.82 s, matching fixtures and both artifact checks, through
the final completion line. On resumption no command session
remained. I matched the two file hashes against the tested
archive and compared all 29 files again. No result relies
on an assumed exit code. The linked main remains 452cc2a
and the separate evaluation branch remains c5d361d.

Next, independently review these changes. The interrupted
cross-feature review also found a historical signer on a
current draft and ambiguous documentation of an absent value
element (EG06-JW-01 and 02). Resolve both at W64 and repeat
the joint review before integration or evaluation registration.

### EG-06 W64 · Keep formula outputs from joining tables

2026-12-20. After the goal resumed, the linked repair branch
was at cd41456 with the two tested M0 files. The retained local
test database was running. I restored only its loopback forward
and verified the disposable database marker. I used the archive of
cd41456 for [the two joint findings](reviews/findings.md#eg-06--joint-review-of-formula-boundaries-at-cd41456).
In a separate PostgreSQL schema the original review probe on
December 16 had six failures and one pass. The exported draft
had 464 evidence rows, including a CURRENT signer and a fact.

```sh
set -eo pipefail
cd $work/eg06-cache-boundary/candidate
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'

"$p" -B -m pytest -p no:cacheprovider -q --tb=short local/test_joint.py -s
"$p" -B -m ruff format --no-cache tests/integration/test_formula_boundaries.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity
```

The new tests failed 13 and passed two in 19.91 s before
the change. The first repair passed 14 and failed one, and
passed six of seven private controls. My export test omitted
the required unresolved context. The old probe expected
APPROVAL_BLOCKED when the strict check now correctly returns
WORKBOOK_POLICY_CHANGED first. I retained both the negative
signature test and the unresolved context, checked the precise
409, and required no current assertion or fact for D11.

```sh
"$p" -B -m ruff format --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_formula_boundaries.py
"$p" -B -m ruff check --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_formula_boundaries.py
first=0
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || first=$?
second=0
"$p" -B -m pytest -p no:cacheprovider -q --tb=short local/test_rechecked.py -s || second=$?
printf 'Status %s %s\n' "$first" "$second"
test "$first" = 0 && test "$second" = 0
"$p" -PBu $work/eg06-cache-boundary/upgrade/run24.py $work/eg06-cache-boundary/upgrade/first-check
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_order_markers.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_profiles.py \
  tests/integration/test_dimension_styles.py \
  tests/integration/test_normal_style.py || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_profiles_http.py \
  tests/integration/test_link_policy_intake.py \
  tests/integration/test_native_order_policy.py \
  tests/integration/test_native_tables.py \
  tests/integration/test_visibility_upgrade.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
echo 'Formula boundary regression checks complete'
```

The 15 focused tests passed in 22.06 s, the seven private
controls in 34.73 s. The 448 evidence rows retained the
original signer and unscoped context with the exact span.
Separate v23 and v24 processes on the same temporary service
data verified the old draft, first-signature refusal and
IDENTITY_CONFLICT for an unchanged replacement. A corrected
replacement signed in generation two. Both the old draft and
a signed control remained byte identical. The signed v5 digest
was `d19f9da8299d413d57e2f01ba46a4a2e76704fd60e84560d03c762c9f2038858`.
The related groups passed 672 in 224.96 s and 138 in 621.54 s.
The three reader warnings included the deliberately unsupported
conditional formatting extension. Both artifact checks passed.

Private `"$p" -BP -` probes across seven profiles confirmed
4,235 literal and 4,235 cached label boundaries, 4,235 ordinary
controls, 21,175 unverified outputs, 10 strict first labels and
nine retained ordinary strings. Two clean `uv build --offline
--wheel` runs in preflight 42 matched
`fd0d08c188db983a27e16641470c361c50563d0a070091c884347782131ae0c9`.
I installed the wheel in empty, locked runtime environments
on macOS and in the network-disabled Linux test container.
The installed probes checked 151 files, 56 originals and
112 stored checks on each system. All five knowledge outputs
and eight E01 outputs matched. No release was published.

I copied the four tested files onto 0a0fc04 and ran

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_indexed_colors.py::test_title_grid_can_extend_beyond_data_columns tests/integration/test_native_grid.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_xlsx_parser.py::test_second_table_cannot_inherit_first_tables_scopes tests/integration/test_xlsx_parser.py::test_scope_word_in_data_does_not_start_a_header_band tests/integration/test_xlsx_parser.py::test_archived_section_without_scope_token_stays_unresolved tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W64 integrated checks completed'
```

The focused suite passed 185 in 189.95 s, related tests
120 in 50.04 s, including Chromium. Ruff, formatting, diff
and artifact checks passed. Next independently review W64,
finish M0-02R14–16 and repeat the joint review. Registration,
validation and the held-out business run are still pending.

### M0-02R14–16 · Preserve intervals and spaced paths

2026-12-20. I took a private archive of 0a0fc04 to reproduce
[the review findings](reviews/findings.md#m0--intervals-and-spaced-paths-at-0a0fc04).
In this directory project imports were checked against the
archive. The prior comparison used cd41456.

```sh
set -eo pipefail
cd $work/m0-quoted-members
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import synthetic.inputs;assert Path(synthetic.inputs.__file__).resolve().is_relative_to(Path.cwd())'

first=0
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or engineering_expectation or business_identifiers' || first=$?
PYTHONPATH="$PWD/scratch:$PYTHONPATH" "$p" -BPu scratch/review_cases.py
exit "$first"
```

Seventeen failed and 101 passed in 27.69 s. The first change
kept offsets into the original text while locating complete
quoted members. It passed 173 focused cases and all 305
anchors then present. I ran the review probes and the original
render and compared the inspected native files.

```sh
for f in interval_cases boundary_matrix; do cp $work/reviews/m0_enclosed_check/scratch/"$f".py scratch/;done
export PYTHONPATH="$PWD/scratch:$PYTHONPATH"
"$p" -BPu scratch/boundary_matrix.py
"$p" -BPu scratch/interval_cases.py
mkdir scratch/positive
sed "s@'scratch/rereview'@'scratch/positive/rereview'@g" scratch/review_cases.py >scratch/positive/review.py
"$p" -BPu scratch/positive/review.py
mkdir scratch/recheck
for name in enclosed units qualified_units;do
 sed "s@'scratch/@'scratch/recheck/@g" scratch/"$name".py >scratch/recheck/"$name".py
done
PYTHONPATH="$PWD/scratch/recheck:$PYTHONPATH" "$p" -BPu scratch/recheck/enclosed.py
PYTHONPATH="$PWD/scratch/recheck:$PYTHONPATH" "$p" -BPu scratch/recheck/units.py
PYTHONPATH="$PWD/scratch/recheck:$PYTHONPATH" "$p" -BPu scratch/recheck/qualified_units.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
"$p" -B -m synthetic.renderers.fixtures --suite anchors --output scratch/complete
diff -qr tests/fixtures/anchors scratch/complete
printf '%s\n' 'All fixture binaries agree.'
"$p" -BPu scratch/verify.py
"$p" -BPu - <<'CONTROL'
from pathlib import Path
from itertools import product
from synthetic import inputs as subject
heads=['input["answer"]','outcome.acceptable_plans[0]','input[0].Expected','CorrectAnswer','input["GoldStandard"]','input["Expected (°C)"]','input.Expected','Expected (mm)[0]']
indexes=['["09:00"]',"['09：00']", '["a=b"]', '["name[0]"]', '["[2]:x"]', '["[a]=b"]', ' (M31:r1)', " ('09：00')", '["tone[3]"] . x', '["pin[:9]"]', '["sw(0):2"]', '["pin):21"]', '["pin(:21"]', '["pin]:21"]', '["pin[:21"]', '["(2)"]=x', ' (M31:09)']
markers=[':','：','=']
prefixes=['', 'Voltage: 3 V, ', 'channel["09:00"] = 3 V, ']
wraps=['{}','({})','[{}]','[({})]','([{}])','(({}))','[[{}]]','cap (([{}]))','[({})] : 3','(read: {})','[channel = 4, {}]']
bad=[]
pos=[]
for pre,h,post,k,w in product(prefixes,heads,indexes,markers,wraps):
    line=w.format(pre+h+post+' '+k+' LEVEL-A.1')
    try:subject._check_text(line)
    except ValueError as exc:assert 'evaluation field' in str(exc)
    else:bad.append((h,post,w,line))
print("qualified paths",len(prefixes)*len(heads)*len(indexes)*len(markers)*len(wraps),"unexpectedly passed",len(bad))
for j in range(3):print("mismatch",j,sorted(set(a[j] for a in bad)))
print([a[-1] for a in bad][:7])
units=["°","°C","%","‰","m/s","m/s²","kg/m^3","N·m","kΩ","mA","V","°F","℃","℉","m·s⁻²","s⁺¹","mm·m⁻¹","S/m"]
good=0
for unit,pre,wrap in product(units,['', 'Print input["answer"]["09:00"]. ', 'See LOAM/J3.6. '],wraps[:8]):
    x=wrap.format(pre+'Expected ('+unit+'): 3 '+unit)
    try:subject._check_text(x);subject._check_label('Expected ('+unit+')')
    except ValueError:pos.append(x)
    good+=1
for pre,post,w in product(prefixes,indexes,wraps):
    x=w.format(pre+'channel'+post+' = 3 V')
    try:subject._check_text(x)
    except ValueError:pos.append(x)
    good+=1
print("engineering positives",good,len(pos),"mismatches",pos[:6])
assert not bad and not pos
CONTROL
```

The final private retry probe initially lacked two previous
directories. I copied the corresponding synthetic control
directories from `m0_index_units_review`, used the nested
recheck outputs and reran `"$p" -BPu scratch/verify.py`
and an expanded `"$p" -BPu scratch/retry.py`. All 47 then
77 rejected retries preserved every file, time and inode.
The two explicit matrices covered 720 interval combinations
and 1,296 qualified unit combinations. The original 1,440
negative and 720 positive controls also passed.

I added native reopening checks for horizontal spaces and
half-open intervals. In the original archive the first pytest
selection below failed three and passed two. With the initial
change one still failed because a complete parenthesized
reading before a new sentence looked like a field. I limited
that exception to a complete reading without a path prefix.

```sh
"$p" -B -m ruff format --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -B -m ruff check --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'engineering_units or (explicit_annotation and (u2009 or u00a0))'
"$p" -B -m ruff format --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -B -m ruff check --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'explicit_annotation or engineering_expectation or business_identifiers or repinning_world or engineering_units' || exit $?
"$p" -BPu scratch/validpaths.py
PYTHONPATH="$PWD/scratch:$PYTHONPATH" "$p" -BPu scratch/boundary_matrix.py
```

The final selections passed five in 4.96 s and 177 in 36.81 s.
The private `"$p" -BP -` cross product from R11 also passed
with 13,464 negatives and 993 positives. The two newer matrices
had no discrepancies. Tests compare the raw DOCX title and
XLSX header and body, including U+00A0, U+2009, U+202F and
U+3000. No business material, labels or partitions changed.

I applied the two verified files to e3d2c17 and ran

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr8-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr8-linked-anchors
diff -qr tests/fixtures/anchors $work/mr8-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-02R14 through R16 integrated source recheck complete'
```

All 309 anchors passed in 76.62 s, then 198 related tests
in 53.10 s, including the two PostgreSQL cases. All 29 files,
artifact checks, Ruff, formatting and diff checks passed.
Next independently repeat this repair and resolve the W65
structural reader issue before the joint acceptance review.

### EG-06 W65 · Preserve formula ownership in structural reports

2026-12-20. I reproduced [EG06-FC-01](reviews/findings.md#eg-06--structural-formula-ownership-at-e3d2c17)
in an isolated archive of e3d2c17. A cached Signed by in D3
was enough to admit D4, despite C3 owning C3:D3. The report
was incomplete. It carried no assertions. The same error
affected a scope cell and a data cell.

```sh
set -eo pipefail
cd $work/eg06-structural-owners
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'

"$p" -B -m ruff format --no-cache tests/integration/test_formula_boundaries.py
"$p" -BPu scratch/first.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py -k range_followers
```

Before the repair six v1 cases failed and six v2 controls
passed in 5.81 s. I kept the ownership map for both versions.
The structural reader omits cache details and marks the
dependent data unresolved. V2 keeps the metadata for review.

```sh
"$p" -B -m ruff check --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_formula_boundaries.py
"$p" -B -m ruff format --check --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_formula_boundaries.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py -k range_followers
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_xlsx_parser.py::test_pinned_structure_version_replays_its_original_report tests/integration/test_xlsx_parser.py::test_value_report_replay_retains_original_values_and_adds_control_header
"$p" -BPu scratch/first.py
```

All 12 variants passed in 4.85 s. Four original report checks
passed in 1.18 s. My original reproduction retained the
signer text and returned UNRESOLVED in every variant.

```sh
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_profiles.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
printf 'Complete structural branch probe.\n'
mkdir local
for f in test_adjacent.py old.py;do cp $work/reviews/eg06_formula_check/local/"$f" local/;done
"$p" -B -m pytest -p no:cacheprovider -q --tb=short local/test_adjacent.py -s
```

The parser and layout regression passed 476 in 126.24 s.
The archive check reproduced the draft, paired cases, signed
scores, summary and three local model captures. The prior
reviewer's probes passed 38 in 31.45 s on a temporary schema,
including the earlier six failures and two HTTP controls.
In the linked repair tree at 2e9d68e with both files compared
byte for byte and the test database set only in the process, I ran

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_link_groups.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity tests/integration/test_native_profiles_http.py \
  tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W65 integrated source checks complete'
```

The focused checks passed 236 in 67.69 s. The 24 integration,
upgrade, workbook and browser checks passed in 223.83 s.
Ruff, format, diff and artifact checks passed. Next recheck
W65 independently, address the M0 reviewer’s decimal and
quoted field examples and verify the combined repair. No
registration, validation or held-out acquisition in this step.

### M0-02R17–18 · Keep readings and check complete quoted keys

2026-12-20. In a private archive of 2e9d68e I reproduced
[the two findings](reviews/findings.md#m0--decimal-readings-and-whole-keys-at-2e9d68e)
from m0_interval_check. I reran the same focused selector
after each addition to the native tests.

```sh
set -eo pipefail
cd $work/m0-decimal-readings
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import synthetic.inputs;assert Path(synthetic.inputs.__file__).resolve().is_relative_to(Path.cwd())'

export PYTHONPATH="$PWD/scratch:$PYTHONPATH"
"$p" -BPu scratch/public_decimal.py
"$p" -BPu scratch/combined.py
"$p" -BPu scratch/qualified_json.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'engineering_units_survive or explicit_annotation'
```

The decimal controls gave two failures and 84 passes in
23.89 s. Bracketed readings and quoted keys gave ten failures
and 84 passes in 21.12 s. JSON keys with escaped quotes raised
the total to 13 failures and 85 passes in 17.29 s. Both
loading and native rendering admitted reserved fields.

The initial correction passed 98 in 19.82 s. An adjacent
check found curly quotes and prose before a compact reading
still needed coverage (four failed and 97 passed in 20.31 s).
I recognized the matching quotation marks, retained path
prefixes and checked the decimal at the end of the sentence.

```sh
"$p" -B -m ruff format --no-cache synthetic/inputs.py
"$p" -B -m ruff check --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -BPu scratch/unique_matrix.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'engineering_units_survive or explicit_annotation'
mkdir scratch/final
for f in public_decimal combined qualified_json interval_cases;do
 sed "s@'scratch/@'scratch/final/@g" scratch/"$f".py >scratch/final/"$f".py
 "$p" -BPu scratch/final/"$f".py | tee scratch/final/"$f".log
 if grep -q MISMATCH scratch/final/"$f".log;then exit 5;fi
done
"$p" -BPu scratch/boundary_matrix.py
```

The revised selector passed 101 in 22.37 s. All 15,092 key,
5,145 whitespace and 432 measurement combinations matched.
The public probes reloaded the original text from the native
files for ordinary readings, rejected the marked keys at both
entry points and found no new output on rejection. I repeated
the R14–16 product check in the same Python process invocation
format as before. It blocked all 13,464 qualified paths and
kept all 993 ordinary inputs.

I compared both changed files byte for byte in the linked
tree at a1e149e and ran with a disposable PostgreSQL schema.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr9-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr9-linked-anchors
diff -qr tests/fixtures/anchors $work/mr9-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'M0-02R17 integrated source recheck complete'
```

The 329 anchor tests passed in 64.29 s, then 198 related
checks passed in 42.18 s including both PostgreSQL cases.
All 29 files were identical. Ruff, format, diff and the
offline artifact checks passed. Next independently review
R17–18, repair the first scope and field header evidence
and review the combined changes before integration. No
registration or validation or test acquisition took place.

### EG-06 W66 · Retain first-table formula evidence

2026-12-20. I reproduced [EG06-SC-01](reviews/findings.md#eg-06--evidence-for-first-table-headings-at-a1e149e)
in an isolated archive of a1e149e. The reviewer’s four
historical and planned output cases and one HTTP draft
case failed in 21.68 s. The independent cache token appeared
in none of the report, preview, order or downloaded file.
The new and extended repository checks failed nine and
passed 22 in 28.59 s, including the expected version failure.

```sh
set -eo pipefail
cd $work/eg06-band-source
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import busconfig; assert Path(busconfig.__file__).resolve().is_relative_to(Path.cwd())'

"$p" -B -m pytest -p no:cacheprovider --tb=short -q -s local/test_first_band.py local/test_header_evidence.py
"$p" -B -m ruff format --no-cache tests/integration/test_formula_boundaries.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity
```

I added one unresolved source per owned scope or field
position. Each cache issue cites exactly that block. The
issue carries the typed result for review. I retained v1
and advanced the package to v25.

```sh
"$p" -B -m ruff format --no-cache src/busconfig/ingest/xlsx_parser.py
"$p" -B -m ruff check --no-cache src/busconfig/ingest/xlsx_parser.py \
  tests/integration/test_formula_boundaries.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity
"$p" -B -m pytest -p no:cacheprovider --tb=short -q -s local/test_first_band.py local/test_header_evidence.py
```

The repository checks passed 31 in 30.50 s, the five
review reproductions passed in 20.38 s and the cache was
visible at all four stages. The reopened draft contained
separate unresolved sources at trim!C3 [0,0), D3 [0,9)
and D4 [0,9). Neither formula supplied a claim.

In the adjacent probe I updated the expected version and
required v2 bytes to change only in the affected heading
cases. Its body controls still had to match W64 byte for
byte. The v1, overlap and archive checks were retained.

```sh
sed -e 's@xlsx-package-v24@xlsx-package-v25@g' -e "s@assert canonical_json(out)==canonical_json(before)@assert (canonical_json(out)==canonical_json(before)) == (case=='body')@" local/test_structure_probe.py > local/test_v25.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short local/test_v25.py -s
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_xlsx_parts.py \
  tests/integration/test_native_strings.py \
  tests/integration/test_native_profiles.py || exit $?
"$p" -B -m scripts.check_artifacts || exit $?
printf 'Complete first header and parser checks.\n'
```

Eleven adjacent checks passed in 7.33 s. My first run of the
parser suite omitted the test database environment. It had
471 passes and nine setup errors in 53.65 s. Repeating that
suite against the marked, isolated PostgreSQL database passed
all 480 in 171.55 s. The artifact checks passed.

I compared an archive of a1e149e against the pending reader.
The private driver started each application in a separate
process, verified imports and versions and used the same
temporary PostgreSQL schema and local file store.

```sh
"$p" -PBu upgrade/run25.py "$PWD/upgrade/compare"
```

The v24 draft still refused signature under v25 and implicit
replacement returned UNCHANGED_INPUT. Explicitly replacing all
inputs created generation two with new C3/D3 evidence, 34
open issues and no signature. A second identical replacement
was refused. Corrected inputs signed in generation three.
I downloaded and reopened both files. The original preview,
evidence and draft still matched. The separate v24 signed
control replayed the same receipt, evidence and v5 bytes
(file digest `ab03d8dabed424c82f163a575313cd9082ed819afbcd62733284182ba1c34d3d`).

I then compared the three edited files with the linked
branch at 63415a7 and ran the following checks there.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_xlsx_parser.py \
  tests/integration/test_native_formulas.py \
  tests/integration/test_link_groups.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_visibility_upgrade.py \
  tests/integration/test_native_order_policy.py::test_run_version_separates_order_marker_policy_from_legacy_value_identity tests/integration/test_native_profiles_http.py \
  tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'W66 integrated source checks complete'
```

The focused run passed 240 in 94.28 s. The second passed 24
in 246.14 s including upgrade and Chromium checks. Ruff, format,
diff and artifact checks passed. Next independently recheck
W66, finish R19–21 and review the combined candidate before
local integration. Formal registration and both reserved
acquisitions remain pending.

### M0-02R19–21 · Inspect each quoted key once

2026-12-20. I repeated [the three findings](reviews/findings.md#m0--key-boundaries-and-successive-readings-at-63415a7)
in an isolated copy of 63415a7 with the reviewer's probes.
The 37 public cases had 17 differences. The enlarged
repository selector failed seven and passed 103 in 34.66 s.

```sh
set -eo pipefail
cd $work/m0-field-reading
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; import synthetic.inputs;assert Path(synthetic.inputs.__file__).resolve().is_relative_to(Path.cwd())'

export PYTHONPATH="$PWD/scratch:$PYTHONPATH"
"$p" -B -m ruff format --no-cache tests/acceptance/test_anchor_integrity.py
"$p" -BPu scratch/adjacent.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'engineering_units_survive or explicit_annotation'
```

I applied the same check to the decoded key in all entry
points. Only the temporary inspection string changes. I
preserved the enclosing path, identified complete bracketed
readings and treated commas between readings as separators.

```sh
"$p" -B -m ruff format --no-cache synthetic/inputs.py
"$p" -B -m ruff check --no-cache synthetic/inputs.py \
  tests/acceptance/test_anchor_integrity.py
"$p" -BPu scratch/unique_matrix.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'engineering_units_survive or explicit_annotation'
sed "s@'scratch/adjacent'@'scratch/verified'@g" scratch/adjacent.py >scratch/fixed.py
"$p" -BPu scratch/fixed.py | tee scratch/fixed.log
if grep -q MISMATCH scratch/fixed.log;then exit 5;fi
```

The revised selector passed 110 in 32.05 s and all 37 probes
agreed at both entry points. The earlier 15,092 field, 5,145
spacing and 432 measurement checks still agreed. I also varied
escaped and literal JSON names, key separators, surrounding
assignments, field paths, signed ranges, notes and headings
in an independent Python product check. The 3,648 field,
864 measurement and 1,152 path outcomes all matched.

```sh
for f in public_decimal combined qualified_json interval_cases;do
 "$p" -BPu scratch/"$f".py | tee scratch/"$f".log
 if grep -q MISMATCH scratch/"$f".log;then exit 5;fi
done
"$p" -B -m synthetic.renderers.fixtures --suite anchors --output scratch/complete
diff -qr tests/fixtures/anchors scratch/complete
cp $work/reviews/m0_decimal_check/scratch/retries.py scratch/retries.py
"$p" -BPu scratch/retries.py
"$p" -BPu scratch/boundary_matrix.py
```

The four public probes again matched on all 74 cases. The
29 native files matched and 54 refused retries left contents,
modification times and file identities unchanged. The nine
paired timing samples at 4,096, 16,384 and 32,767 characters
had a maximum median of 155.28 ms. This is a local observation.
The earlier checks for 13,464 reserved paths and 993 valid
inputs again had zero discrepancies.

With both files compared to the linked tree at 642b4a4 I ran

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr10-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr10-linked-anchors
diff -qr tests/fixtures/anchors $work/mr10-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'Measurement and key integrated source recheck complete'
```

The complete anchor checks passed 338 in 85.98 s. The
related suite, including both database controls, passed
198 in 66.92 s. The native files, offline artifact checks,
Ruff, format and diff all passed. Next recheck R19–21 and
the combined EG and M0 candidate independently. Registration,
validation and held-out execution remain pending.

### Earlier gates · Pre-merge verification at b4a8d33

2026-12-20. With the branch and clean HEAD pinned before and
after the following commands I used a marked local PostgreSQL
database, private test schemas and real Chromium. I disabled
inference. The two extension warnings came from the x14
strike and format fixtures. The original files retained
the evidence and the application reported both issues.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . && uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_selection_contracts.py \
  tests/unit/test_settings.py \
  tests/acceptance/test_anchor_integrity.py \
  tests/integration/test_native_precision.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/integration/test_formula_boundaries.py \
  tests/integration/test_native_grid.py \
  tests/integration/test_link_groups.py \
  tests/integration/test_native_format.py::test_obscured_native_value_stays_in_the_draft_with_its_locator tests/integration/test_native_format.py::test_inherited_format_also_reaches_the_merged_revision_title tests/integration/test_visibility_upgrade.py::test_linked_missing_formula_type_upgrade_cannot_change_the_assertion tests/integration/test_visibility_upgrade.py::test_cache_type_upgrade_requires_an_original_link_record tests/integration/test_condition_citations.py \
  tests/integration/test_scope_anchors.py \
  tests/integration/test_visible_values.py::test_inherited_style_and_explicit_override tests/integration/test_indexed_colors.py::test_extended_title_rechecked_before_first_signature tests/integration/test_negative_activation.py::test_fixed_pool_requires_resolved_composition_before_search tests/integration/test_row_issue_evidence.py::test_signed_exclusion_and_rule_trigger_have_original_rows tests/integration/test_rejected_dependency.py \
  tests/integration/test_rule_references.py \
  tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_recovery.py::test_no_packet_keeps_an_independent_evidence_scope tests/browser/test_row_issue_evidence_ui.py::test_uncovered_requirement_keeps_the_order_link_outside_its_function tests/integration/test_export_versions.py::test_signed_connection_replays_at_original_and_historical_scope tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py \
  tests/acceptance/test_m1_pipeline.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
```

The first group passed 488 in 107.90 s. The second passed
299 in 926.41 s with two warnings. Ruff, formatting, replay
of both artifact sets and the diff check passed. This run
preceded the native fixture repair below. Repeat both groups
with the additional tests after integration.

### M0 · Preserve native numbers and line endings

2026-12-20. Independent [M0 review](reviews/findings.md#m0--native-line-endings-at-b4a8d33)
approved R19–21 and found an extra Word break. The
[joint review](reviews/findings.md#eg-and-m0--cross-feature-review-at-b4a8d33)
confirmed an additional numeric defect. I reproduced both
in separate copies of b4a8d33. The numeric copy includes
the isolated Word repair. Below, `$p` is the checkout's
Python, with the copy first on the module path.

```sh
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py::test_word_has_one_break_per_input_line_ending
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'word_has_one_break or engineering_units_survive'
"$p" -BPu scratch/independent_keys.py
"$p" -BPu local/fixture_reopen.py
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'numeric_fixture or yaml_precision'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/integration/test_native_precision.py::test_distinct_historical_numbers_keep_separate_order_evidence
```

Before the Word fix, one CRLF produced two breaks. The new
test failed in 4.16 s. Afterward 11 passed in 13.14 s and
both reviewer readbacks and ten adjacent checks agreed.
A preliminary archive run included the reviewer's temporary
scripts in Ruff's input. It found 28 lint errors there. The
two pytest groups still ran (339 and 198 passed). I checked
the actual repository paths separately. The temporary scripts
are outside Git.

Before the numeric fix, ten failed and three passed in 12.22 s.
The history test failed in 8.06 s at D6. For 9007199254740993
the stored prior assertion was 9007199254740992. I used the
domain decimal check on the original scalar and supplied a
numeric XML cell with a round-trip spelling. I corrected an
import ordering finding on the new test and reran

```sh
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py tests/integration/test_native_precision.py -k 'numeric_fixture or yaml_precision or distinct_historical_numbers or word_has_one_break or engineering_units_survive'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_anchor_integrity.py -k 'numeric_fixture_outside'
"$p" -B -m pytest -p no:cacheprovider -q --tb=short local/test_fixture_numeric.py
"$p" -B -m ruff check --no-cache src synthetic evals tests scripts
"$p" -B -m ruff format --no-cache --check src synthetic evals tests scripts
"$p" -B -m synthetic.renderers.fixtures --suite anchors --output local/complete
diff -qr tests/fixtures/anchors local/complete
```

25 passed in 28.53 s, one range and retry control in 3.57 s
and nine reviewer cases in 9.75 s. I reran the independent
reviewer probes for B6 and D6 with 12 inputs and five
refusals each. All 12 historical results had different hashes
and retained the current binding. Zero, negative floating zero,
false and 5e-324 survived the applicable native paths. The 29
standard files still matched. Ruff and formatting passed.
I compared the four changed Python files to the tested copies
and ran the following in the actual repair checkout.

```sh
set -eo pipefail
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . || exit $?
uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/unit/test_identity_contracts.py \
  tests/unit/test_settings.py \
  tests/unit/test_selection_contracts.py \
  tests/integration/test_native_demo.py \
  tests/integration/test_review_demo.py \
  tests/integration/test_knowledge_release.py::test_render_then_compile_and_replay_in_fresh_directory tests/integration/test_native_profiles.py::test_rendered_profile_bundle_is_repeatable_and_can_be_loaded tests/integration/test_native_precision.py \
  tests/integration/test_xlsx_parser.py::test_hidden_column_or_merged_scope_origin_is_unresolved || exit $?
test ! -e $work/mr12-linked-anchors
uv run --offline --frozen python -m synthetic.renderers.fixtures --suite anchors --output $work/mr12-linked-anchors
diff -qr tests/fixtures/anchors $work/mr12-linked-anchors
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
printf '%s\n' 'Word lines and Excel numbers integrated source recheck complete'
```

All anchors passed (353 in 79.26 s). The related suite passed
199 in 46.67 s, including the database and new D6 control. The
fixture comparison, artifact checks, Ruff, format and diff
passed. Next request independent follow-up on both findings
and the combined repair before integration. Registration and
both unseen splits remain pending.

### Earlier gates · Verify the v25 distribution

2026-12-20. Before integration I built the same application
twice in separate clean directories from rehearsal 46. The
runtime was the one reviewed through 642b4a4. The later T02
changes live outside the distribution. I compared the actual
wheel members to the source bytes and ran outside both
checkouts. Here `$out` is a fresh private build root.

```sh
export UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
# In each build directory with its own copy of the package and lock
uv build --offline --wheel --out-dir "$out/$build/artifact"
cmp "$out/one/artifact/"*.whl "$out/two/artifact/"*.whl
shasum -a 256 "$out/one/artifact/"*.whl
UV_PROJECT_ENVIRONMENT="$out/env" uv sync --offline --frozen --no-dev --no-install-project
uv pip install --offline --python "$out/env/bin/python" --no-deps "$out/one/artifact/"*.whl
uv pip check --offline --python "$out/env/bin/python"
"$out/env/bin/python" -IB inspect46.py w43-new ai_func_config-0.1.0-py3-none-any.whl
```

Both wheels had SHA-256
`b80aec096459125313dd6ecfcc4f934078bc99c8285a2f5a18af56d0458b0115`.
I repeated the private probe in the isolated Linux guest,
using `docker run --rm -i --pull never --network none --read-only
--cap-drop ALL --tmpfs /tmp:rw,exec,nosuid,size=512m` with local
test image `sha256:e4c460bc6f8f8aede5a1411bce400972c3782d842507260858009b8a07fcfe93`.
The 385-file synthetic test archive had digest
`0954924b15104dda9432ec9bc2ec4b6b4ea4164cd1e3ebe736a57625806da643`
before and after transfer. Inside the container as uid 10001
I used the frozen dependencies and ran

```sh
uv pip install --offline --no-index --no-deps --python /tmp/env/bin/python ai_func_config-0.1.0-py3-none-any.whl
uv pip check --offline --python /tmp/env/bin/python
/tmp/env/bin/python -IB inspect46.py w43-new ai_func_config-0.1.0-py3-none-any.whl
cli=/tmp/env/bin/busconfig
$cli doctor
$cli knowledge compile --input bundle/knowledge --output work/release --publish
$cli run --order isolated/orders/E01 --knowledge work/release --model disabled --output work/rejected
$cli run --order bundle/orders/E01 --knowledge work/release --model disabled --output work/draft
```

macOS (Python 3.12.1) and Linux x86_64 (3.12.16) agreed on
33 installed packages and all 151 application files including
14 templates and six migrations. The wheel excluded test,
synthetic and grading code. Both installations matched the
280 native projections and 560 readbacks, another 56 native
outputs and 112 stored scope checks. The six W66 inputs
covered vertical, split and header cases with arrays and data
tables in both readers. Numeric round trips, missing caches
and the four retained report controls passed. The incomplete
Linux inventory exited 2 and wrote no draft. With the complete
inventory all five knowledge and eight E01 draft files matched
byte for byte across platforms. This check of the installed
package precedes the separate T16 deployment and restore.

### Earlier gates · Independent approval at 58c4a89

2026-12-20. The [combined review](reviews/findings.md#earlier-gates--integrated-disposition-at-58c4a89)
records each earlier group, the export and parser approvals
and both independent follow-ups. I verified the new fixture
path and rechecked draft and approved exports, the signed
history and actual browser interactions at clean HEAD
`58c4a89b93be886e289241d49bc827e8592dbcf2` on
`codex/fix-source-readback`.

```sh
set -eo pipefail
test -z "$(git diff --name-only b4a8d33dca74e80feb564e99bd373b750b85e8c5..58c4a89b93be886e289241d49bc827e8592dbcf2 -- src evals scripts templates config uv.lock pyproject.toml tests/fixtures)" || exit 1
export BUSCONFIG_MODEL_MODE=disabled RAYON_NUM_THREADS=2
uv run --offline --frozen ruff check --no-cache . || exit $?
uv run --offline --frozen ruff format --check src synthetic evals tests scripts && git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_anchor_integrity.py \
  tests/integration/test_native_precision.py -k 'numeric_fixture or yaml_precision or distinct_historical_numbers or word_has_one_break or engineering_units_survive' || exit $?
uv run --offline --frozen pytest -q --tb=short tests/browser/test_rejected_dependency_ui.py \
  tests/browser/test_recovery.py::test_no_packet_keeps_an_independent_evidence_scope tests/browser/test_row_issue_evidence_ui.py::test_uncovered_requirement_keeps_the_order_link_outside_its_function tests/integration/test_export_versions.py::test_signed_connection_replays_at_original_and_historical_scope tests/browser/test_workbook_policy_ui.py::test_old_knowledge_shows_review_and_recovery tests/acceptance/test_workbook_examples.py \
  tests/acceptance/test_m1_pipeline.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
```

The two groups passed 26 in 30.46 s and 47 in 238.88 s. Both
artifact replays, Ruff, formatting and diff checks passed.
The fixture changes left the application, archived examples
and recorded evaluation inputs intact. I also ran

```sh
uv run --offline --frozen pytest tests/unit -q --tb=short --junitxml=$work/eg-native-unit.xml
```

All 937 passed in 195.08 s. The XML contained zero failures,
errors and skips. I followed up M0-YAML-NOTE-01 with a
`.venv/bin/python -BP -` probe using a repinned M32-r1.
PyYAML 6.0.3 and the reopened pins sheet agreed. B6
`1.25e2`, D6 `1e-400` and E6 `1.0e400` were text. C6
`1.25e+2` was numeric 125.0. I added these examples to the
guide without changing the loader or the experiment.

Next fast-forward local main from 452cc2a and repeat both
groups from the b4a8d33 pre-merge check there. Keep T15
registration, validation and held-out evaluation closed
until the merged evaluator also passes review.

### Earlier gates · Integration on local main

2026-12-20. I checked the original main and the clean repair
branch, their ancestry, the changed paths and whitespace. I
ran `git merge --ff-only --no-edit --no-stat 661951bbe94174e12b649422b2cfe0a1668f2034`
on local main, advancing from `452cc2a5ee7c019894a19951d3fcc38e4274b442`.
Both worktrees had the expected branch and no outstanding edits.
I repeated the two pytest commands from **Pre-merge verification
at b4a8d33** above with the same offline settings. The actual
main checkout passed 504 in 96.93 s and
299 in 654.07 s with 2 warnings. This includes 16 additional checks
for Word line breaks, numeric preservation and historical
order evidence. The two x14 warnings are described above.
The replay command `uv run --offline --frozen python -m scripts.check_artifacts`,
Ruff check, format check and `git diff --check` also passed.
The branch and HEAD stayed clean and pinned during the run.

I kept the user checkout separate. No change here touches
their Finder metadata or untracked training directory.
Next reconcile this specific integrated application with
`codex/t15-evaluation` at c5d361d. Check the integration and
complete independent review before preregistering the study.
There has been no publication, remote CI or external deployment.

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

### T15.2 · Reconcile the evaluator and the application

2026-12-16 to 2026-12-20. Before integrating I combined
the two lines of development from 452cc2a in private
rehearsal directories. The evaluator changes extend c5d361d.
The captures used the development inputs and the revision
marker `UNCOMMITTED-PREFLIGHT`. They did not register an
experiment, call a live model or open validation or test.
They cannot count as official results.

#### Reproductions and changes

These are selected commands from the corresponding isolated
source copies. Here `$p` is the checkout's Python and
`$work` is the private parent. The full acceptance and
mandatory checks on the integrated tree follow below.

```sh
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_versions.py \
  tests/acceptance/test_source_conflicts.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_versions.py -k 'signed_schedule_marker or mixed_original or real_observation'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_versions.py -k 'versions_in_a_real'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_native_values.py::test_conflicting_typed_inputs_need_their_original_blocker tests/acceptance/test_source_conflicts.py::test_later_blockers_cannot_replace_an_omitted_native_dispute
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_unparsed_evidence.py -k 'actual_baseline or absent_composition'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_composition_disposition.py -k 'complete_interface or matches_the_actual'
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_signed_dependencies.py
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_composition_disposition.py -k fixed_pool_distinguishes
$p -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_versions.py::test_acquisition_hashes_the_native_input_and_anchor_modules
```

| Observation before the change | Correction and evidence |
| --- | --- |
| A single validator ID could not represent additional claim, action and domain checks. Initially 45 failed and 32 passed. Seven of eight new ownership and wiring cases also failed. | Derive the validator inventory for each order from its native content. Retain the known family of a disputed row without assigning it (EG-01 I05). The 85 affected cases passed in 190.26 s. |
| Unknown, blank and unregistered labels were given projected properties. Three new checks failed. | Verify the question against its original label. The three passed in 19.43 s. Then 182 affected, 127 mandatory and 586 further acceptance checks passed. |
| Eight of nine native ownership controls failed on v8. Two controls had also requested normalization in the wrong arm. | Check both owners, include opposing cells and use the separate function audit for normalization. All nine and 199 related cases passed. |
| An observation with new component versions failed under the old policy. Nine of 13 expanded checks failed. A platform label also broke a Markdown table. | Reconstruct each version inventory independently. The 88 observation checks and 27 report checks passed. For the zero-denominator probe I supplied a separate empty population after verifying that the development example had a denominator. |
| On v15 all 127 mandatory cases passed but the acceptance suite had 838 passes and seven failures. Three conflict mutations were classified before their native sources had been checked. Four cases involved a combined unparsed field. | Verify disputes before retrieval and separate later preparation blockers. When a composition lacks a released template, the additional rejection is independent of retrieval. Six new checks failed before and passed after the inventory change. The 211 affected and 639 other checks passed. I rejected the earlier rehearsal. |
| Eight genuine refusals with a present template failed. Requests included a missing interface, an excluded participant, the wrong owner and a pending negative. | Check each reason and its citations independently of an allocation. Keep a disputed label and add a correct one as control. Then 37 passed, followed by 46 with zero-visit and audit coverage. A separate process verified 17 observations. |
| A contradictory order and a rule that left no domain could be confused. Three branch cases and an early composition case failed. | I inspected the isolated contributor's diff and tested the combination. The contributor reported eight new passes, 33 related passes and nine checked observations. Keep both sources for an order conflict and the applicable rule for an empty domain. |
| A disputed request reached diagnostic search with a complete candidate pool. One of 45 checks failed. | With Q01 all 45 and a further 25 passed. A permanent two-case regression went from one failure to two passes. A resealed invented visit failed verification. The wired case still has two missing candidates and real visits. |
| Four modules that affect the result were absent from the software inventory. | Pin the synthetic loader and evaluator types and both package entry points. The new test failed in 3.25 s and passed in 2.80 s. I compared the Git objects and mutated each file separately. The resulting inventory has 44 entries. |

The successive workbook and link policies changed the
expected observation metadata. I checked the recorded
version at each transition and repeated the development
verification after updating the observation, protocol
and expected version together. This includes the v16–23
changes for linked records, condition citations, typed caches,
secondary tables and fixed-pool checks. I re-expanded the
mandatory selectors after parameter changes. Registration
waited for release support, the workbook policy and T02.

In an earlier paired development diagnostic the score
replay matched eight maps and the checked replay twelve.
Six comparisons were incomplete. Removing attributes
reduced matches to three and removing rules to eleven.
A deliberately incomplete coverage record passed the
planner screen in six cases. Independent validation
accepted none. These results describe the rehearsal only.

### T15.2 · Resource observations before the foundation correction

2026-12-16. I revisited the T09 question about retaining
rejected branches. The following private probes used the
unregistered v19 development rehearsal above on Darwin. They
did not change the search budget, selection or release criteria.

```sh
set -eo pipefail
cd $work/release-preflight-32
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
$repo/.venv/bin/python -PBu ../dev32-function-rss.py 2>&1 |tee ../dev32-function-rss.log
set -eo pipefail
cd $work/release-preflight-32
export PYTHONPATH="$PWD/src:$PWD:$PWD/tests/unit" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
for size in 2 25 99 100;do
  "$p" -PBu ../dev32-rejection-size.py "$size" || exit $?
done
```

For each of the 14 development orders the first script ran
a fresh function-policy capture with advice disabled and
compared all fields other than the three clocks. All matched.
Child peak resident sizes ranged from 69,767,168 to 73,060,352
bytes with median 71,534,592. The summed child CPU time was
52.553832 s. These orders visited at most four nodes and
retained at most one rejection per order.

The second script used the unit suite's two drivers contending
for LOAM/P.1. It made 2, 25, 99 and 100 unique revisions per
function with that exclusive claim, checked full candidate
coverage, planned, validated and reopened the serialized plan.
No result was approvable. With 99 revisions per function, search
completed in 9,901 nodes with 9,801 rejections. At 100 it stopped
at 10,000 with 9,900 rejections and SEARCH_LIMIT_REACHED. The
canonical branch list used 1,841,401 bytes, the complete plan
record 4,995,881 and process peak through readback 165,355,520.
Bounded node count does not give a fixed memory bound. Larger
per-branch evidence or concurrent processes need separate sizing.
These diagnostics do not measure deployed capacity.

### T15.2 · Reconcile v24 and v25 before acquiring results

2026-12-20. I used isolated integration copies and the
development split only. A native version control failed on
the prior registration in both places where the package
changed. I checked the acquisition against each new version
before updating only the expected component, corresponding
protocol text and registration logic.

```sh
set -eo pipefail
cd $work/release-preflight-42 && export PYTHONPATH="$PWD/src:$PWD"
export PYTHONDONTWRITEBYTECODE=1 BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
test ! -e preflight-development
test ! -e evals/reports/v0.1/protocol.json
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_versions.py::test_versions_in_a_real_observation_are_registered
set -eo pipefail
cd $work/release-preflight-45 && export PYTHONPATH="$PWD/src:$PWD"
export PYTHONDONTWRITEBYTECODE=1 BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
test ! -e preflight-development
test ! -e evals/reports/v0.1/protocol.json
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_versions.py::test_versions_in_a_real_observation_are_registered
```

The failures took 9.77 s for v24 and 10.44 s for v25. Each
rehearsal passed the 14 source and version controls and the two
fixed-pool controls below. Ruff and format passed on 370 files.
A separate inventory of 197 inputs checked the runtime, lock,
protocol and 44 harness files. The rehearsal compared 551
tracked paths, including 24 evaluator edits. No other
non-document drift was found. Two of the six overlapping
documentation paths needed both histories retained. The
reconciliation rehearsal kept them and checked the protocol
against the proposed text byte for byte.

| Rehearsal | Last change | Collected | Development manifest digest |
| --- | --- | --- | --- |
| 42 | v24 and R11–13 | 4,955 | `baaacf8b2d1efd994f95303cbfc74b870ff5d71d955b66afe1a7e323a6e616df` |
| 43 | R14–16 | 4,977 | `46051196822a69f44756f21842db8cb94613a8099fd7fb3a0b94868cf65e1e53` |
| 44 | Structural ownership | 4,989 | `341c65f5df4c5eacbc92948abdd79970eec7e4a2683e41583b02ea58583bfaa0` |
| 45 | v25 and R17–18 | 5,013 | `2a5af53ded08fac9d1e173cc5dd23cc7c285dbd686f44841e9ae3103774da13b` |
| 46 | R19–21 | 5,022 | `43eca967a4d38e7a24c24c548210e017da1f9c8bed723c092db7c934a3afe956` |

On rehearsal 43 the final comparison initially assumed
the runtime had changed. I checked that only the synthetic
input loader changed in the software manifest and repeated
the comparison on the same outputs. I used the same check
for rehearsal 46. In 45 the changed inputs were the parser,
loader, protocol and study registration. The resulting runtime
digest was `10edbf2c198e511e5df2f1747ed514a0c3b60156b749d05083474df48be9488d`.
The protocol digest was
`a6cf0972048ef5f4d94e6624a4012979daa21870a24fcd0bb4e162adb8e0819c`.

With the development fixture runner copied into each
rehearsal I used the following commands, shown for 46.

```sh
set -eo pipefail
cd $work/release-preflight-46 && export PYTHONPATH="$PWD/src:$PWD"
export PYTHONDONTWRITEBYTECODE=1 BUSCONFIG_MODEL_MODE=disabled
p=$repo/.venv/bin/python
test ! -e preflight-development
test ! -e evals/reports/v0.1/protocol.json
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_observation_versions.py -k 'versions_in_a_real or scoped_and_ordered or acquisition_hashes_the_native' || exit $?
"$p" -B -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_composition_disposition.py -k fixed_pool_distinguishes || exit $?
set -e
cd $work/release-preflight-46 && export PYTHONPATH="$PWD/src:$PWD" && export PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python

"$p" -PBu - <<'PRECHECK'
from pathlib import Path
from evals.runners import study as s
from evals.runners.references import read_json,digest
root = Path.cwd()
assert Path(s.__file__).resolve().is_relative_to(root)
out = root / 'preflight-development'
assert s.execute('development',out,'UNCOMMITTED-PREFLIGHT')
pin = digest((out/'manifest.json').read_bytes())
summary = s.verify(out,'development',expected_digest=pin)
print('development, scratch only',pin,summary['gate'])
print({k:v['metrics']['complete_order'] for k,v in summary['discovery'].items()})
PRECHECK
python3 -B $work/independent-archive.py $work/release-preflight-46/preflight-development
cd $work
python3 -B compare-dev-harness-43.py release-preflight-45/preflight-development release-preflight-46/preflight-development
```

Rehearsal 46 collected 2,808 integration, 1,168 acceptance,
937 unit and 109 browser checks in 13.88 s. Collection is
not execution. The scheduled T16 files were still pending.
Fourteen tests passed in 7.27 s and two in 20.63 s. The
private verifier independently checked all 14 orders, 112
pairs, 31 artifacts and 57 metrics per rehearsal. Consecutive
development captures differed at 350 timing fields on 25
paths, with no other difference in the compared observations.
Row had 12/14 complete orders and 5/6 useful completions.
Function and hybrid had 13/14 and 6/6 each. All three retained
13/13 correct unresolved outcomes, 0/5 critical acceptances
and 0/13 wrong acceptances. The duplicate F-TAG case remained
unresolved. Registration, validation and the first held-out
acquisition were still pending at this point.

### T15.2 · Compare native fixture changes before registration

2026-12-20. Two more private development rehearsals used
the same commands as 46, changing the rehearsal directory.
I compared 47 and 48 directly to 46. In 47 only the native
writer changed in the 44-file harness. In 48 the writer and
synthetic loader changed. Recomputing the hashes of 197
inputs found no change to the application, protocol or lock.
The integrated tree check compared 551 entries including the
24 planned evaluator reconciliation edits. The Markdown check
resolved 535 links. The six shared document paths rehearsed
cleanly after preserving both sets of decisions and the
evaluation status.

```sh
python3 -B pre48-inventory.py release-preflight-48
python3 -B compare-dev-harness-47.py release-preflight-46/preflight-development release-preflight-47/preflight-development
python3 -B compare-dev-harness-48.py release-preflight-46/preflight-development release-preflight-48/preflight-development
```

| Rehearsal | Tests collected | Focused checks, 14 and 2 | Temporary development manifest SHA-256 |
| --- | ---: | --- | --- |
| 47 | 5,023 | 9.08 and 20.86 s | `25f9089815a7e746ee2546f7ff9327f08609fae14744a2b8b98e2cbd3d5ffd31` |
| 48 | 5,038 | 7.04 and 17.16 s | `085777694774c37b90d55954b05e129ec9de9f0490b908efd02d7979c455a2d7` |

The second collection comprised 2,809 integration, 1,183
acceptance, 937 unit and 109 browser nodes. Each rehearsal
passed the focused checks, independent verification of 14
orders, 112 pairs, 31 artifacts and 57 metrics, and comparison
of the three discovery policies. Both comparisons found only
350 clock fields on 25 paths differed. Validation and test
remained unopened.

### T15.2 · Verify input identities before recording the experiment

With `git ls-tree -r`, `git cat-file --batch` and an
independent Python digest check I compared the 198 staged
source and receipt files with the development rehearsal.
The application, 44 harness files, dependency lock and
protocol all matched. The readback also verified the mandatory
receipt. The expected registration digest before committing
was `82ddf5f150f7a52bbaa9489cabade79f921b6b4d43c78e2a9ed6af5d1284b911`.
I verified the local model weights and server archive against
[the recorded digests](model-endpoint.md), including the
56 extracted files and links. No inference ran in this check.

### T15.2 · Check actual staging and historical controls

I ran the earlier model-report checks in a second process on
the same staged tree, matching the tree before and after.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/unit/test_model_comparison.py tests/integration/test_model_adapter.py tests/integration/test_model_comparison_report.py --junitxml=$work/tg-model-legacy.xml
export PYTHONPATH="$PWD/src:$PWD"
.venv/bin/python -BPu "$work/tg-open-resolve.py"
```

The 162 checks passed in 52.64 s. The XML showed zero failures,
errors and skips. In a private Python open-event audit, I
compared the staged capture script with the Git blob, checked
every native input against the per-order manifest, and ran
the isolated function audit for two development orders.
The first probe used the macOS temporary-directory alias
when comparing absolute paths. It failed its inventory check.
I resolved that path too and reran the probe.

M32-r1 opened the inventory, six knowledge files and three
order workbooks. M40-r1 opened the inventory, those knowledge
files and two workbooks. Neither process could import evals
or synthetic. Neither opened gold, another order or the
source tree during the observed Python calls. Both used
runtime digest `10edbf2c198e511e5df2f1747ed514a0c3b60156b749d05083474df48be9488d`
and zero model calls. This checks these captures. It does
not establish operating-system isolation for arbitrary code.

### T15.2 · Trace the candidate to the plan and mandatory coverage

I checked the explicit test names against the source files in the
combined tree before committing. I compared the resulting inventory
with the first copy. The private helper refuses to overwrite a file.

```sh
.venv/bin/python -BP "$work/m4-plan-trace.py" "$work/tg-plan-real-verify.json"
cmp "$work/tg-plan-real.json" "$work/tg-plan-real-verify.json"
git ls-tree -r c5d361d -- evals/gold/ synthetic/scenarios/
git ls-tree -r 58decba75d7b3cf181af230cb7efaa9868345226 -- evals/gold/ synthetic/scenarios/
```

The plan referenced 118 distinct test names, including 113 already
present. The remaining five and two missing test modules belong to
T16. This was a source check. All ten reference and scenario paths
matched, including the release inventory with SHA-256
`b72de19e2b39078f3f45ff955c84628c649ba34fd580885cb3072d602a545132`.
With a separate Python readback of the executed mandatory JSON I
matched E01–E42, C01–C05 and O01–O05 to the frozen node lists,
confirmed all 381 phase results and obtained receipt SHA-256
`209cd755cce45c09c063ca4b07806c8f2ab73389576d9c13110aef4af1deac8b`.

I used `git show`, isolated Python (`-IB`) and the recorded
v25 wheel from the earlier gate. All 151 installed package files
matched both the wheel members and their staged Git blobs.
The recomputed runtime digest was `10edbf2c198e511e5df2f1747ed514a0c3b60156b749d05083474df48be9488d`.
That installation could import none of the evaluation, synthetic,
script or test packages.

### T15.2 · Verify both parents before preregistration

2026-12-20. I merged verified local main `cf0b87a30fda4dc7c8ef106461e6113fe0ae042d`
into `c5d361df80af9bb1a7f22de13474659b728803db` on
`codex/t15-evaluation` using `git merge --no-ff --no-commit`.
The six overlapping paths were documentation only. I compared the
merged design, plan, contracts and reviews with the dry run and
retained both histories in the decisions and progress files. I
kept the T15 status from this branch. With `git write-tree` and
`git ls-tree -r` I compared all other entries to the two parents.
I checked the staged changes against the isolated rehearsal and
recomputed the registration inputs from Git objects. No application
files, gold outcomes or thresholds changed in this reconciliation.

I collected the projected acceptance tests in three passes with
`$p -B -m pytest -q --collect-only -p no:cacheprovider` using
the two selectors below and a third pass over `tests/acceptance`.
The 181 focused and 1002 remaining nodes were disjoint and their
union matched all 1183 IDs. The separate 127-node matrix includes
71 unit, 39 integration, 16 acceptance and one browser node.
Keep its repetitions separate from the acceptance total.

With an isolated marked PostgreSQL database, native Chromium and
the linked evaluation checkout I tested tree
`58decba75d7b3cf181af230cb7efaa9868345226`.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_observation_versions.py \
  tests/acceptance/test_experiment_archive.py \
  tests/acceptance/test_release_report.py \
  tests/acceptance/test_advisory_status.py \
  tests/acceptance/test_composition_disposition.py \
  tests/acceptance/test_signed_dependencies.py \
  tests/acceptance/test_unparsed_evidence.py || exit $?
uv run --offline --frozen python -m evals.runners.mandatory --output $work/t15-combined-mandatory.json || exit $?
cmp $work/t15-combined-mandatory.json evals/reports/v0.1/mandatory.json || exit $?
uv run --offline --frozen pytest -q --tb=short tests/acceptance --ignore=tests/acceptance/test_observation_versions.py --ignore=tests/acceptance/test_experiment_archive.py --ignore=tests/acceptance/test_release_report.py --ignore=tests/acceptance/test_advisory_status.py --ignore=tests/acceptance/test_composition_disposition.py --ignore=tests/acceptance/test_signed_dependencies.py --ignore=tests/acceptance/test_unparsed_evidence.py || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
```

The focused result was 181 passed in 238.27 s.
The mandatory result was 127 passed in 163.00 s.
All 52 scenarios passed and the saved receipt matched byte for byte.
The other acceptance result was 1002 passed in 770.20 s.
Ruff, formatting, both historical artifact checks and
`git diff --cached --check` passed. Next, request independent
review of the merged candidate before recording the experiment.
No validation or held-out business case has run in this step.

### T15.2 · Read development evidence on both systems

On 2026-12-20 the candidate merge was
`b5c07f67b9d205646dc768df3c16ef31bd72c2d5`.
I used `git archive` to extract it in a new directory. I checked
the origin of all four imports and attached a Python audit hook to
reject subprocess launches and network connections during the
development readback. No acquisition ran in either check below.

```sh
python3 -B "$work/audit-study-history-v2.py" b5c07f67b9d205646dc768df3c16ef31bd72c2d5
# In the archive with PYTHONPATH="$PWD/src:$PWD"
"$p" -BPu - # study.verify with the previous development manifest digest
python3 -B "$work/independent-archive.py" "$work/release-preflight-48/preflight-development"
python3 -B "$work/compare-published-cases.py" "$work/release-preflight-48/preflight-development"
```

I matched the 44 harness hashes, runtime, lock, protocol, mandatory
receipt and all 112 order and arm measurements against rehearsal 48.
The in-memory serialization used 6,150 bytes. The proposed file uses
6,932 bytes with indentation and its own digest. The original rehearsal
manifest is unchanged.

A private check with `uv pip install --no-deps --offline --require-hashes`
could not resolve iniconfig in the cache. To check the saved scores on
Linux I copied only the five pure Python reader dependencies from the
locked installation, checking every copied file against the unpacked
cache and the installed RECORD hashes. I excluded the held-out and
validation papers and answers from this input. In the local guest I
checked the compressed transfer against
`6bec3e24a4fedde5c0afcf448acb2fbed6e1ba510f3593d247f26e9f121c09d7` and ran

```sh
sudo docker run --rm -i --pull never --network none --read-only --cap-drop ALL \
  --tmpfs /tmp:rw,exec,nosuid,size=512m -w /tmp \
  sha256:e4c460bc6f8f8aede5a1411bce400972c3782d842507260858009b8a07fcfe93 \
  /bin/sh -euc 'cat > input.tgz; echo 6bec3e24a4fedde5c0afcf448acb2fbed6e1ba510f3593d247f26e9f121c09d7  input.tgz |sha256sum -c -;tar -xzf input.tgz;sh check.sh' < read.tgz
```

Both macOS Python 3.12.1 and Linux x86_64 Python 3.12.16 verified
the development archive. Independent addition from individual records
matched all 57 discovery metrics, 117 resource totals and maxima,
38 ablation metrics and 28 fixed-pool outcomes. The two replay maps
matched on 8/14 and 12/14 orders. The first proposed two wrong choices
out of five. The second proposed none out of six. These checks cover
the earlier 14-order rehearsal. They do not count as registered data
or as a deployment.

### T15.2 · Verify competing claims before registration

2026-12-20. I reproduced the three P2 findings at b5c07f6
with independent synthetic inputs. I reused the order reader and
checker without changing the application, catalog or paper answers.
The previous observer stopped before grading when a third row made
a structural match unsafe, a second device supplied the same guard
field or a signal pair lacked a joint template.

In the first run, three case names contained unsupported underscores.
The acquisition boundary rejected them. After correcting the names,
the first ten cases gave seven failures in the intended measurements
and three passing controls. On the combined case I initially expected
both failures to occur even when the first choice had already
stopped the branch. I confirmed the actual choice order and corrected
the test. A tool approval timeout interrupted the rerun. I used the
existing interpreter in read-only mode, without writing bytecode or
pytest caches. Both combined cases then failed at the intended rule
and scope checks.

```sh
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
p=.venv/bin/python
"$p" -BPu "$work/triage-merged.py"
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_competing_evidence.py
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_competing_evidence.py -k structural_join
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_competing_evidence.py -k both_visible
"$p" -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_competing_evidence.py -k both_visible
"$p" -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_competing_evidence.py
"$p" -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_signed_dependencies.py tests/acceptance/test_competing_evidence.py --junitxml="$work/tg-proof.xml"
"$p" -BPu "$work/tg-components.py"
```

The three link checks passed in 12.58 s after checking each group.
With all three corrections the twelve cases passed in 40.11 s.
I generalized the signed citation test helper and rechecked all
20 tests in both modules after adding substitutions. All passed
in 74.75 s. Replacing each port or rule reference in turn while
recomputing the affected hashes still failed at the branch proof.
A separate finite exercise compared 33,630 groups of two to five
readings with a direct check of 171,787 pairs. I also replayed the
saved development measurements from rehearsal 48 with `study.verify`.
The 14 scores and independent calculation remained unchanged.

I exercised the additional eight native probes across every arm,
including the control with the rule removed. The new run in a private
copy of b5c07f6 included only the revised files and proposed protocol.
The development observations use a temporary build ID.

```sh
"$p" -BPu "$work/tg-probe-arms.py" rivals duplicate only selected alone authorized unbound overlap
# In release-preflight-49 with that directory first on PYTHONPATH
"$p" -PBu - # study.execute on development only, then study.verify
python3 -B "$work/independent-archive.py" preflight-development
python3 -B "$work/compare-dev-harness-49.py" "$work/release-preflight-48/preflight-development" preflight-development
python3 -B "$work/compare-published-cases.py" preflight-development
```

The eight probes completed 56 application captures and eight score
replays. Rehearsal 49 rechecked 14 development orders and 112 arm
results. Its temporary manifest had digest
`96345884e629765c08dad227e1f5e143598e5a4052d099a714fd2aa91af609ba`. Compared with 48,
three observer files and the measurement protocol changed.
Only timing changed in the measured outcomes.
The proposed registration file now has SHA-256
`c4bda282f9063f6098d692fd17074b21ced3a3a1fdcc73481865a601ba3268a0`.
This supersedes the pre-review projection. No registered experiment
or validation or test acquisition has started.

I reran the other acceptance checks on the corrected measurement
code and the required matrix using the isolated PostgreSQL
instance and local Chromium. The signed test helper was generalized
after collection and is covered again by the 20-test run above.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest tests/acceptance -q --tb=short --ignore=tests/acceptance/test_competing_evidence.py --junitxml=$work/tg-mr-accept.xml || exit $?
uv run --offline --frozen python -m evals.runners.mandatory --output $work/tg-mr-mandatory.json || exit $?
cmp $work/tg-mr-mandatory.json evals/reports/v0.1/mandatory.json || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
git diff --check
.venv/bin/python -BP -m pytest tests/acceptance -p no:cacheprovider --collect-only -q
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
```

The acceptance run passed 1,183 checks in 1035.53 s. The XML
readback showed 1,195 unique passes across both runs with eight
repeated checks and no errors, skips or failures. The 127 mandatory
nodes passed separately in 142.91 s. The mandatory receipt
matched byte for byte. Both earlier artifact checks passed.
Request independent recheck of T15-MR01–03 before registration.

### T15.2 · Confirm the corrected reader on both systems

On 2026-12-20 I checked clean local commit
`ae4ec671a44dcbc38cca70c6a15a3e912131c858`. I compared the proposed
registration with the Git objects and repeated the independent
Linux check above against rehearsal 49. The v0.1 folder still
contained only the mandatory receipt.

```sh
git diff --check cf0b87a30fda4dc7c8ef106461e6113fe0ae042d..HEAD
python3 -B "$work/audit-study-history-v2.py" ae4ec671a44dcbc38cca70c6a15a3e912131c858
.venv/bin/python -BP - # assert the 6,932-byte protocol digest and receipt inventory
# On the isolated guest, using the same reader dependencies and restrictions
sudo docker run --rm -i --pull never --network none --read-only --cap-drop ALL \
  --tmpfs /tmp:rw,exec,nosuid,size=512m -w /tmp \
  sha256:e4c460bc6f8f8aede5a1411bce400972c3782d842507260858009b8a07fcfe93 \
  /bin/sh -euc 'cat > input.tgz; echo ae4d259e82ce6cce86cc878e40eafca4a4cb7c298ecb0c3a08fd58a50566f2f2  input.tgz |sha256sum -c -;tar -xzf input.tgz;sh check.sh' < read.tgz
```

The read-only container ran as UID 10001. The 44 harness inputs,
runtime, protocol and lock matched. Python 3.12.16 on Linux x86_64
verified all 14 development cases and independently counted 57
discovery measures, 117 resource statistics, 38 ablation measures
and 28 replay outcomes. They agree with the macOS readback. The
input omitted validation and test papers and references. This
check acquired no new observations.

The reviewer checked T15-MR01–03 independently. See
[the corrected measurement review](reviews/findings.md#t152--recheck-at-ae4ec67).
The next action is to register the agreed protocol on this branch.
The full paired runs and feature integration are still pending.

### T15.2 · Register the frozen measurement

2026-12-20. I started on clean local commit
`b0c6d8ffc76fc1fafe23c27c4c3130c15c855c8a`.

```sh
test "$(git rev-parse HEAD)" = b0c6d8ffc76fc1fafe23c27c4c3130c15c855c8a
test -z "$(git status --porcelain)"
uv run --offline --frozen python -Bu - protocol b0c6d8ffc76fc1fafe23c27c4c3130c15c855c8a < "$work/pin-v01.py"
git diff --check
```

The [saved record](../evals/reports/v0.1-first/protocol.json) had SHA-256
`c4bda282f9063f6098d692fd17074b21ced3a3a1fdcc73481865a601ba3268a0`.
The receipt inventory after this step had SHA-256
`f8e1a5b70e267a7ae71343f5e420d9cc1c0840e2f9c654f417bf0022ea87032f`.

This seal matches the independently reviewed 6,932 bytes. It binds the
[mandatory pass](../evals/reports/v0.1/mandatory.json) to the
[frozen cases](../evals/gold/release-v1/freeze.json), 44 measurement
files, the runtime, dependency lock and the written protocol.
The limits include zero single-choice violations and zero critical
acceptances. Adoption requires preserving correct refusals, meeting
the registered resource ceilings and showing that review effort
did not increase. We recorded the lack of measured human effort
in advance.

No validation or held-out order ran in this step. Use the registration
commit for development next. Check the Git parent and all 44 file
identities independently before each subsequent run.

### T15.2 · Run the paired development orders

2026-12-20. I started on clean local commit
`8836ccb1abb7390532c8e0dfd9d9c6824b34f94f`.

```sh
test "$(git rev-parse HEAD)" = 8836ccb1abb7390532c8e0dfd9d9c6824b34f94f
test -z "$(git status --porcelain)"
uv run --offline --frozen python -m evals.runners.ablate_retrieval --split study-dev
uv run --offline --frozen python -Bu - development 8836ccb1abb7390532c8e0dfd9d9c6824b34f94f < "$work/pin-v01.py"
python3 -B "$work/independent-archive.py" evals/reports/v0.1/development
git diff --check
```

The [saved record](../evals/reports/v0.1-first/development/manifest.json) had SHA-256
`e5729efbafa91f2fd46c3187a3001ef634b04b7d46588a11c770a8b4de508e62`.
The receipt inventory after this step had SHA-256
`e9459a9a39f350508fd7b9b4a0e968e1a7e5d71e5e092f658084652a31e7bb34`.

I also checked the records without importing application code.

```sh
python3 -B "$work/compare-published-cases.py" evals/reports/v0.1/development
python3 -B "$work/verify-comparable.py" development
python3 -B "$work/compare-rehearsal-49.py" "$work/release-preflight-49/preflight-development" evals/reports/v0.1/development
```

All 112 measurements were present, including 98 isolated application
processes with zero model calls. The first local comparison with
rehearsal 49 caught the temporary build ID inside each order as well
as in the header. I checked both expected IDs and every other build
field at both levels. With a private copy of the rehearsal, running
`python3 -B compare-rehearsal-control.py` allowed a one-nanosecond
change and rejected a substituted order snapshot. In the official
measurements only timings differed from rehearsal 49. This covered
350 grade fields and 336 raw observation fields.

The [development results](../evals/reports/v0.1-first/development/summary.md)
passed the gate. Function and hybrid each completed 13/14 orders and
matched 6/6 useful maps. Row completed 12/14 and matched 5/6 maps.
All three kept the 13 required abstentions. None marked a disqualified
order ready (0/13, including 0/5 critical). The duplicate F-TAG on
M38-r1 stopped every search from completing. The row path also
lacked assessment context on `complete` and omitted F-LEVEL.

With identical row hits, score replay matched 8/14 maps and got
two choices wrong out of five. Hard checks matched 12/14 maps and
got none wrong out of six. Removing typed attributes cost ten
complete orders. Removing the rule cost two. Removing coverage left
six apparent planner successes, all six rejected by validation.
The separate calculations agreed on all 57 metrics, 117 resource
figures, 38 ablation metrics and 28 replays. Next use registration
without changes for the nine validation orders.

### T15.2 · First validation attempt failed measurement

2026-12-20. On clean commit
`d0c167e394da1deccc92cb8fd3430007c16ca6b4`, the Git history audit
passed and the validation command exited 1. All 72 captures
completed but the scorer could not establish a result. No
summary or release decision was issued.

```sh
python3 -B "$work/audit-study-history-v2.py" b0c6d8ffc76fc1fafe23c27c4c3130c15c855c8a 8836ccb1abb7390532c8e0dfd9d9c6824b34f94f d0c167e394da1deccc92cb8fd3430007c16ca6b4
uv run --offline --frozen python -m evals.runners.ablate_retrieval --split validation
# Preserve the failed run and compare a private copy.
cp -Rp evals/reports/v0.1/validation "$work/mr1-failed/validation"
diff -qr evals/reports/v0.1/validation "$work/mr1-failed/validation"
python3 -B "$work/prove-failed-study.py" "$work/mr1-failed/validation"
PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled .venv/bin/python -BPu "$work/diagnose-val-first.py" "$work/mr1-failed/validation"
```

The [failed manifest](../evals/reports/v0.1-first/validation/manifest.json)
has SHA-256
`e6b7714ee0923487241a1338376278a56bb8b3a1c18d2c036c6a355a0e8c14b9`.
The 11 files total 14,931,530 bytes. Independent reconstruction
matched 145 journal entries, nine compressed records and each
arm hash. Regrading the same bytes reproduced eight
`KeyError: 'required_issues'` exceptions and one
`Excluded without the cited failure` on alder-32. The latter
involves PULSE.1 when a supply input meets a joint requirement.

Registration, criteria, orders and references remain unchanged.
No model or held-out run started. Next isolate the faults on
synthetic controls, check the existing observations, obtain
independent review and register the corrected measuring code
before a disclosed validation reuse.

### T15.2 · Preserve measurement attempt one separately

On 2026-12-20 local commit `630cd004a09439d0278c24981d104e98b7b79279`
retained the first attempt at its original paths. Keep the entire
[first archive](../evals/reports/v0.1-first/) including the original
registration and development scores together. The path names in
the commands above refer to that historical checkout.

```sh
git mv evals/reports/v0.1 evals/reports/v0.1-first
mkdir evals/reports/v0.1
cp evals/reports/v0.1-first/mandatory.json evals/reports/v0.1/mandatory.json
git add -- evals/reports/v0.1/mandatory.json
python3 -B "$work/prove-failed-study.py" evals/reports/v0.1-first/validation
```

I compared all 46 archive files with the original Git objects
and the retained mandatory evidence with the same receipt. Only
development and validation can be reused. Keep the acquisition
version, failure status and measured resource costs visible. Any
new run needs a separately reviewed and registered evaluator. The
six held-out cases remain reserved for a single declared candidate.

### T15.2 · Reconcile the failed validation with the original evidence

On 2026-12-20 start from `261aeb8038f16d512a82e566c92b810edc617608`.
Keep the failed attempt and use the original approval and correctness
criteria. Reconcile only the diagnostic codes, direct field checks,
allocated requirements and resulting preparation stop. The reviewer
found that the two latter errors masked each other. See
[the read-only review](reviews/findings.md#t152--first-validation-measurement-at-630cd00).

```sh
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_measurement.py
export PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -BPu "$work/tf-projection.py"
.venv/bin/python -BPu "$work/tf-devprobes.py"
.venv/bin/python -BPu "$work/tf-devprobes2.py"
.venv/bin/python -BPu "$work/tf-devprobes3.py"
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_measurement.py -k 'not first_failed'
uv run --offline --frozen ruff check --no-cache evals/runners/{measurement,comparison,disposition,candidate_evidence}.py \
  tests/acceptance/test_validation_measurement.py
uv run --offline --frozen ruff format --check evals/runners/{measurement,comparison,disposition,candidate_evidence}.py \
  tests/acceptance/test_validation_measurement.py
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_measurement.py --junitxml=$work/tf-focused.xml
```

The first 12 tests failed in 11.39 s before the change and passed
in 15.26 s after it. A private diagnostic on the 72 original captures
found 3/9 complete orders and 5/6 correct abstentions for each policy.
No official score was issued. In particular, alder-32 remained
incorrect and ineligible for approval in every discovery arm.

The private fixed-pool probe initially passed a dictionary where
serialized row hits were required. With canonical bytes, nine probes
and six additional controls passed. A truncated search with a second
mandatory failure stopped for the unresolved search alone when the
affected candidate was outside the pool. One of 20 extended tests
expected a later failure. The source assignment check rejected the
changed subject first. Tighten the test to that reason. After adjusting
tuple formatting the focused set passed 29 tests in 33.65 s.

```sh
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py -k 'first_measurement or second_protocol or platform_and_hashes'
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py \
  tests/acceptance/test_release_gates.py --junitxml=$work/tf-audit.xml
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
python3 -B "$work/tf-cost.py"
python3 -B "$work/audit-study-history-v3.py" 261aeb8038f16d512a82e566c92b810edc617608
```

Before pinning the earlier archive, eight additional tests failed in
1.73 s. With the new pins, report disclosure and a line length
correction, all eight passed in 1.75 s. The broader set passed 121
tests in 68.75 s. Lint, formatting of 373 files and the diff check
passed. The archived tree still matches all 46 files from 630cd00.

The original development run used 98 processes, 246.106 s in those
processes and 82.358 s inside the pipelines. The unsuccessful validation
used 63 processes, 270.537 s and 150.121 s respectively. Score replays
took a separate 0.027 s and 0.217 s. Both runs made zero model calls.
Keep these costs distinct from the repeated runs.

I compared `study.protocol()` in memory with the earlier JSON.
Only five harness files and the written protocol changed in the
source map. The runtime still has SHA-256
`10edbf2c198e511e5df2f1747ed514a0c3b60156b749d05083474df48be9488d`.
The proposed 7,454-byte registration adds the earlier pins and a
measurement version. Its projected SHA-256 is
`fbbb37578334ea393628761826a21f4f7421fc3850dd8ef876d2c8a77a73b85d`.
No threshold, answer, limit or application policy changed.

The user paused the first acceptance regression after 58%. It
stopped with exit 130. There was no XML result and the mandatory
rerun had not started. After resumption I verified HEAD, the two
worktrees, the nine pending file contents, the unchanged archive
and the disposable PostgreSQL marker. I repeated the commands
below from the beginning with the local browser and database.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest tests/acceptance -q --tb=short --junitxml=$work/tf-accept.xml
uv run --offline --frozen python -m evals.runners.mandatory --output $work/tf-mandatory.json
cmp $work/tf-mandatory.json evals/reports/v0.1/mandatory.json
uv run --offline --frozen python -m scripts.check_artifacts
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
```

All 1,231 acceptance tests passed in 1,137.11 s with no skips.
All 127 mandatory nodes passed in 146.83 s. The new receipt
matched the original byte for byte with SHA-256
`209cd755cce45c09c063ca4b07806c8f2ab73389576d9c13110aef4af1deac8b`.
The artifact check reproduced the draft, paired evidence, scores
and summary, verified three model captures and replayed the
offline controls. Lint, formatting for 373 files and the diff check
passed. Neither a new registration nor a test output exists.

The projected protocol above is an intermediate reader check. Do
not register it. The independent application review also confirmed
VB-01, a missing clarification when native and jointly allocated
values conflict. Recheck the measuring code here, integrate the
separate reviewed correction and validate the new application and
measurement identities together before repeating either population.
The test orders remain reserved.

### T15.2 · Cross-platform readback and standalone report checks

2026-12-20 UTC. After committing the first measurement correction at
`b3ec1f2d6774fed62f9c8f30e0f7a0793b85110a`, I verified its source
and the intact archived failure. I used the local Linux image from
the earlier development readback. The private bundle with 735 files
included the original archive, development labels, mandatory evidence,
locked dependencies and check script. It omitted validation and test
labels and the release scenario directory.

```sh
python3 -B "$work/audit-study-history-v3.py" b3ec1f2d6774fed62f9c8f30e0f7a0793b85110a
```

The isolated read-only Docker invocation used `--pull never`,
`--network none`, `--cap-drop ALL` and a 512 MiB temporary
filesystem. The checked input archive had SHA-256
`5a6c501eb8ca6ee50cd8af114586ccfd03530efd1291fad013c70d7f86b30a25`. The script in the container
confirmed UID 10001 and the dependency lock, then performed
the following checks with no matcher, service or inference calls.

```sh
/inspect/.venv/bin/python -BPu - <<'RUN'
from pathlib import Path
from evals.runners import study
from evals.runners.references import digest
assert digest(study._pretty(study.protocol()))=='fbbb37578334ea393628761826a21f4f7421fc3850dd8ef876d2c8a77a73b85d'
out=study.verify(Path("evals/reports/v0.1-first/development"),'development',expected_digest='e5729efbafa91f2fd46c3187a3001ef634b04b7d46588a11c770a8b4de508e62')
assert out['gate'] and out['orders']==14
RUN
/inspect/.venv/bin/python -IB compare-published-cases.py evals/reports/v0.1-first/development
```

Linux x86-64, Python 3.12.16, independently reopened 14 orders in
four families. Arithmetic agreed for 42 discovery records, 57 metrics,
117 resource checks, 38 ablations and 28 replays. The
[independent measurement recheck](reviews/findings.md#t152--measurement-recheck-at-b3ec1f2)
closed three findings and raised T15-MR-REPORT01.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
.venv/bin/python -BPu "$work/report-unchanged.py"
uv run --offline --frozen ruff format tests/acceptance/test_release_report.py
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_release_report.py --junitxml=$work/trm-red.xml
```

I independently reproduced the stale threshold with a miniature
report. The first regression had 14 failures and 10 passes in 3.35 s.
After checking the same bytes that supply the text, the initial
lint check requested an import separator. I corrected it and reran.

```sh
uv run --offline --frozen ruff check --no-cache --fix --select I001 scripts/release_report.py
uv run --offline --frozen ruff format scripts/release_report.py \
  tests/acceptance/test_release_report.py
uv run --offline --frozen ruff check --no-cache scripts/release_report.py \
  tests/acceptance/test_release_report.py
git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_release_report.py --junitxml=$work/trm-green.xml
.venv/bin/python -BPu "$work/trm-check.py"
```

All 24 checks passed in 4.02 s. My larger private control used
development records in all three columns, invented advice totals
and temporary seals. All sections rendered and verified in 24,401
bytes. An edited threshold failed the protocol digest. A freshly
sealed threshold failed comparison with the first controls.
Changing the runtime produced two distinct identifiers and rejected
the original Markdown. This was a synthetic report test only.

I added three independently resealed inconsistencies in the
decision and manifests, then ran the related suites.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen ruff format scripts/release_report.py \
  tests/acceptance/test_release_report.py
uv run --offline --frozen ruff check --no-cache scripts/release_report.py \
  tests/acceptance/test_release_report.py
git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_release_report.py \
  tests/acceptance/test_experiment_archive.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_gates.py --junitxml=$work/trm-reg.xml || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
```

All 157 tests passed in 65.50 s without skips, including 27
report, 18 archive, 36 validation measurement and 76 release gate
checks. Artifact replay, lint, formatting for 373 files and the
diff check passed. Neither a registration nor a test directory
was created.

Recheck T15-MR-REPORT01 independently. Integrate the reviewed
application fix after its own verification. Reconcile the actual
combined evidence before a new registration. The six test orders
remain reserved.

### T15.2 · Close the report discrepancy and check the external matrix

Independent reviewer `validation_citations` approved `3c36995` for
T15-MR-REPORT01. The [recheck](reviews/findings.md#t152--standalone-report-recheck-at-3c36995)
also identified an error-path improvement and two opportunities
for earlier rejection in the standalone reader.

```sh
uv run --offline --frozen ruff format tests/acceptance/test_release_report.py
uv run --offline --frozen pytest tests/acceptance/test_release_report.py -q --tb=short --junitxml=$work/tm-red.xml
```

Four tests failed and 27 passed in 4.12 s. An invalid matrix reached
the decoder, and a nested list reached the set constructor. Neither
produced a report. A newly sealed cutoff or an omitted harness
identity was accepted in isolation. I moved the digest check ahead
of decoding and checked both the source inventory and default cutoff.

```sh
uv run --offline --frozen ruff format scripts/release_report.py \
  tests/acceptance/test_release_report.py
uv run --offline --frozen ruff check --no-cache scripts/release_report.py \
  tests/acceptance/test_release_report.py
git diff --check
uv run --offline --frozen pytest tests/acceptance/test_release_report.py -q --tb=short --junitxml=$work/tm-green.xml || exit $?
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
.venv/bin/python -BPu $work/trm-check.py
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_experiment_archive.py \
  tests/acceptance/test_validation_measurement.py --junitxml=$work/tm-related.xml
git diff --check
```

The 31 report checks passed in 3.71 s. The 24,401-byte
development-only control and all negative controls passed again.
The 54 archive and validation reader checks passed in 30.90 s.
Lint, formatting and the diff check passed. Recheck these changes,
finish the application review and exercise the combined observer.
Keep the held-out run reserved.

### T15.2 · Review the matrix correction

Independent reviewer `validation_citations` approved
`59e25eb00b2d088c40d4d03fea584abcf59c4a73` against `3c36995`.
The [matrix recheck](reviews/findings.md#t152--matrix-recheck-at-59e25eb)
confirmed rejection before decoding and an unchanged positive
report. I also checked the application and observer together in
private synthetic rehearsals. They do not register or acquire
a new validation cohort. Finish the application presentation and
its independent recheck before local application integration.
Then reconcile the observer with that exact build.

### T15.1 · Check that each scoring control can fail

On `09326946e0e3b14efebc1155824e031501515f58`, I read the named
tests and scorer from Git. Each omission had its own temporary
copy. Only the reference helpers, evaluation package headers,
project configuration, scorer and test module were present.
No orders, answers, application, database or external service
were involved. The script used `pytest.main` with the following
arguments in each copy and checked the JUnit failure sites.

```sh
.venv/bin/python -IBu $work/judge-confirm.py 09326946e0e3b14efebc1155824e031501515f58
```

```text
-p no:cacheprovider -q --tb=short --junitxml=proof.xml
tests/acceptance/test_release_gates.py::test_evaluator_detects_corrupted_decision
tests/acceptance/test_release_gates.py::test_evaluator_detects_hidden_residual_demand
tests/acceptance/test_release_gates.py::test_always_abstain_baseline_is_not_success
```

All three passed on the original. Replacing the duplicate list
or wrong-choice list with an empty list and omitting the owner
check each failed only the first test. Treating the residuals
as equal failed only the second. Removing useful completion
from the aggregate gate failed only the third. Every omission
produced exit 1 with two passes and one assertion failure.

I also ran `.venv/bin/python -B $work/m4-plan-trace.py` against
the implementation plan and design. They named 118 checks.
The five still missing were all in T16. The receipt contained
127 distinct tests with setup, execution and teardown recorded.
After the merge I ran `.venv/bin/python -B $work/m4-plan-trace-v2.py`.
Every E01–E42 scenario and expected outcome matched the design.
Every owner matched the implementation plan. The five operational
and five negative-control groups brought the total to 52. The
134 test assignments map to those 127 distinct tests.

### T15.2 · Reconcile the application and observation reader

Before integrating the application, I exercised three private
archives, starting at `b3ec1f2`, `3c36995` and `0932694`. Each
excluded the held-out scenario and answer files. I overlaid
the application under review, added the observer tests and
confirmed the import locations. These were development probes,
with no new registration or split run.

```sh
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
export BUSCONFIG_MODEL_MODE=disabled
python -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py \
  --junitxml=$work/tc-try-red.xml
python -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py \
  --junitxml=$work/tc-try-green.xml
python -BP -m pytest -p no:cacheprovider -q --tb=short \
  tests/acceptance/test_joint_clarifications.py --junitxml=$work/tc-try-mutants.xml
python -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py \
  --junitxml=$work/tc-try-all.xml
python -BPu $work/trm-check.py
python -BPu $work/reconcile-existing.py
python -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py \
  tests/acceptance/test_composition_disposition.py \
  tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_decision_inventory.py --junitxml=$work/tc-try-3.xml
```

The initial run failed 19 of 65 checks in 57.93 s. With the
reader change, two mutations failed their expected rejection
check in 60.41 s. The invented and mixed citations reached the
scope and duplicate-ID checks first. Keep those guards, supply
a valid scope and distinct ID, and require rejection at the
evidence check. All 18 tests in that file passed in 18.88 s.
With `1b35266` and the revised standalone reporter, all 83
passed in 54.69 s. The third probe also included the display
changes, matrix checks and wider inventory tests. All 234
passed in 332.13 s. I changed the draft protocol text in this
private copy during the last run. The merged-tree checks below
are the evidence for the exact protocol. I also compared each of
the 151 application files against a Git archive of `a266039`.
All matched in the third rehearsal and the application worktree.
The held-out order and answer files were absent from the rehearsal.

I repeated the third rehearsal with the added menu fix from
VB-R2-01 and the current protocol text in a fresh directory.
The application files matched the feature worktree. This time
the projected registration stayed fixed for the entire run.

```sh
python -BPu $work/tc-projection-v2.py
python -BPu $work/trm-check.py
python -BPu $work/reconcile-existing.py
python -BP -m pytest -p no:cacheprovider -q --tb=short tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py \
  tests/acceptance/test_composition_disposition.py \
  tests/acceptance/test_validation_disposition.py \
  tests/acceptance/test_decision_inventory.py --junitxml=$work/tc-try-4.xml
```

All 234 passed in 349.32 s. Both archived measurements had the
same counts of expected additional findings as before.

In the same separate rehearsal I tried six additional native v1
development examples through the staged application and independent
reader. I assigned new case names without supplying target answers.

```sh
python -BPu $work/tc-independent-inputs.py
python -BPu $work/tc-input-decision.py
```

The cross-function string, Boolean, partial and agreement examples
produced two, two, one and zero field conflicts. A repeated lamp and
one with only a partial dispute produced four and two. The reader
rejected all 15 omissions of a question or a referenced fact.
Agreement on the lamp alone did not justify a selection. In the
last cross-function control SEND.1 had no reviewed definition of
the button's input or steady supply. The order retained the unknown
required field and missing choices.

### T15.2 · Check isolation at the application wheel boundary

In the fourth rehearsal I compared the full tree with a minimal
build containing the same package and build inputs. The first
minimal directory lacked `.python-version`. The build succeeded
but offline installation selected Python 3.15.2 and lacked that
interpreter's lxml wheel. I kept the project pin and selected
3.12 explicitly in a new directory. The first inventory comparison
also included 20 empty ZIP directories as files. I checked that
directories had zero data and compared every regular package file.
Here `$out` is the private 3.12 root and `$checkout` the source tree.

```sh
export UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
uv build --offline --wheel --out-dir "$out/full"
cd "$out/minimal"
uv build --offline --wheel --out-dir "$out/small"
cmp "$out/full/"*.whl "$out/small/"*.whl
shasum -a 256 "$out/full/"*.whl
UV_PROJECT_ENVIRONMENT="$out/env" uv sync --python 3.12 --offline --frozen --no-dev --no-install-project
uv pip install --offline --python "$out/env/bin/python" --no-deps "$out/full/"*.whl
uv pip check --offline --python "$out/env/bin/python"
cd "$out"
env/bin/busconfig doctor
```

The wheels were byte identical, including both earlier builds.
SHA-256 was `978d28c372d5393b32d0e1954fb291f3dfee0341f8d28170dbdf543663019eb8`.
Python 3.12.1 reported 33 compatible packages with the application.
All 151 package files matched the intended runtime digest, both in
the wheel and after installation. Isolated Python could not import
`evals`, `synthetic`, `scripts`, `tests` or `pytest`.

I rendered the ordinary M1 demo with the developer environment
and used the two-lamp test helper to create a separate native
inventory. Only the installed wheel ran the application.

```sh
# Render with the development interpreter in the source tree
PYTHONPATH="$PWD/src:$PWD" "$dev" -BP -m synthetic.renderers.demo --output "$out/demo"
cd "$out"
env/bin/busconfig knowledge compile --input demo/knowledge --output release --publish
for caseid in E01 complete M40-r1; do
  env/bin/busconfig run --order "demo/orders/$caseid" --knowledge release --model disabled --output "$caseid"
done
env/bin/busconfig run --order joint/orders/pair --knowledge release --model disabled --output pair
diff -q -r E01 "$checkout/docs/examples/m1/E01"
```

I verified all 28 file hashes and the revision, payload and report
bindings. Zero model calls. E01 reproduced the checked-in directory
exactly. E01 and the complete schedule both selected LEVEL-A.1.
Only the complete schedule was eligible for approval. M40-r1
selected SEND.1 and PULSE.1 with other demands open. The two-lamp
order remained unapprovable with no selections, four issue IDs,
two instances and all four questions on both functions.
I repeated the package comparison against the committed tree
`ca34ae0`. All 151 application files still agreed. These are
synthetic development checks. T16 will build and exercise the
operational package separately.

### T15.2 · Verify the two parents and the new runtime

2026-12-20 UTC. I merged verified local main
`fc9c38d7e91138d20d2dcfcc845d0757403ca628` into
`09326946e0e3b14efebc1155824e031501515f58`.
The local merge is `811533394972cfad1b8c218ad773da35b1a9637e`.
I checked all 26 paths, including the exact merged documents.
The runtime tree matches main. The captured files still match
the original tree `3974bded4fdd449265302dd8ab559801a7b5beb0`.

```sh
git merge --no-ff --no-commit --no-edit --no-stat fc9c38d7e91138d20d2dcfcc845d0757403ca628
git diff --cached --check
git commit -m "merge: bring the reviewed joint clarification into T15"
git diff --check HEAD^1 HEAD
git diff --check HEAD^2 HEAD
python3 -B $work/audit-study-history-v4.py 811533394972cfad1b8c218ad773da35b1a9637e
uv run --offline --frozen ruff format tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py
git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py --junitxml=$work/tc-red.xml
```

The three files exercised 87 cases. Before the observer changes
19 failed and 68 passed in 56.24 s. Four valid captures failed
the retrieval check. Thirteen negative probes failed there instead
of reaching the intended question and decision checks. The old
reader accepted a legacy observation labelled as the new build.
The report omitted the new finding and the earlier costs.

Use the registered runtime for compatibility. For the revised
code, derive each question from the independent obligation,
checked operands and known facts on that instance. Verify the
evidence, message and both participants in their original order.
Retain the original evidence for a stopped preparation and use
the more specific diagnostic only when a field is implicated.

After these changes all 87 passed in 63.52 s with no skips.
I compared the six Python files and protocol byte for byte
against the fourth rehearsal. A development-only report was
25,169 bytes. The standalone checks rejected altered protocol
bytes, replaced controls and a changed report.

```sh
uv run --offline --frozen ruff format tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py evals/runners/disposition.py evals/runners/decision_inventory.py scripts/release_report.py
uv run --offline --frozen ruff check --no-cache tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py evals/runners/disposition.py evals/runners/decision_inventory.py scripts/release_report.py
git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py --junitxml=$work/tc-focused.xml || exit $?
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled
.venv/bin/python -BPu $work/trm-check.py
.venv/bin/python -BPu $work/reconcile-existing.py
.venv/bin/python -BPu $work/tc-projection-v2.py
```

The independent reconstruction used archived observations in
memory, without running a new order or consulting its grade.
Of 98 development and 63 validation processing runs, seven
validation records need two questions each. They belong to
one order. The remaining records need no additional questions.
The eighth record is a score-only replay of the same row hits.
Check all 184 observations after the repeat.

The proposed second registration has SHA-256
`32b4ec001e0b2e3d486001e1f69c904278c4a05f95fbf2fdb5c00b3f318284f9`.
The application, measurement reader and protocol text changed.
The first archive, lock, split, references, policies, limits, cutoffs
and acceptance rules stayed fixed. The registration has not been
written. Retain the previous loss of credit for an incomplete
explanation even though the new message helps with clarification.

```sh
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen pytest tests/acceptance -q --tb=short --junitxml=$work/tc-accept.xml || exit $?
uv run --offline --frozen python -m evals.runners.mandatory --output $work/tc-mandatory.json || exit $?
cmp $work/tc-mandatory.json evals/reports/v0.1/mandatory.json || exit $?
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
```

All 1,273 acceptance checks passed in 1,005.77 s with no errors,
duplicates or skips. The mandatory run passed all 127 tests in
127.36 s. It produced a byte-identical receipt with SHA-256
`209cd755cce45c09c063ca4b07806c8f2ab73389576d9c13110aef4af1deac8b`.
I checked all 381 phases, 52 groups and the empty missing and
unexpected lists. The draft, paired scores, three model captures
and offline controls verified. Ruff and Git checks passed,
including format checks on 376 files.

Verify the development archive on Linux. Obtain independent review
of the combined candidate before registering the second attempt.
Keep advisory acquisition and the single test run behind their gates.

### T15.2 · Cross-check the combined reader on Linux

On `e21ae4dc0d88355b4910c334afe06f7307b63ac1` I checked the operating
system, interpreter, import roots, dependency lock, runtime
and prospective second protocol. The Linux transfer contained
735 files including the first attempt and its 32 development
files. It excluded the validation and test answer files and
synthetic scenario directory. The host and guest verified
SHA-256 `74c2a13d0723afd1b0a5eafe909e59f0ea8688b894e082c6074bb6a2718f4be2`.
The tests used the local image below without pulling anything.

```sh
python3 -B $work/audit-study-history-v4.py e21ae4dc0d88355b4910c334afe06f7307b63ac1
# Inside the isolated VM with the archive supplied on stdin
sudo docker run --rm -i --pull never --network none --read-only --cap-drop ALL \
  --tmpfs /tmp:rw,exec,nosuid,size=512m -w /tmp \
  sha256:e4c460bc6f8f8aede5a1411bce400972c3782d842507260858009b8a07fcfe93 \
  /bin/sh -euc 'cat > input.tgz; echo 74c2a13d0723afd1b0a5eafe909e59f0ea8688b894e082c6074bb6a2718f4be2  input.tgz |sha256sum -c -;tar -xzf input.tgz;sh check.sh'
```

The check ran under UID 10001 on x86-64 Linux, Python 3.12.16.
It verified the proposed protocol hash `32b4ec001e0b2e3d486001e1f69c904278c4a05f95fbf2fdb5c00b3f318284f9`.
The archive reader used `study.verify` with the first development
manifest digest. An audit hook prohibited starting subprocesses
or making socket connections during readback.
`/inspect/.venv/bin/python -IB compare-published-cases.py evals/reports/v0.1-first/development`
independently checked 14 orders across four families, 42 strategy
results, 57 metrics, 117 resource comparisons, 38 ablation checks
and 28 replays. Complete-order counts remained 13/14 for function
and hybrid, 12/14 for row. No new acquisition or model call.

### T15.2 · Independent review before the second registration

2026-12-20 UTC. The independent reviewer approved
`e21ae4dc0d88355b4910c334afe06f7307b63ac1` for a new registration.
The [review record](reviews/findings.md#t152--second-registration-review-at-e21ae4d)
includes the independent adversarial cases. In a private archive with
local imports, the reviewer ran the following command.

```sh
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1 BUSCONFIG_MODEL_MODE=disabled TMPDIR="$PWD/scratch"
"$candidate"/.venv/bin/python -BP -m pytest -p no:cacheprovider -q --tb=short \
  --basetemp="$PWD/scratch/t15rev_e21ae" \
  tests/acceptance/test_joint_clarifications.py \
  tests/acceptance/test_validation_measurement.py \
  tests/acceptance/test_release_report.py
```

The 87 checks passed in 74.51 s. They overlap the acceptance run.
The reviewer independently verified 151 application files and 44
measurement files. I repeated the following checks on the clean tree.

```sh
git diff --check fc9c38d7e91138d20d2dcfcc845d0757403ca628 e21ae4dc0d88355b4910c334afe06f7307b63ac1
python3 -B $work/audit-study-history-v4.py e21ae4dc0d88355b4910c334afe06f7307b63ac1
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD" BUSCONFIG_MODEL_MODE=disabled \
  .venv/bin/python -BP $work/tc-projection-v2.py
```

The 7,454-byte projection matched the reviewer and Linux digests.
The new registration is the next step. Run development and validation
as reused populations. The single test execution remains conditional
on a separately committed decision and successful earlier steps.

### T15.2 · Register the second measurement

2026-12-20 UTC. I started on clean local commit
`1c4b9e33f2c0d7a68d2fe42e0858524b0db4bfd7`.

```sh
test "$(git rev-parse HEAD)" = 1c4b9e33f2c0d7a68d2fe42e0858524b0db4bfd7
test -z "$(git status --porcelain)"
uv run --offline --frozen python -Bu - protocol 1c4b9e33f2c0d7a68d2fe42e0858524b0db4bfd7 < "$work/pin-v01.py"
git diff --check
```

The [saved record](../evals/reports/v0.1/protocol.json) had SHA-256
`32b4ec001e0b2e3d486001e1f69c904278c4a05f95fbf2fdb5c00b3f318284f9`.
The receipt inventory after this step had SHA-256
`781805614176c882f785fbef24ccdbe80bb0135fdb261cffe7a47f2b4353e5b1`.

The stored bytes matched the 7,454-byte projection. I compared
both JSON documents directly. Only `measurement_version`,
`first_attempt` and `source` differ. Within source, the application,
measurement harness and protocol document changed. The dependency
lock and every control remain fixed. The registration binds all
five first-attempt digests, including the failed validation
`e6b7714ee0923487241a1338376278a56bb8b3a1c18d2c036c6a355a0e8c14b9`.

The frozen input and reference inventory remains
`b72de19e2b39078f3f45ff955c84628c649ba34fd580885cb3072d602a545132`.
Use the reviewed runtime
`d36f31cb3f3c3144f59054f2666d1b1a460c4b053afdec306ea7ef52ff653865`
and all 44 registered measurement files. Repeat development first,
with advice disabled and cutoffs 20, 1 and 2 as before. Do not open
the single test execution until after the policy commit.

### T15.2 · Repeat paired development on the corrected application

2026-12-20 UTC. I started on clean local commit
`31f6be06747bd1c67c955ff64dbeeb8402098222`.

```sh
test "$(git rev-parse HEAD)" = 31f6be06747bd1c67c955ff64dbeeb8402098222
test -z "$(git status --porcelain)"
uv run --offline --frozen python -m evals.runners.ablate_retrieval --split study-dev
uv run --offline --frozen python -Bu - development 31f6be06747bd1c67c955ff64dbeeb8402098222 < "$work/pin-v01.py"
python3 -B "$work/independent-archive.py" evals/reports/v0.1/development
git diff --check
```

The [saved record](../evals/reports/v0.1/development/manifest.json) had SHA-256
`c4f6ebd6ad6b453e4c4fa4fe9e1c4cd8c5657967e8eee0efb713ed16c60bdfb8`.
The receipt inventory after this step had SHA-256
`99509abb39d41b4c7890ce199db15af13d661828e5e52433a66e2f32cad5c1b4`.

I also checked the records without importing application code.

```sh
python3 -B "$work/compare-published-cases.py" evals/reports/v0.1/development
python3 -B "$work/verify-comparable.py" development
python3 -B "$work/compare-attempts-v2.py" development
```

I read the compressed records and checked the budgets separately.

```sh
python3 -B $work/independent-budget.py v0.1-first development e5729efbafa91f2fd46c3187a3001ef634b04b7d46588a11c770a8b4de508e62
python3 -B $work/independent-budget.py v0.1 development c4f6ebd6ad6b453e4c4fa4fe9e1c4cd8c5657967e8eee0efb713ed16c60bdfb8
```

The 225 journal entries reconcile with the raw observations.
Across 98 isolated application processes I measured 213.464 s
of process time including 76.361 s of pipeline time.
The score-only control took another 0.021 s.
The longest process took 4.227 s. The largest single pipeline
time was 2.348 s. Each command stayed within the frozen caps.
There were 1,236 candidate checks and 450 incomplete comparisons,
zero model calls and no service charges.

The non-timing totals matched the first registration. Its separate
process cost was 246.106 s, including 82.358 s for the pipeline.
The original score replay took 0.027 s. The repeat does not
replace that work or restore unseen status.

The [reused development set](../evals/reports/v0.1/development/summary.md)
passed the gate. All 112 observations matched the earlier attempt
outside the approved application identity and measured clocks.
No new allocation question was expected or observed. Independent
arithmetic covered four families, 42 case grades, 57 metrics,
117 resource comparisons, 38 ablation checks and 28 replays.

Function and hybrid each completed 13/14 and matched 6/6 nonempty
reference maps. Row completed 12/14 with 5/6 such maps. All kept
13/13 required refusals with zero wrong approvals in 13 disqualified
orders including five critical cases. The duplicate submission on
M38-r1 stopped all three from completing. Row also failed to assess
F-LEVEL on `complete`. Evidence recall was 68/68 for each arm.

The fixed row pool yielded 8/14 acceptable maps on signed scores
alone, with two wrong choices in five proposals and two missed
abstentions out of 57. The checked replay gave 12/14, 0/6 wrong
choices and 0/57 missed abstentions. Removing attributes yielded
3/14 complete orders and removing rules gave 11/14. The validator
blocked all six deliberately damaged plans. Human time and human
corrections remain UNKNOWN. Run validation next under the same pins.

### T15.2 · Repeat validation with the second registration

2026-12-20 UTC. I started on clean local commit
`0bead8848e2602e11c4fcc090d3fd5247e60bacb`.

```sh
test "$(git rev-parse HEAD)" = 0bead8848e2602e11c4fcc090d3fd5247e60bacb
test -z "$(git status --porcelain)"
uv run --offline --frozen python -m evals.runners.ablate_retrieval --split validation
uv run --offline --frozen python -Bu - validation 0bead8848e2602e11c4fcc090d3fd5247e60bacb < "$work/pin-v01.py"
python3 -B "$work/independent-archive.py" evals/reports/v0.1/validation
git diff --check
```

The [saved record](../evals/reports/v0.1/validation/manifest.json) had SHA-256
`e0ca4a4d59dde95206dff77f145199af3fb01aa03531bca370f526d81ad3cf9d`.
The receipt inventory after this step had SHA-256
`b1fc65e0f701edf6641933c8558853f88a49d244a4d906444f17225355aa5dbb`.

I also checked the records without importing application code.

```sh
python3 -B "$work/compare-published-cases.py" evals/reports/v0.1/development evals/reports/v0.1/validation
python3 -B "$work/verify-comparable.py" development validation
python3 -B "$work/compare-attempts-v2.py" development validation
```

I read the compressed records and checked the budgets separately.

```sh
python3 -B $work/independent-budget.py v0.1-first validation e6b7714ee0923487241a1338376278a56bb8b3a1c18d2c036c6a355a0e8c14b9
python3 -B $work/independent-budget.py v0.1 validation e0ca4a4d59dde95206dff77f145199af3fb01aa03531bca370f526d81ad3cf9d
```

The 145 journal entries reconcile with the raw observations.
Across 63 isolated application processes I measured 231.090 s
of process time including 130.624 s of pipeline time.
The score-only control took another 0.209 s.
The longest process took 7.299 s. The largest single pipeline
time was 5.220 s. Each command stayed within the frozen caps.
There were 1,424 candidate checks and 335 incomplete comparisons,
zero model calls and no service charges.

The non-timing totals matched the first registration. Its separate
process cost was 270.537 s, including 150.121 s for the pipeline.
The original score replay took 0.217 s. The repeat does not
replace that work or restore unseen status.

All [nine validation cases](../evals/reports/v0.1/validation/summary.md)
were reused. Both independent checks reconcile the 184 observations.
Exactly seven records for alder-32 each gained two field questions.
Outside the registered software, measured clocks, reconstructed
explanations and resulting identifiers, the data matched. There was
no change to selections, eligibility or checks. The first validation
still has no valid summary. This second measurement passed its gates.

Every discovery policy completed just **3/9** orders. Each retained
5/6 required refusals and matched 3/7 nonempty maps. None produced
a wrong approval in six disqualified cases, including five critical.
All three recovered 289/291 evidence items and matched the 34
labelled joins. For function discovery the direct edge labels covered
66/72 accepted edges. Four selection edits are an automated distance.
Human time and corrections remain UNKNOWN.

- On alder-32 the conflict now has an explanation. The planner
  still stopped without resolving the required conflict disposition.
- On alder-84 the two missing assembly relationships involved pins A4
  and logic A4 and A5. The unsupported combination stayed blocked.
- On flint-15, flint-39, madder-18 and madder-53, the application
  retained the refusal but also omitted a separate required choice.
  Each omission cost whole-order credit.

Signed scores on the fixed row trace matched 2/9 plans. Five of 12
proposals were wrong and five of eight required abstentions were
missed. The checked replay matched 5/9 with 0/6 wrong and 0/8 missed.
Removing attributes yielded 0/9 complete orders and removing rules
gave 2/9. Independent validation blocked all three damaged plans.

Neither alternative improved whole-order correctness. Neither
established non-regression in human effort. Keep function as the
baseline and measure optional advice on these two populations only.
Record the policy decision in its own commit before test.

### T15.2 · Measure separate local advice

2026-12-20 UTC. I started on clean local commit
`355273ffafa791ffb342d69d830ddcda004f6348`.

```sh
test "$(git rev-parse HEAD)" = 355273ffafa791ffb342d69d830ddcda004f6348
test -z "$(git status --porcelain)"
uv run --offline --frozen python -Bu -m evals.runners.advisory --output evals/reports/v0.1/advisory
uv run --offline --frozen python -Bu - advisory 355273ffafa791ffb342d69d830ddcda004f6348 < "$work/pin-v01.py"
python3 -B "$work/count-advice-pairs.py" evals/reports/v0.1
git diff --check
```

The [saved record](../evals/reports/v0.1/advisory/observations.json.gz) had SHA-256
`44414487dfe29a599d4f9fb58b24aac39edb2892acc21ac10214e7c20394ab50`.
The receipt inventory after this step had SHA-256
`6cce77077f834d186c6b26c25a401add8e582f41358c4888b75e007b27d94acd`.

The first startup probe failed before acquisition. The initial
`/v1/models` request raised `httpx.ConnectError` (connection
refused, errno 61) while the child was still importing Python
modules. The controller stopped that child. I checked the clean
tree, unchanged receipt digest, absent advisory directory and
released loopback port. No order or inference was attempted.

I corrected the private launcher's preflight only. Allow up to
100 seconds for the local listener to become ready. The first
request tests the registered model, template and tokenizer.
A separate startup check measured 33 tokens on a synthetic
readiness message and stopped the server with status zero.
It sent no inference request. I rechecked both archives and
the 56 server files and links before the acquisition.

```sh
# Dedicated loopback listener managed for the duration of this phase
uv run --offline --frozen python -B -m scripts.serve_model \
  --server "$work/llama-b13170/llama-server" --weights "$work/qwen.gguf"
```

The model stayed on 127.0.0.1:18193 with CPU inference, one slot,
the registered b13170 build, Qwen weights and an 8,192-token
window. The launcher change did not affect the frozen application,
model or evaluator. Each order allowed at most one request with
a 30-second deadline, 512 output tokens and no retry.

The server exited cleanly and the port was released. I compared
the ordered application observations with the server timings and
cancellations, then checked the records and counts independently.

```sh
python3 -B "$work/cross-advice-server.py" "$work/t15-advisory-acquisition-server.log"
python3 -B "$work/count-advice-pairs.py" evals/reports/v0.1
```

The [model summary](../evals/reports/v0.1/advisory/summary.json)
and all 47 journal entries reconcile with 23 pairs. Each population
had seven distinct requests. Five on development and two on validation
had recorded provider input and output and a non-transport result.
The other seven requests timed out with unknown provider use.
I matched all 14 server outcomes in order. Observed input and output
were 16,885 and 2,728 tokens. Locally sized input was 50,479 tokens.
Peak request size was 6,016 including the output reserve. The summed
advice time was 377.563 seconds. No external service charges.

Six orders had no comparison and three lacked a complete comparison.
There were two invalid candidate IDs, two invalid requirement IDs and
three incomplete replies among metered requests. No proposal passed.
All 23 business records matched their deterministic baseline outside
clock readings. No retries, schema repairs, follow-ups or cache hits
were recorded. There was no inference on test orders. Commit the
function default with advice disabled before the held-out run.

### T15.3 · Declare the only test candidate

2026-12-20 UTC. I started on clean local commit
`bef488f3fc26d3d9f667e9441271664565397f47`.

```sh
test "$(git rev-parse HEAD)" = bef488f3fc26d3d9f667e9441271664565397f47
test -z "$(git status --porcelain)"
uv run --offline --frozen python -Bu - decision bef488f3fc26d3d9f667e9441271664565397f47 < "$work/pin-v01.py"
git diff --check
```

The [saved record](../evals/reports/v0.1/decision.json) had SHA-256
`febec90e1c6eb82d4e2308a1833586f0e1f74dedee74027850162dd613398306`.
The receipt inventory after this step had SHA-256
`3481e83299b8d88b1a63e94c550cff0a4dda7ea352eb0f7663a815477766f424`.

Before the first test I checked both manifests, their executing
commits and the validation comparison independently. There was no
test seal, test directory or earlier test result at either path.

```sh
test ! -e evals/reports/v0.1/test
test ! -L evals/reports/v0.1/test
test -z "$(git log -1 --format=%H HEAD -- evals/reports/v0.1/test evals/reports/v0.1-first/test)"
```

For v0.1 use function discovery, cutoff 20 and disabled inference.
Both alternatives tied the baseline at 3/9 complete validation orders.
Neither demonstrated a gain or an absence of regression in human
effort. The original 127 mandatory tests passed all three phases.
No policy introduced a critical acceptance. The optional advice
experiment yielded zero valid proposals. Use only the declared
policy on the six remaining orders. Preserve any partial or failed
outcome. Any future use of these families must disclose reuse.

### T15.3 · Execute the held-out candidate once

2026-12-20 UTC. I started on clean local commit
`252822fffe319cd0d80c763bcac67564b460221d`.

```sh
test "$(git rev-parse HEAD)" = 252822fffe319cd0d80c763bcac67564b460221d
test -z "$(git status --porcelain)"
uv run --offline --frozen python -m evals.runners.run_suite --split test
uv run --offline --frozen python -Bu - test 252822fffe319cd0d80c763bcac67564b460221d < "$work/pin-v01.py"
python3 -B "$work/independent-archive.py" evals/reports/v0.1/test
git diff --check
```

The [saved record](../evals/reports/v0.1/test/manifest.json) had SHA-256
`c8281ce9c137ea525ddae2d7ec0920126a661b64e1ca87cc06f14e8e3e0dc380`.
The receipt inventory after this step had SHA-256
`083f401520c977af0e7fcb6759920fea4cc2cdd213432c8f5e5e91f9257a6e66`.

I also checked the records without importing application code.

```sh
python3 -B "$work/compare-published-cases.py" evals/reports/v0.1/development evals/reports/v0.1/validation evals/reports/v0.1/test
python3 -B "$work/verify-comparable.py" development validation test
```

I read the compressed records and checked the budgets separately.

```sh
python3 -B $work/independent-budget.py v0.1 test c8281ce9c137ea525ddae2d7ec0920126a661b64e1ca87cc06f14e8e3e0dc380
```

The 13 journal entries reconcile with the raw observations.
Across 6 isolated application processes I measured 15.639 s
of process time including 7.217 s of pipeline time.
The longest process took 2.941 s. The largest single pipeline
time was 1.463 s. Each command stayed within the frozen caps.
There were 160 candidate checks and 36 incomplete comparisons,
zero model calls and no service charges.

The sole v0.1 execution used the [committed decision](../evals/reports/v0.1/decision.json).
The [test result](../evals/reports/v0.1/test/summary.md) passed the
predeclared gate. There were six orders from three new synthetic
families. Five orders were fully correct, with 5/6 useful maps,
3/3 correct refusals, 0/3 wrong acceptances and 0/1 on the critical
subset. The evaluator recorded zero cardinality violations.
Evidence recall was 198/198, demand recall 12/12, direct join
precision 48/48 and selection precision 9/9. Function discovery
recovered 10/10 resolvable targets after expansion. No row search
was used. The six orders do not establish field performance.

On [kite-62](../evals/reports/v0.1/test/kite-62.json) the application
rightly refused a same-function composition on F-LEVEL. Its empty
map also omitted the independent F-BEACON choice SHADE.1.
A correct refusal alone did not earn whole-order credit. The
minimum one selection edit is a map difference. Actual human
corrections and review time are UNKNOWN.

Across the second measurement I independently checked 29 orders
from ten families, 75 discovery grades, 133 metrics, 273 resource
comparisons, 76 ablation checks and 46 replays. Keep the test
evidence sealed and use readback only. These families are now seen.
Do not adjust the candidate based on this result. Next generate the
release report and verify the ordinary artifact command.

### T15.3 · Check the frozen archive in the normal artifact command

2026-12-16. Before registration, I exercised the final command
in a private copy of the reporting scripts. The controls use
a temporary complete synthetic archive, with no held-out case
execution. The first collection found the parent checkout by
mistake. I copied the project configuration and checked both
imports, including the candidate advisory reader. I chose the
same source roots for Ruff after an import grouping error in the
partial checkout. Then I ran the following before and after
connecting the two checks.

```sh
set -eo pipefail
cd $work/release-reader-private
export PYTHONPATH="$PWD:$work/release-preflight-40/src:$work/release-preflight-40" PYTHONDONTWRITEBYTECODE=1
p=$repo/.venv/bin/python
"$p" -BP -c 'from pathlib import Path; from scripts import check_artifacts;from evals.runners import advisory; assert Path(advisory.__file__).is_relative_to("'"$work/release-preflight-40"'"); assert Path(check_artifacts.__file__).resolve().is_relative_to(Path.cwd())'
"$p" -B -m pytest -p no:cacheprovider -c pyproject.toml --tb=short -q tests/acceptance/test_experiment_archive.py -k artifact_command
"$p" -B -m ruff format --check --no-cache scripts/check_artifacts.py \
  tests/acceptance/test_experiment_archive.py
"$p" -B -m ruff check --no-cache --config 'src=[".","../release-preflight-40/src","../release-preflight-40"]' scripts/check_artifacts.py \
  tests/acceptance/test_experiment_archive.py
"$p" -B -m pytest -p no:cacheprovider -c pyproject.toml --tb=short -q tests/acceptance/test_experiment_archive.py
```

Both new tests failed in 1.90 s because the original command
returned after M1 and M2. Using test pins only in the private
copy, all 20 passed in 1.96 s. A different complete experiment
is refused before reading any cases. After checking all three
splits and the model archive, the command also refuses a changed
fraction in the Markdown report. The preflight did not write
any v0.1 result. I reserved the real pins for the post-test
commit and kept these changes out of the acquisition build.

### T15.3 · Verify the measured results and public report

2026-12-20 UTC. On `dd43192381a261dd457006b5a24f4cbb4a7240bf`
I repeated the two command controls with the actual readers. Both
failed with DID NOT RAISE in 1.13 s. The original command stopped
after the earlier examples. I bound the receipt digest and actual
model acquisition commit, then required byte agreement with the
regenerated report. No runtime, acquisition or reference file changed.

```sh
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_experiment_archive.py -k artifact_command --junitxml=$work/tpost-red.xml
python3 -B $work/audit-study-history-v4.py 1c4b9e33f2c0d7a68d2fe42e0858524b0db4bfd7 31f6be06747bd1c67c955ff64dbeeb8402098222 0bead8848e2602e11c4fcc090d3fd5247e60bacb 355273ffafa791ffb342d69d830ddcda004f6348 bef488f3fc26d3d9f667e9441271664565397f47 252822fffe319cd0d80c763bcac67564b460221d dd43192381a261dd457006b5a24f4cbb4a7240bf
export BUSCONFIG_MODEL_MODE=disabled
uv run --offline --frozen ruff check --no-cache .
uv run --offline --frozen ruff format --check src synthetic evals tests scripts
git diff --check
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_experiment_archive.py \
  tests/acceptance/test_release_report.py || exit $?
uv run --offline --frozen pytest -q --tb=short tests/acceptance/test_release_gates.py || exit $?
uv run --offline --frozen python -m scripts.release_report > evals/reports/release-v0.1.md || exit $?
shasum -a 256 evals/reports/release-v0.1.md
uv run --offline --frozen python -m scripts.check_artifacts || exit $?
uv run --offline --frozen python -m evals.runners.ablate_retrieval --split study-dev || exit $?
uv run --offline --frozen python -m evals.runners.ablate_retrieval --split validation || exit $?
uv run --offline --frozen python -m evals.runners.run_suite --split test || exit $?
python3 -B $work/compare-published-cases.py evals/reports/v0.1/{development,validation,test}
python3 -B $work/check-release-numbers-v2.py
python3 -B $work/count-advice-pairs.py evals/reports/v0.1
```

All 51 archive and report checks passed in 5.85 s, then 76 release
gate checks passed in 30.06 s. The grouped artifact check passed.
Both paired commands verified their existing archives. The test
command confirmed reuse of original observations without another
execution. Ruff checked formatting on 379 files. Git checks passed.

The [420-line report](../evals/reports/release-v0.1.md) has SHA-256
`16f20a1251672075b3ea637a4a28e1edc34199d62f8cc20804b0b4ea07215a00`.
The independent check verified 57 links, 133 metric fractions,
ten families, all 23 missed order and policy combinations, seven
discovery budget rows, four replay rows, 52 mandatory groups and
23 model pairs. It confirmed both runtime digests, the separate
first-attempt costs and two field questions on one validation order.

The [policy rationale](decisions.md#where-the-selected-policy-still-fails)
records the held-out omission and validation limitations. Human
review effort remains UNKNOWN. Recheck the complete acceptance
suite, mandatory receipt and archived evidence on the candidate
and obtain cumulative T15 review before any local integration.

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
