# Bus function configuration

The Windows workstation and the Python service share a selection engine.
Each function can select **one complete configuration at most**. Missing
evidence, source conflicts and unverified behavior remain visible.

**Working on the repository?** Start with [AGENTS.md](AGENTS.md).
[Resume implementation](docs/status.md) or [find a specific task](docs/README.md).

The workstation supports standardized synthetic inputs. The
[native engineering migration](docs/design/selection-implementation-plan.md)
is planned. The shell commands below cover the service and CLI.

| To try | Start here |
|---|---|
| Desktop workflow with synthetic orders | [Workstation walkthrough](docs/guides/desktop.md#workstation-walkthrough) and [Windows evidence](docs/operations/desktop.md) |
| A model-free draft without services | [Local setup](#local-setup) and [native draft](#run-a-native-draft) |
| Interactive review in a local browser | [Development walkthrough](docs/guides/review-demo.md) |
| Four example orders and a signed workbook | [Demonstration and learning guide](docs/guides/demo.md) |
| Private Linux installation, backup and restore | [Operator runbook](docs/operations/runbook.md) and [delivery record](docs/operations/release-readiness.md) |
| Measurement results and limitations | [Frozen v0.1 study](evals/reports/release-v0.1.md) |

Use synthetic inputs only. The 0.1.1 package defaults to function
discovery with the model disabled. Use the commands below in the
**source checkout**. If reading this inside a Linux kit, keep the
matching source checkout for the linked guides and evaluation
materials. The kit includes operator scripts and four orders under
`demo/`. Follow the runbook from the verified transfer step.

## Engineering guides

Synthetic-data application following the [detailed design](docs/design/Bus_Config_AI_Detailed_Design_EN_v3.md)
and [implementation plan](docs/design/Bus_Config_AI_Implementation_Plan_EN_v1.md).
Local work covers immutable [contracts](docs/reference/contracts.md), native
XLSX and DOCX ingestion, reviewed [knowledge](docs/guides/knowledge-authoring.md),
[order interpretation](docs/reference/source-language-templates.md), [retrieval](docs/reference/retrieval-baseline.md),
[engineering validation](docs/reference/engineering-validation.md) and
[model-free drafts](docs/guides/m1-demo.md). An optional [local model adapter](docs/reference/model-endpoint.md)
provides advisory proposals. Both the [original comparison](evals/reports/m2-comparison.md)
and the [current order check](docs/reference/model-endpoint.md#current-custom-order-comparison)
found no useful live gain.
See the [local PostgreSQL setup](docs/operations/database.md) for schema migrations.
The [worker guide](docs/reference/api.md) covers the durable queue, restart
demonstration, model fallback and shared artifact directory.
The [interactive demo](docs/guides/review-demo.md) walks through local sign-in,
native import, evidence comparison, replacement, approval and export in a browser.

For a release that needs review after an upgrade, follow the
[order recovery steps](docs/reference/api.md#recover-an-order-after-a-knowledge-change).
Compare a [draft](tests/fixtures/exports/draft.xlsx) and the
[earlier approval](tests/fixtures/exports/approved.xlsx) using the
[workbook guide](docs/reference/export-columns.md).
The [progress ledger](docs/history/progress.md) records commands and local integration.

## Local setup

Use Python 3.12 and uv (verified versions and hardware are in
[environment.md](docs/operations/environment.md)). From the repository root:

```sh
uv sync --locked
uv run python -c 'import busconfig'
uv run busconfig doctor
```

The distribution retains the repository name `ai-func-config`; the import package
is `busconfig` and the console command is `busconfig`. `uv.lock` pins resolved
dependencies. No database, Docker, GPU, model endpoint or credentials are needed
for the disabled baseline.

`doctor` prints JSON with Python/application/library versions, environment, model
mode, and the data directory's write check. It creates the configured data directory
if absent, writes and removes a temporary probe, and does not contact external
services. Exit codes: `0` local checks succeeded, `2` invalid settings/arguments,
`3` data-directory operation failed. Success does not establish model or database
connectivity, or validate a bus configuration.

## Run a native draft

Use fresh output paths from the repository root.

```sh
uv run python -m synthetic.renderers.demo --output runtime/demo
uv run busconfig knowledge compile --input runtime/demo/knowledge --output runtime/demo-release --publish
uv run busconfig run --order runtime/demo/orders/E01 --knowledge runtime/demo-release --model disabled --output runtime/demo-run
```

Open `runtime/demo-run/draft.md` or see the
[recorded draft](docs/examples/m1/E01/draft.md).
[The demonstration guide](docs/guides/m1-demo.md) describes the conflict,
connected behavior and complete signed schedule examples.

## Settings

[.env.example](.env.example) documents the process-environment variables. The
application does not automatically load or execute `.env` files. For example:

```sh
BUSCONFIG_DATA_DIR=./runtime/local-data BUSCONFIG_MODEL_MODE=disabled uv run busconfig doctor
```

Supported diagnostic mode names are `disabled` (default), `fake`, and `http`.
The doctor checks that `http` has a model name and HTTP(S) URL. The inference
client additionally requires the pinned local model on an explicit loopback
port. One request runs at a time. The default deadline is 120 seconds,
with up to two transport retries, one format repair and two optional
follow-ups per function. Preparation and search limits must be positive.
Credentials and endpoint values are omitted from diagnostic reports, and credential values embedded in diagnostic paths are
redacted. Invalid settings report field names without input values.

Keep actual credentials in an untracked environment or secret store. Only invented
engineering inputs may be used in this independent project.

## Verification

Integration and full-suite checks require the dedicated PostgreSQL test
URL from the [database guide](docs/operations/database.md). Browser checks require a
[compatible Chromium binary](docs/operations/environment.md#local-review-application-environment).
Deployment and recovery checks require a dedicated Linux Docker
host, the pinned local images and a verified wheelhouse. Configure
the [full test environment](docs/operations/environment.md#configure-the-full-test-suite)
before running all groups. Use a clean checkout so that local data
stays outside test discovery. Unit tests and the model-free draft
run independently of those services.

Run the grouped local checks and inspect the [paired results](evals/reports/m1/summary.md).
[The evaluation protocol](docs/evaluation-protocol.md) explains how to reproduce
the row, function and hybrid comparisons from native sources.

```sh
bash scripts/verify.sh
uv run pytest tests/unit/test_identity_contracts.py -q
uv run pytest tests/unit/test_selection_contracts.py tests/unit/test_settings.py -q
uv run pytest tests/unit -q
uv run pytest -q
uv run ruff check .
```

## Recheck the frozen study

Read the [Mica evaluation decision](evals/reports/release-v0.1.md)
alongside the [measurement protocol](docs/evaluation-protocol.md)
and the [scenario register](evals/gold/release-v1/mandatory.json).
For v0.1 the default is function discovery with the model disabled.
It completed 3/9 validation orders and 5/6 held-out orders.
[The decision record](docs/history/decisions.md#where-the-selected-policy-still-fails)
explains the missed choices. The report includes per-family counts, the
failed first validation and the cost of reusing known cases.
The [policy record](evals/reports/v0.1/decision.json) predates
the single held-out run. Review time and human corrections were
not measured. These synthetic results cannot establish field accuracy.

To check the committed evidence, use a clean, complete checkout.
Run the artifact check first. Stop on any missing file or mismatch.
The following commands verify saved observations without contacting
a model or running the application on the held-out orders.

```sh
set -e
uv run --frozen python -m scripts.check_artifacts
uv run --frozen python -m evals.runners.ablate_retrieval --split study-dev
uv run --frozen python -m evals.runners.ablate_retrieval --split validation
uv run --frozen python -m evals.runners.run_suite --split test
```

Both paired commands fail if any required archive is missing.
To measure the current code on the 14 development orders, use a
fresh directory outside `evals/reports`. Follow the
[paired protocol](docs/evaluation-protocol.md#paired-m4-protocol--version-01).
Keep the new measurement separate from v0.1.

To repeat the mandatory scenarios, start the isolated test services
described above and follow the [matrix procedure](docs/evaluation-protocol.md#reproduce-the-mandatory-matrix).
It writes a new receipt at a fresh path. Keep the frozen reports
and their inputs intact.

See
[progress.md](docs/history/progress.md) for exact commands, observed results, scope
decisions, remaining limitations and the next subtask.
