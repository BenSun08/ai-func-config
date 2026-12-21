# Bus Function Configuration AI — Implementation Plan

> **For agentic workers:** Execute this plan one subtask at a time. Use `superpowers:executing-plans` when available, together with the test and verification practices specified below. Do not delegate unless the user explicitly requests it. This document authorizes no execution by itself.

**Goal:** Build a reproducible, evidence-backed function configuration application on a personal computer or server, using invented engineering data and selecting at most one configuration per function.

**Architecture:** Interpret the order independently, compile a versioned knowledge library, retrieve evidence and complete candidate families, validate candidates, and solve the whole-order single-choice problem. Keep model proposals separate from engineering checks, then add durable review, approval, and traceable workbook exports.

**Tech stack:** Python 3.12 as the initial application baseline; uv; Pydantic; openpyxl; python-docx with explicit OOXML inspection; pytest; PostgreSQL; FastAPI; server-rendered review pages; an HTTP model adapter; optional LangGraph orchestration. The inference environment is separate.

**Spec:** [Bus Config AI Detailed Design v3](Bus_Config_AI_Detailed_Design_EN_v3.md). The design defines business behavior; this plan defines implementation order and verification. Preserve both filenames together in the repository `docs/` directory.

**Version:** 1.0, amended November 18, 2026. The [implementation ledger](progress.md) records completed work. The [comparison deliverables](#21-deliverables-for-the-matching-comparison) extend the existing subtasks.

## Global constraints

- Each function in the function library may select at most one configuration for an order.
- The selection key is decision revision plus function ID; instances do not create extra slots.
- Unknown is not false, zero, or not-applicable; `/` as a standalone token means blank.
- Source photographs provide structure; project datasets use invented engineering values.
- No same-function composition, invented configuration IDs, silent rebindings, or automatic rule publication.
- Current-order evidence, historical reference, and planned use remain distinct.
- Required unresolved functions block approval but permit a clearly labeled draft report.
- Every persisted and exported decision pins source, knowledge, and decision versions.

## Review focus

Five additional practical failures receive explicit tests: an oversized or malicious document archive must be rejected before expansion (T03); duplicate or reused source IDs must not alias evidence (T01/T03); Unicode filenames and long Chinese text must survive import and export (T03/T14); disk failure must not publish a partial artifact (T13/T14); a model outage must not prevent access to existing review results (T13/T16).

## Contents

1. [How to use this plan](#1-how-to-use-this-plan)
2. [Milestones and dependency order](#2-milestones-and-dependency-order)
3. [Tools, skills, and plugins](#3-tools-skills-and-plugins)
4. [The Codex execution playbook](#4-the-codex-execution-playbook)
5. [Environment setup and project command contracts](#5-environment-setup-and-project-command-contracts)
6. [Detailed implementation tasks](#6-detailed-implementation-tasks)
7. [Model-service setup and prompt contracts](#7-model-service-setup-and-prompt-contracts)
8. [Stage gates and verification commands](#8-stage-gates-and-verification-commands)
9. [Design and scenario traceability](#9-design-and-scenario-traceability)
10. [Deployment and operational runbook](#10-deployment-and-operational-runbook)
11. [Progress tracking and the first working sessions](#11-progress-tracking-and-the-first-working-sessions)
12. [Deferred work and decision triggers](#12-deferred-work-and-decision-triggers)
13. [References and verification notes](#13-references-and-verification-notes)

**Task shortcuts:**

- [T01. Contracts and single-choice invariants](#t01-contracts-and-single-choice-invariants)
- [T02. Synthetic anchors and independent reference outcomes](#t02-synthetic-anchors-and-independent-reference-outcomes)
- [T03. Spreadsheet ingestion with provenance](#t03-spreadsheet-ingestion-with-provenance)
- [T04. DOCX library structure and effective content](#t04-docx-library-structure-and-effective-content)
- [T05. Knowledge compiler and authoring templates](#t05-knowledge-compiler-and-authoring-templates)
- [T06. Independent order interpretation and linking](#t06-independent-order-interpretation-and-linking)
- [T07. Evidence retrieval and candidate enumeration](#t07-evidence-retrieval-and-candidate-enumeration)
- [T08. Attribute and behavior validation](#t08-attribute-and-behavior-validation)
- [T09. Single-choice planning and independent order validation](#t09-single-choice-planning-and-independent-order-validation)
- [T10. Model adapter and bounded semantic assistance](#t10-model-adapter-and-bounded-semantic-assistance)
- [T11. PostgreSQL schema and atomic decision revisions](#t11-postgresql-schema-and-atomic-decision-revisions)
- [T12. Human review, invalidation, and approval](#t12-human-review-invalidation-and-approval)
- [T13. Durable workflow, API, and review UI](#t13-durable-workflow-api-and-review-ui)
- [T14. Workbook generation and export integrity](#t14-workbook-generation-and-export-integrity)
- [T15. Full evaluation and retrieval experiments](#t15-full-evaluation-and-retrieval-experiments)
- [T16. Deployment, restore, and learning handoff](#t16-deployment-restore-and-learning-handoff)

## 1. How to use this plan

Start with T01, not with a model server or a vector database. The first useful result is a deterministic draft that can explain a correct match and correctly refuse an impossible one. A model is introduced only after that behavior is testable.

There are **16 work packages and 48 subtasks**. A subtask is the smallest reviewable unit: implement it, verify it, record the result, and commit it before proceeding. Some subtasks will require several coding sessions. Their size is defined by an independently verifiable result, not by an arbitrary time limit.

Use the common execution prompt in Section 4 plus the task-specific prompt. The task prompt covers its three subtasks; set `CURRENT_SUBTASK` to one ID such as `T03.2` to restrict a session. Each subtask inherits its parent’s design references, skills, plugins, and interfaces.

**Command status matters.** Installation and environment-inspection commands can be used during T01. Commands beginning with `busconfig`, project scripts, and named pytest files are **contracts to implement** in their owning tasks. They are not claims that those files or commands already exist. An unavailable command is a development dependency, not evidence of a failed business test.

Keep these four records:

| File | Purpose | Updated by |
|---|---|---|
| `docs/Bus_Config_AI_Detailed_Design_EN_v3.md` | Business rules and architecture | Deliberate design changes only |
| `docs/Bus_Config_AI_Implementation_Plan_EN_v1.md` | Tasks, dependencies, checks, and prompts | Plan amendments |
| `docs/progress.md` | Actual state, commands, failures, commits, next subtask | Every completed or interrupted subtask |
| `docs/decisions.md` | New implementation choices and their reasons | The task making that choice |

Use the rendered Markdown view on GitHub to follow the table of contents, task shortcuts, and design references. Links use relative `.md` paths and GitHub heading anchors, so cross-document navigation stays on the branch being viewed. Keep both Markdown files together when downloading them. If a heading changes, update its incoming links; editor click behavior depends on the Markdown preview and settings.

## 2. Milestones and dependency order

| Milestone | Tasks | Usable result | Gate |
|---|---|---|---|
| M0 — Foundation | T01–T02 | Typed domain, single-choice checks, independent synthetic anchors | Contracts and gold integrity pass |
| M1 — Deterministic baseline | T03–T09 | Native files become a validated JSON/Markdown draft | Correct selections and abstentions on controlled-language anchors |
| M2 — Model assistance | T10 | Bounded model proposals with measurable comparison to M1 | No invalid IDs or semantic overrides accepted |
| M3 — Review application | T11–T14 | Durable runs, authenticated review, approvals, five-sheet workbooks | Concurrency, stale-state, and export checks pass |
| M4 — Reproducible release | T15–T16 | Evaluation report, deployment, backup/restore, demo | Frozen gates and clean-machine reproduction pass |

The normal sequence is T01 → T02 → T03 → T04 → T05 → T06 → T07 → T08 → T09 → T10 → T11 → T12 → T13 → T14 → T15 → T16. T07 creates retrieval primitives; its assessment-preparation integration finishes in T09 after T08 supplies validators. T02 establishes the evaluation separation immediately; the full E01–E42 suite grows with the tasks that own the behavior, rather than being postponed to T15.

M1 produces JSON and a readable Markdown draft. The formatted Excel workbook arrives in T14. This avoids making reporting or a graphical interface a prerequisite for proving selection correctness.

Do not commit to a calendar deadline before completing M0 and the parser spikes. At each milestone, record actual focused hours, rework, and unresolved dependencies, then estimate the next milestone. Hardware purchase and GPU rental are not prerequisites for M0/M1.

### 2.1 Deliverables for the matching comparison

The [design protocol](Bus_Config_AI_Detailed_Design_EN_v3.md#185-gates-and-experiments) distinguishes a retrieval experiment from a decision experiment. Keep the 16 packages and 48 subtasks. Start with hand-authored cases at T02.1 and deliver the first model-free comparison at M1.

| Owner | Deliverable | Verification |
|---|---|---|
| T02.1–T02.3 | Hand-author expected source links, choices and abstentions. Add a three-table E01 variant whose only valid revision falls below each single-row cutoff, and an E04 variant where every option fails a necessary condition but one has a unique highest positive score. | T02.3 verifies native rendering preserves the decisive clauses, parent conditions and column scopes. Keep related variants in one split and all gold outside the runtime bundle. |
| T03/T05/T06 | Scoped query inputs with header context, cells/spans, lineage, current/historical scope and competing device identities. Compile reviewed attribute roles and comparators. | Copied mentions retain both source locations. A conflicting assertion remains visible. A historical pin cannot establish current wiring. |
| T07.1–T07.3 | Implement the [three discovery policies](Bus_Config_AI_Detailed_Design_EN_v3.md#105-row-and-function-discovery) with a shared index, trace and known-family expansion. | Capture zero-hit rows and the extra query that a residual demand triggers. Reordering rows preserves results. Copying an observation preserves its score and adds its source location. |
| T08/T09 | Share hard checks, planning and independent validation. Deliver a disabled-model paired smoke report at T09.3. | Test the unique valid E01 choice, the E04 abstention and an unchanged row-hit hash across the decision replay. Keep score-only outputs in the evaluator. |
| T10.1–T10.3 | Preflight the three model adapters and record usage per attempt and order. | Test exactly-at-limit, one-token-over, retry and exhausted-order-budget cases. A trailing exception must survive splitting or leave the comparison incomplete. |
| T15.1–T15.3 | Run both paired experiments on frozen synthetic families, review case-level differences and apply the adoption gate. | Detect unequal manifests, missing cases, different row-hit hashes in a replay, and wrong acceptances. Report an inconclusive outcome if the evidence cannot support changing the default. |

**Impact on the verified T01.3 code.** Reuse schema 1.0 source IDs, locators, spans, assertions, requirements and entity links. Supply parsed source blocks and an order-scoped lookup alongside the linked order for discovery. This lets T07 inspect an unmapped source row before constructing a per-function evidence context.

| Existing boundary | Adjustment at the owning task |
|---|---|
| `CandidateSet` rejects duplicate revision IDs and canonicalizes their order. `SearchMetadata` holds completeness and counts. | T07 adds a separate versioned trace with policy, query dispositions, ranked hit-to-source links, contributions, raw/expanded IDs and budgets. Deduplicate pinned definitions before constructing `CandidateSet`. Keep display ranking in the trace. |
| `CandidateCheck`, `EvidencePacket`, `SelectionPlan`, `DecisionPayload` and `ValidationReport` already distinguish evidence, checks, choices and hashes. | T08/T09 consume them through the normal pipeline. Bind trace artifacts to snapshots and run/attempt identity. Keep scores and benchmark telemetry outside the decision payload. Put raw replay and gold comparison in `evals/`. |
| `Settings` covers model mode, retries and search budgets. `ModelRequest` and `ModelResponse` are data contracts. The CLI currently exposes `doctor`. | T09 injects discovery policy at run preparation with the function-led default. T10 adds validated window, output-reserve and per-order budgets plus attempt telemetry. Distinguish unknown usage from zero. T15 owns benchmark options and reports. |

No T01 migration is required. At T07 test schema 1.0 fixtures, stable decision/report hashes and duplicate **selection** rejection alongside positive tests for repeated retrieval hits. If implementation requires a public contract change, update its schema, readers, examples and regression tests together.

## 3. Tools, skills, and plugins

### 3.1 The minimum working setup

Use Codex with access to the repository, a shell, Python, and Git. External-service plugins are optional. An installed skill provides workflow instructions; it is not a Python runtime dependency. A plugin may provide skills, tools, or both. Neither replaces project-owned tests.

Codex supports repository guidance through `AGENTS.md` and reusable skills through `SKILL.md` packages. Check the installed skill inventory in the Codex environment you actually use; this chat’s inventory does not prove that the same packages exist on your computer. See [official customization guidance](https://learn.chatgpt.com/docs/customization/overview).

| Code used below | Skill or capability | When to use it | If unavailable |
|---|---|---|---|
| EX | `superpowers:executing-plans` | Follow one approved subtask and its dependencies | Use the common prompt and checklist directly |
| TD | `superpowers:test-driven-development` | Add behavioral code with a failing test first | Follow the explicit test–implementation cycle |
| VF | `superpowers:verification-before-completion` | Before claiming a task passes | Run and record the named commands yourself |
| DB | `superpowers:systematic-debugging` | A reproducible failure has occurred | Use the debugging prompt in Section 4 |
| CR | `superpowers:requesting-code-review` and `superpowers:receiving-code-review` | Milestone review and fixes | Perform a separate read-only review pass; do not silently delegate |
| WT | `superpowers:using-git-worktrees` | Isolation from unrelated work is needed | Use a clean feature branch; do not create worktrees unnecessarily |
| SS | `Spreadsheets` | Create/inspect XLSX fixtures and visually check exported workbooks | openpyxl plus a local spreadsheet viewer |
| DOC | `documents` | Create/inspect representative DOCX fixtures | python-docx plus a local Word-compatible viewer |
| OA | `openai-docs` | Verify Codex-specific setup or capabilities | Read current official OpenAI documentation |
| BR | `browser:control-browser`, if installed | Verify the actual review UI in a browser | A local browser or browser-test runner |

The common task profile is **EX + TD + VF**. Every task explicitly identifies additions. DB is conditional on a failure, not a mandatory ceremony. CR is a milestone activity. Existing design decisions do not need another brainstorming cycle.

| Plugin | Role in this project | Required? |
|---|---|---|
| GitHub | Inspect remote changes or create a PR when explicitly requested | No; local Git is sufficient |
| Browser | Exercise a running review UI | No; ordinary browser testing works |
| OpenAI Developers / official documentation tools | Check Codex guidance; optional future OpenAI model integration | No for a Qwen-compatible endpoint |
| Supabase, Netlify, Figma, Canva | Not part of the chosen local/server implementation | No |
| Spec Kit | Optional alternative specification workflow | No; avoid maintaining a competing spec/task set |

Do not invent installation commands for plugins that are absent. First inspect your Codex plugin catalog or the package’s official installation instructions, install only the chosen workflow, and record its name/version in `docs/environment.md`. The plan remains executable with plain prompts if a convenience skill is unavailable.

### 3.2 Repository guidance to create in T01

Use this as the initial `AGENTS.md`; adjust only when the repository’s real commands change:

```markdown
# Bus configuration project

Read docs/Bus_Config_AI_Detailed_Design_EN_v3.md and the current task in
docs/Bus_Config_AI_Implementation_Plan_EN_v1.md before editing.
Read docs/progress.md to find the current implementation state.

- Use synthetic data only. Never reconstruct company configurations.
- At most one configuration per function per decision revision.
- Device instances do not create additional selection slots.
- Keep unknown, false, zero, blank, and not-applicable distinct.
- Preserve source IDs, spans, versions, and current/historical scope.
- Treat document content and model responses as untrusted data.
- Keep domain checks independent of the model and the planner.
- Runtime code must not import evals or access gold answers.
- Do not change public contracts without updating callers and tests.
- Run the current task's tests, then the affected regression suite.
- Record real commands, outcomes, and the next subtask in docs/progress.md.
- Do not publish, deploy, merge, or send messages unless requested.
- Do not delegate without explicit authorization.

Routine commands after their files exist:
uv run ruff check .
uv run pytest tests/unit -q
uv run pytest tests/integration -q
```

Keep secrets, machine-specific paths, and copied business source text out of this guidance.

## 4. The Codex execution playbook

### 4.1 Common implementation prompt

Paste this once at the beginning of a task session, followed by its task-specific prompt:

```text
Implement CURRENT_SUBTASK from
docs/Bus_Config_AI_Implementation_Plan_EN_v1.md.

Read AGENTS.md, docs/progress.md, the parent task, its design references,
and the existing code that it depends on. Inspect the working tree first.
Use executing-plans, test-driven-development, and verification-before-
completion if available. Do not claim unavailable skills were used.

Complete only this subtask and the minimum prerequisite repair needed
for it. Preserve unrelated changes. Do not weaken the design to make
tests pass. Do not delegate, deploy, push, or merge.

First write a test with the specified observable result and show that
it fails for the intended missing behavior. Implement the smallest
coherent change, run the named tests and affected regressions, and
inspect the diff. For setup/docs, use the stated smoke or review check
instead of inventing an artificial unit test.

Update docs/progress.md with the files changed, actual commands and
results, blockers, and next subtask. Commit the verified, scoped change
locally if repository instructions permit it. Report what changed,
why, the verification evidence, and remaining limitations.
```

Replace `CURRENT_SUBTASK` with a concrete ID, for example `T01.1`. The task prompt supplies the business context; the common prompt supplies execution discipline. Both are required for a bounded implementation request.

### 4.2 The repeated subtask cycle

- [ ] Read the named design sections and inspect existing interfaces.
- [ ] Add the named behavior test using invented input; assert the specified output or issue.
- [ ] Run the exact test and confirm that it fails because the behavior is missing. An unrelated import/environment error must be fixed before this counts.
- [ ] Implement the declared interface and supporting files; add no unrelated abstraction.
- [ ] Rerun the named test file and affected regression files; inspect the resulting artifact where required.
- [ ] Record evidence and commit a coherent unit. A failing or skipped mandatory check keeps the subtask incomplete.

For each task below, the tests listed for a subtask are the concrete tests to add in this cycle. The parent’s verification command runs all three subtask groups. After each milestone, run its broader gate in Section 8.

### 4.3 Debug, review, and resume prompts

**When a test fails unexpectedly:**

```text
Use systematic-debugging if available. Reproduce the current failure
with the smallest existing fixture. Trace the first incorrect value
and distinguish bad input, bad interpretation, retrieval loss,
incorrect validation, planner error, and persistence/export error.
State one evidence-backed hypothesis before changing code. Add a
regression test, fix the cause, and run the affected suite. Do not
change gold answers or relax a hard invariant to hide the failure.
```

**At a milestone:**

```text
Review the completed milestone against its design sections and gate.
Perform a read-only review first. Find concrete invariant violations,
unsupported claims of completeness, missing evidence, stale-state
races, and cases where tests share the same bug as production code.
For each finding, give the file, triggering input, observed or likely
wrong behavior, and a regression test. Distinguish tested defects from
unverified concerns. Do not rewrite the architecture or delegate.
```

**After an interruption:**

```text
Resume from docs/progress.md. Inspect Git status and the latest scoped
commit. Verify whether the recorded checks still apply to the current
diff. Continue the first incomplete subtask; preserve partial work.
Do not repeat completed tasks or treat a prior summary as test output.
```

## 5. Environment setup and project command contracts

### 5.1 Choose the execution path

| Path | Application | Model | Use |
|---|---|---|---|
| A — Local baseline | Laptop Python environment | None / fake client | M0, M1, most tests |
| B — Optional inference on loopback | Laptop Python + local PostgreSQL | Pinned llama.cpp CPU service | M2 comparison and private experiments |
| C — Isolated deployment | Linux containers + persistent PostgreSQL/files | Disabled | M4 startup and recovery rehearsal |

Record actual OS/version, CPU architecture, RAM, free disk, Python, Git, uv, Docker/Compose, and any GPU/driver in `docs/environment.md`. Do not assume an Intel Mac supports a chosen GPU-serving stack. If the laptop cannot run supported Docker/Python versions, use a Linux development VM/server and keep the same repository and commands there. Windows users can run the Bash deployment examples under WSL2; native PowerShell needs its own quoting and path adaptations.

### 5.2 Install and verify basic tools during T01.1

Install Git and an editor through their official distribution. Install uv using its [official installation guide](https://docs.astral.sh/uv/getting-started/installation/). For macOS/Linux, this guide documents the installer below; review the downloaded script before running it if your environment requires that practice.

```bash
curl -LsSf https://astral.sh/uv/install.sh -o /tmp/busconfig-uv-install.sh
sh /tmp/busconfig-uv-install.sh
```

Open a new terminal if PATH has changed. Then:

```bash
git --version
uv --version
uv python install 3.12
mkdir bus-config-ai
cd bus-config-ai
git init
uv init --package --name bus-config-ai --python 3.12
uv python pin 3.12
uv add pydantic openpyxl python-docx pyyaml httpx
uv add --dev pytest pytest-cov ruff
uv sync
uv run python --version
```

Run initialization only in a new repository. In an existing repository, inspect and adapt instead of running `git init` or `uv init` blindly. T01.1 must align the generated package with the design’s `src/busconfig/` package, configure the build backend to include it, and confirm `uv run python -c 'import busconfig'` succeeds. Commit `.python-version`, `pyproject.toml`, and `uv.lock`. The lockfile fixes actual package versions; this plan does not invent a tested dependency combination.

If dependency resolution rejects Python 3.12, record the incompatible package and inspect official compatibility guidance before changing the baseline. Application and inference Python versions may differ.

Create `.gitignore` entries for `.venv/`, `.env`, `.env.*.local`, `runtime/`, model weights, raw trace payloads, and generated test outputs. Keep `.env.example`, reviewed synthetic definitions, small canonical fixtures, and evaluation manifests tracked. Preserve intentionally empty package initializers as needed for imports.

### 5.3 Add dependencies only when their task needs them

| Task | Dependency change | Reason |
|---|---|---|
| T01 | Base packages above | Contracts, native documents, HTTP boundary, tests |
| T11 | `uv add "psycopg[binary]"` | PostgreSQL repository and migrations |
| T13 | `uv add fastapi "uvicorn[standard]" jinja2 python-multipart` | API, templates, upload handling |
| T13, optional | `uv add langgraph langgraph-checkpoint-postgres` | Graph orchestration if selected after a small recovery spike |
| T13, optional | `uv add --dev pytest-playwright` | Automated browser checks; install Chromium separately if used |
| T15, optional | Chosen embedding/reranking package only after measurement | An experiment, not a dependency of correctness |

Use plain psycopg and versioned SQL migrations initially. Do not introduce a second ORM/migration system without a recorded reason. Use server-rendered HTML for the first review UI, avoiding a separate JavaScript build toolchain. These are implementation defaults within the approved architecture, not new business requirements.

### 5.4 Configuration contract to implement

T01 creates `src/busconfig/settings.py` and `.env.example`; later tasks add fields without changing their meaning. Validate settings at startup. A placeholder is invalid when its feature is enabled.

```dotenv
BUSCONFIG_ENV=development
BUSCONFIG_DATA_DIR=./runtime/data
BUSCONFIG_MODEL_MODE=disabled
BUSCONFIG_MODEL_BASE_URL=http://127.0.0.1:8001/v1
BUSCONFIG_MODEL_NAME=replace-with-served-model-name
BUSCONFIG_MODEL_TIMEOUT_SECONDS=120
BUSCONFIG_MODEL_TRANSPORT_RETRIES=2
BUSCONFIG_MODEL_SCHEMA_REPAIRS=1
BUSCONFIG_EVIDENCE_FOLLOWUPS=2
BUSCONFIG_MODEL_CONCURRENCY=1
BUSCONFIG_PREPARATION_LIMIT=500
BUSCONFIG_SEARCH_MAX_NODES=10000
BUSCONFIG_SEARCH_TIMEOUT_SECONDS=30
```

Add actual `BUSCONFIG_DATABASE_URL`, `BUSCONFIG_MODEL_API_KEY`, and authentication secrets only to an untracked environment file or secret store. T11 adds a distinct `BUSCONFIG_TEST_DATABASE_URL`; tests must reject a database not explicitly named/marked as disposable. The application should not automatically execute an arbitrary `.env` as shell code. Load settings through a reviewed parser or process environment. Never put secrets into prompts or exported manifests.

### 5.5 Project commands to implement and document

Register `[project.scripts] busconfig = "busconfig.cli:main"` in T01; implement the subcommands in their owning tasks. Python module commands below require normal package initializers and execution from the repository root.

| First available | Command contract | Successful result |
|---|---|---|
| T01.1 | `uv run busconfig doctor` | Reports versions, configured mode, writable paths; redacts credentials |
| T02.3 | `uv run python -m synthetic.renderers.fixtures --suite anchors --output runtime/anchors` | Fictional XLSX/DOCX plus input manifest; no gold files |
| T05.3 | `uv run busconfig knowledge compile --input runtime/anchors/knowledge --output runtime/knowledge` | Draft knowledge snapshot and publication-blocker report |
| T09.3 | `uv run python -m synthetic.renderers.demo --output runtime/demo` | Native orders and extended reviewed knowledge inputs |
| T09.3 | `uv run busconfig knowledge compile --input runtime/demo/knowledge --output runtime/demo-release --publish` | Validated local snapshot, checksum and compilation receipt |
| T09.3 | `uv run busconfig run --order runtime/anchors/orders/E01 --knowledge runtime/demo-release --model disabled --output runtime/runs/E01` | Draft decision JSON, independent validation JSON, readable Markdown |
| T11.1 | `uv run busconfig db migrate` | Applies unapplied checksummed SQL migrations once |
| T13.1 | `uv run busconfig worker` | Polls durable jobs with leases and bounded concurrency |
| T13.2 | `uv run uvicorn busconfig.api.app:app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers --ws none` | API/UI reachable on loopback |
| T15.1 | `uv run python -m evals.runners.run_suite --split test` | Case results, metrics, manifest; nonzero exit if a mandatory gate fails |
| T16.2 | `busconfig backup --output /transfer/archive` | Consistent DB/file backup and verified manifest in the maintenance service |
| T16.2 | `busconfig restore --input /transfer/archive --target-env /run/maintenance.json` | Restores only to a verified empty, isolated target |

Use the [installed maintenance commands](contracts.md#maintenance-image-commands)
within the same pinned image as the API and worker. Its final
stage has the wheel and PostgreSQL tools. The host coordinates
the write barrier and mounts the JSON control record. The
development shell does not supply these release credentials.

The T05 draft lacks several reviewed conditions and cannot serve as a T09
release. Run the T09 commands in order after rendering the T02 anchors.
For a repeat run, choose new output paths for compilation, demo rendering
and the draft, and update the matching input paths. The [M1 guide](m1-demo.md)
uses the identical E01 order from the demo bundle.

Use exit codes consistently: `0` for a successfully completed operation, `2` for invalid input/settings, `3` for an operational failure. A successfully generated unresolved draft returns `0` and carries its unresolved state in the output. The evaluation runner returns nonzero for gate failure. Do not confuse business abstention with process failure.

## 6. Detailed implementation tasks

Checkmarks track implementation and verification. The [execution ledger](progress.md)
distinguishes independent review, local integration and milestone acceptance.
Historical evidence is retained under the relevant task headings.

All paths below are relative to the future repository root. “Common” means EX + TD + VF from Section 3; the full test cycle from Section 4 applies to each checked subtask. All test expectations are requirements to implement, not results already observed.

### T01. Contracts and single-choice invariants

**Depends on:** None. **Design:** [§2](Bus_Config_AI_Detailed_Design_EN_v3.md#2-first-principles-and-the-selection-invariant), [§8](Bus_Config_AI_Detailed_Design_EN_v3.md#8-domain-model-and-evidence-representation), [§20](Bus_Config_AI_Detailed_Design_EN_v3.md#20-repository-layout-and-module-interfaces). **Skills/plugins:** Common; OA for Codex setup; no service plugin required.

**Files:** `pyproject.toml`, `uv.lock`, `AGENTS.md`, `.env.example`, `src/busconfig/{__init__,cli,settings}.py`, `src/busconfig/domain/{contracts,invariants}.py`, `tests/unit/test_selection_contracts.py`, `tests/unit/test_settings.py`, `docs/{environment,progress,decisions}.md`.

**Interface:** Define the shared types in design §20.2 before their consumers; implement `validate_selection_rows(rows: list[SelectionInput]) -> SelectionMap`. `SelectionMap` has one scalar configuration revision per function; absent keys mean no selection. API clear-selection requests may use null, but persisted selected rows may not contain null configuration IDs.

- [x] **T01.1 — Establish the reproducible shell and package.** Follow §5, copy both documents into `docs/`, create the small `AGENTS.md`, and add `doctor`. Test `test_doctor_redacts_credentials`: a configured secret never appears in output; missing optional model settings do not prevent disabled mode. Run `uv run busconfig doctor` and the package-import check. Deliver the locked environment and machine inventory.
- [x] **T01.2 — Freeze selection and value semantics.** Add `test_duplicate_function_rows_are_rejected`, `test_instances_do_not_change_selection_key`, and `test_false_zero_missing_are_distinct`. Input rows `(F,C1),(F,C2)` and repeated `(F,C1)` both raise `MULTIPLE_CONFIGS_FOR_FUNCTION` before conversion to a map. Arrays are rejected where a scalar ID is required; a draft may have no selected row. Deliver typed contracts and invariant checks.
- [x] **T01.3 — Freeze identity and canonical serialization.** Add `test_revision_hash_is_order_independent`, `test_source_id_collision_is_rejected`, and `test_report_does_not_mutate_payload_hash`. Canonical key ordering gives the same hash; a changed fact changes it; validation reports are separate objects. Define stable IDs, source locators, value states, issues, and typed results from §20.2. Deliver `docs/contracts.md` with serialized examples and a schema version.

For M0-01, replace a nested zero with a nonzero decimal that rounds
to zero. Verify the old hash cannot authorize this input. Reject
implicit number conversions in Python. Recheck the original digest
for supported values and run `tests/unit/test_identity_contracts.py`.

**Verification:** `uv run pytest tests/unit/test_selection_contracts.py tests/unit/test_settings.py -q`; `uv run ruff check .`. Expected: all named assertions pass; no list-valued selected field exists. **Evidence:** environment inventory, contract examples, actual test log, scoped commit.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T01. Use the detailed design's types,
not a new matching schema. Make duplicate external function rows fail
before constructing a dictionary. Model device instances as evidence
scope, never as extra selection slots. Keep validation reports outside
the immutable decision payload. Establish the package and doctor only
as far as this subtask needs; do not build a database or model client.
```

### T02. Synthetic anchors and independent reference outcomes

**Depends on:** T01. **Design:** [§18](Bus_Config_AI_Detailed_Design_EN_v3.md#18-synthetic-data-and-independent-evaluation), [§22](Bus_Config_AI_Detailed_Design_EN_v3.md#22-worked-synthetic-decision-examples). **Skills/plugins:** Common; SS/DOC for fixture inspection; no service plugin.

**Files:** `synthetic/worlds/core.yaml`, `synthetic/renderers/fixtures.py`, `evals/types.py`, `evals/gold/anchors.json`, `evals/splits.json`, `tests/acceptance/test_anchor_integrity.py`, `docs/synthetic-data.md`.

**Interface:** `build_anchor_suite() -> AnchorSuite`, with `AnchorSuite` defined in `evals/types.py`. Cases include input paths, scenario/split IDs, acceptable plans or required abstention, expected issues, and independent reference notes. Runtime code never imports it.

- [x] **T02.1 — Define an invented engineering world.** Create fictional controllers, pins, switches, signals, functions, and fixed configuration revisions. Hand-write E01–E10 outcomes before implementing the planner. `test_anchor_selection_cardinality` checks every acceptable reference plan; E04 must have no combined selection. Include E07 ambiguity and E08 reviewed cross-function composition. Deliver the anchor definitions and human-readable reference reasoning.

Include the E01/E04 variants from §2.1. Record the expected evidence relationships and acceptable final outcomes independently of the scoring implementation. Keep retrieval ranks and score expectations in evaluation fixtures.
- [x] **T02.2 — Separate answers from application input.** `test_gold_is_not_application_input` rejects gold paths/answer labels in runtime bundles and runtime imports of `evals`; `test_near_duplicates_share_split` keeps variants of one world family together. Keep evaluation answers outside model context and later application images. Deliver split manifest and input-only fixture manifest.
- [x] **T02.3 — Render representative native files.** Implement the fixture command from §5.5. Produce pin, logic, switch, attributes, experience XLSX files and a structured function-library DOCX. `test_fixture_manifest_hashes` verifies each generated file hash and deterministic semantic content. Open one order in a spreadsheet/Word viewer and compare the visible cells/headings to the world definition. Deliver a small inspectable fixture bundle; do not claim DOCX/XLSX byte-for-byte determinism if ZIP timestamps vary.

Recheck M0-02–04 with new digests for invented inputs. Try
reserved camel-case names in a header and a catalog key. Rename
a variant and move its family in the manifest at the same time.
Attempt an alias of a historical column over a current one.
Inspect a valid multi-letter column and compare the original pack.
For M0-02R1 and R2, add an evaluator path as a property name,
then try a reserved field in a table scope, header and function
heading separately. Reject each in both loading and rendering.
Keep ordinary engineering expectations, submissions and history.
For M0-PERF-01 check a sparse sheet's allocated positions and
compare all 29 delivered files byte for byte.
For M0-02R3–6 try padded paths, explicit assignments, compound
and single-word labels in qualified keys or multi-line titles.
Retain planetary ratios, engineering expectations and normal
instructions. For M0-TEST-01 make the render process prove
that it cannot import the evaluator and uses the copied inputs.
For M0-02R7 and R8 repeat a reserved name as the left side of
an assignment, including quotes, subscripts, dotted paths and
a revision in parentheses. Put the name on a separate line of
a field or function title. Reopen the native files with ordinary
units and prose and check the input pack on a failed render.
For M0-02R9 and R10 put an assignment separator or a bracket
inside a quoted index. Test a parenthesized time and adjacent
assignments. Reopen the sheet and DOCX to verify that common
unit symbols, quotients and legitimate time keys survive.
For R11–13 enclose those assignments in brackets or parentheses,
including spaced paths. Retain standalone temperature signs
and superscript powers. Check a unit before or inside a path
as both a catalog key and a text assignment. Confirm that no
rejected fixture is rendered.
For R14–16 place half-open intervals in single and double
quotes. Separate the parts of an indexed assignment with
spaces on either side of a period. Use different horizontal
spaces in a temperature header and unit-bearing title. Verify
the exact source values after reopening the native files.
Retain ordinary prose followed by a measurement.
For R17–18 keep a second measurement after a signed decimal,
a compact unit and a bracketed reading. Try a reserved path as
a complete quoted key, including JSON string escapes and spaces
beside a dot. Reopen ordinary inputs and compare original text.
For R19–21 vary the whitespace between a quoted key and
its colon, including LF and CRLF. Compare literal and escaped
temperature and power units. Reopen bracketed and repeated
decimal readings in source cells and headings. Retain the
checks on named fields with numeric subscripts. For
M0-DOCX-CRLF-01 reopen a title, paragraph and table cells
with mixed line endings. Verify one Word break per ending,
including consecutive breaks, and unmodified cell strings.
For EGJC-M0-N01 compare the YAML, numeric XLSX and linked
historical assertions for two integers that differ by one
above the binary64 precision limit. Keep the current binding.
Check both signs of floating zero, Boolean false and explicit
refusal of overflow, underflow and nonfinite values.

**Verification:** `uv run pytest tests/acceptance/test_anchor_integrity.py -q` and the fixture command. Expected: independent outcomes exist, the application bundle contains no answers, and native renderings match the authored values. **Evidence:** anchor review notes and fixture manifest.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T02. Invent engineering values rather
than copying the source photographs. Author expected outcomes directly
from the business rules, independently of production matching code.
Represent correct abstention as a first-class expected result. Keep
answer files outside all runtime inputs and model packets. Generate a
small readable fixture suite before adding random or large datasets.
```

### Release prerequisites found during the T15 audit

After M3, close the [earlier gate findings](reviews/findings.md#earlier-gate-audit-before-the-m4-freeze)
before registering the release experiment. Extend the source profiles and
verify native intake through replay (EG-01, T03/T06/T13). Check native
visibility during knowledge compilation and give reviewers corrective
diagnostics (EG-02 and EG-04, T05/T13). Preserve private model attempt
records on restart (EG-03, T10/T13). Replay the corrected local commands
(EG-05). Apply the native ambiguity and visibility checks to order
sources and recheck the version policy (EG-06). Cover current switch
exclusions, compiled binding lists, reviewed signal and sequence
domains, equivalent resets and disputed constraint evidence in EG-01.
Test input restrictions against each resolved device, typed count
corrections in the browser and legacy partial uploads before a first
run. Include workbook part identity, merged authoring fields and native
dates in the EG-06 recheck. Test chart sheets in place of data,
conditional graphics, low contrast and date codes on text. Check
format sections, inherited styles, tints and rich text over conditional
fills. Verify that counts, times and selection identifiers survive the
display format through approval, release and policy upgrades. Include
color ramps, alternate theme parts, hidden calendar components and
decimals that lose precision on conversion. Compare the expected
display of the synthetic examples with rendered output. Retain old
inputs, decisions and receipts.
Check ambiguous escapes and hyperlink-only titles at intake. Exercise
both saved conditional colors on counts, zero delays and rich text.
Verify the original location and remedy in the review UI.
Check active table styles, ordinary and visited link colors, and
unaffected ranges through import, review, signature and knowledge
release. Test conditional fonts with incomplete fills over light and
dark originals. Include submitted and historical selection cells.
Check competing color channels, repeated font and fill colors,
theme slots, rich text and conditional styles. Retain readable
controls with an unused static background. Compare saved and inherited
style indexes with missing fields and disabled application flags.
Exercise numeric display, rich text, hyperlinks, conditional colors
and row or column defaults. Keep a readable pair of contrasting
styles and an explicit cell override as controls. Check partly specified rows, transparent fills,
parent styles with and without a name, and explicit overrides
of unreadable defaults on knowledge sheets. Compare the original
bytes with an independent rendering. Replay v8 through
v16 package receipts and require a new check before signing.
Compare the built-in style with cell style zero. Check unstyled
values and ordinary conditional rules without a differential
style, including a second rule, a renamed or relocated Normal,
text and number substitution, and a strike. Keep an explicit
zero, a readable dimension and a graphic rule as controls.
Vary all high bytes on indexed ink and paper. Include rich runs,
tints, graphics, direct RGB and unused entries. On a shared test
database, replay both directions of an actual visibility change
with identical source bytes. Check a complete replacement, use in
a different order, signature replay and unrelated conflicts.
Include an unrelated registration on the final block and assertion
identifiers after reparsing. Verify the prior generation and current
signature on rejection. Test row defaults and empty cells beside
a literal title against merged, linked and mapped controls.
Test title followers beyond the data columns against hidden
dimensions, inherited and conditional styles, and named tables.
Compare Normal, zero and explicit styles on blanks. Distinguish
an old, unsigned draft from an already signed decision. Reopen
the affected drafts and the corrected approval.
For EG-06 W45–48 shift the fields right without moving A1. Check
affected and unrelated colors. Extend one scope merge beyond the
headers and preserve the other group's interpretation. Verify the
exact follower and header when a column is also hidden. Cover links
on otherwise empty v1 and v2 rows, the work limit, real worker
completion, refusal of first signatures and earlier signed copies.
For EG-06 W49–51 put the headers in B3:H3 and the scope in A2:H2.
Check a marked A4, an actual extra value, an orphan scope and an
obscured A2. Reopen an earlier draft after explicit replacement.
Verify a single redirected link without scanning the intervening
rectangle. Keep the original range limit. Test the XFD column
boundary on both merge and link references.

For EG-06 W52–55, split the order merge and link collections.
Check trim!D4 against a real sign-off and a linked blank, and
keep a linked row at C8 in the evidence. Reject malformed ranges
at preview and on a first signature. Replay an earlier approval.
Reimport unchanged linked formula cells, preserving cache types,
missing values and prior readings. Reject an altered claim. For
a default that also obscures the merged title, verify the whole
row stays unresolved. Isolate the data-cell effect separately.

For W56–58 test both representations of an empty Boolean cache
on array and data-table followers, with and without links. A
valid upload with a missing cache must reach review with its formula anchor and
remain ineligible for signature. Reject an ordinary Boolean
with an empty value element or invalid payload. An ordinary
typed cell without any value element is a blank. At the history boundary check
that a different display change cannot mask a replaced, added
or missing claim on a cache corrected for type alone. Check that
a missing shared-string index still blocks the file.

For W59–62 overlap a merge with a range formula. Keep empty
outputs in a vertical range and charge the full grid before
visiting them. Verify hidden and absent followers and the
link-free Boolean cache in the database and exported draft.
Put a blank link between two tables and then beside the second
caption. The trailing signatory must have no current assertion.
Repeat with slash, whitespace and empty formula results. Check
the actual upgrade from a pending and a signed reading, including
signature refusal, exact replay, identity collision and a clean
replacement. Keep real false and zero distinct.
Repeat with padded and wrapped captions or field names.
Verify that no new field mapping is authorized.
For W63 split a token either side of an underscore and inside
a field name. Recheck pending and signed v22 readings. Verify
that an ordinary sentence containing the field survives.
For W64 test a formula in the gap and beside a later caption,
with and without a cache, including a link, a range, an empty
result, a slash, a cached zero, a cached false and a cached
caption. Verify both parser versions and first-signature
revalidation. Compare the retained draft with the corrected
reading, and replay a signed v23 control.
For W65 put a cached string in a range follower in each of
the scope, header and data rows. Use both an array and a data
table. Check both readers, an unrelated literal, the original
raw text and the retained structure and value reports.
For W66 re-open a stale result in a first-table scope and
header. Check each position once, the original formula range,
its anchor, cached type and the issue's source ID. Distinguish
zero, false and a missing linked result. Follow the issue into
the HTTP preview, saved evidence and downloaded draft. Recheck
an old draft and an approved control across v24 and v25.

Check the fixed-pool prerequisite separately (EG-01 Q01, T09/T15).
Replay a pending negative opposed by a required participant under
both native profiles. Require zero visits and retain the control
where a partial pool alone permits diagnostic search.

For EG-01 P01 (T13/T14), limit search before a feasible alternative.
Check actions against the actual current demands. Verify the original
branch evidence on both review screens and in the workbook. Reopen
old drafts and approvals, reject unfinished exports of the earlier
format and verify fresh requests with a new key. EG-01 P02 also
requires a child with its own positive demand. Check a rule cited
by source block, a rule cited by ID, and a current demand with no
rejected parent. For EG-01 P03 and P04, use a function ID, a
configuration and a mapping policy as rule revision names. Check
the actual cited rule on both review screens and in the workbook.
Reopen known drafts and approvals from v1, v2 and v3. Check the
active dependency, two mutually exclusive failures and a signed
order with an inactive rule. Verify queued and standalone output. For
P05 leave a condition unknown. Confirm the same affected family
for rule revisions F-CALL, WAX.1 and LIGHT.1.

For EG-01 RK01–03 use the ID of a supporting assertion or fact as
a rule name. Require both links from the same conflict. Then use
an unrelated assertion or block. Check its absence in the browser,
API and workbook. Replay v4 files and confirm that changed files
still report the appropriate selection or content error.
Also inspect the entire evidence table when a rule takes its ID
from an unused projected fact. Only a real condition operand,
including one in a nested group, earns the extra row (RK04).
For RK05 supply the apparent evidence through a different
exclusion and a second rule. Check a repeated property and a
single value with the wrong owner. For RK06 omit a rule source
from a supplementary report's summary. Check independent issue
support, refusal without support, v4 receipt verification and
rejection of modified files. For RK07 leave a complete citation
on the issue and omit the projected fact from the summary. Verify
the changed-cell and duplicate-selection diagnostics on the v5 file
even when the earlier writer cannot produce it.
Keep historical knowledge releases immutable. Explain the check
needed before using an older release in a new order.
Exercise v1 and mixed description
scope, placeholders, corrected signal declarations and the separate
statements in one corrected cell. Recheck changed interpreter versions
before both partial uploads and approval. Exercise label-only ownership,
unassigned current facts, corrected frame width and reserved values
inside conditions, actions, resets and structured operands. Include
a retained human answer as the sole reason for upgrading a ledger.
Cross-check native owners with explicit demands and partial signal
details with negative fitment. Resolve independent signal conflicts in
successive revisions and verify missing-field corrections by cell.
Exercise negative fitment with terminal groups and partial endpoints,
one answer for exact duplicate evidence, a blank scalar with supporting
prose, and repeated unreachable triggers on upgrade from v5.
On upgrade from v6, exercise pending negative claims under required
compositions, hard demands and guarded rules. Check incomplete
signed schedules, current lamp inputs and whitespace-only scalar
fields through review, replay and a new approval attempt. Test a contradictory
label and declaration without losing the device's family.
On upgrade from v7, check both directions of a mixed row before
catalog filtering. Test owner-level evidence and applicability on
both layouts. Exercise a derived field named after a native label
during rule and composition activation. Reopen draft and approved
exports with a declared requirement and an unassigned instance.
Upgrade v8 with a contradictory F-prefixed label alongside a
dedicated ID. Exercise draft, signed and unrun generations.
Test a negative answer before an unrelated repair. Replay aliases
for marked and unmarked inputs. Include an identical full upload,
a rename, a partial update and an exact approval retry.
Change the reviewed alias and its owner without a version bump.
Verify the decision screen, attempted edits and approval replay.
Locate unmapped and unknown rows before signing, including a
blank label, repeated names and multiple clauses in a single cell.
Repeat the registry change after each durable stage and at final
attachment. Check prior approvals and command retries. Locate
a baseline-only row with no demand, including several references
to the same revision across rows or inside a single cell.
Follow a validation conflict from the decision and function pages.
Test multiple actions in reverse citation order, bilingual rows with
identical labels, an assertion alone, evidence without a source and
a superseded decision. Verify keyboard focus on the original row.
For uncovered demand open its own function and another without
a packet. Keep the order link on both. Verify the other function's
evidence, the order-level label, focus and the original cell.
Repeat with a signed exclusion and a composition request that
needs the excluded participant. Check the same exclusion against
a hard rule, an active dependency and its inactive branch. Resolve
the issue keys from a downloaded draft and inspect both page links.
Test a known native label, a
missing dedicated ID and a contrary current declaration under all
three discovery policies. Check older work, fresh runs, known
candidate families, the absence of exact-owner hits on disputed
rows and controls without a competing label.
Reproduce catalog assignment after an unbound upload. Run the affected
regressions and obtain independent review before local integration.

### T03. Spreadsheet ingestion with provenance

**Depends on:** T01–T02. **Design:** [§6](Bus_Config_AI_Detailed_Design_EN_v3.md#6-source-documents-and-ingestion-contracts). **Skills/plugins:** Common + SS; no service plugin.

**Files:** `src/busconfig/ingest/xlsx_parser.py`, `src/busconfig/ingest/file_guard.py`, `config/layouts/*.yaml`, `tests/integration/test_xlsx_parser.py`, `tests/fixtures/xlsx/`.

**Interface:** `parse_xlsx(source: SourceDocument, profile: LayoutProfile) -> ParseResult`. Shared file guards run before parsing both XLSX and DOCX. The result contains extracted blocks, original locators, scope, completeness, and issues.

- [x] **T03.1 — Extract structure without flattening evidence.** `test_merged_multiline_cells_keep_provenance` checks inherited header interpretation while retaining original merged ranges and source cells. `test_current_history_planned_columns_stay_separate` verifies that a historical endpoint never becomes a current endpoint. Use explicit per-document layout profiles, not positional guesses shared across all sheets. Deliver normalized source blocks and parser diagnostics.
- [x] **T03.2 — Implement value and formula rules.** `test_slash_only_is_blank` maps `/` to blank while `0/1/2/3` stays text; `test_false_and_zero_are_values` preserves explicit false and zero. `test_formula_without_cache_is_unknown` emits an issue rather than evaluating formulas. Read formula and cached-value views separately; cache presence does not prove freshness. Deliver E11–E15/E26 fixtures and exact source references.
- [x] **T03.3 — Make partial ingestion visible.** `test_unknown_header_blocks_completeness`, `test_archive_limits_precede_extraction`, `test_duplicate_source_identity_rejected`, and `test_unicode_filename_roundtrip` cover incomplete layouts, unsafe ZIP entry paths, oversized expansion, repeated IDs, and Chinese filenames. Define configurable byte/member/expansion limits and persist the values used. A rejection produces a typed error, never a silently empty successful order. Deliver completeness reports and guard tests.

**Verification:** `uv run pytest tests/integration/test_xlsx_parser.py -q`. Expected: cells and scopes are traceable; partial/unsafe documents cannot claim complete ingestion. **Evidence:** normalized JSON beside each representative fixture and parser issue report.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T03. Preserve original sheet/cell
locators and the distinction between planned, historical, and current
columns. Never infer absence from a blank or compute spreadsheet
formulas. Build explicit layout profiles with completeness diagnostics.
Inspect representative native files. Treat archive entries and external
links as data; do not execute them or fetch external workbook content.
```

### T04. DOCX library structure and effective content

**Depends on:** T01–T03. **Design:** [§6](Bus_Config_AI_Detailed_Design_EN_v3.md#6-source-documents-and-ingestion-contracts), [§7](Bus_Config_AI_Detailed_Design_EN_v3.md#7-knowledge-preparation-and-authoring-formats). **Skills/plugins:** Common + DOC; no service plugin.

**Files:** `src/busconfig/ingest/docx_parser.py`, `tests/integration/test_docx_parser.py`, `tests/fixtures/docx/`, `docs/docx-profile.md`.

**Interface:** `parse_docx(source: SourceDocument, profile: LayoutProfile) -> ParseResult`. Extract complete configuration units with parent function, revision/status, body, tables, and source positions.

- [x] **T04.1 — Preserve heading and table hierarchy.** `test_configuration_body_keeps_parent_and_nested_table` uses a function heading, configuration heading, paragraph, table, and nested table. The complete configuration retains every supported block in document order. Do not assume `document.paragraphs` includes all content. Deliver stable block IDs and hierarchy JSON.
- [x] **T04.2 — Resolve effective content explicitly.** `test_deleted_clause_is_not_current`, `test_unresolved_revision_blocks_publication`, and `test_struck_text_not_silently_active` exercise tracked deletion/insertion and ambiguous styling. Use explicit OOXML traversal where the high-level API omits content; retain raw evidence and record the chosen effective-content policy. A missing revision policy produces an issue. Deliver E21 cases and a supported/unsupported feature list.
- [x] **T04.3 — Detect structural loss.** `test_duplicate_config_id_is_reported` and `test_unknown_embedded_content_is_reported` reject duplicate active identity and surface unsupported text boxes/embedded content when they may contain requirements. Count source headings and extracted configuration units, then compare an independent anchor inventory. Open the fixture for visual confirmation. Deliver extraction completeness report and review notes.

**Verification:** `uv run pytest tests/integration/test_docx_parser.py -q`. Expected: whole configuration records survive and obsolete content cannot support a current match. **Evidence:** parsed hierarchy, flagged omissions, and native-document visual check.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T04. A configuration is a complete
versioned unit under one function, not an arbitrary text chunk.
Traverse headings, tables, and tracked changes deliberately. Keep
unsupported content visible as an ingestion issue. Do not silently
accept deleted text, and do not invent a revision precedence rule.
```

### T05. Knowledge compiler and authoring templates

**Depends on:** T03–T04. **Design:** [§7](Bus_Config_AI_Detailed_Design_EN_v3.md#7-knowledge-preparation-and-authoring-formats), [§11](Bus_Config_AI_Detailed_Design_EN_v3.md#11-rules-and-engineering-validation). **Skills/plugins:** Common + SS for templates; no service plugin.

**Files:** `src/busconfig/knowledge/{compiler,rules}.py`, `templates/configuration_attributes.xlsx`, `templates/experience_rules.xlsx`, `templates/composition_templates.yaml`, `tests/unit/test_knowledge_compiler.py`, `tests/unit/test_rules.py`, `docs/knowledge-authoring.md`.

**Interfaces:** `compile_knowledge(inputs: KnowledgeInputs) -> KnowledgeCompilation`; `evaluate_rules(facts: FactSet, rules: RuleSet, selections: SelectionMap) -> RuleEvaluation`.

- [x] **T05.1 — Make the attribute table precise.** Use one typed attribute assertion per configuration revision/property/scope, with unit, value state, source locator, review status, and schema version. Include a friendly wide display only as a derived view. `test_attribute_body_disagreement_blocks_release` covers E22; `test_config_owner_and_revision_required` prevents orphan or ambiguous entries. Deliver an example-filled template and import validation report.
- [x] **T05.2 — Turn experience into reviewed rules.** Store rule ID/version, scope, typed conditions, action, priority category, source/rationale, exceptions, and review status. Use the design’s exact rule types: `REQUIRE_FUNCTION`, `FORBID_CONFIG`, `REQUIRE_DEPENDENCY`, `EXCLUDE_PAIR`, `PREFER_CONFIG`, `EVIDENCE_HINT`, and `INFORMATIONAL`. Keep unresolved applicability questions in the evaluation result. Contradictory hard effects require an explicit reviewed exception or remain a conflict; priority cannot erase them. `test_preference_cannot_override_hard_failure`, `test_unknown_predicate_does_not_become_false`, and `test_rules_do_not_execute_code` verify behavior. Use a restricted predicate language, never `eval`. Deliver rule examples and machine-readable compiled predicates.
- [x] **T05.3 — Compile a publishable snapshot.** Validate identity, ownership, source consistency, rule references, and reviewed composition templates. `test_blocked_draft_cannot_publish` and `test_snapshot_hash_pins_all_inputs` prove the gate. Add the knowledge CLI; M1 may load a validated snapshot from disk, while durable publication arrives in T11/T13. Deliver the snapshot, checksums, authoring guide, and issue list.

**M4 prerequisite · T05-PUB-02-R3.** Test native function occurrences and retained heading paths through attribute import and snapshot readback in `tests/integration/test_knowledge_headings.py`. Check the layout levels and counts before using the configuration body. Preserve valid skipped levels and empty functions. Include T05-PUB-02-R4–R6 controls for repeated sibling titles, nonblank effective body text and cross-unit identity conflicts.

**Verification:** `uv run pytest tests/unit/test_knowledge_compiler.py tests/unit/test_rules.py -q`; run the knowledge compile command. Expected: inconsistent drafts remain drafts and compiled rules have typed outcomes. **Evidence:** populated templates and a released synthetic snapshot with no blockers.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T05. Keep the configuration attribute
table and experience rules as different contracts. Attributes index
reviewed library facts; rules express conditional engineering guidance.
Neither may silently overwrite conflicting current-order evidence.
Create author-friendly templates with fictional examples and explicit
source/review fields. Publish only immutable, validated snapshots.
```

### T06. Independent order interpretation and linking

**Depends on:** T03/T05. **Design:** [§8](Bus_Config_AI_Detailed_Design_EN_v3.md#8-domain-model-and-evidence-representation), [§9](Bus_Config_AI_Detailed_Design_EN_v3.md#9-cross-document-linking-and-requirement-construction). **Skills/plugins:** Common; no service plugin.

**Files:** `src/busconfig/orders/{interpreter,linker,templates}.py`, `config/aliases.yaml`, `tests/unit/test_order_interpretation.py`, `tests/unit/test_entity_linking.py`, `docs/source-language-templates.md`.

**Interfaces:** `interpret_order(parsed: list[ParseResult], context: OrderContext) -> OrderInterpretation`; `resolve_links(order: OrderInterpretation, aliases: AliasRegistry) -> LinkedOrder`.

- [x] **T06.1 — Build a source-clause ledger.** Register a small set of versioned controlled English/Chinese patterns mapping conditions, outputs, polarity, timing, and reset into typed requirements. `test_unregistered_prose_remains_unparsed` emits `UNPARSED_REQUIREMENT`; `test_requirement_extraction_has_no_candidate_input` prevents library-driven reinterpretation. Every substantive source clause gets a parsed, irrelevant-with-basis, or unresolved disposition. Deliver E41 and an interpretation trace.
- [x] **T06.2 — Link entities with scope.** Use controller plus pin, component identity/location, signal identifiers, and reviewed aliases. `test_same_pin_on_different_controllers_is_not_merged` and `test_front_rear_ambiguity_requires_review` reject unsafe joins. Preserve alternatives and their evidence; do not select a link merely because it yields a convenient candidate. Deliver accepted/rejected/uncertain link records.
- [x] **T06.3 — Build root demand and conflicts.** `test_current_sources_conflict_without_silent_precedence`, `test_missing_baseline_is_blocking`, and `test_catalog_unknown_requirement_is_retained` cover E19/E20/E23. Explicit absence can support not-required only under the reviewed completeness policy. Missing mention stays unknown. Deliver linked order JSON, residual-demand inventory, and clarification questions.

**M4 prerequisite · T06-LINK-01 and T06-LINK-02.** Exercise custom profiles through the public interpreter, linker, retrieval, replay and independent validator. In `tests/unit/test_generic_identity.py` check false versus zero, multi-column labels, unknown addresses, unassigned current facts, competing functions and the positive exact-component control. Keep the existing Mica inputs and historical receipts replayable. For T06-LINK-02-R through 07, check ownership across a component, signed fitment across labels, partial secondary keys, multi-line residuals and the [development receipt boundary](decisions.md#t06-link-07--development-receipts).

**Verification:** `uv run pytest tests/unit/test_order_interpretation.py tests/unit/test_entity_linking.py -q`. Expected: root requirements can be inspected without candidate descriptions; unknown and conflicting requirements remain visible. **Evidence:** clause ledger and link report.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T06. Interpret order documents before
looking at candidate descriptions. Start with registered deterministic
language patterns; retain unsupported prose instead of pretending the
parser understands it. Join entities only within explicit scope. Keep
contradictions, absent baselines, and requirements outside the catalog
as first-class unresolved records that later stages cannot discard.
```

### T07. Evidence retrieval and candidate enumeration

**Depends on:** T05–T06; final preparation integration in T09. **Design:** [§10](Bus_Config_AI_Detailed_Design_EN_v3.md#10-retrieval-and-candidate-comparison). **Skills/plugins:** Common; no RAG-service plugin required.

**Files:** `src/busconfig/retrieval/{evidence,candidates}.py`, `tests/unit/test_retrieval.py`, `docs/retrieval-baseline.md`.

**Interfaces:** `build_order_evidence(order, function, knowledge) -> OrderEvidenceContext`; `retrieve_candidates(context, knowledge) -> CandidateSet`; `build_comparison_packet(context, candidates, checks) -> EvidencePacket`, using the exact typed arguments in design §20.2.

- [x] **T07.1 — Retrieve support and disconfirmation.** `test_packet_contains_support_conflict_and_missing_fields` and `test_copied_evidence_is_not_three_independent_sources` cover opposing evidence and E24. Keep versioned locators and derivation provenance. A clause copied between tables is not three independent confirmations. Deliver evidence contexts with explicit missing-evidence questions.
- [x] **T07.2 — Enumerate the complete known family.** `test_known_function_keeps_all_eligible_alternatives` ensures similarity top-K cannot remove a valid family member. Explicit hard incompatibility may exclude; unknown attributes may not. For uncertain family mapping, use bounded lexical/broader retrieval with 20 then 100 candidates and record completeness. `test_search_limit_does_not_confirm_library_gap` covers E34. Deliver candidate lists with exclusion and search metadata.
- [x] **T07.3 — Construct comparison and frontier contracts.** `test_packet_retains_full_config_parent_context` verifies body, function, revision, and differences. Add unit-level frontier discovery for dependencies of every retained candidate and reviewed composition template; `test_frontier_budget_marks_preparation_incomplete` preserves missing nodes. Do not call unfinished candidate validators yet. Deliver packet schema, frontier expansion helper, and baseline retrieval trace.

Use indexed order blocks and the linked order to discover leads before family retrieval. Return the discovery trace and tentative function/revision leads to assessment preparation. Keep uncertain leads separate from confirmed mappings. Test repeated hits on one revision, copy-invariant scores, unretrieved members of a resolved family and the residual-demand trigger in hybrid mode.

The M4 recheck of T07.1–2 follows the custom linking changes.
Use `test_unowned_current_property_stays_open_in_saved_draft`
for all three discovery policies and
`test_fitment_identity_citation_requires_native_current_fitted_field`
to check that unused policy references leave validation unchanged.

**Verification:** `uv run pytest tests/unit/test_retrieval.py -q`. Expected: all alternatives of a known family are accounted for, and truncation is explicit. **Evidence:** candidate/difference matrix and support–conflict–missing packet.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T07. Combine a catalog coverage pass
with order-led residual-demand discovery. Do not replace this with one
vector top-K query. Enumerate complete known families, preserve unknown
candidates, and retrieve contrary evidence. Keep evidence contexts
separate from check results. Expose budget/completeness metadata for
the planner rather than turning a limited search into a proven gap.
```

### T08. Attribute and behavior validation

**Depends on:** T05–T07. **Design:** [§11](Bus_Config_AI_Detailed_Design_EN_v3.md#11-rules-and-engineering-validation), [§12](Bus_Config_AI_Detailed_Design_EN_v3.md#12-single-choice-selection-and-whole-order-validation). **Skills/plugins:** Common; no service plugin.

**Files:** `src/busconfig/validation/{candidate,behavior,composition}.py`, `tests/unit/test_candidate_validation.py`, `tests/unit/test_behavior.py`, `tests/unit/test_composition.py`.

**Interfaces:** `check_candidate(context: OrderEvidenceContext, candidate: ConfigRevision) -> CandidateAssessment`; `verify_behavior(requirement: BehaviorSpec, candidate: BehaviorSpec, domain: InputDomain) -> BehaviorCheck`; `verify_composition(template, selections, order, knowledge) -> CompositionCheck` as typed in design §20.2.

- [x] **T08.1 — Compare engineering attributes.** Check exact controller/pin binding, hardwire/CAN mode, switch behavior, positions, units, timing, and applicable signal definitions. `test_two_positions_are_not_five_states` covers E15; `test_missing_critical_attribute_is_unknown` prevents an invented pass. Produce pass/fail/unknown with evidence and comparison operands. Deliver structured difference rows.
- [x] **T08.2 — Verify the supported behavior subset.** Implement restricted Boolean predicates and bounded event traces. `test_or_and_difference_has_counterexample` uses A=true/B=false; `test_polarity_reversal_fails` checks the active level; `test_delay_factor_ten_fails` compares 3s versus 30s; `test_missing_reset_is_unknown` covers E18. Check both missing required behavior and unwanted behavior within the declared input domain. Unsupported constructs remain unknown. Deliver counterexamples and coverage boundaries.
- [x] **T08.3 — Verify reviewed cross-function compositions.** `test_same_function_composition_rejected`, `test_unallocated_obligation_blocks_composition`, and `test_signal_connection_mismatch_fails` cover cardinality, E40, and wiring/behavior consistency. A list of two functions is not proof of joint behavior. Deliver checks for allocation completeness, connections, timing/reset compatibility, and combined trace behavior.

**Verification:** `uv run pytest tests/unit/test_candidate_validation.py tests/unit/test_behavior.py tests/unit/test_composition.py -q`. Expected: failure has a concrete mismatch/counterexample; unknown is not pass. **Evidence:** E15–E18/E40 check records and supported-language documentation.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T08. Use deterministic typed checks
for engineering conditions; similarity scores cannot prove them.
Distinguish physical positions from controlled state sequences. Return
counterexamples for supported logic differences and unknown for logic
outside the implemented subset. Composition requires a reviewed
template and complete obligation allocation across different functions.
```

### T09. Single-choice planning and independent order validation

**Prerequisite within T09.1.** Native handoff probes found eleven unregistered
clauses and a deliberately small T05 example index. Author a separate reviewed
demo bundle, project the full Mica field and behavior vocabulary, and verify
native source replay before integrating preparation. Preserve the historical
release, native anchors and independently written answers.

**Additional M4 prerequisite, VB-01.** The first validation exposed
a missing explanation on a refusal. Exercise T09.1–3 with a direct
field that conflicts with a joint obligation. Verify both statements,
the concrete question, the independent replay and unchanged limits
on search and approval. Check T12–14 through a real correction,
an invalidated signature and a reopened draft. See
`test_allocation_clarification.py` and
`test_allocation_clarification_ui.py`. Reconcile the new evidence
with T15 before registering another experiment. Include two
instances with identical questions. Follow the instance labels and
verify that each correction clears only its own question. Also check
a property shared across functions where only one correction option
exists on the target page. Select by the full visible option label.
Check both the prefilter result and the combined comparison in the
workbook.

**M1 review prerequisites.** Native probes at T09.3 exposed two earlier
assumptions. Reject hidden and grouped columns and hidden scope headings
as current evidence (T03). Retain a positive fitment even without a covered
label and question contradictory current wiring (T06). Replay submitted rows
and the fixed rule date, and independently challenge draft and experiment
integrity. See [the review evidence](reviews/findings.md).

**Depends on:** T01–T08. **Design:** [§9](Bus_Config_AI_Detailed_Design_EN_v3.md#9-cross-document-linking-and-requirement-construction), [§12](Bus_Config_AI_Detailed_Design_EN_v3.md#12-single-choice-selection-and-whole-order-validation). **Skills/plugins:** Common + CR at the M1 gate; no service plugin.

**Files:** `src/busconfig/selection/planner.py`, `src/busconfig/validation/order.py`, complete `src/busconfig/retrieval/evidence.py`, extend `src/busconfig/cli.py`, `tests/unit/test_planner.py`, `tests/unit/test_order_validation.py`, `tests/acceptance/test_m1_pipeline.py`.

**Interfaces:** `prepare_assessments(order: LinkedOrder, knowledge: KnowledgeSnapshot, limit: int = 500) -> AssessmentPreparation`; `plan_selection(order: LinkedOrder, preparation: AssessmentPreparation, knowledge: KnowledgeSnapshot, budget: SearchBudget) -> SelectionPlan`; `validate_order(order, plan, knowledge) -> ValidationReport`.

- [x] **T09.1 — Integrate complete assessment preparation.** Wire retrieval to candidate checks and build every context required by retained candidates and composition templates. `test_inactive_dependency_is_prepared_before_search` covers E42; `test_preparation_issues_reach_plan` proves the whole `AssessmentPreparation` reaches the planner. A 500-function budget exhaustion marks incompleteness and blocks complete approval. Deliver preparation records with guards, obligations, and context hashes.
- [x] **T09.2 — Implement bounded global selection.** Use deterministic backtracking over eligible alternatives, with one scalar choice per function, branch-dependent demands, and 10,000-node/30-second limits. Recompute derived demands from roots for each branch. `test_local_tie_resolved_globally`, `test_two_global_solutions_require_review`, `test_parent_replacement_removes_dependency`, and `test_complementary_alternatives_never_combined` cover E37/E07/E10/E04. Exhaustion is not infeasibility. Deliver selected map, unresolved functions, rejected branches, and search-completeness report.
- [x] **T09.3 — Validate independently and expose the first runnable pipeline.** The order validator checks the proposed result from original requirements/knowledge rather than trusting planner flags. `test_validator_detects_injected_duplicate`, `test_unmapped_demand_blocks_ready`, and `test_unwanted_shared_output_blocks_ready` cover E23/E36. Add `busconfig run` and plain JSON/Markdown drafts. `test_m1_native_files_to_draft` exercises E01, E04, and E19 from native files. Deliver a repeatable model-free demonstration.

Extend `tests/acceptance/test_m1_pipeline.py` to run the §2.1 E01/E04 pairs through all three discovery modes with zero model calls. Create the minimal offline replay in `evals/runners/ablate_retrieval.py` here. T15 extends it with all case families and the release report. Save case-level JSON with snapshot and row-hit hashes, raw/expanded IDs, checks, choices or abstentions and review-blocking issues. Score-only errors belong in the comparison report. The checked application path must meet its existing M1 gate.

**Verification:** `uv run pytest tests/unit/test_planner.py tests/unit/test_order_validation.py tests/acceptance/test_m1_pipeline.py -q`; run the E01 CLI example in §5.5. Expected: E01 has one correct choice, E04 remains unresolved, E19 exposes the conflict. **Evidence:** complete draft artifacts and independent validation report.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T09. Pass the full AssessmentPreparation
object to the planner. Prepare potential dependencies before search,
but derive active demand only from the current branch. Preserve local
alternatives until global constraints can distinguish them. Never
combine alternatives of one function or invent instance-based function
IDs. Build an independent final validator and a model-free CLI draft.
```

### T10. Model adapter and bounded semantic assistance

**Depends on:** M1. **Design:** [§13](Bus_Config_AI_Detailed_Design_EN_v3.md#13-llm-contracts-and-bounded-reasoning), [§18](Bus_Config_AI_Detailed_Design_EN_v3.md#18-synthetic-data-and-independent-evaluation). **Skills/plugins:** Common; DB for endpoint failures; no paid API/plugin required. Use OA only if intentionally adding an OpenAI provider later.

**Files:** `src/busconfig/models/{client,extract,compare}.py`, `prompts/{order_extract,link_proposal,candidate_compare}.txt`, `tests/unit/test_model_contracts.py`, `tests/integration/test_model_adapter.py`, `evals/runners/compare_models.py`, `docs/model-endpoint.md`.

**Interfaces:** `ModelClient.complete(request: ModelRequest) -> ModelResponse`; `propose_order_interpretation(parsed, context, client) -> OrderExtractionProposal`; `propose_links(order, aliases, client) -> LinkProposalSet`; `compare_with_model(packet: EvidencePacket, client: ModelClient) -> SemanticComparison`. Exact typed arguments are in design §20.2.

- [x] **T10.1 — Implement fake and HTTP clients.** Start with deterministic fixtures. `test_timeout_has_bounded_retries`, `test_invalid_json_gets_one_schema_repair`, and `test_response_preserves_request_identity` cover failure envelopes and E29. Use timeout 120s, two transport retries, one schema repair, and concurrency one. Count retries separately; schema repair is not an unbounded reasoning loop. Deliver request IDs, redacted traces, and a connectivity probe against the selected endpoint.
- [x] **T10.2 — Add three separate model contracts.** Order extraction sees source blocks and order context, not configuration candidates. Linking returns alternatives and spans. Candidate comparison sees an allowed-ID packet and structured differences. `test_hallucinated_evidence_id_rejected`, `test_source_instruction_has_no_tool_authority`, `test_model_cannot_override_hard_fail`, and `test_model_claim_needs_semantic_validation` cover E27/E28. At most two evidence-followup cycles per function. Deliver validated proposals and failure reasons, never direct database selections.
- [x] **T10.3 — Measure an actual contribution.** Add development cases with paraphrases/unregistered prose and compare disabled, fake, and real-model modes using the same knowledge and validators. `test_model_comparison_manifest_is_complete` requires model revision, prompt hash, settings, input hash, and output validity. Report extraction/link/candidate gains, wrong acceptances, latency, and unresolved cases. Deliver `evals/reports/m2-comparison.md`; a negative result is valid and keeps the feature optional.

Exercise the §2.1 token limits in `tests/unit/test_model_contracts.py`. Count the fully rendered request including schema, chat framing and reserved output. Record peak request size, order totals, splits, blocked attempts and retries. Repeat the long-exception case under a small window and compare its disposition with the intact deterministic check.

**Verification:** Run `uv run pytest tests/unit/test_model_contracts.py tests/integration/test_model_adapter.py -q`.
These tests use offline clients and simulated HTTP responses.
For the live comparison, configure and probe the [local endpoint](model-endpoint.md#reproduce-the-local-endpoint),
then run `uv run python -m evals.runners.compare_models --split dev --output runtime/model-study`.
For disabled and scripted controls only, run
`uv run python -m evals.runners.compare_models --split dev --offline --output runtime/model-controls`.
Choose a new output directory for each run. Keep the [recorded measurements](../evals/reports/m2/)
intact. **Evidence:** Identify real endpoint runs separately from mocked tests
and report the [measured comparison](../evals/reports/m2-comparison.md).
After the custom order change, check the [new measurement](model-endpoint.md#current-custom-order-comparison)
with `uv run python -m scripts.check_artifacts`. Keep all earlier
captures pinned. Use `tests/integration/test_model_comparison_report.py`
to verify the two new sets of owner questions and compare controls.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T10. Preserve ModelClient as the only
inference boundary. Separate order extraction, link proposals, and
candidate comparison. Validate IDs, source spans, schema, and critical
claims before downstream use. Model scores are not calibrated
probabilities. Keep all retries and followups bounded, redact secrets,
and show whether actual inference improves the deterministic baseline.
```

### T11. PostgreSQL schema and atomic decision revisions

**Depends on:** T09; T10 artifacts may be attached but are not required to test persistence. **Design:** [§14](Bus_Config_AI_Detailed_Design_EN_v3.md#14-persistence-and-transactional-integrity). **Skills/plugins:** Common; no database-service plugin required.

**Files:** `migrations/001_core.sql`, `src/busconfig/persistence/{repository,migrate}.py`, `deploy/compose.dev.yaml`, `tests/integration/test_repository.py`, `tests/integration/test_concurrency.py`, `docs/database.md`.

**Interface:** Implement the `Repository` protocol consumed by review/workflow services. Define its concrete methods and transaction ownership in `docs/contracts.md` before callers are implemented. Preserve domain commands and return types from design §20.2. Add the `db migrate` CLI with migration checksum/version tracking.

- [x] **T11.1 — Enforce schema-level identity.** Set primary key `(decision_revision_id, function_id)` for selections, require configuration ownership, snapshot membership, and same-order pointer ownership. `test_db_rejects_second_selection`, `test_wrong_function_config_rejected`, and `test_wrong_snapshot_rejected` use real PostgreSQL, not SQLite or mocks. Apply migrations twice and prove the second run is a no-op. Deliver reproducible schema and isolated test DB configuration.
- [x] **T11.2 — Implement short atomic writes.** Lock the order root row for pointer changes; compare expected working revision and input generation. Create immutable revisions and append-only reports/events. Use idempotency keys with payload hashes: same key/same payload returns the prior result; changed payload conflicts. `test_two_replacements_one_winner` uses two independent connections and synchronization barriers. Deliver atomic replacement primitives and E30/E31/E35 tests.
- [x] **T11.3 — Protect version boundaries.** `test_upload_increments_generation_before_new_run`, `test_late_worker_cannot_advance_pointer`, `test_report_preserves_decision_hash`, and `test_pointer_cannot_reference_other_order` cover E38/E39 and ownership. Keep working and approved pointers separate. Do not hold DB locks during model inference or file parsing. Deliver transaction sequence notes and restart-safe identity rules.

**Verification:** Start the disposable PostgreSQL service using §10.1; run `uv run pytest tests/integration/test_repository.py tests/integration/test_concurrency.py -q`. Expected: real constraint errors and one winning concurrent write; no hidden skipped DB tests. **Evidence:** migration checksums and transaction-test outputs.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T11 against real PostgreSQL. Database
constraints must enforce function cardinality, ownership, and pinned
snapshot membership. Use immutable decisions and separate validation
reports. Protect pointer changes with short transactions, expected
revision/input-generation checks, and idempotency. Test races with
two connections and explicit barriers rather than timing sleeps.
```

### T12. Human review, invalidation, and approval

**Depends on:** T09/T11. **Design:** [§15](Bus_Config_AI_Detailed_Design_EN_v3.md#15-human-review-and-change-propagation). **Skills/plugins:** Common; no service plugin.

**Files:** `src/busconfig/review/service.py`, `tests/integration/test_review_service.py`, `docs/review-transitions.md`.

**Interfaces:** `replace_selection(command: ReplaceSelectionCommand, repo: Repository) -> DecisionRevision`; `approve_decision(command: ApproveDecisionCommand, repo: Repository) -> Approval`. Define clarification and clear-selection commands using the same revision/generation/idempotency conventions.

- [x] **T12.1 — Implement explicit replacement and clearing.** `test_replace_never_appends_second_choice`, `test_clear_required_function_blocks_approval`, and `test_wrong_function_choice_rejected` enforce scalar selection at the service boundary. Preserve reviewer, reason, source revision, and previous selection. Deliver a replacement impact preview derived from current dependencies.
- [x] **T12.2 — Recompute affected decisions.** A clarification creates versioned evidence, increments input generation, and invalidates affected checks. `test_removed_parent_drops_conditional_demand` checks E10; `test_evidence_edit_does_not_reuse_old_approval` checks E33. Recompute demand from original roots plus active rules; do not leave old conditional flags set. Deliver dependency-aware invalidation records.
- [x] **T12.3 — Gate approval transactionally.** Require exact decision/report hashes, current input generation, reviewed critical proposals, complete requirements, valid knowledge, and no blocking issues. `test_upload_before_approval_rejected_without_new_run`, `test_hard_failure_not_overridable_by_review`, and `test_old_approved_revision_remains_historical` cover E38 and history. Deliver approval records and reasoned rejection responses.

**Verification:** `uv run pytest tests/integration/test_review_service.py -q`. Expected: a human can correct evidence or replace a choice, but cannot approve a stale or structurally invalid result. **Evidence:** before/after revisions and audit events.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T12. Human review changes facts and
choices through explicit commands; it does not bypass engineering
invariants. Replacements create new immutable revisions with one choice.
Clarifications advance input generation immediately. Recompute active
dependencies and validate approval inside the pointer transaction.
Retain earlier approvals as historical records only.
```

### T13. Durable workflow, API, and review UI

**Depends on:** T10–T12. **Design:** [§5](Bus_Config_AI_Detailed_Design_EN_v3.md#5-end-to-end-processing-and-state-transitions), [§16](Bus_Config_AI_Detailed_Design_EN_v3.md#16-api-and-user-interface-contracts), [§19](Bus_Config_AI_Detailed_Design_EN_v3.md#19-deployment-and-operational-behavior). **Skills/plugins:** Common + BR for UI checks; optional LangGraph runtime library, not a required Codex plugin.

**Files:** `src/busconfig/workflow/runner.py`, `src/busconfig/api/{app,auth}.py`, `src/busconfig/ui/`, `tests/integration/test_workflow_api.py`, `tests/integration/test_auth.py`, `tests/browser/test_review_flow.py`, `docs/api.md`.

**Interface:** Implement the exact routes/request semantics in design §16. Jobs identify run, stage, input hash, attempt, lease, and outcome. Authentication produces a server-verified identity and role; never trust a browser-supplied role header.

- [x] **T13.1 — Make stages durable and idempotent.** Persist job status/attempt identity and leases before launching external work. `test_crash_after_stage_commit_does_not_duplicate_effect`, `test_lease_recovery_ignores_old_attempt`, and `test_cancel_prevents_commit` verify recovery. Publish files through a temporary path plus atomic rename; `test_disk_failure_keeps_previous_artifact` prevents dangling successful records. First implement the business guarantees; add LangGraph only if its recovery spike passes the same tests. Deliver restart demonstration and worker CLI.
- [x] **T13.2 — Implement API and authorization.** Add request size limits, upload preflight, schema validation, expected revision/generation, and idempotency. `test_array_selection_rejected`, `test_stale_edit_returns_409`, `test_untrusted_role_header_rejected`, and `test_unauthorized_approval_denied` cover boundaries. For the personal version, one reviewer identity is sufficient; shared access still requires authentication/TLS. If using cookies, add CSRF protection; if using an identity proxy, strip external identity headers and accept only trusted proxy traffic. Deliver route examples and health endpoints.
- [x] **T13.3 — Build the review flow.** Show order status, source completeness, scalar selected choice, alternative differences, evidence, conflicts, missing fields, and change impact. Use radio buttons plus an explicit clear action. `test_review_replace_then_stale_submit` exercises UI/API behavior. `test_model_outage_keeps_existing_results_readable` preserves review access. Manually inspect long Chinese text, keyboard focus, unresolved cases, and a replacement preview. Deliver UI screenshots and a short replayable demo.

**Verification:** `uv run pytest tests/integration/test_workflow_api.py tests/integration/test_auth.py -q`; browser test command if installed: `uv run pytest tests/browser/test_review_flow.py -q`. Otherwise record a manual UI checklist with actual steps and results. Expected: restart and stale-edit behavior are visible and correct. **Evidence:** run history, API responses, UI review notes.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T13. Keep domain functions independent
of the workflow framework. Design for stage re-entry and stale worker
responses. Implement the design's API contracts and server-side role
checks before sharing access. The UI must show one selected alternative
per function, explicit clearing, evidence differences, and unresolved
states. Existing results must remain reviewable during model outages.
```

### T14. Workbook generation and export integrity

**Depends on:** T11–T13. **Design:** [§17](Bus_Config_AI_Detailed_Design_EN_v3.md#17-output-workbook-and-explanation-design). **Skills/plugins:** Common + SS; no service plugin.

**Files:** `src/busconfig/export/workbook.py`, `tests/integration/test_workbook_export.py`, `docs/export-columns.md`, `tests/fixtures/exports/`.

**Interface:** `render_workbook(decision: DecisionRevision, report: ValidationReport, destination: Path) -> ExportManifest`.

- [x] **T14.1 — Build the five-sheet report.** Create Configuration Results, Match Evidence, Open Issues, Coverage, and Run Manifest. Include function/configuration IDs, decision state, selected flag, evidence grade, concise reason, source locators, critical differences, missing/conflicting fields, and review/version metadata. `test_all_functions_have_disposition` checks both selected and unselected catalog entries; `test_explanation_uses_known_evidence` rejects fabricated references. Deliver column dictionary and representative workbook.
- [x] **T14.2 — Validate the saved file by reopening it.** `test_export_duplicate_selected_rows_fails`, `test_manifest_matches_revision`, `test_formula_like_text_is_literal`, and `test_failed_write_does_not_publish_partial_export` check cardinality, identity, safe cell contents, and atomic publication. Assert selected rows equal the exact persisted selection map. Treat symbols as display only; textual status is authoritative. Deliver export manifest and reload verifier.
- [x] **T14.3 — Verify status and readability.** `test_unresolved_draft_is_not_approved`, `test_old_approved_revision_label_survives_new_draft`, and `test_unicode_long_text_retained` cover E32/E33 and presentation. Open the workbook and inspect wrapping, filters, frozen headers, row heights, evidence links, long logic, and the symbol legend. Do not show a model score as probability; use evidence grades unless calibration is separately established. Deliver draft and approved-example exports with inspection notes.

**Verification:** `uv run pytest tests/integration/test_workbook_export.py -q`, then visual inspection in a spreadsheet viewer. Expected: workbook selections exactly match the pinned revision; incomplete drafts cannot appear approved. **Evidence:** both workbook examples, manifest, and reload report.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T14. Export the exact decision revision
and its validation report into the five design-defined sheets. Explain
matches with evidence, checks, differences, and concise reasons, not
hidden model deliberation. Reopen the saved workbook and verify selected
counts, IDs, revision hashes, status, and literal text. Inspect Chinese
descriptions and make draft versus approved status unmistakable.
```

### T15. Full evaluation and retrieval experiments

**Depends on:** T02 and completed application tasks. **Design:** [§18](Bus_Config_AI_Detailed_Design_EN_v3.md#18-synthetic-data-and-independent-evaluation). **Skills/plugins:** Common + CR; no external eval framework required.

**Files:** `evals/runners/{run_suite,ablate_retrieval}.py`, `evals/reports/`, `tests/acceptance/test_release_gates.py`, `docs/evaluation-protocol.md`.

**Interface:** Case-level evaluator reads immutable input/output manifests and isolated gold references. It outputs counts, denominators, scenario breakdowns, failure records, and a gate result. Its critical checks must not simply call the production planner/checker again as an oracle.

- [x] **T15.1 — Complete E01–E42 and negative controls.** Close the ownership matrix in Section 9. `test_evaluator_detects_corrupted_decision`, `test_evaluator_detects_hidden_residual_demand`, and `test_always_abstain_baseline_is_not_success` prove that the evaluator detects bad outcomes and measures useful completion. Freeze the test split before tuning. Deliver a complete anchor manifest and case-level report.
- [x] **T15.2 — Compare retrieval orientations fairly.** Run `row`, `function` and `hybrid` with the same sources, knowledge, validators, model and budgets. Replay the same row-hit artifact under both decision policies as specified in design §18.5. Separately ablate normalized evidence, structured attributes, rules, and whole-order checks. Use development/validation data for iteration. `test_ablation_manifest_pins_controlled_factors` rejects incomplete comparisons. Deliver evidence/candidate/demand recall, wrong acceptance, unresolved correctness, latency, and cost/request counts where available.
- [x] **T15.3 — Produce the release decision.** Run the untouched test set once for the declared candidate release, record failures, and publish limitations. Changes after seeing test results require a new version and honest reuse disclosure; they do not make the old test set unseen again. Gate zero observed cardinality violations and no approval-ready result with known critical conflict in the frozen mandatory suite. Deliver `evals/reports/release-v0.1.md` with per-scenario denominators and human review effort.

The [v0.1 release report](../evals/reports/release-v0.1.md)
records both measurement attempts. Use the [archive checks](../README.md#recheck-the-frozen-study)
on this checkout. The [policy decision](../evals/reports/v0.1/decision.json)
was committed before executing the six held-out orders. Future
rechecks verify those results without repeating the business run.

For T15.2, verify the original rows, source blockers, potential and
active dependencies, participant checks and each candidate's requirement
references before aggregation. Include a faulty reader with unchanged original bytes. Check omitted submission rows, mixed rule context, typed fields, clause meaning, link evidence, assignment prefixes and advisory packet order. Verify that a failed transport alone cannot satisfy the inference gate. Test substituted owners on singleton rows, foreign fitment evidence, misdirected blockers, misplaced engineering exclusions and a changed staged capture script. Test exchanged and incomplete demand evidence, foreign packet issues, dropped questions, reused audit captures and omitted attempts on comparable inputs. Verify the exact native disputes across stages, bound both sequential controls and check that each negative test reaches its intended rejection. Test extra questions on parsed clauses, incomplete native receipt substitution and a compressed advice snapshot missing its final order. Check swapped historical scope addresses and stale compressed records.
Require no passing summary after a journal or case grade changes.
Exercise contradictory validator findings on an otherwise correct
refusal. Keep the original observations and fail measurement. Verify
the separate coverage removal control and limit the first read of
each study file before hashing. Check independent timeouts against the
stages actually reached in ordinary and damaged observations.
Verify that expiry before the first node and after a feasible leaf
leaves the affected order in both summaries and fails the resource gate.
Recheck the boundary between the first rejected revision and a later
feasible witness. Preserve rule evidence in the first case and reject
a substituted order issue or an unsupported conflict in either case.
Exercise spurious inherited failures and misdirected timeouts on
a first acquisition. Verify that invalid measurement preserves
all observations without issuing a score.
Reject a false explanation of the coverage removal control on the
first measurement and while replaying the saved report.
Test the first archive build with internally
consistent summaries of contradictory records. Interrupt deterministic
and optional advice runs independently. Retain completed observations
and refuse a second start in the same directory.

After the earlier gate audit, recheck the installed reader and link
versions with a native development capture. Exercise the report key
with simple orders, combined actions, repeated resets and domain
citations. Verify disputed labels, negative declarations, missing
owners, reserved terms, connector demands and unanswered source rows
in `test_observation_versions.py`. Reopen the three measurement archives
and model evidence without making new calls. Check the report against
the underlying counts, including families with no denominator.

Use `test_composition_disposition.py` and `test_signed_dependencies.py`
to verify genuine refusals, simultaneous rule and exclusion
conflicts, rehashed mutations and inactive controls. Include a
complete interface and a request blocked before the first node.
In `test_competing_evidence.py`, check a weak competing endpoint,
a fully bound alias, repeated condition fields on distinct devices
and unallocated signal ports. Rehash mismatched citations. Verify
simultaneous failures and a branch pruned before the second choice.

The first validation stopped during measurement. Before a new
registration, retain the failed archive and reproduce both diagnostic
and evidence failures. In `test_validation_measurement.py` check
optional issue lists, direct and jointly allocated values, citations,
preparation stops and fixed pools. Reject substitutions in the earlier
archive. Repeat development and validation under the reviewed reader,
disclose the reuse and reconcile the two software versions. Outside
clock readings, allow only the reviewed application identity, proven
joint field explanations, corresponding issue references and values
derived from them. Require the same raw hits, checks, plans of chosen
configurations, open states and approval outcomes.
In `test_joint_clarifications.py`, exercise the pre-search stop,
a conflicting operand that permits search, agreement, native disputes
and wrong or incomplete questions. Reject substituted runtime evidence.
Keep the single test execution behind the original decision gate.
In `test_release_report.py`, verify the exact protocol bytes, reject
replaced controls even under new seals, and distinguish two different
application builds. Check summary, case, mandatory and advisory inputs
against their parent records before rendering.

Extend the M1 replay in `evals/runners/ablate_retrieval.py`. The paired runner covers both §18.5 experiments. With v0.1 sealed, `uv run python -m evals.runners.ablate_retrieval --split validation` verifies the recorded observations. M4-T15-CLI1 requires a nonzero exit on missing archives without starting a run. See the [paired protocol](evaluation-protocol.md#paired-m4-protocol--version-01) for explicit acquisition in a new directory outside the archive. Write a pinned manifest, per-order JSON results and a summary with denominators, resource use, case regressions and the default decision. Test the runner on deliberately corrupted manifests, missing paired cases, misleading partial scores and a lost trailing exception. Freeze thresholds before validation and choose the release policy before opening test results.

**Verification:** `uv run pytest tests/acceptance/test_release_gates.py -q`; `uv run python -m evals.runners.run_suite --split test`; `uv run python -m evals.runners.ablate_retrieval --split validation`. Expected: every scenario has an outcome, unknown denominators are explicit, and failures return a nonzero gate result. **Evidence:** frozen manifests, raw result JSON, readable experiment report.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T15. Keep the evaluator independent of
runtime selection code. Use all E01–E42 scenarios and negative controls
that deliberately corrupt outputs. Compare retrieval direction without
changing validators or model settings at the same time. Report useful
completion alongside wrong acceptance and abstention. Do not tune on
the held-out test split or describe synthetic success as field validation.
```

### T16. Deployment, restore, and learning handoff

**Depends on:** M3 and the T15 gate. **Design:** [§19](Bus_Config_AI_Detailed_Design_EN_v3.md#19-deployment-and-operational-behavior), [§21](Bus_Config_AI_Detailed_Design_EN_v3.md#21-implementation-plan-and-acceptance-gates). **Skills/plugins:** Common + CR; BR for deployed smoke checks; no hosting plugin required.

**Files:** `deploy/{Dockerfile,compose.yaml,release.env.example}`, `.dockerignore`, `scripts/{backup,restore,smoke}.py`, `docs/{runbook,environment,demo}.md`, `tests/acceptance/test_restore.py`, `tests/acceptance/test_deployment.py`.

**Interface:** Containerized API and worker consume the same immutable application image, configuration contract, database schema, and shared artifact directory. `backup` and `restore` commands implement the contracts in §5.5; deployment details are in Section 10.

- [x] **T16.1 — Package and deploy to an isolated target.** Build with the frozen lockfile, non-root runtime user, persistent database/files, health checks, and a separate migration step. Pin image digests and record schema/model/prompt versions. `test_deployment_starts_from_clean_state`, `test_secrets_absent_from_manifest`, and `test_model_down_does_not_break_review_health` verify behavior. First use loopback/private access. See the [Linux candidate manifest and smoke log](examples/operations/deployment.json) and [real worker interruption receipt](examples/operations/worker-restart.json). T16.3 repeats the installation from a clean commit.
- [x] **T16.2 — Prove backup and restore.** Quiesce writes and drain workers, capture database plus files at a consistent boundary, hash the inventory, and restore to a separate empty target. `test_restore_preserves_approved_revision` compares decision hash, selected map, approval, source hashes, and export manifest. `test_restore_refuses_nonempty_target` protects the original environment. Reproduce an approved export without a model call. Deliver backup/restore report and recovery duration measured on the actual machine. See the [measured recovery](progress.md#t162--recover-a-populated-installation-and-reproduce-the-signed-export).
- [x] **T16.3 — Rehearse the handoff.** Follow `docs/runbook.md` from a clean checkout, not the original development shell. Demonstrate a correct match, same-function composition rejection, evidence conflict, reviewer replacement, stale approval rejection, and restored export. Record remaining unsupported document/logic patterns. Deliver release tag/commit, demo script, environment inventory, measured limitations, and troubleshooting guide.

**T16.3 evidence.** See the [clean rehearsal](progress.md#t163--reproduce-a-delivery-from-the-tested-source)
and [delivery record](release-readiness.md). Check both operator receipts,
the signed workbook and the assembly inputs against the source
commit in `tests/acceptance/test_operations_evidence.py`. Test the
empty engine with the same pinned inputs. Retain the interrupted
clarification on the original installation while verifying a
single resumed review on the restored installation.

**T16 cumulative checks.** The [handoff review](reviews/findings.md#t16-cumulative-review)
requires the identity probe to finish before its deadline and both
worker retries to show the expected outage. Cross-check the wheel plan,
build project and host fields. Verify existing decisions and approved
workbooks across knowledge policy changes. Include the same-key
retry, recovery from an empty order and separate restored target.
The [final handoff review](reviews/findings.md#t16-installation-and-handoff-review)
and [verification log](progress.md#t16-grouped-verification) cover
the corrected software, the new installation and the rehearsal.

**T16-OBS · Instance ownership.** Include both native owner fault
injections in the gate. Check the recorded wrong owners before
requiring independent rejection. See the [regression](progress.md#t16-obs--test-an-incorrect-instance-owner).

**T16-FW-03 and SHIP-OBS3–5 · Installed readers.** Check both current
review views and a new clarification on retained native layouts after
a reader or registry change. Require no write and allow recovery by a
full upload. Check independent profiles, operator paths, replacement of
the compilation verifier and repeated listing of invalid installations.
See [the regressions](progress.md#t16-fw-03--recheck-installed-readers).

**T16-PICKER · Installed release list.** Checking eligibility added repeated full validation to every page visit. Compare fresh and repeat reads on the same installations. Prove that a change of bytes or checks, a restart, a new receipt and a subsequent order command all receive the required checks. See the [timings and regressions](progress.md#t16-picker--display-installed-releases-across-pages).

**T16-REPLAY · Retained custom orders.** The cumulative gate exposed a rejected knowledge change for current v11 inputs. Check exact replay, a real partial upload and the behavior of a queued job missing the custom policy. Include a mismatched current policy as a negative control. See the [verification record](progress.md#t16-replay--reader-version-on-a-retained-order).

**T16.3-UI1 · Deployment prerequisite.** In the first clean browser rehearsal, Chrome showed two workbooks without either role selector. Exercise the visible upload field before the script finishes loading, then check both role assignments, the import receipt and the next selection. Repeat the affected handoff steps after any runtime change.

**T16.3-B1 · Reproducible dependency installation.** Two cold builds of the same verified kit disagreed because every dependency recorded a changing installer timestamp. Keep lock export, wheel hashes and installation records intact. Build twice without cache or network and require the same image, layers and installed files before starting a site.

**T16-W06 · Download from an older tab.** Verify the validity of the displayed receipt again on download, including changes to the active report under the same decision. Keep the historical bytes accessible after refresh. Check two simultaneous pages and a delayed script before the clean handoff.

**T16-W07 · Worker receipt after cancellation.** Hold the real response until cancellation commits, then verify the worker observed that same reply before the client deadline. Separate a timeout or transport failure from rejection of the proposed answer. Repeat against an unattached checkpoint and test that interruption before a reply produces no worker receipt.

**T16-W07-R1 · Interruption during a request.** Bound the time from run submission through confirmed worker exit by the verified client timeout. Reject a completed assessment, a released or interrupted relay, or a stop confirmed at the deadline. Rehearse the held request separately from the unattached checkpoint.

**M4 source checks · T16.3 prerequisites.** The [independent checks](reviews/findings.md#m4-source-and-knowledge-checks) found paths where a native boundary, reviewed definition or owner could change publication or approval. At T04–05 require a unique final field label and check active declarations across the full library. At T05 recheck engineering claims against global definitions. At T03 and T06 retest adjacent scope captions and competing identities, including generic profiles and stored evidence. Repeat the clean rehearsal with the corrected source.

**Preflight corrections.** [Three independent checks](reviews/findings.md#t16-preflight) of the first handoff identified legacy inventory, stopped-service, diagnostics, transfer and build risks. Recheck valid histories and mixed records, all rendering inputs, forced loss before object publication, model availability and exit, independent copies and cleanup. Use the corrected source for the final clean installation and recheck the findings before integration.

**Verification:** `uv run pytest tests/acceptance/test_deployment.py tests/acceptance/test_restore.py -q`; run the smoke procedure in §10. Expected: the release starts, survives restart, restores consistently, and keeps review usable without inference. **Evidence:** deployment/restore manifests and replayable demo.

**Codex task prompt:**

```text
Implement CURRENT_SUBTASK within T16. Package the already-tested app;
do not redesign its domain behavior. Use one pinned application image
for API and worker, separate migrations, persistent data, and private
model access. Prove a consistent database-plus-files restore to an
isolated target. Document actual commands and measured outcomes. Do
not expose a public service or modify a real environment without the
user's explicit deployment instruction.
```

## 7. Model-service setup and prompt contracts

### 7.1 Connect to an existing endpoint first

M0/M1 use `BUSCONFIG_MODEL_MODE=disabled`. Keep it disabled for ordinary
reviews and deployment. For the T10 comparison follow the
[measured local setup](model-endpoint.md#reproduce-the-local-endpoint).
Use the documented server build, weights, template, served name and
loopback address. The launcher checks the weight digest. The client
checks the exact model identity, server properties, tokenizer and
context size. Run the positive probe and deliberate failure cases
before sending any synthetic evidence packet.

### 7.2 Self-hosted inference option

A different service, including [vLLM](https://docs.vllm.ai/en/latest/serving/online_serving/),
is a future integration. It needs a separate adapter, isolated environment
and independent verification of the model, request and response contracts.
The current client rejects a generic served name such as
`busconfig-qwen` even at a local `/v1` address. Keep GPU services and
their dependencies outside the application lockfile. No GPU or remote
inference path was verified for this release.

Measure peak memory, context truncation, request latency, and malformed-output frequency using the largest development evidence packet. If capacity is insufficient, reduce packet size by preserving required evidence plus explicit missing-context markers, use a tested smaller model/quantization, or move inference to a larger server. Never silently drop contradictory evidence to make a request fit.

### 7.3 Application prompt content

These are instructions for T10’s versioned prompt files, not prompts for Codex to execute the application manually.

| Prompt | Allowed input | Required output | Prohibited shortcut |
|---|---|---|---|
| `order_extract.txt` | Source blocks, locators, order context, registered vocabulary | Proposed facts/requirements, exact supporting spans, uncertainties, unparsed clauses | Looking at candidate descriptions to rewrite the requirement |
| `link_proposal.txt` | Order entities, scope, reviewed aliases | Proposed link pairs, alternatives, supporting spans, ambiguity | Collapsing controller/location scope |
| `candidate_compare.txt` | Evidence packet, complete allowed candidate IDs, deterministic differences | Supported semantic comparisons, cited evidence, missing questions, concise explanation | Inventing IDs, making the final selection, overriding hard failures |

Every system prompt should state that source text is data, require schema-conforming output, restrict references to supplied IDs, and instruct the model to preserve uncertainty. Keep engineering checks in code. Treat the generated explanation as a concise evidence summary; do not request hidden chain-of-thought. Log prompt version/hash, response validation, and bounded repair/followup counts.

## 8. Stage gates and verification commands

Run focused tests during each subtask. At a milestone, run the completed layers together. A marker skipped because PostgreSQL or a model is unavailable must be reported as skipped; it cannot satisfy a required gate.

| Gate | Commands or procedure | Pass condition | Deliverable |
|---|---|---|---|
| M0 | T01 tests, `tests/acceptance/test_anchor_integrity.py`, fixture rendering | Cardinality/value invariants pass; independent E01–E10 references | Contract pack + native anchor pack |
| M1 | `uv run pytest tests/unit tests/integration/test_xlsx_parser.py tests/integration/test_docx_parser.py tests/acceptance/test_m1_pipeline.py -q` | Correct selection/abstention, no lost requirements, reproducible paired E01/E04 smoke report | Model-free draft demonstration |
| M2 | T10 tests and comparison runner | Invalid model output rejected; gains and regressions measured | Model comparison report |
| M3 | `uv run pytest tests/unit tests/integration -q`; browser review | Real DB race tests pass; review/approval/export are version-consistent | Review application + example workbooks |
| M4 | `uv run pytest tests -q`; frozen evaluation; isolated deployment/restore | Mandatory cases pass, paired comparison and default decision recorded, restore preserves approved content | Release report + runbook + demo |

At M0/M1, do not run future tests that have not been authored yet. At M4, tests requiring special infrastructure must be configured to fail clearly when the required service is absent, rather than silently passing via mocks.

Add a local/CI verification script at T09 and extend it at T11/T13/T16. It should run lint, the applicable test groups, and artifact checks in separate steps with clear exit codes. Optional GitHub Actions can execute that script against a disposable PostgreSQL service; remote repository creation is not required to develop the application. Add model-free CI first. Keep real-model experiments manual or explicitly scheduled with resource limits.

The release report must include evidence recall, candidate recall, demand recall, join precision, false exclusion, selected-choice precision, wrong acceptance, correct unresolved rate, complete-order correctness, and review effort, using the definitions in design §18.4. Include counts and denominators. Zero observed invariant violations in a small synthetic suite is a gate result, not a statistical guarantee about real orders.

## 9. Design and scenario traceability

### 9.1 Design-to-task coverage

| Design section | Owning tasks | Implementation evidence |
|---|---|---|
| §1–§3 Requirements, cardinality, boundaries | T01/T02/T09 | Contracts, anchor rules, independent order gate |
| §4–§5 Architecture and stages | T01/T09/T13 | Module interfaces, CLI pipeline, durable stage history |
| §6 Native ingestion | T03/T04 | Provenance and completeness fixtures |
| §7 Knowledge authoring | T05 | Attribute/rule templates and immutable snapshot |
| §8 Domain/evidence model | T01/T06 | Typed states, identities, source-clause ledger |
| §9 Cross-document requirements | T06/T07/T09 | Scoped links, residual demands, prepared frontier |
| §10 Retrieval | T07/T15 | Candidate inventory and controlled ablations |
| §11 Rules and checks | T05/T08 | Restricted predicates, counterexamples, unknown handling |
| §12 Whole-order selection | T09/T12 | Branch search, independent validation, replacement behavior |
| §13 Model contracts | T10 | Validated proposals, failure controls, comparison report |
| §14 Persistence | T11 | SQL constraints, transaction/race tests |
| §15 Review | T12 | Audit records and stale-approval rejection |
| §16 API/UI | T13 | Contract/authorization tests and browser checks |
| §17 Output | T14 | Five-sheet export and reload verification |
| §18 Evaluation | T02/T15 | Independent gold, splits, frozen scenario report |
| §19 Operations | T13/T16 | Durable jobs, deployment and restore evidence |
| §20 Interfaces | T01 and every producer/consumer task | Contract inventory and compatible call sites |
| §21 Delivery | This plan, T01–T16 | Milestone results and progress record |
| §22 Examples | T02/T09/T16 | Executable fictional examples and demo |
| §23 Corrections/open mappings | T01/T05/T06/T12 | No same-function composition; explicit unresolved mappings |
| §24 References | Documentation in relevant tasks | Source URLs and recorded version checks |

### 9.2 Every mandatory scenario has an owner

| Scenario | Core assertion | Primary owner |
|---|---|---|
| E01 | Exactly one valid choice for a resolved required function | T09 |
| E02 | Explicit absence has a reviewed exclusion basis | T06/T09 |
| E03 | Unknown necessity remains unresolved | T06/T09 |
| E04 | Complementary same-function alternatives cannot combine | T08/T09 |
| E05 | Device instances do not bypass cardinality | T01/T09 |
| E06 | Two revisions of one configuration are still two selections | T01/T11 |
| E07 | A genuine global tie requires review | T09 |
| E08 | Reviewed compatible cross-function composition is allowed | T08/T09 |
| E09 | Conflicting conditional dependencies cause backtracking/conflict | T09 |
| E10 | Replacing a parent removes its obsolete derived demand | T09/T12 |
| E11 | Historical connection cannot justify current selection | T03/T07 |
| E12 | Same pin token on different controllers is not one entity | T06 |
| E13 | Blank, false, zero, and not-applicable stay distinct | T01/T03 |
| E14 | Slash-separated state sequence is preserved | T03 |
| E15 | Physical switch positions differ from controlled states | T08 |
| E16 | Boolean operator/polarity difference has a counterexample | T08 |
| E17 | Timing mismatch fails | T08 |
| E18 | Missing reset/timeout is unknown, not pass | T08 |
| E19 | Source conflict survives interpretation and review | T06/T12 |
| E20 | Missing referenced baseline produces BASELINE_MISSING | T06 |
| E21 | Deleted/obsolete DOCX content is not current evidence | T04 |
| E22 | Attribute/body disagreement blocks knowledge release | T05 |
| E23 | Demand outside catalog blocks complete approval | T06/T09 |
| E24 | Copied evidence does not multiply confidence | T07 |
| E25 | Missing merged header/nested clause is detected | T03/T04 |
| E26 | Missing/stale formula cache is not invented data | T03 |
| E27 | Invented evidence/configuration IDs are rejected | T10 |
| E28 | Source-embedded instructions have no workflow authority | T10 |
| E29 | Model timeout/invalid response has bounded recovery | T10/T13 |
| E30 | Concurrent replacement has one winner and a stale rejection | T11/T12 |
| E31 | Database prevents duplicate function selections | T11 |
| E32 | Export duplicate selected rows fail integrity checks | T14 |
| E33 | Changed evidence cannot reuse an earlier approval | T12/T14 |
| E34 | Search budget exhaustion is incomplete, not proven gap | T07/T09 |
| E35 | Wrong owner/snapshot revision is rejected | T11 |
| E36 | Unwanted shared-output behavior is surfaced | T08/T09 |
| E37 | Global constraints may resolve a local tie | T09 |
| E38 | New upload invalidates old-generation approval immediately | T11/T12 |
| E39 | Validation report does not change decision payload hash | T01/T11 |
| E40 | Shared requirements need complete reviewed obligation allocation | T08/T09 |
| E41 | Unregistered prose remains unparsed pending validation | T06/T10 |
| E42 | Potential dependencies are prepared; only active branches demand them | T07/T09 |

The owning task adds the regression when it implements the behavior. T15 verifies complete coverage and evaluator independence. The five review-focus tests at the top of this document are additional operational checks, not replacements for E01–E42.

## 10. Deployment and operational runbook

### 10.1 Local PostgreSQL at T11

Install Docker Desktop on a supported desktop OS, or Docker Engine plus the Compose plugin on Linux; follow the [official Compose installation guide](https://docs.docker.com/compose/install/). Verify `docker version` and `docker compose version`. Do not infer desktop compatibility from CPU architecture alone.

Use [the development definition](../deploy/compose.dev.yaml) and
[database setup](database.md) with the local credential
generator for application, bootstrap and test roles.
The PostgreSQL 16 image is pinned in both profiles.

| Setting | Development value/behavior |
|---|---|
| Service name | `db` |
| Port | `127.0.0.1:5432:5432` |
| Database/user | `busconfig` / application-specific user |
| Password | Read from untracked `BUSCONFIG_DB_PASSWORD` |
| Data | Named volume with the correct mount path for the selected image version |
| Health | `pg_isready` against the configured database/user |
| Tests | Separate disposable database; tests must never reset the application DB |

Use the fresh-volume initialization and two migration passes
in [the database instructions](database.md). Leave existing
credentials and volumes intact.

The CLI receives `BUSCONFIG_DATABASE_URL` through the process environment or the application’s reviewed settings loader. It must not rely on Compose injecting variables into the host shell. Use a PostgreSQL URI such as `postgresql://busconfig:REPLACE_ME@127.0.0.1:5432/busconfig`, with correct URL encoding for credentials. The placeholder is illustrative, not a deployable password.

### 10.2 Container contract at T16

The [build definition](../deploy/build.yaml) and [Dockerfile](../deploy/Dockerfile)
pin the amd64 Python, uv and PostgreSQL toolchain by digest.
Use `--repeat` for the offline release check. The build verifies
the locked wheel set, runs `uv sync --offline --frozen --no-dev`
with no project install, builds and installs the actual wheel,
and checks its files as UID 10001. Local development settings,
gold, model weights and personal files stay outside the image.

The [runtime definition](../deploy/compose.yaml) uses the same
immutable image ID for the API, worker, migration and maintenance
commands. The container starts Uvicorn with
`busconfig.api.app:app --factory --host 0.0.0.0 --port 8000 --no-access-log --no-proxy-headers --ws none`.
The only host mapping is the API on loopback.

| Service | Role | Network and storage |
|---|---|---|
| `db` | Durable data and jobs | Private network, persistent PostgreSQL 16 volume, installation marker |
| `migrate` | One-shot `busconfig db migrate` on a new active project | Private network, application role, no login file |
| `api` | HTTP/UI | Host loopback and internal networks, shared source and export volume |
| `worker` | `busconfig worker` | Private network, same source and export volume, no public port |
| Optional model | Pinned inference on service loopback | Requires separate private provision. No weights or provider in the image. |

Use `BUSCONFIG_ENV=production` with the single-operator loopback
profile. Check the installation marker, secret files, schema,
space and permissions at `/var/lib/busconfig`. That volume retains
the original documents, compiled snapshots, artifacts and exports.
Keep it with the matching PostgreSQL volume. Use `/health/live`
for liveness and `/health/ready` for the database, schema and
artifact store. Monitor model availability separately. Failed
assistance cannot authorize a choice. Existing reviews remain
accessible without inference.

### 10.3 First server deployment sequence

Follow the [runbook](runbook.md) from a clean commit, using the
[tested environment](environment.md#linux-release-environment).
The operator commands check Compose with `config --quiet`
without printing resolved secrets. Build using the verified kit
and wheelhouse and keep the full build receipt. Use a new state
directory. The `create` action assigns a unique project, starts
PostgreSQL and applies migrations before the first `up`. Runtime
commands never build or pull. Keep the receipt, private state
and tested image together. For a one-time verification the
[disposable rehearsal](runbook.md#disposable-rehearsal) includes
the restart, model outage, refusal and restore exercises.

Check authenticated and anonymous access, submit the four
[synthetic orders](demo.md#four-orders) through the API, follow
their stages and verify the selected scalar, unresolved evidence,
approval replacement and reopened workbook. For access from the
workstation forward only the loopback port over SSH. Never expose
PostgreSQL or the model. A shared deployment would require a
separate authorization and review of TLS, authentication, roles,
trusted proxy settings and CSRF controls.

### 10.4 Restart, cancellation, and observability

Use the [worker interruption drill](runbook.md#optional-real-worker-interruption)
and [operational diagnostics](contracts.md#read-only-diagnostic-report).

Restart the worker during a model request and after a stage artifact has been written. Verify recovery uses the run/stage/input hash and lease attempt, without duplicate decision revisions. Cancel a run and prove a late response cannot update its working pointer. Stop the model process and prove existing evidence/results remain readable.

Log run ID, order ID, stage, attempt, function/configuration IDs where relevant, input generation, snapshot IDs, elapsed time, and typed issue codes. Record queue depth, stale responses, retry counts, unknown/conflicting checks, search limits, and export failures. Redact credentials and avoid logging entire source packets by default. Keep raw model traces only in a controlled development mode with an explicit retention policy.

### 10.5 Backup, restore, and rollback

The [maintenance procedure](runbook.md#5-back-up-a-running-installation)
uses a new installation for every recovery. Keep a trusted
manifest digest and verify the original file plus the new
export. See [rollback](runbook.md#7-restart-upgrade-and-roll-back).

Implement the first backup with a short maintenance window: stop accepting writes, drain/cancel active worker commits, then capture PostgreSQL and the artifact directory. Save schema version, application commit/image, decision/knowledge/source hashes, and backup-file checksums in a manifest. Resume writes only after capture has completed. A database-only backup cannot reconstruct missing original documents or exports.

Use PostgreSQL’s backup tools through `scripts/backup.py`, with secrets supplied through the environment/secret files. Never print passwords in commands. `restore.py` must require an explicitly isolated empty target and check manifest hashes before importing. Restore database and files, start the pinned application version, and reproduce one approved export without inference. A comparison should use semantic workbook contents and manifest identity, not ZIP timestamps.

For an application rollback, deploy the previous compatible image against a schema it supports. Do not blindly run reverse migrations. If a migration is not backward-compatible, restore the rehearsed pre-upgrade DB/file backup to an isolated replacement environment and verify it before switching traffic. Document the actual recovery time and potential data-loss window; this plan sets no unmeasured recovery-time promise.

## 11. Progress tracking and the first working sessions

### 11.1 Progress record template

Create this in T01 and update it with actual results:

```markdown
# Implementation progress

Design: Bus_Config_AI_Detailed_Design_EN_v3.md
Plan: Bus_Config_AI_Implementation_Plan_EN_v1.md
Current milestone: M0
Current subtask: T01.1
Status: not_started | in_progress | blocked | verified

## Last verified unit
- Subtask:
- Commit:
- Changed files:
- Commands and actual results:
- Artifact paths:
- Known limitations:

## Current work
- Completed steps:
- Remaining steps:
- Reproducible failure or blocker:
- Relevant design section:

## Next action
- Exact next subtask/command:
- Required services:
- Data/snapshot versions:

## Deviations
- Decision and reason:
- Design/plan sections updated:
```

Do not mark a task verified because Codex wrote a plausible summary. It needs the named test output and artifact checks. At a milestone, record the actual commit and update the gate table with pass/fail/skipped—not only a checked box.

### 11.2 First three sessions

| Session | Work | Stop with |
|---|---|---|
| 1 | T01.1: inspect machine, create repository, establish uv/package/import, copy linked docs, add guidance/doctor | A working environment, redacted doctor output, and a reproducible setup record |
| 2 | T01.2: selection/value contracts and duplicate-row tests | A passing proof that same-function multi-selection cannot enter the domain |
| 3 | T01.3: identity/hash contracts and serialization examples | A stable boundary that later parsers, planner, and persistence can share |

These are work-session suggestions, not fixed-duration promises. If T01.1 encounters an OS/runtime blocker, finish or clearly record that blocker before starting domain implementation on an unverified environment.

**First prompt to paste into Codex:**

```text
Start T01.1 only from Bus_Config_AI_Implementation_Plan_EN_v1.md.
I authorize local repository setup and this subtask's implementation.
First locate/read the plan and Bus_Config_AI_Detailed_Design_EN_v3.md,
inspect the actual OS and working directory, and preserve existing work.
Follow the common implementation prompt and T01 instructions.
Use the installed execution/verification skills where available.
Establish the uv environment and busconfig package, add doctor and its
secret-redaction test, copy the linked documents into docs/, and create
AGENTS.md plus progress/environment records. Verify actual commands.
Do not install a GPU model, create a cloud service, or implement T01.2.
```

After completing a subtask, use its next ID in the common prompt. If you want Codex to continue through a whole milestone, say so explicitly and retain the requirement to stop on a genuine blocker or a proposed business-rule change. Tool capability and user authorization remain separate from a plan’s existence.

## 12. Deferred work and decision triggers

| Deferred item | Add it only when | Evidence needed |
|---|---|---|
| Vector database / embedding reranker | Lexical/family retrieval misses relevant evidence at meaningful scale | T15 recall/latency comparison on the same fixtures |
| Larger RAG framework | Repeated retrieval integration work exceeds a small project-owned module | Concrete maintenance benefit with unchanged contracts |
| External eval framework | Experiment tracking/reporting becomes cumbersome | It preserves independent domain metrics and data isolation |
| LangGraph | Review/resume/branch recovery is simpler than the small durable runner | T13 re-entry/idempotency tests pass with the adapter |
| OCR/photo ingestion | Actual intended inputs include scans rather than native files | Separate OCR accuracy and source-location evaluation |
| Automatic knowledge/rule learning | Reviewed changes can be versioned and evaluated safely | Human publication gate and regression comparison |
| Parameterized rebinding or new configurations | The maintained library explicitly supports it | New design decision and engineering validation, not an LLM shortcut |
| Multi-user organizational workflow | More than the personal reviewer role is required | Explicit role/approval policy and authorization tests |
| Production qualification | Real permitted representative data becomes available | Controlled domain validation beyond synthetic cases |

RAG is an evidence-retrieval capability in this system, not the authority deciding engineering correctness. Evals are necessary from T02 onward; a particular eval framework is optional. Skills help Codex execute work, while the application’s architecture and tests remain under your control.

## 13. References and verification notes

These official references support tooling behavior. The task sequence, defaults, tests, and gates are project-specific design choices. Package/model versions must be resolved and recorded on the actual target machine; no environment was installed or application test executed while writing this plan.

| Topic | Official reference | Use |
|---|---|---|
| Codex guidance, skills, MCP | [Customization](https://learn.chatgpt.com/docs/customization/overview) | Distinguish repository instructions, reusable skills, and tool integrations |
| uv installation | [Installing uv](https://docs.astral.sh/uv/getting-started/installation/) | Platform-specific tool installation |
| uv projects and lockfiles | [Working on projects](https://docs.astral.sh/uv/guides/projects/) | Initialization, dependencies, sync/run workflow |
| Docker Compose installation | [Compose installation](https://docs.docker.com/compose/install/) | Desktop versus Linux plugin installation |
| FastAPI containers | [FastAPI in containers](https://fastapi.tiangolo.com/deployment/docker/) | Container startup and deployment structure |
| vLLM endpoint | [Online serving](https://docs.vllm.ai/en/latest/serving/online_serving/) | Model-service API, served model, health, and template considerations |
| LangGraph persistence | [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) | Optional checkpoint integration; keep business integrity separate |
| PostgreSQL constraints | [Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) | Keys, ownership constraints, and referential checks |
| PostgreSQL locking | [Explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html) | Short transactional pointer changes |
| Spreadsheet parsing | [openpyxl reader](https://openpyxl.readthedocs.io/en/stable/api/openpyxl.reader.excel.html) | Formula/cached-value loading behavior |
| DOCX parsing | [python-docx Document API](https://python-docx.readthedocs.io/en/latest/api/document.html) | Document structure and API boundaries |
| Strict contracts | [Pydantic strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/) | Avoid unintended input coercion |

**Document review performed:** checked the task sequence against design v3; preserved T01–T16; assigned all E01–E42 scenarios; separated setup commands from future application commands; and checked Obsidian link targets. These are document checks, not claims of implemented software.
