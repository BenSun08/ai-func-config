#!/usr/bin/env bash
# Run in a locked, synced checkout. Every failure propagates to the caller.
set -euo pipefail
cd "$(dirname "$0")/.."
export BUSCONFIG_MODEL_MODE=disabled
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
printf '%s\n' 'Running acceptance tests'
run_locked pytest tests/acceptance -q
printf '%s\n' 'Checking recorded artifacts'
run_locked python -m scripts.check_artifacts
git diff --check
