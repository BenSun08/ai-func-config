# Model-free native demonstration

Run from a locked Python 3.12 checkout. Use fresh paths. All examples are
fictional. These commands create local source files, a validated local
snapshot and a draft. They do not contact a model, database or remote service.

```sh
uv sync --locked
uv run python -m synthetic.renderers.demo --output runtime/demo
uv run busconfig knowledge compile --input runtime/demo/knowledge --output runtime/demo-release --publish
uv run busconfig run --order runtime/demo/orders/E01 --knowledge runtime/demo-release --model disabled --output runtime/demo-run
```

For the original plan's E01 command, the logic workbook in the earlier
anchor pack is byte-identical. Use the extended reviewed release above
as its knowledge input. The smaller historical T05 example does not
declare every engineering condition. Draft compilation without
`--publish` does not produce a runnable release.

The path supplied to `--knowledge` is a local trust decision. Compilation
writes `snapshot.id` separately from the validated snapshot and byte checksum.
For independent pinning or an older directory, pass `--knowledge-id` with the
trusted compilation ID. Never accept a supplied directory as proof of its
own authorship. The extended demo at service source revision
`bb257a2` compiled to
`sha256:fe016e2b5faceb01831b453901c0bf1307ba0bf9051517beb218fba2e2e11ead`.
The [archived E01 draft](../examples/m1/E01/manifest.json) uses the earlier ID
`sha256:3af2c1ee19512da76c2457a14e0718498ea09e53365ac7d20b77de8ae5ea1480`.

## What to inspect

| Native order folder | Expected observation |
| --- | --- |
| `E01` | One shelf control proposal. Four unrelated applicability questions remain. |
| `M32-r1` | Three sources support the same shelf control. Try `--discovery row --row-limit 1`. |
| `M35-r1` and `M36-r1` | Two incomplete beacon alternatives. Neither is selected. |
| `M37-r1` | Two devices, one function slot and incompatible mechanisms. |
| `M38-r1` | Duplicate submitted selections are rejected before map conversion. |
| `M39-r1` | The two tied drivers remain open for review. |
| `M40-r1` | One counter and one lamp, linked by the reviewed joint trace. |
| `M41-r1` | Dependency conflict eliminates announced counting. |
| `M42-r2` | The previous lamp selection remains historical. |
| `E19` | Two current sources disagree. Resolve the binding first. |
| `complete` | The extended fit schedule explicitly excludes the other four functions. Independent validation permits a separate approval step. |

Exit 0 means the draft was written, including any blockers. Invalid inputs
or pins return 2. An already existing output returns 3 and is left intact.
The [sample directory](../examples/m1/E01/) contains the following artifacts.

| File | Purpose |
| --- | --- |
| `draft.md` | Function inventory, unresolved findings, native addresses and search summary |
| `order.json` | Linked interpretation, all source scopes, clause ledger and reviewed identities |
| `discovery.json` | Policy, query coverage, row hits, signed contributions and expanded IDs |
| `preparation.json` | Evidence packets, typed checks, exclusions, guards and allocations |
| `plan.json` | Proposed choices, coverage, active dependencies and rejected branches |
| `decision.json` | Immutable proposed revision with payload digest |
| `validation.json` | Independent checks and report digest bound to the decision |
| `manifest.json` | Identity, disabled model mode, zero calls and seven individual file hashes |

Identical offline reruns use a content-derived run ID and first-attempt ID.
Worker leases use independent live attempt tokens. The CLI honors positive
`BUSCONFIG_PREPARATION_LIMIT`, `BUSCONFIG_SEARCH_MAX_NODES` and
`BUSCONFIG_SEARCH_TIMEOUT_SECONDS`. A limited search cannot certify a
complete decision.

The renderer checks the plan, evidence trace, preparation, decision and
validation together before it creates the output. If a destination is
already in use or writing fails, the process returns 3. Choose a fresh
directory and verify write access and space. The diagnostic omits raw
storage exception text. `uv run python -m scripts.check_artifacts` also
checks the archived demonstration against a fresh replay. See [current status](../status.md) for the known mismatch.
