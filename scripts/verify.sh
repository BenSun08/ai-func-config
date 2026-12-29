#!/usr/bin/env bash
# Run in a locked, synced checkout. Every failure propagates to the caller.
set -euo pipefail
cd "$(dirname "$0")/.."
export BUSCONFIG_MODEL_MODE=disabled
if [[ -z "${BUSCONFIG_TEST_DATABASE_URL:-}" ]]; then
    echo 'Set BUSCONFIG_TEST_DATABASE_URL for disposable PostgreSQL. See docs/operations/database.md.' >&2
    exit 2
fi
if [[ "${BUSCONFIG_RELEASE_WHEELS:-}" != /* ]]; then
    echo 'Set BUSCONFIG_RELEASE_WHEELS on the Linux host. See docs/operations/environment.md.' >&2
    exit 2
fi
if [[ "${BUSCONFIG_RELEASE_SUDO:-0}" != [01] ]]; then
    echo 'Set BUSCONFIG_RELEASE_SUDO to 0 or 1.' >&2
    exit 2
fi
if [[ "$OSTYPE" != linux* && -z "${BUSCONFIG_RELEASE_LIMA:-}" ]]; then
    echo 'Run on Linux or set BUSCONFIG_RELEASE_LIMA for a dedicated local VM.' >&2
    exit 2
fi
run_locked() { uv run --frozen "$@"; }
printf '%s\n' 'Checking lint and formatting'
run_locked ruff check --no-cache .
run_locked ruff format --check src synthetic evals tests scripts
printf '%s\n' 'Running unit tests'
run_locked pytest tests/unit -q
printf '%s\n' 'Running integration tests'
run_locked pytest tests/integration -q
printf '%s\n' 'Running browser tests'
run_locked pytest tests/browser -q
printf '%s\n' 'Running acceptance tests including Linux deployment and recovery'
run_locked pytest tests/acceptance -q
printf '%s\n' 'Checking recorded artifacts'
run_locked python -m scripts.check_artifacts
git diff --check
