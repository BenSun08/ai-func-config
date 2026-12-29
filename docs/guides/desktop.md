# Desktop development and evidence

Follow [the implementation plan](../design/desktop-implementation-plan.md)
and [current handoff](../status.md#desktop-next-action). Use Python 3.12 and
[the locked setup](contributing.md). All files below are invented. Run from
the checkout root and choose a new output directory.

## Service control

```sh
uv run --frozen python -m scripts.desktop_baseline
```

This checks the [D00.1 receipt](../examples/desktop/service-baseline.json)
at service base `f8bc3e9`. It compares all seven fresh E01 file digests
and their manifest, discovery and search budgets, and four paired smoke
cases against that base. The paired hashes omit only the five elapsed-time
samples per case via `measured_result`. Platform, dependency versions and
commit are printed separately. The script writes no reference files.

The unchanged base fails `uv run --frozen python -m scripts.check_artifacts`
and two of 36 cases in `uv run --frozen pytest -q tests/acceptance/test_m1_pipeline.py`.
The [demo](m1-demo.md) records the two knowledge pins. E01 retains identical
order bytes, the LEVEL-A.1 choice, four issues and a blocked report.
The knowledge identity differs in discovery, candidate material, preparation,
plan and decision bindings. This changes validation and manifest identifiers
and the three identity lines of the draft. For each paired case the only
changed leaf fields after timing removal were knowledge_snapshot_id,
knowledge_hash, raw_artifact_hash, trace_hash, preparation_hash,
decision_hash and report_hash. Selection and eligibility stayed the same.
D00 checks stability across desktop changes. Service release replay remains
open until the historical comparison is resolved separately.

## Prism development orders

```sh
uv run --frozen python -m synthetic.renderers.desktop --output runtime/prism
uv run --frozen pytest -q tests/desktop
```

This creates a versioned inventory, library, blank template, draft experience
and four orders under `orders/`. Each has vehicle, pin, switch and logic
workbooks, historical observations and two devices for one function.
`complete` and `alternative` exercise different choices across nine systems.
`conflict` contains two incompatible fan observations. `missing` lacks a
trim condition. The CALL-GLOW example connects two systems.

The [offline inventory](../../evals/desktop/inventory.py) assigns all
four to one exposed development family. Each system has two [synthetic
choice controls](../../tests/desktop/expected.py) and two cases reserved
for checking blockers without whole-order labels. There are zero independent
validation or blind families. The older Mica study covers a different
catalog. None of these counts provides an estimate of field accuracy.
