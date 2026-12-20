# Development environment — T01.1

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
[model endpoint](model-endpoint.md). This is separate from any GPU or
shared service qualification.

## Model-free verification

For the full suite (`uv run pytest -q`) or `bash scripts/verify.sh`, first
configure `BUSCONFIG_TEST_DATABASE_URL` for the [disposable PostgreSQL database](database.md)
and a [local browser](#local-review-application-environment) with loopback access.
The script checks Ruff, runs the unit, integration, browser and acceptance
groups separately, verifies the recorded M1 and M2 artifacts and checks
whitespace. It replays deterministic controls without live inference.
Set `UV_OFFLINE=1` for an existing local cache. This local verification
script neither dispatches remote CI nor grants publication authority. See
[the demonstration](m1-demo.md) and [evaluation protocol](evaluation-protocol.md).

## 2026-12-15 · T11 local PostgreSQL

This workstation used a dedicated disposable Linux VM (Lima 2.3.1,
Ubuntu 24.04 amd64, no host mounts). Docker Engine 29.1.3 and Compose
2.40.3 ran the same [development definition](../deploy/compose.dev.yaml)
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
[application guide](api.md) for the server, access file and worker.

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
[replay and inspection notes](review-demo.md).
