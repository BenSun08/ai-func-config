# Mica 0.1.1 local delivery record

**T16 verified on the feature branch. Local integration, final system review and the main regression remain open.**

[Run the four orders](../guides/demo.md#four-orders) · [Install on private Linux](runbook.md) ·
[Inspect the recovered workbook](../examples/operations/approved.xlsx) ·
[Read the frozen comparison](../../evals/reports/release-v0.1.md)

This single-reviewer application uses synthetic files and a
loopback-only API. It keeps one selection slot per function and
retains unresolved requirements. The default is function-led
discovery with model assistance off. Known families are checked in
full. See the [search limits for uncertain mappings](../reference/retrieval-baseline.md). An independent check of the
whole order precedes approval. A new material revision needs its
own approval.

## Reproduce this installation

For [step 1](runbook.md#1-assemble-a-clean-kit), use the following
source commit from a complete local checkout. Keep the matching
[operator environment](environment.md#linux-release-environment).
The [delivery inventory](../examples/operations/kit.json) binds the
runtime, operator tools, renderer inputs, sample files and outputs.

```bash
export RELEASE_COMMIT=95accefc6844458f6375a7bf89950269b0d1bc10
export KIT_SHA256=92c7a12316a44b4de8950c380d51e22629475182b71251f6744dd9b6e8dec511
```

| Check | Observation |
|---|---|
| Source assembly | Two independent archives matched at 575,977 bytes on the recorded toolchain. |
| Offline installation | Both cold builds agreed on all 6 layers and all 165 installed application files. The worker drill produced the same image again. |
| Local image | `sha256:a1530a5f75310cd0f1e9ee2946adeb14788b988df3eeda9d9e3d7f4ac49fe9e2` |
| Runtime | Same immutable image for API and worker, UID 10001, dedicated PostgreSQL volumes, six separate migrations. See [deployment receipt](../examples/operations/deployment.json). |
| Browser | Four real Chrome sessions across two widths on the second installation. The [walkthrough](../guides/demo.md) and [inspection record](../history/progress.md#second-installation-and-browser-walkthrough) cover original, recovered and restarted sites. |
| Earlier deployment evidence | [T16.1 and T16.2](../history/progress.md#t162--recover-a-populated-installation-and-reproduce-the-signed-export) used development kits. The measurements below use the identified source. |

The archive includes its source commit. Use the two exports above
for this build. Keep this guide and the runbook open in the delivery
checkout. The detached assembly checkout predates the final reports.
Rebuilding from a later documentation commit gives the archive a
different identity. See the [identification policy](../history/decisions.md#t163--identify-the-tested-source-separately-from-the-integration-record).

In the complete delivery checkout, verify the source relationship
and the receipts separately from the Linux build.

```bash
git merge-base --is-ancestor "$RELEASE_COMMIT" HEAD
uv run --offline --frozen pytest tests/acceptance/test_operations_evidence.py -q
```

These checks read the committed build and recovery records, compare
the source blobs and reopen the workbook. Retain the independent
archive digest. Run [step 2](runbook.md#2-verify-the-transfer-and-local-dependencies)
against the transferred file before extraction.

### Reload the local images

The private offline copy includes `linux-amd64-images.tar`
(209,654,784 bytes) beside the kit and 32 wheels. The repository
identifies these prerequisites and excludes their binary archives.
The image archive holds PostgreSQL, Python and uv for **Linux
amd64**. It has no application containers or database volumes.
Keep it local. Use the [tested Docker engine](environment.md#linux-release-environment)
with the containerd image store.

For a new empty local engine only, set `BASE_ARCHIVE` to the
absolute path of this file. In [step 2](runbook.md#2-verify-the-transfer-and-local-dependencies),
set the `engine` array first. Run the block below before the image
inspection loop. If the three pinned references are already
available, skip this import. Do not clear a populated engine.
An image ID alone can be insufficient after a transfer. Restore
the version tags in the Dockerfile and verify the pinned digests. Stop if any check fails.

```bash
export BASE_SHA256=ce3985b5f745cab46ff827d6a657d654bc2d826b191a85e01ef313f96918f058
set -euo pipefail
: "$BASE_ARCHIVE" "$BASE_SHA256"
printf '%s  %s\n' "$BASE_SHA256" "$BASE_ARCHIVE" | sha256sum -c -
listed=$("${engine[@]}" image ls -aq)
test -z "$listed"
"${engine[@]}" image load --input "$BASE_ARCHIVE"
while read -r pin; do
  id=${pin#*@}
  name=${pin%@*}
  local_tag="$name"
  format='{{.Id}} {{.Os}} {{.Architecture}}'
  test "$("${engine[@]}" image inspect --format "$format" "$id")" = "$id linux amd64"
  if ! "${engine[@]}" image inspect "$pin" >/dev/null 2>&1; then
    if "${engine[@]}" image inspect "$local_tag" >/dev/null 2>&1; then
      echo "Local tag already exists" >&2
      exit 1
    fi
    "${engine[@]}" image tag "$id" "$local_tag"
  fi
  test "$("${engine[@]}" image inspect --format "$format" "$pin")" = "$id linux amd64"
  echo "Verified $pin"
done <<'PINS'
postgres:16-bookworm@sha256:cd0e9518bda5f2ea667ff84d22795d089720c883f288e215d97ce57437e8ef37
python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ghcr.io/astral-sh/uv:0.13.8@sha256:5cc1805e2426484abca4ad46ea783bab281fdb225fd82d8ce6d66a81254bac85
PINS
```

The local archive passed a readback of 39 content blobs and the
19 layer entries across the three amd64 image manifests.
A separate, empty engine with no external network loaded the
archive. Both fresh builds from the kit and wheels reproduced
the [deployment image](../examples/operations/deployment.json),
ordered layers and installed application inventory.

## What survived recovery

At `2026-12-21 08:38:30.064499+00` the operator had stopped admission,
drained the queues and stopped the worker. The snapshot covered
four orders, four runs, six revisions, two approvals and two
exports. Inventory checked 430 rows across 21 tables and
34 objects (1,836,428 bytes). All original referenced
objects were present. The archive manifest SHA-256 was
`052d187f7efd1e0c7e9bfc43530e53591b806883c2d8363f594b028a6b23f6bc`.

A separate installation recovered the database and files from
a verified copy. A changed archive, a running target and existing
database or file data all prevented restore. The original exports
stayed in place. The old `INK.2` approval remained historical.
The current `WAX.1` decision retained its sources, signed payload
and validation. A new export job reproduced all five typed sheets
without another workflow run or model call.
Open [the resulting workbook](../examples/operations/approved.xlsx)
and follow the [source-cell walkthrough](../guides/demo.md#inspect-the-export-and-replay).
Its SHA-256 is `e2513d9158f28659528b96c9fa37c8e90ec64e7af4649a742bc9c169f35c9969`. The original and replay
also matched byte for byte in this trial. Another export can have
different ZIP metadata.

| Interval on the disposable host | Seconds |
|---|---:|
| Source maintenance window | 48.184 |
| New recovery installation through readiness | 67.805 |
| Same start through verified export | 102.525 |
| Whole automated exercise including builds and controls | 710.75 |

Readiness and export times overlap. The last measurement includes
a separate storage exercise. After hard process loss during order
parsing, knowledge loading and object publication, all three
operations succeeded on retry. Both restored files matched. These figures exclude
acquiring a replacement host. Recovery covers the recorded
snapshot only. Later work may be lost. Use the [maintenance
instructions](runbook.md) to verify a backup before changing
versions. Cross-version restore is unsupported.

### Older knowledge after an upgrade

A separate [upgrade exercise](../history/progress.md#upgrade-an-existing-installation)
restored three orders, five revisions, two signatures and four
existing exports. Both approved workbooks printed again with the
same bytes. An earlier knowledge release could still explain a
signature but could not authorize a new order. Associating an
eligible release advanced just the recovered order. See
[recover an order](../reference/api.md#recover-an-order-after-a-knowledge-change)
for the required actions. Use the same kit for backup and restore.
This exercise tested data from earlier application logic in the
current installation. It did not test restoring with a different
kit or running a mixed-version cluster.

## Worker failure and recovery

Three [earlier attempts](../history/progress.md#interruption-with-the-dedicated-cpu-model)
ended without a complete receipt. Two provider replies missed the
30 s deadline. Another attempt lacked the third observation after
shutdown. None produced a success report. The figures below
cover a complete run with all checks enabled. They do not predict response times or
recovery success rates.

On the same isolated image, [the worker drill](../examples/operations/worker-restart.json)
exercised three real requests to the pinned local CPU model.
The provider reported 7257 input and 957 output tokens.
The limits stayed at one comparison and 30 seconds per attempt.

| Event | Observation after intervention |
|---|---|
| Cancel, then release the held reply | The worker recorded `INVALID_CANDIDATE_ID` after 27.744 s. One stale response, no new revision, original pointer unchanged. |
| Kill during the held request | Submission through confirmed exit took 3.255 s, including preflight. No client receipt. Recovered one revision in 188.837 s. |
| Kill after file creation | The worker recorded `INVALID_CANDIDATE_ID` after 25.873 s. Its uncommitted digest remained unattached. Recovered one revision in 185.605 s. |

The recovery intervals include lease expiry. Each retry used
a new attempt with the original input hash. With the relay
absent for retry, independent validation preserved `LEVEL-A.1`
and left both revisions awaiting review. Neither discarded
answer entered a decision. A separate health check saw the
provider before shutdown. Confirmed process exit and kept the
original private forward open. Three probes observed no response
bytes. The application still served its signed evidence and
workbook. The whole drill took 688.117 s, including two
cold builds. This exercise measures recovery with synthetic
inputs. See the [separate quality comparison](../../evals/reports/m2-comparison.md).

## Milestones and limits

| Gate | Reproducible evidence |
|---|---|
| M0 · T01–02 | [Scope and ledger](../history/progress.md#persistent-goal-ledger) cover typed values, immutable identities, native anchors and isolation of expected answers. |
| M1 · T03–09 | [Native draft](../guides/m1-demo.md) and [paired smoke](../../evals/reports/m1/summary.md). All three checked strategies matched 4/4. Score alone proposed one wrong choice. |
| M2 · T10 | [Nine paired orders](../../evals/reports/m2-comparison.md). Deterministic outcomes held on all nine. Only the scripted client demonstrated a useful positive result. The [current CPU measurement](../reference/model-endpoint.md#current-custom-order-comparison) confirmed the negative result with the new owner questions. All seven live replies were rejected. Two orders required no inference. |
| M3 · T11–14 | [Review walkthrough](../guides/review-demo.md) and [workbook checks](../reference/export-columns.md#screen-and-print-inspection). PostgreSQL revisions and evidence support review, approval, invalidation and export. |
| M4 · T15–16 | [Frozen comparison](../../evals/reports/release-v0.1.md), this clean handoff and the [learning exercise](../guides/demo.md#turn-a-review-into-a-reproducible-correction). The second installation recovered an [interrupted correction](../history/progress.md#recover-an-interrupted-clarification). The [T16 verification](../history/progress.md#t16-grouped-verification) passed. |

## Frozen results behind the default

The [v0.1 decision](../../evals/reports/v0.1/decision.json) preceded the
only held-out run. Neither challenger met all the adoption conditions.
Use the [metric definitions](../evaluation-protocol.md) and the [paired
results and controls](../../evals/reports/release-v0.1.md) to compare
discovery, ranking and independent validation.

| Function-led, model disabled | Development | Validation | Held out |
|---|---:|---:|---:|
| Complete-order correctness | 13/14 | 3/9 | 5/6 |
| Useful selection maps | 6/6 | 3/7 | 5/6 |
| Correct unresolved rate | 13/13 | 5/6 | 3/3 |
| Wrong acceptance | 0/13 | 0/6 | 0/3 |
| Wrong acceptance on critical cases | 0/5 | 0/5 | 0/1 |
| Evidence recall | 68/68 | 289/291 | 198/198 |
| Candidate recall before family expansion | 0/8 | 0/10 | 0/10 |
| Candidate recall after expansion | 7/8 | 10/10 | 10/10 |
| Candidate recall after assessment | 8/8 | 10/10 | 10/10 |
| Demand recall | 14/14 | 18/18 | 12/12 |
| False exclusion | 0/14 | 0/18 | 0/12 |
| Join precision on labelled pairs | 6/6 | 34/34 | 28/28 |
| Direct join precision on labelled edges | 8/8 | 66/66 | 48/48 |
| Labelled edges / accepted edges | 8/9 | 66/72 | 48/48 |
| Selected-choice precision | 8/8 | 6/6 | 9/9 |
| Single-choice violations | 0 | 0 | 0 |
| Minimum selection-map edits | 0 | 4 | 1 |

Function-led discovery starts without a row shortlist. The next two
candidate rows show what family expansion and assessment recovered.
Human active review time and actual corrections are **UNKNOWN** for
all three splits. The last row counts the fewest changes needed to
reach an acceptable map. These are synthetic diagnostics.

On the six held-out orders the retained policy kept all three
required abstentions. It missed the independent `SHADE.1` choice
on `kite-62`. The separate optional model trial covered only
development and validation. It made 14 calls in 23 pairs. Seven
timed out. No reply qualified as usable advice. The first failed validation
and the repeated measurements remain available. Use the [archive
checks](../../README.md#recheck-the-frozen-study) without collecting
new observations. The 0.1.1 application has no new validation or
held-out score.

The [clean installation check](../history/progress.md#t163--reproduce-a-delivery-from-the-tested-source)
also compared `95accef` with `2bed79d` on development orders only.
Both used the newer v26 spreadsheet reader. Function and hybrid
each completed 13/14 orders and row completed 12/14. The fixes
left all 42 sets of selections, approval eligibility, decision
hashes and validation reports unchanged on these inputs. The
[ownership checks](../history/progress.md#order-evidence-after-linking) cover
the separate custom layouts that exposed the two defects.

## Limits before wider use

[Unsupported patterns](../guides/demo.md#limits-to-explain-at-handoff)
include scans, unsupported document revisions and unbounded
behavior claims. Production capacity and
field accuracy are unknown. The [history reader](../history/findings.md#t12-c04--t131-follow-up--fixed_and_verified)
now uses one connection. Replay cost still grows with review depth.
The [deferred scope](../design/Bus_Config_AI_Implementation_Plan_EN_v1.md#12-deferred-work-and-decision-triggers)
includes automatic learning, OCR, new configurations and multi-user
workflows. A shared deployment would need an
explicit operating policy, authentication and role decisions,
TLS, retention and recovery objectives and separate verification.
External CI, publication and production deployment were outside
the local assignment.

## Review and verification

The [software recheck](../history/findings.md#independent-recheck-through-95accef)
covers the [cumulative findings](../history/findings.md#t16-cumulative-review).
The [operator log](../history/progress.md#t163--reproduce-a-delivery-from-the-tested-source)
retains earlier failures and identifies the checks repeated after the
last change. The [test guide](environment.md#configure-the-full-test-suite)
gives the Linux, PostgreSQL and Chromium prerequisites.

The [handoff review](../history/findings.md#t16-installation-and-handoff-review),
[test repair](../history/findings.md#t16-obs--acceptance-gate) and
[grouped verification](../history/progress.md#t16-grouped-verification) cover
`1c686306e1ee7bc7dfe522cd60de78e93ba1c7d7`. All 6,012 tests passed
without skips, including the deployment and recovery suite. The
mandatory matrix reproduced all 381 phases. Local integration,
final system review and the main regression remain open.
