"""Acceptance tests exercise current development cases separately from the sealed study."""

from evals.runners import study

# Pin the expected reader independently of the runtime and the worker response.
# Keep the archived acquisition contract unchanged, including on historical replay.
DEVELOPMENT_COMPONENTS = {**study.COMPONENTS, "package": "xlsx-package-v26"}


def development_inputs(folder, work, revision):
    cases = study.inputs("development", folder, work, revision)
    return {
        name: {**pins, "components": DEVELOPMENT_COMPONENTS.copy()} for name, pins in cases.items()
    }
