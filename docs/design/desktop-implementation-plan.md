# Windows desktop implementation plan

Build an offline order workflow for one engineer on Windows 10 and 11 x64.
The [agreed decisions and thresholds](desktop.md) govern scope. This plan
translates them into work against Python 0.1.1 at `d73886c`. Paths, test
filenames, protocol details and sequencing below are implementation defaults.
Record justified changes with their compatibility tests. The
[service milestones](Bus_Config_AI_Implementation_Plan_EN_v1.md) retain their own IDs.

**First usable result.** On a disconnected machine, publish a library and
experience, bind four inputs, run all nine systems, inspect the frozen
pre-review result **R0**, correct and confirm **Rn**, then reopen two matching
workbooks. An independent human reference **H** is optional and isolated.
Capability, target performance and blind R0 quality need separate evidence.

## Native selection follow-up

D00–D13 describe the standardized workstation path. For native engineering
documents, see the [selection core](selection-core.md) and
[D14–D20 implementation slices](selection-core.md#9-implementation-slices).
Keep D10 advice as the regression control. The new design places verifiable
model evidence before selection. Keep the original D13 registration and
results separate from future studies with a changed protocol.

## Resume a task

1. Read [AGENTS](../../AGENTS.md), [status](../status.md) and the
   [contributor workflow](../guides/contributing.md). Check the actual base,
   outstanding changes and last verified task. The table is a dependency graph.
   Start at **D00.1** on a fresh implementation. Otherwise pick the lowest
   unfinished, unblocked ID with satisfied dependencies. Within a row, follow
   numbered tasks in order. The dependencies govern phase completion. Early
   integration points are listed below the table.
2. Deliver one reviewable change at a time. Write the listed success and
   failure tests with the code. Keep service interfaces compatible. Change a
   shared contract, its callers, tests and reference together. Run the
   [checks](#verification-contract) and inspect the diff before advancing.
   Close a phase only when its tests and exit criteria have evidence. Continue
   to the next ready task within the authorized scope.
3. If a check fails, reproduce on the unchanged base with identical inputs.
   Fix regressions before dependent work. For missing infrastructure record
   the exact pending check and continue independent tasks. A mock, skip or
   missing receipt cannot close a target gate. Never regenerate frozen answers
   to clear a failure. Use only synthetic data, including in screenshots.
4. Keep a single short desktop entry in [status](../status.md). Record
   `completed IDs | commit or PR | OS and versions | commands and results |
   pending evidence or blocker | next ready ID and first action`. Keep long
   logs outside Git and sanitized evidence in the PR. Reopen affected gates
   if inputs, contracts or the candidate build change. Follow the repository
   PR process. This plan grants no release, deployment or destructive permissions.

| Phase | Requires | Observable result | Decisions |
| --- | --- | --- | --- |
| [D00](#d00-baseline-and-fixtures) | None | Reproducible service comparison and nine-system fixtures | Q4, Q11, Q14–15, Q17 |
| [D01](#d01-application-and-pipe-contract) | D00 | Typed application boundary and real Python pipe exchange | Q1–6 |
| [D02](#d02-windows-host) | D01 | Restricted Tauri host starts and stops one child | Q1–6, Q16 |
| [D03](#d03-project-store-and-recovery) | D01 | Durable local commands and crash recovery | Q2–6, Q16 |
| [D04](#d04-library-and-order-inputs) | D03 | Published catalog and independent requirement ledger | Q4, Q17, Q21–22 |
| [D05](#d05-experience) | D04 | Tested experience versions and Excel round trip | Q10, Q13 |
| [D06](#d06-whole-order-r0) | D05 | Model-free R0 with traceable coverage in every system | Q4–5, Q17 |
| [D07](#d07-review-and-confirmation) | D06 | Read-only preview, corrections and confirmed Rn | Q5, Q9, Q17 |
| [D08](#d08-workbook-pair) | D07 | Reconciled audit and delivery pair | Q18, Q21–22 |
| [D09](#d09-independent-comparison) | D08 | Separate R0/H and Rn/H differences | Q23–24 |
| [D10](#d10-model-connections) | D06 | Three pinned modes with bounded fallback | Q7–8, Q12, Q16 |
| [D11](#d11-integrated-workstation) | D02, D09, D10 | Complete engineer workflow in WebView2 | Q1–10, Q12–13, Q17–18, Q21–24 |
| [D12](#d12-offline-delivery-and-rehearsal) | D11 | Recoverable offline build on both Windows targets | Q1–6, Q16 |
| [D13](#d13-blind-quality-decision) | D09, D10, D12 | Auditable per-mode decision on the frozen build | Q11, Q14–15, Q19–20, Q23–24 |

D02 and D03 can proceed independently. D10 can proceed alongside D07–D09.
Start D11 screens against each completed command as soon as D02 is available.
Its gate needs all three branches. Start the D13 scoring harness on development
fixtures after D09. Keep blind data sealed through D12. A missing Windows host
does not block portable Python work.

## Code reuse assessment

Paths below point to existing code. Keep the CLI, browser service, PostgreSQL
migrations and Linux delivery working throughout. Put new Python adapters in
`src/busconfig/desktop/`, host and local UI assets in `desktop/`, and desktop
checks in `tests/desktop/`. Extract shared code only where a caller actually
needs it. Keep platform I/O out of the domain.

| Area | Reuse and evidence | Change for desktop |
| --- | --- | --- |
| Identity | [DecisionPayload and ValidationReport](../../src/busconfig/domain/contracts.py), [validate_selection_rows and validate_report_binding](../../src/busconfig/domain/invariants.py), [canonical serialization](../../src/busconfig/domain/serialization.py) | **Reuse** the row check before any dictionary conversion, parent and payload hashes. **Add** run, system, release and R0/Rn bindings around existing revisions. D01, D03, D06–07. |
| Native evidence | [Archive guard](../../src/busconfig/ingest/file_guard.py), [XLSX](../../src/busconfig/ingest/xlsx_parser.py), [DOCX](../../src/busconfig/ingest/docx_parser.py), [interpretation](../../src/busconfig/orders/interpreter.py) | **Refactor** [native intake](../../src/busconfig/orders/native.py). Its Mica roles, title, revision and alias checks cannot define the four desktop inputs. Separate extraction from catalog-aware [linking](../../src/busconfig/orders/linker.py) and [replay](../../src/busconfig/orders/replay.py). D04. |
| Library | [KnowledgeInputs and SnapshotCompilation](../../src/busconfig/knowledge/snapshots.py), [reviewed engineering](../../src/busconfig/knowledge/engineering.py) | **Reuse** effective blocks, membership and source checks. **Refactor** the required DOCX, attributes, rules and composition bundle. Add stable system ownership and source order separately from sorted snapshot IDs. D04. |
| Experience | [RuleSet](../../src/busconfig/knowledge/rule_contracts.py), [compile_rules and evaluate_rules](../../src/busconfig/knowledge/rules.py), [cell checks](../../src/busconfig/knowledge/authoring.py) | **Refactor** workbook-only entry and [project_rule_facts](../../src/busconfig/validation/constraints.py) scope assumptions. **Add** editable drafts, test receipts and publication. D05. |
| Computation | [run_pipeline and Draft.check_binding](../../src/busconfig/pipeline.py), [discovery](../../src/busconfig/retrieval/candidates.py), [planner](../../src/busconfig/selection/planner.py), [whole-order validator](../../src/busconfig/validation/order.py) | **Reuse** the computation sequence and independent checks. **Adapt** [evidence preparation](../../src/busconfig/retrieval/evidence.py) and [library material](../../src/busconfig/retrieval/material.py) where concrete compiled snapshots or Mica fields control evidence. Add system coverage and immutable R0. D06. |
| Persistence and jobs | [Repository protocol](../../src/busconfig/persistence/repository.py), [revision evidence](../../src/busconfig/persistence/evidence.py), [runner](../../src/busconfig/workflow/runner.py) | **Extract** narrow operations and checkpoint semantics. The protocol module imports psycopg, the runner uses database transactions, and [BlobStore](../../src/busconfig/workflow/files.py) uses POSIX flags and directory descriptors. **Build** SQLite, Windows files and a restart journal. D01, D03. |
| Review | [Commands](../../src/busconfig/review/commands.py), [preview and recomputation](../../src/busconfig/review/service.py), [impact](../../src/busconfig/review/impact.py), [approval replay](../../src/busconfig/persistence/approvals.py) | **Reuse** expected revisions, reason, impact and eligibility rules. **Extract** replay from PostgreSQL locking and role checks. Add local actor, risk queue and Rn receipt. D07. |
| Workbooks | [Report projection](../../src/busconfig/export/report.py), [text handling](../../src/busconfig/export/text.py), [integrity](../../src/busconfig/export/integrity.py) | **Adapt** the one-workbook projection and reopen checks. [Snapshot resolution](../../src/busconfig/export/snapshot.py) queries PostgreSQL and [file reads](../../src/busconfig/export/workbook.py) use POSIX flags. **Add** a shared export snapshot, delivery mapper and paired publication. D08. |
| Models | [Proposal validation](../../src/busconfig/models/compare.py), [client budgets](../../src/busconfig/models/client.py), [advice](../../src/busconfig/workflow/advice.py) | **Reuse** response checks. [Endpoint](../../src/busconfig/models/endpoint.py) pins loopback llama.cpp and tokenizer probes. Worker advice samples one packet. **Add** a separate provider interface, redaction, credential store and dispatch log. D10. |
| Host and UI | [Presentation](../../src/busconfig/ui/presentation.py), [routes](../../src/busconfig/ui/routes.py), [browser scenarios](../../tests/browser/) | **Reuse** guidance and interaction cases. FastAPI, Jinja sessions and HTTP mutations remain service-only. **Build** restricted windows, batched pipe calls and local screens. D01–02, D11. |
| Evaluation and delivery | [Isolated capture](../../evals/runners/acquire.py), [study](../../evals/runners/study.py), [fixed Mica catalog](../../evals/runners/references.py), [Linux recovery](../../src/busconfig/operations/recovery.py) | **Reuse as test patterns** only. **Add** isolated H comparison, a nine-system offline scorer and Windows upgrade drills. Keep gold, study code and Docker tooling outside the runtime. D00, D09, D12–13. |

## Verification contract

Run existing commands from the root in Python 3.12. Use disabled models and
temporary project directories. Set `BUSCONFIG_MODEL_MODE=disabled` in the shell.
Use a writable `UV_CACHE_DIR` for direct uv calls if needed.

```sh
python scripts/check_repo.py setup
python scripts/check_repo.py quick
python scripts/check_repo.py core
```

Use `quick` during iteration and `core` before code PRs. For documentation,
run `python scripts/check_repo.py docs`. After selective staging run
`python scripts/check_repo.py review` and the branch review from the
[workflow](../guides/contributing.md#review-and-hand-off).

**New tests.** Proposed Python test filenames below are relative to
`tests/desktop/` unless a full path is given. Create them with each phase
and run the relevant file, for example,
`uv run --frozen pytest -q tests/desktop/test_baseline.py`. Repeat the entire
portable group with `uv run --frozen pytest -q tests/desktop` after each
phase. Keep Windows-only checks under `desktop/tests/` with their own target
commands. [Current CI](../../.github/workflows/checks.yml) runs core on Linux
and includes the portable command from D00. D02 adds a supplemental Windows
Server check. Add the isolated scorer
tests with D13. Never count an empty group as a pass.

**Existing regressions.** Each linked test file is a repository-root selector
for `uv run --frozen pytest -q`. Run the affected ones as well as new tests.
Database-backed service tests need the [isolated test database](../operations/database.md).
Browser tests also need [Chromium](../operations/environment.md#configure-the-full-test-suite).
Follow the contributor guide for the full affected groups. Keep these services
out of the desktop test prerequisites.

## D00 Baseline and fixtures

1. **D00.1** Capture an unchanged-base receipt with commit, tool versions,
   discovery policy, budgets, snapshot IDs, decisions and report hashes.
   Run the commands below and compare fresh temporary outputs with
   [E01](../examples/m1/E01/) and the [paired smoke records](../../evals/reports/m1/).
   Use [the native demo](../guides/m1-demo.md) in fresh directories.
2. **D00.2** Add a synthetic renderer beside [demo.py](../../synthetic/renderers/demo.py)
   for a library, matching blank template, four order workbooks and a versioned
   fixture inventory. Include one valid order spanning 车身、底盘、电器、热管理、三电、上下客、饰件、上退电、通用
   with alternatives per system, a cross-system dependency and two devices
   sharing one function. Derive separate conflict and missing-condition cases.
   Give each system an expected positive and negative case.
   Keep expected results in tests, outside the input bundle.
3. **D00.3** Inventory eligible synthetic labeled families, label provenance,
   system counts, exposure to rule authors and ambiguity. Assign development,
   validation and reserved families before sizing any holdout. Record gaps
   even if there are zero eligible families. Add the portable CI check.

```sh
uv run --frozen python -m scripts.check_artifacts
uv run --frozen pytest -q tests/acceptance/test_m1_pipeline.py
```

**Tests.** In `test_baseline.py` render twice and compare normalized inventories,
source hashes and role counts. Reject duplicate family assignments, missing
systems and any reference file in the input directory. Recheck
[selection contracts](../../tests/unit/test_selection_contracts.py).

**Exit.** Account for every baseline difference. At the planning base the
artifact replay, E01 byte comparison and paired smoke comparison already
fail. Record exact differences and isolate service repair in its own change.
Unchanged failures block service release verification. They need not block
independent desktop work. A new or unexplained regression blocks progression.
The nine-system fixture and split checks must pass before using them.

## D01 Application and pipe contract

1. **D01.1** Define versioned Python request/result types for project,
   intake, knowledge, run/status/cancel, review, export and comparison.
   Start with health and one paged read. Define narrow interfaces for storage,
   file grants, clock, credentials and provider calls. Exercise them in memory.
2. **D01.2** Add a long-lived `python -m busconfig.desktop` worker. Reserve
   stdin/stdout for length-prefixed UTF-8 JSON frames. Negotiate protocol
   version, frame and batch limits before work. Include request ID, deadline,
   operation and typed payload. Mutations carry a durable idempotency key
   and applicable expected generation/revision. Return bounded error codes.
3. **D01.3** Document actual numeric limits and examples with the schema.
   Batch lists and page evidence by cursor. Cancel by run ID. Keep large
   files behind short-lived handles, diagnostics separate and sanitized.

**Tests.** In `test_protocol.py` start the real worker, exchange multiple
commands, fragment frames, exceed limits by one, send duplicate JSON keys,
unknown operations, truncated data and wrong versions. Test timeout, late
responses and EOF. Recheck [identity](../../tests/unit/test_identity_contracts.py).

**Exit.** One child serves successive valid requests with matching IDs.
Invalid input cannot mutate state. Fatal framing errors close the channel
cleanly. No listener, web server, database service or evaluation import
is needed to complete the exchange.

## D02 Windows host

1. **D02.1** Scaffold Tauri 2 and local WebView2 assets under `desktop/`.
   Pin toolchains and dependencies, commit lockfiles and document a clean
   build. Restrict each window to named commands. Deny remote navigation,
   arbitrary shell execution, raw filesystem access and direct network calls.
2. **D02.2** Start the D01 worker by trusted path with private pipes. Use
   the locked interpreter for development and the bundled one in D12.
   Check the handshake. Bound pending requests and drain diagnostics.
   Grant access only to files picked through the host. Revoke handles on
   project close. Supervise child exit, restart and parent termination.
3. **D02.3** Add a Windows test entry point under `desktop/tests/` and a
   status screen showing worker version, readiness and safe retry actions.
   Reconnect with a status query. Exercise the in-memory contract here
   and test recovery of durable D03 commands during D11.

**Tests.** Add shared wire cases to `test_protocol.py`. Run
`cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml` and the new
`powershell -NoProfile -File desktop/tests/host.ps1` on Windows. Exercise
Unicode and space-containing paths, timeout, dead child, rapid reopen,
unauthorized window calls and invalid or expired file grants.

**Exit.** Both target versions can start offline, read a page, recover a
killed child and close with zero orphan workers or application listeners.
Unprivileged windows cannot open a path or launch a command. Save OS,
WebView2 and build versions with results.

## D03 Project store and recovery

1. **D03.1** Implement Python-only SQLite writes, versioned migrations and
   foreign keys. Store project, releases, input generations, runs, revisions,
   evidence, reports, confirmations, events and export receipts. Enforce
   unique (revision, function) and membership in the bound catalog. Preserve
   old revisions. Reject a second writer and unknown newer schema.
2. **D03.2** Store immutable source bytes by digest with size checks, safe
   Windows staging, reopen verification and path containment. Persist verified
   files before referencing them in a transaction. Ignore incomplete staging
   on reopen. Detect missing or corrupted objects before use.
3. **D03.3** Journal each command key, input digest, stage and result. In one
   transaction compare expected state, commit the result and move pointers.
   Return the stored result on each matching retry and reject changed payloads.
   Record provider dispatch intent before network I/O. Treat an interrupted
   dispatch as uncertain and suppress automatic resend. Add a consistent
   SQLite backup plus an inventory
   of referenced files, restore to a fresh location and verify before switching.

**Tests.** In `test_store.py` use real temporary databases. Inject crashes
before and after publish, commit and reply. Race stale writes, replay commands,
corrupt files, simulate disk full and interrupt a migration. Port invariants
from [repository tests](../../tests/integration/test_revision_repository.py)
and [concurrency cases](../../tests/integration/test_concurrency.py).

**Exit.** Every restart yields the complete previous or next revision with
one matching event. No dangling committed links, duplicate selection or second
dispatch. Restored project digests and pointers match the original. Repeat
Windows filesystem failure cases in D12.

## D04 Library and order inputs

1. **D04.1** Add versioned input profiles for 车型配置、引脚定义、开关布局、逻辑表.
   For each input, pin role, source ID, business version, byte digest, layout and
   parser version. Capture original sheet/cell or paragraph spans and scope.
   Reject missing, duplicate, mismatched or unsupported roles before execution.
   Preserve incomplete readings as visible issues.
2. **D04.2** Add desktop library draft, validation and immutable publication.
   Map each function to one of the nine systems and each complete alternative
   to its exact revision, effective definition, citations and original ordinal.
   Preserve the source layout for D08. Derive supported comparison fields
   from the library, retaining unknowns for review. Do not require an engineer
   to fill the service attribute workbook. Keep the old compiler strict.
   Adapt validated desktop releases to the shared evidence accessors. Test
   that rule evaluation and source citations still work when the service's
   `CompiledKnowledgeSnapshot` type checks would otherwise skip them.
3. **D04.3** Extract a requirement ledger using only the four sources and
   pinned interpretation profile. Persist its digest before linking to the
   released catalog and aliases. Track unresolved mappings separately from
   absences. Bind all four sources and a published library to one generation.
   Replacing a binding starts a new generation and invalidates current actions.

**Tests.** In `test_intake.py` swap or shuffle the library while keeping
sources fixed. Check identical pre-link requirements and distinct bindings.
Exercise hidden or struck text, formula uncertainty, historical rows, malformed
archives, changed hashes, duplicate owners, missing files and unknown versus
false, zero, blank and not applicable. Recheck [parsers](../../tests/integration/test_xlsx_parser.py),
[DOCX](../../tests/integration/test_docx_parser.py), [compilation](../../tests/unit/test_knowledge_compiler.py)
and [generic identity](../../tests/unit/test_generic_identity.py).

**Exit.** A valid four-input order and a published nine-system library
reopen with identical pins and resolvable citations. Historical evidence
cannot become a current requirement. A library change cannot rewrite the
extraction. Missing critical evidence remains unresolved.

## D05 Experience

1. **D05.1** Implement create, edit, inspect, clone and retire operations.
   Record stable identity, version, scope and dates, triggering evidence,
   effect, exceptions, missing-evidence behavior, rationale and author.
   Reject order-specific answers and unsupported predicates.
2. **D05.2** Use one validation path for app edits and Excel batch import.
   Import only to a draft, report row and cell errors and export a round-trip
   workbook. Check library references and conflicts across active rules.
3. **D05.3** Run positive, counterexample, missing-evidence and regression
   cases on the exact draft and library. Bind receipts to both hashes.
   Let one engineer publish a passing version. Invalidate old receipts on
   edits. Pin the chosen version per run and retain prior releases.

**Tests.** In `test_experience.py` exercise all four test classes, an exception,
expired and conflicting rules, duplicate IDs, draft mutation after passing,
literal text resembling formulas and Excel reimport. Recheck
[rule evaluation](../../tests/unit/test_rules.py) and [authoring cells](../../tests/integration/test_authoring_cells.py).

**Exit.** Imported and edited drafts with the same meaning compile identically.
A failing or stale test blocks publication. Only the bound published rules
can affect a run. Restoring a prior binding preserves both versions.

## D06 Whole-order R0

1. **D06.1** Assemble an immutable run manifest with generation, four source
   pins, library, experience, mapping and reader versions, policy, search
   limits, validator and connection mode. Default to function discovery and
   disabled mode. Reuse `run_pipeline` where the validated inputs fit.
2. **D06.2** Trace each demand to the full released family and applicable
   experience. Keep evidence, rejected alternatives, missing candidates,
   dependencies, exclusions and budget exhaustion. Plan across all systems
   together. Check the complete proposal independently with `validate_order`.
   Surface conflicts, omissions and every unverified necessary condition.
3. **D06.3** Persist trace, preparation, plan, decision and bound report
   together. Freeze the first completed pre-review revision as R0 per run,
   including abstentions and blocked drafts. Expose progress, cancellation,
   evidence pages and coverage by system. A rerun gets a new run identity.
   Keep it separate from the content-derived ID in `write_draft`.

**Tests.** In `test_r0.py` exercise every D00 case, cross-system dependency
and exclusion, two instances, a truncated candidate set, forged planner
success, cancelled runs, duplicate requests and changed knowledge. Compare
system-level selections and abstentions with D00 expectations outside the
runtime from this first run onward. For shared code changes, replay the D00
service cases under the same pins. Compare choices, evidence and eligibility
against the unchanged base and explain every difference. Recheck
[retrieval](../../tests/unit/test_retrieval.py), [planner](../../tests/unit/test_planner.py)
and [independent validation](../../tests/unit/test_order_validation.py).

**Exit.** The complete fixture has an accounted outcome for every function
across all nine systems and zero model calls. Every choice resolves to one
eligible revision. Missing proof and conflicts prevent confirmation. Reopen
reproduces the same decisions and cited checks. Cancelled work cannot publish R0.

## D07 Review and confirmation

1. **D07.1** Rank hard conflicts, missing proof and possible omissions by
   severity and affected choices with a stable tie-break. Expose the cause,
   competing alternatives, source spans and affected dependency paths.
2. **D07.2** Support clarify, replace and clear with a reason and local actor.
   Preview by recomputing without writes. On submit recheck generation and
   parent, rerun the whole order and append a child with before/after choices,
   changed rules, checks and impact. Discard stale previews.
3. **D07.3** Allow self-confirmation only after fresh replay of the current
   revision, original pins, review chain, payload and eligible report. Bind
   Rn to a separate immutable confirmation receipt even for unchanged R0.
   Later edits clear current eligibility for delivery and retain earlier Rn.

**Tests.** In `test_review.py` confirm an unchanged order, correct a dependent
choice, race two edits and retry a lost reply. Attempt confirmation after
source replacement, forged verification, an open exclusion or a missing
necessary condition. Recheck [review service](../../tests/integration/test_review_service.py)
and [approval](../../tests/integration/test_review_approval.py) when extracting behavior.

**Exit.** Preview leaves the event count and state unchanged. The committed
impact matches fresh computation. All invalid confirmations fail even through
direct pipe calls. R0 remains byte-identical and each Rn can be reconstructed.

## D08 Workbook pair

1. **D08.1** Resolve a single currently confirmed Rn and verify report,
   selections and release. Prefill delivery cell D1 from pinned order fields,
   show the proposed title, accept a literal edit and retain the final title
   with the export request. Bind template identity and both outputs to it.
2. **D08.2** Build the audit workbook with all candidates and flags, evidence,
   unresolved items, coverage and run history. Build delivery from the bound
   library layout or matching blank template. Map stable function and revision
   keys to original rows. Reject incomplete, duplicate, extra, incompatible,
   preselected or ambiguous mappings and unmapped choices.
3. **D08.3** Stage both files in one new directory. Independently reopen them
   and reconcile every key and selection to Rn, row order to the source and
   D1 to the saved title. Check current revision again before publishing the
   directory as a unit. Journal its manifest and safely reconcile an interrupted
   publish by digest. Never overwrite an earlier pair.

**Tests.** In `test_exports.py` exercise both layout sources without H,
shuffled keys, missing rows, duplicate keys, long Unicode titles, formula-like
text, a changed Rn, tampering, file locks and a crash between writes. Recheck
[text encoding](../../tests/unit/test_export_text.py), [workbook export](../../tests/integration/test_workbook_export.py)
and [integrity](../../tests/integration/test_workbook_integrity.py).

**Exit.** Both reopened selection sets equal Rn exactly. Each audit candidate
has the correct flag. Delivery retains original order and the edited D1 after
restart. Any failure leaves no newly advertised pair or partial delivery.
Neither file contains H, comparison data or scores.

## D09 Independent comparison

1. **D09.1** Add a separate local comparison operation for already frozen
   results. Accept optional H through a distinct file grant and storage
   namespace. Validate the order, library version, function ownership and
   row keys before scoring. Do not reuse the service submission input for H.
2. **D09.2** Align by order, function and exact revision. Distinguish an
   explicit negative from an unlabeled blank. Quarantine ambiguous groups
   with reason and location. Report missed, extra and wrong-version choices
   separately for R0 against H and Rn against H. Export a separate comparison
   artifact. Never merge it into the D08 pair.
3. **D09.3** Exercise isolation with an instrumented reader and a synthetic
   marker in H. Deny access to H during extraction, retrieval, planning,
   model requests, review and delivery. Keep comparison code independent of
   `evals` and the blind study.

**Tests.** In `test_comparison.py` omit, add, replace and corrupt H. Include a
review that corrects one error and introduces another. Test duplicate keys,
multiple marks, blanks and incompatible versions. Use the isolation checks in
[the existing capture tests](../../tests/acceptance/test_evaluation_capture.py)
as a reference.

**Exit.** H changes only comparison outputs. Pin and compare R0, Rn, evidence
and reopened workbook contents before and after each case. No selection path
reads H. A bad reference blocks comparison only. Only R0 can feed D13 quality.

## D10 Model connections

1. **D10.1** Provide disabled, intranet and external modes with a replaceable
   OpenAI-compatible Chat Completions adapter. Pin one endpoint identity,
   mode, model, prompt, policy and limits per run. Store secrets in the OS
   credential store behind an interface. Keep only a reference in settings.
   No separate authorizer, signed policy import or per-order approval dialog.
2. **D10.2** Build a minimal allowlisted payload from locally permitted,
   redacted evidence. Reject raw text, files, paths, H and identifying fields.
   Disable ambient proxies and redirects. Validate schema, references and
   coverage of proposals locally. Keep reasons and timing in sanitized events.
   No model may bypass the independent checks or silently change networks.
3. **D10.3** Connect advice to the run before R0 freezes. Start with verified
   candidate comparisons as advice. Record intended and effective mode,
   dispatched count, fallback reason and uncertain outcomes. On refusal,
   timeout, invalid output, changed settings or interrupted dispatch, finish
   through the disabled path with visible status. Never retry a possibly
   billed call automatically.

**Tests.** In `test_providers.py` inject mock transports with captured payloads
for success, timeout, invalid JSON, invented evidence, oversize, redirect,
missing secret, forbidden fields, cancellation and crash after send. Assert
zero calls when disabled or redaction fails. Recheck [model contracts](../../tests/unit/test_model_contracts.py)
and [existing wire behavior](../../tests/integration/test_model_adapter.py).

**Exit.** No prohibited evidence reaches the provider. Credentials appear
only in the credential store and the selected connection's authentication
headers, never in project data, prompts, exports or diagnostics.
No unpinned destination receives traffic. Restart produces at most one billed
attempt per dispatch key and one decision. A failed provider yields the
same selections and blockers as the matched disabled run. Mocked results
establish behavior only.

## D11 Integrated workstation

1. **D11.1** Wire the D02 shell to project open/create/restore, library and
   experience draft, test, publish, four-input binding and connection settings.
   Display versions, source problems and which changes invalidate the run.
2. **D11.2** Connect start, progress, cancel, resume, nine-system coverage,
   ranked issues, candidate comparison and evidence navigation. Page long
   lists. Preserve context through keyboard navigation and reconnection.
   Render all untrusted content as inert text.
3. **D11.3** Connect reason entry, impact preview, commit and confirmation.
   Separate R0, working and confirmed views. Surface stale state and blockers.
   Offer D1 editing, pair export and isolated optional comparison. Keep
   buttons and pipe commands subject to the same business preconditions.

**Tests.** Add `test_workstation.py` for end-to-end pipe scenarios and
`powershell -NoProfile -File desktop/tests/workstation.ps1` for the real
WebView2 path. Exercise keyboard-only completion, scaling, long Chinese
evidence, hostile markup, reload during correction and failed export recovery.
Kill the child after a write but before its response. Reconnect, read
durable command status and verify that the UI shows one committed change.
Use [review](../../tests/browser/test_review_flow.py) and [export](../../tests/browser/test_export_flow.py)
scenarios for parity where applicable.

**Exit.** One engineer completes the D00 order offline from a clean project
without a CLI, database setup, H or external service. A conflicting order
cannot be confirmed from any view. Reopening the app restores the exact
revision and title. Capture sanitized screens and compare the reopened pair
with the stored Rn.

## D12 Offline delivery and rehearsal

1. **D12.1** Pin and bundle Tauri, local assets, Python runtime and wheels,
   required resources and offline WebView2 installation. Record build command,
   supported OS builds, versions, licenses and checksums. Exclude credentials,
   projects, evaluation data, dev servers and private inputs. Produce a local
   installer and a prior-version fixture for manual upgrade tests.
2. **D12.2** Quiesce work, use D03 backup, verify restore to a fresh location
   and migrate only after verification. On failure preserve the old project
   and reopen it with the compatible binary. Fail safely on an invalid backup,
   locked file or newer schema. Document recovery in `docs/operations/`.
3. **D12.3** Run the matrix below on clean Windows 10 and 11 x64 machines.
   Record machine specs, build and fixture hashes, repetitions, failures,
   startup, pipe round-trip and whole-order times, peak memory and recovery
   time. Report observed distributions with sample counts. Avoid performance
   claims without comparable target runs.

| Rehearsal on each OS | Required observation |
| --- | --- |
| Disconnect before clean install, no preinstalled Python or application services | Offline WebView2 provision, launch, D11 order and both workbooks succeed in Unicode paths |
| Kill the worker during import, selection, confirmation, mocked dispatch and paired export | Recovery yields the last committed state or one complete new result, with no orphan, duplicate decision, partial pair or repeated dispatch |
| Interrupt backup, migration and first start after upgrade | Original or verified restored project opens. Source, R0, Rn, event, export and release hashes reconcile. No silent downgrade |
| Restore a damaged backup and a valid backup separately | Damaged copy is refused without touching the live project. Valid copy replays the order and opens both workbooks |

**Tests.** Add portable backup failure cases in `test_recovery.py` and
`powershell -NoProfile -File desktop/tests/rehearsal.ps1` for disposable
Windows projects. Repeat D02 and D11 scripts on the installer build. Keep
Linux [release tests](../../tests/acceptance/test_restore.py) separate.

**Exit.** Every row passes on both targets for the same candidate. Store a
sanitized capability record, known gaps and rollback instructions. Missing
target evidence keeps capability open. Do not publish the installer.

## D13 Blind quality decision

1. **D13.1** Build the offline scorer under `evals/`. Use the D00 inventory
   to freeze family splits, eligibility, minimum sample sizes per system and
   mode, critical errors common to all platforms and platform-specific ones,
   scoring rules, fallback treatment and build pins **before unblinding**.
   Exclude any family exposed during development, tuning or experience
   authoring from blind use. If counts are inadequate, record the gaps and
   keep the decision open. Never promote the development fixtures to holdout.
2. **D13.2** Run each eligible order through the frozen runtime without H.
   Pair each experiment with the disabled baseline on identical orders,
   library, experience, budgets, eligibility and scorer. For changes within
   a mode also pair against the previous configuration of that mode. Freeze
   R0 receipts before the isolated scorer sees labels. Keep failed attempts,
   exclusions and fallback in the original mode's accounting. Real provider
   measurements require the configured target and authorized use. Never
   substitute mocks or an all-fallback run for provider measurements.
3. **D13.3** Report raw and comparable groups, TP, FP, FN, excluded counts
   by reason, failures, fallback counts and rates by mode and system. Count
   a wrong revision as FP and FN, a missed known positive as FN, an extra
   choice as FP. Quarantine blank, multiple, duplicate and incompatible
   reference groups. Trace every changed FP and FN to evidence and stage.
   Keep Rn corrections and Rn/H comparisons outside the quality numerator
   and denominator. Retain the first result and use fresh blind families
   after tuning.

**Tests.** Add `tests/acceptance/test_desktop_quality.py`. Run
`uv run --frozen pytest -q tests/acceptance/test_desktop_quality.py`.
Check hand-counted synthetic rows, exact thresholds and just-below cases,
a failing system hidden by a good aggregate, critical errors, leakage,
fallback, missing denominators and mismatched paired inputs. Follow the
[existing evaluation protocol](../evaluation-protocol.md) for evidence
discipline and preserve its frozen artifacts. Document the new runner's
reproduce command and checksums before collecting blind results.

**Exit.** Apply the [agreed gates](desktop.md#acceptance-evidence-still-needed)
to **pre-review R0 for each mode separately**. Compute micro precision
TP/(TP+FP) and recall TP/(TP+FN) from pooled counts. Require **≥95% and
≥90% overall**, respectively, and **≥90% and ≥80% in every system**.
One critical error fails acceptance. An unresolved critical group,
unknown or zero denominator, insufficient sample or missing mode cannot
pass. Report pass, fail or insufficient evidence with the reason for each
mode and system. No aggregate, repaired Rn or successful installation can
waive a failed gate.
