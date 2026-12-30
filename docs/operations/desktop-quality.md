# Blind R0 quality decision

[Desktop policy](../design/desktop.md#acceptance-evidence-still-needed) applies
to the first whole-order result before review. Use the
[study runner](../../evals/desktop/study.py) in a separate checkout, outside
the application, installer, projects and service. Keep all data and detailed
output in protected directories outside Git. Use only public, synthetic
examples here. A reviewer needs the registration and capture pins independently
of the directories being checked.

## Current scope and reproduction

At D00 the [inventory](../../evals/desktop/inventory.py) contains one invented
platform, Prism. Its four variants share one family. Two have authored
development controls and two have no independent answers. **Zero families
qualify for a blind decision.** All 27 combinations of mode and system have
insufficient evidence. There is no measured model benefit.

With the project's locked Python 3.12 environment and disabled models, run
these commands from the repository root. Use fresh names for all outputs.

```sh
export BUSCONFIG_MODEL_MODE=disabled
work="$(mktemp -d)"
uv run --frozen python -m evals.desktop.study inventory --output "$work/inventory.json"
uv run --frozen python -m evals.desktop.study schema --output "$work/schema.json"
uv run --frozen python -m evals.desktop.study demo --output "$work/prism"
uv run --frozen pytest -q tests/acceptance/test_desktop_quality.py
```

The demo now uses the [reviewed workbook](../guides/desktop.md#experience-authoring).
The four orders, library, label commitment and scoring rules are unchanged.
Of 19 workbook files in the sample, only `experience.xlsx` changed.
The inventory and schema files differ from their previous versions only
in the scorer fingerprint, which includes the development input generator.

| Current input or output | SHA-256 |
| --- | --- |
| Reviewed Prism manifest | `0ce066b5de0d7395f7aec042b9bb9d9b317ea35251c3cf0e09193e0ca4cc9ea4` |
| Criteria and scorer code | `a6c025109a87359126a16dadb3480a06999be77b5c208d2ecb73e6bfcd38b750` |
| Canonical inventory report | `58c3133ae001b848543d853a3256e8b56c1752b81f1e1d73020261a822e32394` |
| Registration and label schema | `11cfc723893e82276659102a19e45c58e8b84f44843ecbc0383cfb4dd23f4bc6` |

For earlier runs, keep these original pins. The sample generator without
`--reviewed` still gives the original manifest. Use the original checkout
and lock to verify an earlier registration.

| Historical input or output | SHA-256 |
| --- | --- |
| D00 Prism manifest | `1070dbe5c345ce5c0ef1026996b838e20c1fee4818d73a48ae2fbc75b6a01631` |
| Criteria and scorer code | `e2db43d9725bf2e752e1806c34604cc76cc023afe47e95b2b749f8121ed6ebbd` |
| Canonical inventory report | `979b2d0f016a6f378ee9892c525dffc5eeb52308cfd01524eca9729db870c5b4` |
| Registration and label schema | `715dd1792e89ef85dde70bf1d1cebe182d2af24df3811625a0c881aae5c2c1ce` |

The scorer fingerprint covers the criteria, every Python file in
`evals/desktop`, the D12 payload verifier and client checker, and `uv.lock`,
with normalized line endings. Pin the checkout, lockfile,
interpreter version and operator protocol in the external study record.
Changing the implementation invalidates prior registrations. Do not update
the service's [frozen evidence](../evaluation-protocol.md).

The [development run](../../evals/desktop/development.py) starts four isolated
workers with disabled connections. It checks source bytes and release IDs,
creates one project per order, then verifies and records R0 before scoring.
Expect 36 raw groups, 18 comparable correct choices and 18 quarantined blank
groups. Random project and run IDs make receipt hashes vary. Check the
printed pins for that run. Never include these controls in a holdout.
Earlier Windows builds wrote the ZIP creator byte for Windows and CRLF
in the manifest. D13 preserves the original D00 creator byte and LF on
both systems. Both sets of native workbook fingerprints stay exposed.
The two long-history UI variants also remain exposed and do not add
independent orders or labels to the D00 control set.
The service renderer retains its default metadata.

On the Windows installer runner, run the same `demo` with the additional
arguments `--runtime "$INSTALLED_APP" --build "$MANIFEST_PIN"`. These
identify the installed x64 MSVC application folder and the SHA-256 of
its `BUILD.json`, with the `sha256:` prefix. Both are required together.
The runner verifies every installed file, calls only the bundled worker
and checks the same control counts. It leaves the installer untouched.
The checkout supplies the external scorer. Neither this control nor a
Server run satisfies the client requirement for blind collection.

## Frozen scoring rules

1. Assign independent families to development, validation or reserved before
   counting eligible orders. Keep a single custodian ledger across versions.
   Disclose development, tuning, experience authoring and earlier unblinding
   in `exposure`. An exposed, repeated or known Prism family cannot be a blind
   family. IDs and native file hashes catch known repeats. Independent review
   must identify related variants even after renaming or changing bytes.
2. Register the nine-system catalog per order. Each function has one owner
   and a complete list of unique revision keys. The label custodian records
   one row per alternative with `yes`, `no` or null. Explicit all-no is a
   negative. A missing group or blank mark is unknown. Duplicate groups,
   duplicate choices, multiple positives, incomplete alternatives and
   incompatible system, key or library versions are quarantined with reasons.
   An extra unregistered group invalidates the study. Freeze each family's
   comparable and quarantined counts per system. A mismatch keeps the gate open.
3. Declare each group's risk before collection. Common critical errors are
   multiple selections, a choice with the wrong owner, an unverified choice,
   or ready status despite a required block, blocking issue or exhausted
   search. For `safety` groups any extra, wrong or missed choice is critical.
   For `platform` groups name a specific pre-registered `platform_rule` and
   apply the same mismatch rule on that family's platform. Preserve the rule
   definition with the sealed protocol. Set `must_block` in the committed
   reference for known unsafe orders. One critical error fails the gate.
   Unknown critical evidence cannot pass.
4. Use identical inputs, release IDs, actor, mapping, search budget, eligibility
   and scorer across arms. Include disabled for every order. For a changed
   mode register the previous configuration too. For a binary comparison
   also pin the previous build and give the runner that verified installation.
   Compare provider arms to disabled and to the previous arm when applicable.
   A provider needs at least one effective result on comparable groups
   per system, including in the previous arm when required. A provider
   that answered only for excluded groups cannot pass on fallback
   choices. Mocked runs cannot establish provider quality. The adapter checks
   comparisons as advice. A successful call alone does not show improved
   selection accuracy.
5. Keep fallback and failed attempts with their **intended** mode. Report
   failed and fallback order counts divided by attempted orders, separately
   from missing attempts. Include fallback selections. For a failed attempt
   count no proposals and one FN per known positive. Missing attempts keep
   the gate open. Never replace the first attempt, even if the failure was
   operational. Never use Rn, H comparisons or later corrections as R0.
6. Pool TP, FP and FN across comparable groups in each mode, then repeat
   separately in each system. Match the exact revision. A wrong revision
   adds both FP and FN, a missed positive adds FN, an extra proposal adds FP.
   Keep each changed error with its before and after stage, input and trace
   hashes and available evidence IDs. Investigate changes before making
   claims. Archive failures, exclusions, fallback reasons and unknown dispatches.

| Gate per mode | Precision TP/(TP+FP) | Recall TP/(TP+FN) |
| --- | --- | --- |
| Pooled | ≥95% | ≥90% |
| Each of nine systems | ≥90% | ≥80% |

The [protocol](../../evals/desktop/protocol.py) uses integer comparisons
before rounding. The execution defaults per mode and system require at
least **five independent families with known positives, 20 known positives
and 20 proposals**. These floors guard against small samples and provide
no confidence guarantee. Revisit them only before enrollment with new pins.
Missing pairs, missing modes, unknown or zero denominators, inadequate
samples or unresolved critical groups cannot pass. Inspect `overall`,
`systems`, `below` and `reasons` as well as the top-level decision.

## Registration and collection

Use the [client checker](desktop.md#check-both-client-records) on complete
D12 evidence before enrolling a blind candidate. Do not collect now with
the D00 inventory. The following protocol is for an independent custodian
with new authorized families, trusted client records and a frozen build.

- Prepare a spec against the emitted schema. Use the reported scorer digest,
  the SHA-256 of the installed `BUILD.json` as `build`, and the client report
  commitment as `client_evidence`. The D12 client checker and study use
  the same compact, key-sorted UTF-8 JSON, including non-ASCII processor descriptions.
  Keep the checker's original file and pin. Use `sha256:` followed by lowercase hex.
  `study pin --document FILE` prints a canonical JSON commitment. Use it
  separately on the custodian's label set and on each arm's settings object.
  The operator receives only the label commitment. Keep label files outside
  the collection computer. Include split and provenance, never answers, in
  the registration.
- Prepare one subdirectory per enrolled order under `inputs`, named by its
  opaque order ID. Include exactly `vehicle.xlsx`, `pins.xlsx`, `switches.xlsx`,
  `logic.xlsx`, `library.xlsx` and `experience.xlsx`. Pin their raw SHA-256
  digests and the published library and experience IDs separately. Prepare
  the release pins with the study actor `工程师`. Do not grant a template,
  H, a project, labels or an export destination.
- In local `settings.json`, map each arm name to its connection object.
  Use `{"mode":"disabled"}` for disabled. Live settings include the intended
  mode, canonical full endpoint, model, permission for redacted comparisons
  and optional Windows credential reference. Keep credentials in the
  [OS store](../guides/desktop.md#optional-model-connection). Include
  `previous-intranet`, `previous-external` or `previous-disabled` only for
  declared changes. Do not log endpoint details, references or secrets.

`register` reports an upper bound on eligible family and group counts for
each system without opening labels. Review the reported `capacity` before
reserving orders. If even this upper bound cannot meet the frozen minima,
`collect` stops before opening any order. Keep the result insufficient and
obtain new, independent families. The actual known positives and proposed
choices can still fall below these limits at scoring.

Run the relevant commands in the checkout. Each output must be new.
Record the registration hash as `REGISTRATION_PIN` before any measurement.
Set the shell variables below to independently retained values. Use a
pre-existing, access-controlled first-attempt ledger shared by custodians.

```sh
uv run --frozen python -m evals.desktop.study register --spec spec.json --output registered.json
uv run --frozen python -m evals.desktop.study collect \
  --registration registered.json --pin "$REGISTRATION_PIN" \
  --runtime "$INSTALLED_APP" --client-evidence clients.json \
  --settings settings.json --inputs inputs --ledger "$LEDGER" --output capture
```

The collector needs Windows and the full installed MSVC build. When comparing
a previous binary add `--previous-runtime` with its verified application
directory. For registered live arms only, independent authorization for the
actual endpoints, data and costs must exist before adding
`--authorize-live "$REGISTRATION_PIN"`. A pin cannot grant permission.
There is no automatic live test in CI.

[Collection](../../evals/desktop/acquire.py) verifies configured arms,
native bytes and application inventory. It reserves all enrolled families,
orders and input bundles before any attempt. Each fresh isolated worker
runs without H. The collector writes an intent before each attempt, records
the result or a sanitized failure and seals the exact receipt set. An
interruption leaves the first attempt reserved. Retain partial captures,
never retry a possible dispatch, and treat an unsealed run as incomplete.
A ledger and digest cannot prevent a dishonest party from replacing both.
Keep custody records and pins separately.

## Isolated scoring

Move only the registration, sealed receipts and their externally retained
hashes to the authorized offline scoring computer. The label custodian
supplies the committed references there. The
[scorer](../../evals/desktop/score.py) receives only normalized rows and
R0 observations. A missing file, changed registration or invalid seal
stops the CLI before it reads the labels.

```sh
uv run --frozen python -m evals.desktop.study judge \
  --registration registered.json --pin "$REGISTRATION_PIN" \
  --receipts capture --seal "$CAPTURE_PIN" --labels labels.json --output verdict.json
```

Retain the verdict hash, first attempts and matched diagnostics. Successful
execution means the report was written. Read the decision for each arm
and system. The report contains reference keys and must remain protected.
After any tuning retire all opened families. Register fresh ones for the
next blind measurement. Never use an exposed order to improve its own result.

## Native reference inventory

Run [the v2 reader](../../evals/selection/reference.py) in the independent
evaluation checkout. The reader accepts no selections. Keep the original
reference, its byte digest and the independently confirmed publication with
the custodian. Never infer version identity from the predictions. The
[synthetic controls](../../tests/unit/test_reference_alignment.py) run with
`uv run --frozen pytest -q tests/unit/test_reference_alignment.py`.

Use a single visible worksheet named 原生对照. The first row holds
`原生对照-v2`, order key, library version, scope, optional independently verified
release digest and an empty cell. Row 2 has these six literal headers.

| 系统 | 功能 | 配置版本 | 人工标记 | 正文摘要 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 车身 | 8.2 4路提示 | 8.2.01 首次 | 是 | | |
| 车身 | 8.2.02 重复 | / | 否 | | |

These example rows have only structural evidence. Strict comparison also
requires the complete version group, matching scope, order and published
release digest, identical titles and each effective body digest. Use the
canonical digest of the ordered pair of effective description and condition
text, including null. Version titles start with the full local number and
whitespace. A literal slash moves the version title to the function column
and identifies the parent by removing exactly the last dotted segment.
Keep zeros and separators intact. Only vertical merges in A or B within the
data may supply an ancestor. A merged title cannot serve as both function
and version. Use literal text. Unexpected numeric and boolean marks are
kept as unknown. Missing or unknown systems cannot group rows by a bare
local number. Formulas, cached formula strings, defined names, hidden rows,
external links and macros are rejected. The 10,000-row ceiling excludes
the header rows.

Use `Catalog.from_release(details, pin, critical=critical_function_ids)`
with the published chapter data and a separately retained release pin, or
`Catalog.parse(inventory)` for an independently registered projection.
The custodian must verify that projected digests cover real, effective text.
The projection rejects digests of empty and null pairs, but a digest alone
cannot prove its source or validate the underlying text.
Use `read_reference(path, expected_pin=reference_pin)` to check the retained
SHA-256 byte digest before decoding the sheet. A read without a supplied
digest is for initial inventory only.
`reconcile(catalog, reference, order=order_key)` preserves raw
cells, source rows, merge origins, conflicts on both sides and every reason
in fixed precedence. Count the first reason once per quarantined group.
Neither a structural match nor a digest supplied only by the reference
establishes a blind label. Leave earlier `desktop-r0-v1` records untouched.

## Native comparison reports

Use [native-comparison-v2](../../evals/selection/coverage.py) for one order
and arm at a time. Its output is diagnostic. Keep all inputs and the new
report in an owner-controlled evaluation directory outside projects, exports
and Git. Never give H or the adjudications to the worker.

1. Retain the [registered inventory](#native-reference-inventory), including
   the critical functions, independently of H and the selections.
2. Freeze the first attempt before opening H. For a v1 study, check the
   registration pin and use [sealed](../../evals/desktop/acquire.py) with the
   retained seal for the **whole** capture. Use
   `Frozen.from_attempt(catalog, plan, item)` on each validated attempt.
   It checks the registered systems, functions, versions and critical flags.
   Keep the original receipts. A projected record cannot authenticate itself.
3. Supply the [Frozen](../../evals/selection/coverage.py) JSON projection.
   Bind the order, family, intended mode, native input digest, release, first
   attempt number, root, revision, receipt and blocking state. Include each
   registered function once, even with no selection. Record the actual
   choices, candidates, verified choices, evidence IDs or review digests and
   trace digest. Retain fallback and any unresolved demand IDs. If demand
   coverage was never captured, leave it null. An explicit empty list records
   a measured zero. A recorded failure has no root, revision or groups and
   is blocked. A missing attempt cannot be scored.
4. Optional Rn needs the independently checked confirmation receipt and
   observations for that confirmed revision. Verify the confirmation chain
   before projection. The order, family, mode, fallback, inputs, release and
   root must match R0. An unchanged confirmation preserves the R0 record
   exactly apart from the confirmation. A revised result needs its own receipt.

Use the original SHA-256 byte digest of H. For JSON retain the canonical
pins, for example `uv run --frozen python -m evals.desktop.study pin --document "$work/r0.json"`.
Each digest uses the `sha256:` prefix. On the offline evaluation machine,
run with independently retained pins and a fresh output filename.

```sh
uv run --frozen python -m evals.selection.coverage \
  --catalog "$work/catalog.json" --catalog-pin "$CATALOG_PIN" \
  --r0 "$work/r0.json" --r0-pin "$R0_PIN" \
  --reference "$work/H.xlsx" --reference-pin "$H_PIN" \
  --output "$work/native-report.json"
```

To include Rn add `--rn "$work/rn.json" --rn-pin "$RN_PIN"`. For independent
adjudication add `--adjudications "$work/maps.json" --adjudications-pin "$MAPS_PIN"`.
Use a JSON array of [adjudications](../../tests/unit/test_reference_report.py)
with a mapping version, original H digest, order, scope, system, both release
digests and versions, source local function, target function ID, reviewer,
reason and `without_predictions: true`. List every source local version and
target choice ID with its common body digest. Only complete, unambiguous
one-to-one mappings are supported. Conflicting owners, repeated bodies in
the mapped group, changed text, partial labels, split or merged groups
cannot establish equivalence. Invalid mappings reject the request. Retain
the original strict run and file later adjudications as separate analyses.

Check the printed digest against the report. Inspect each stage independently.

| View | What to check |
| --- | --- |
| `inventory` and `coverage` | Account for both sides, including one-sided groups and missing or extra versions. Comparable groups plus first-reason counts must equal the union. Raw positive marks include ambiguous groups. Known positives require explicit, unambiguous marks. Unknowns stay separate. Inspect positive and proposal coverage per system. |
| `strict` | A wrong revision contributes one FP and one FN with a shared difference ID. Abstention or a recorded failure contributes one FN per comparable positive. Blocking never erases an actual selection. Zero denominators yield null. |
| `added` and `combined` | Recompute from the newly adjudicated groups alone and then together with strict groups. Compare critical mismatches and unresolved groups in each view. Preserve the strict result. |
| `critical` | Check multiple selections, wrong ownership and unverified choices even outside strict coverage. Keep evidence for every excluded observation. Unresolved critical groups prevent a quality claim. |

Treat the difference stage and tags as the first visible gap in these
observations. Consult the retained traces before concluding which step
caused the error. A fallback or a blocked result alone cannot explain it.

The [hand-counted example](../design/selection-core.md#7-reference-reconciliation)
and [Prism isolation check](../../tests/desktop/test_reference_isolation.py)
can be repeated with `uv run --frozen pytest -q tests/unit/test_reference_report.py tests/desktop/test_reference_isolation.py`.
The test changes H, reverses rows and withdraws H before re-exporting both
workbooks. Only R0 is relevant to algorithm acceptance. The exposed examples
do not establish model gains or a blind result.
