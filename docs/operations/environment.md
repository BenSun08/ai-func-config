# Development and Linux environments

For the current release use the [Linux inventory](#linux-release-environment)
and [full test setup](#configure-the-full-test-suite). Earlier observations
below identify the original baseline and changes in prerequisites.

## Development environment — T01.1

Observed on 2026-11-17 (Asia/Shanghai), on the existing local checkout.
This is a local baseline inventory, not a deployment or inference qualification.

| Item | Observed result |
| --- | --- |
| OS | macOS 26.7.1, build 25G241 (`sw_vers`) |
| Architecture | x86_64 (`uname -m`) |
| CPU | Intel Core i5, 2 GHz, 4 cores reported by `system_profiler SPHardwareDataType` |
| RAM | 16 GB reported by `system_profiler` |
| Disk | 466 GiB total, 36 GiB available on workspace volume (`df -h .`); transient measurement |
| GPU | Intel Iris Plus Graphics, integrated, dynamic VRAM max 1536 MB, Metal supported |
| GPU driver | No separate driver version reported; no CUDA/inference stack installed or tested by this task |
| Python baseline | CPython 3.12.1, existing Homebrew interpreter; `.python-version` selects 3.12 |
| Other initial Python | `python3 --version`: 3.13.7; original project `.venv`: 3.15.2 |
| Git | 2.43.0 |
| uv | 0.13.8 (3d97a6aad, x86_64-apple-darwin) |
| Docker / Compose | `docker` not on PATH; neither needed for T01.1 |
| Skills used | Installed superpowers 7.0.1: executing-plans, test-driven-development, verification-before-completion; local scoped self-review, no delegation |

The sandbox denied `sysctl -n machdep.cpu.brand_string hw.memsize`; the profiler
also warned that CPU/cache sysctl queries were restricted. CPU/core details above
are the profiler's reported values, not independently confirmed measurements.
Machine serial numbers/UUIDs were excluded from the inventory.

## Reproducible package baseline

`uv sync` resolved 26 packages and installed 25, including this project, on Python
3.12.1 without changing the supplied dependency lower bounds. The lockfile is the
full version/hash record. Verified direct versions:

| Runtime | Version | Development | Version |
| --- | --- | --- | --- |
| pydantic | 2.14.3 | pytest | 9.2.0 |
| openpyxl | 3.1.5 | pytest-cov | 7.1.0 |
| python-docx | 1.2.0 | ruff | 0.17.5 |
| PyYAML | 6.0.3 | uv_build (build backend) | 0.13.8 |
| httpx | 0.28.1 | | |

The installed package imports as `busconfig`; distribution metadata remains
`ai-func-config==0.1.0`. Doctor's verified default report has environment
`development`, model mode `disabled`, data path `runtime/data`, and `writable: true`.

## Reproduction and sandbox notes

For a first check from the repository root, use the default disabled model
mode. After dependency installation these checks need no database, browser
or running service.

```sh
uv sync --locked
uv run python --version
uv run python -c 'import busconfig'
uv run busconfig doctor
uv run pytest tests/unit/test_selection_contracts.py tests/unit/test_settings.py -q
uv run ruff check .
```

The initial sandbox invocation could not write the default uv cache. Subsequent
sandbox checks set `UV_CACHE_DIR=/tmp/busconfig-uv-cache`. Initial dependency
resolution with that cache hit blocked DNS; approved `uv sync` outside the sandbox
then succeeded. No application-network permission or service connection is needed.
`uv build --out-dir /tmp/busconfig-t011-dist` also succeeded using the build backend.

At T01.1 only this macOS/Python combination was exercised. For the later
T10.1 offline CPU server, exact hashes, probe and controlled failures see
[model endpoint](../reference/model-endpoint.md). This is separate from any GPU or
shared service qualification.

## Model-free verification

For the full suite (`uv run pytest -q`) or `bash scripts/verify.sh`, first
configure `BUSCONFIG_TEST_DATABASE_URL` for the [disposable PostgreSQL database](database.md)
and a [local browser](#local-review-application-environment) with loopback access.
Also configure [Linux release checks](#configure-the-full-test-suite).
The script checks Ruff, runs the unit, integration, browser and acceptance
groups separately, verifies recorded M1, M2 and frozen M4 artifacts
and checks whitespace. It replays deterministic controls without live inference.
Set `UV_OFFLINE=1` for an existing local cache. This local verification
script neither dispatches remote CI nor grants publication authority. See
[the demonstration](../guides/m1-demo.md) and [evaluation protocol](../evaluation-protocol.md).

## 2026-12-15 · T11 local PostgreSQL

This workstation used a dedicated disposable Linux VM (Lima 2.3.1,
Ubuntu 24.04 amd64, no host mounts). Docker Engine 29.1.3 and Compose
2.40.3 ran the same [development definition](../../deploy/compose.dev.yaml)
as the [local setup](database.md). Used
`postgres:16-bookworm@sha256:cd0e9518bda5f2ea667ff84d22795d089720c883f288e215d97ce57437e8ef37`
with server PostgreSQL 16.16. Verified the health check and both
non-superuser roles from the host through private loopback forwarding
from port 15432 to guest loopback 5432. No shared host paths, published
non-loopback database ports or existing application credentials were needed.
The image replaces neither the project's external backups nor the need
to validate the next upgrade on an isolated restored copy.

## Local review application environment

The T13 lock adds FastAPI 0.168.1, Starlette 1.10.0, Uvicorn 0.57.0,
Jinja2 3.1.6 and python-multipart 0.0.34. Development dependencies
include Playwright 1.66.0 and pytest-playwright 0.10.0. A browser
binary is a separate prerequisite for UI checks. See the
[application guide](../reference/api.md) for the server, access file and worker.

For these checks the Playwright driver ran a local headless Chrome
158 binary on macOS, with temporary browser data and no external UI
requests. To select a binary set `BUSCONFIG_CHROMIUM_PATH` to the path
of a compatible Chromium or Chrome executable. By default tests try
`chromium`, `google-chrome`, the macOS Google Chrome application and
finally Playwright's installed Chromium. With no local binary install
a compatible one before testing, for example using
`uv run --frozen playwright install chromium` in a connected setup.
There is no automatic skip. The local server and browser checks need
permission to open loopback sockets. See the
[replay and inspection notes](../guides/review-demo.md).

## Linux release environment

Use the [operator runbook](runbook.md) with the [tested source](release-readiness.md) for a dedicated disposable
Linux x86-64 host. The source checkout and the operator kit serve
different roles. Assemble on a machine with the locked development
dependencies. The Linux operator uses the standard library, local
Docker and the prepared wheel directory. No uv installation on the
guest, external model, network registry or development database is
required at deployment time.

| Component | Observed with the 0.1.1 candidate |
|---|---|
| Assembly | Intel macOS 26.7.4, Git 2.43.0, CPython 3.12.1, uv 0.13.8, local wheel and source cache |
| Rehearsal | Dedicated Lima VM, Ubuntu 24.04 amd64, kernel 6.8.0-147-generic, no workstation mounts |
| Resources | 2 virtual CPUs, 4,104,110,080 bytes reported RAM, 15 GiB root, 6.4 GiB free at the first check, 1.3 GiB during workbook inspection and 2,086 MiB after closing Calc |
| Operator | Regular account, Python 3.12.3, Bash, GNU tar, sha256sum, local Docker socket via noninteractive sudo |
| Engine | Docker 29.1.3 with the containerd image store and overlayfs, Compose 2.40.3+ds1-0ubuntu1~24.04.1 |
| Containers | Python 3.12.16 slim Bookworm, PostgreSQL 16.16, uv 0.13.8 for building, 32 [locked wheels](../../deploy/runtime-wheels.sha256) |
| Application | `ai-func-config==0.1.1`, six schema migrations, `workflow-v5`, `workbook-v5`, application UID/GID 10001 |
| Access | Loopback-only API, authenticated single reviewer, SSH loopback forwarding to the VM, no externally published service |
| Inference | Disabled by default. The separate [CPU experiment](../reference/model-endpoint.md#reproduce-the-local-endpoint) runs on the workstation via a private socket only during the interruption drill. |

Capacity requirements for larger workloads remain UNKNOWN. The [deployment
receipt](../examples/operations/deployment.json) records the full image
IDs, layers, toolchain references, prompt, schema and runtime hashes.
The [worker drill](../examples/operations/worker-restart.json) records
provider identity and attempts. Keep the source, kit, build record
and original wheels for recovery. Retain Git history to identify
the tested source and its relation to the integration commit.

### Configure the full test suite

Use a complete, isolated Git checkout with the development
dependencies. Configure a [marked disposable test database](database.md)
and [local Chromium](#local-review-application-environment).
Do not use an application or recovery database for pytest.
If you set `TMPDIR` or `pytest --basetemp`, use a fresh private test directory
owned by the current account and its primary group. Operator tests create
private state there. The directory must be outside the source checkout.
Use an absolute path without symlinks or traversal segments. Use only
ASCII letters, digits and `._/-` in the path. On macOS a parent
under `/private/tmp` can pass down a different group. Check `ls -ldn`
against `id -u` and `id -g`. Choose a suitable parent for the test
directory if the group differs. Keep the Linux ownership checks enabled.
Prepare the Linux dependencies from [runbook step 2](runbook.md#2-verify-the-transfer-and-local-dependencies)
on a dedicated local Docker host. Set the following variables in
the **source checkout** shell.

```bash
export BUSCONFIG_MODEL_MODE=disabled
export BUSCONFIG_RELEASE_WHEELS=/absolute/linux/path/to/wheels
export BUSCONFIG_RELEASE_SUDO=1
```

Replace the sample path with the actual absolute directory on
Linux. Use `BUSCONFIG_RELEASE_SUDO=0` if the regular account can
already use the local socket. For a Linux host run directly.
For a workstation using a local Lima VM add the following.

```bash
export BUSCONFIG_RELEASE_LIMA=bc
limactl list "$BUSCONFIG_RELEASE_LIMA"
```

Substitute the dedicated VM name. The test driver uses
`limactl shell --workdir=/tmp` and pipes the kit over stdin.
For an isolated Lima configuration keep `limactl` on PATH,
set `LIMA_HOME` to its existing private state directory and
`BUSCONFIG_RELEASE_LIMA_HOME` to the HOME used to create the
instance if it differs from your shell's. Use the same
`XDG_CACHE_HOME` if applicable. These settings are unnecessary
on native Linux. The browser and PostgreSQL tests still run
where pytest runs. Keep both accessible over local loopback.

```bash
uv run --frozen pytest tests/acceptance/test_deployment.py tests/acceptance/test_restore.py -q -s
bash scripts/verify.sh
uv run --frozen pytest tests -q
```

The first command isolates Linux deployment and recovery. The last
two are grouped and single-run routes through all tests.
Each full invocation performs its own two builds, synthetic orders
and restore. Expect private archives and local image caches to
consume space. No shared application should use this Docker host.
Real inference interruption is a separate
[manual drill](runbook.md#optional-real-worker-interruption).
