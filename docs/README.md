# Documentation map

**Ongoing work** → [current task and blockers](status.md) → one linked task.
For a specific change, use the corresponding row below. Open the referenced
section, implementation and tests. See the [glossary](../GLOSSARY.md)
when a term is unclear.

[Setup](guides/contributing.md#prepare-a-change) · [Verification matrix](guides/contributing.md#select-verification-by-impact) · [Regression triage](guides/contributing.md#investigate-a-failure) · [Commit through merge](guides/contributing.md#review-and-hand-off)

## Choose a task

### Desktop and repository

The [host and UI](../desktop/) use a [Python worker](../src/busconfig/desktop/)
and SQLite. The service uses [its own workflow](../src/busconfig/workflow/)
and PostgreSQL. Both reach the [selection engine](../src/busconfig/pipeline.py).
The [independent scorer](../evals/desktop/) stays outside both runtimes.

| Change | Read first | Entry points | Focused tests |
| --- | --- | --- | --- |
| Setup, documentation, CI or PR | [Contributor workflow](guides/contributing.md) | [check_repo.py](../scripts/check_repo.py) | [`unit/test_check_repo.py`](../tests/unit/test_check_repo.py) |
| Windows desktop or new product scope | [Desktop decisions](design/desktop.md) and [implementation plan](design/desktop-implementation-plan.md) | [Code reuse assessment](design/desktop-implementation-plan.md#code-reuse-assessment) | [Desktop guide](guides/desktop.md) and [phase checks](design/desktop-implementation-plan.md#verification-contract) |
| Native inputs and selection | [D14–D20 tasks](design/selection-implementation-plan.md), [contract](design/selection-core.md) and [decision](design/adr/0001-shared-selection.md) | [Original documents](guides/desktop.md#original-document-walkthrough), [desktop runs](../src/busconfig/desktop/runs.py), [shared pipeline](../src/busconfig/pipeline.py) | [First result](../tests/desktop/test_r0.py), [quality](../tests/acceptance/test_desktop_quality.py) |
| Independent reference alignment | [Native inventory](operations/desktop-quality.md#native-reference-inventory), [comparison reports](operations/desktop-quality.md#native-comparison-reports) and [reconciliation](design/selection-core.md#7-reference-reconciliation) | [Offline reader](../evals/selection/reference.py), [scorer](../evals/selection/coverage.py) | [Synthetic references](../tests/unit/test_reference_alignment.py), [counts](../tests/unit/test_reference_report.py), [isolation](../tests/desktop/test_reference_isolation.py) |
| Workstation UI or local worker | [Workstation checks](guides/desktop.md#workstation-checks) and [pipe protocol](guides/desktop.md#worker-protocol-v1) | [UI](../desktop/ui/), [command dispatch](../src/busconfig/desktop/application.py) | [Chromium](../desktop/tests/test_ui.py), [worker](../tests/desktop/test_workstation.py) |
| Desktop installation, upgrades and recovery | [Offline delivery](operations/desktop.md) | [Installer](../desktop/installer/), [backup](../src/busconfig/desktop/backup.py) | [Recovery](../tests/desktop/test_recovery.py), [Windows rehearsal](../desktop/tests/rehearsal.ps1) |
| Desktop R0 quality | [Blind decision procedure](operations/desktop-quality.md) | [Study runner](../evals/desktop/study.py), [scoring](../evals/desktop/score.py) | [Desktop quality controls](../tests/acceptance/test_desktop_quality.py) |

### Shared engine and service

Section numbers refer to [service design v3](design/Bus_Config_AI_Detailed_Design_EN_v3.md).
Paths start at [src/busconfig](../src/busconfig/) or at the root for a
leading slash. Test selectors are relative to [tests](../tests/).

| Change | Read first | Entry points | Focused tests |
| --- | --- | --- | --- |
| Service behavior and invariants | [Design v3](design/Bus_Config_AI_Detailed_Design_EN_v3.md) §§1–5, 8 and [contracts](reference/contracts.md) | [`domain/`](../src/busconfig/domain/), [`pipeline.py`](../src/busconfig/pipeline.py) | [`unit/test_identity_contracts.py`](../tests/unit/test_identity_contracts.py) |
| Workbook or document ingestion | [DOCX profile](reference/docx-profile.md), design §6 | [`ingest/`](../src/busconfig/ingest/) | [`integration/test_xlsx_parser.py`](../tests/integration/test_xlsx_parser.py), [`integration/test_docx_parser.py`](../tests/integration/test_docx_parser.py) |
| Knowledge and requirements | [Authoring](guides/knowledge-authoring.md), [source templates](reference/source-language-templates.md), §§7, 9 | [`knowledge/`](../src/busconfig/knowledge/), [`orders/`](../src/busconfig/orders/) | [`unit/test_rules.py`](../tests/unit/test_rules.py), [`unit/test_order_interpretation.py`](../tests/unit/test_order_interpretation.py) |
| Matching, constraints and selection | [Retrieval](reference/retrieval-baseline.md), [validation](reference/engineering-validation.md), §§10–12 | [`retrieval/`](../src/busconfig/retrieval/), [`validation/`](../src/busconfig/validation/), [`selection/`](../src/busconfig/selection/) | [`unit/test_retrieval.py`](../tests/unit/test_retrieval.py), [`unit/test_candidate_validation.py`](../tests/unit/test_candidate_validation.py), [`unit/test_selection_contracts.py`](../tests/unit/test_selection_contracts.py) |
| Model behavior | [Local endpoint](reference/model-endpoint.md), §13 | [`models/`](../src/busconfig/models/), [`prompts/`](../src/busconfig/prompts/) | [`unit/test_model_contracts.py`](../tests/unit/test_model_contracts.py) |
| Storage and recovery | [Development database](operations/database.md), §14 | [`persistence/`](../src/busconfig/persistence/), [`workflow/`](../src/busconfig/workflow/), [`/migrations/`](../migrations/) | [`integration/test_revision_repository.py`](../tests/integration/test_revision_repository.py) |
| Review, API and UI | [Transitions](reference/review-transitions.md), [HTTP contract](reference/api.md), §§15–16 | [`review/`](../src/busconfig/review/), [`api/`](../src/busconfig/api/), [`ui/`](../src/busconfig/ui/) | [`integration/test_http_api.py`](../tests/integration/test_http_api.py), [`browser/test_review_flow.py`](../tests/browser/test_review_flow.py) |
| Export | [Column contract](reference/export-columns.md), §17 | [`export/`](../src/busconfig/export/) | [`integration/test_workbook_export.py`](../tests/integration/test_workbook_export.py), [`browser/test_export_flow.py`](../tests/browser/test_export_flow.py) |
| Evaluation | [Synthetic data](reference/synthetic-data.md), [frozen protocol](evaluation-protocol.md), §18 | [`/synthetic/`](../synthetic/), [`/evals/`](../evals/) | [`acceptance/test_release_report.py`](../tests/acceptance/test_release_report.py) |
| Release and recovery | [Environment](operations/environment.md), [operator runbook](operations/runbook.md), [release evidence](operations/release-readiness.md) | [`operations/`](../src/busconfig/operations/), [`/deploy/`](../deploy/), [`/scripts/`](../scripts/) | [`unit/test_release_bundle.py`](../tests/unit/test_release_bundle.py), [`acceptance/test_operations_evidence.py`](../tests/acceptance/test_operations_evidence.py) |

For a walkthrough use the [model-free draft](guides/m1-demo.md),
[review demo](guides/review-demo.md) or [end-to-end demo](guides/demo.md).
For service task IDs and dependencies search the [implementation plan](design/Bus_Config_AI_Implementation_Plan_EN_v1.md)
by task number. It records the service milestones. The desktop has separate requirements.

## Where to write

| Directory | One home for each kind of material |
| --- | --- |
| [design](design/) | Product scope, architecture, decisions, implementation plans and acceptance design |
| [guides](guides/) | Step-by-step tasks for developers and users |
| [reference](reference/) | Current interfaces, input semantics, validation and domain behavior |
| [operations](operations/) | Environment inventory, deployment, recovery and release records |
| [examples](examples/) | Synthetic artifacts and their local captions. Keep reusable blank forms in [templates](../templates/). |
| [history](history/) | [Verification through PR 26](history/verification-through-pr26.md), earlier [ledger](history/progress.md), [decisions](history/decisions.md), [review notes](history/findings.md) and [past goal](history/persistent-goal.txt). Search by ID when investigating earlier behavior. |

Keep standing rules in [AGENTS.md](../AGENTS.md). Replace the active entry
in [status.md](status.md) when work advances. Treat archived goals as history.
Use Git and PRs for per-change history. Link a maintained page from this index
instead of copying it elsewhere. Keep generated measurements in [evals/reports](../evals/reports/).
The protocol is hashed at its original path. Six title-only forwarding pages
at this level keep frozen links usable. Do not add content to those pages.
