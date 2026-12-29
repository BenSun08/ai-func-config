# Operate one private Mica installation

Use this procedure for synthetic inputs on a dedicated Linux x86-64
host or VM under one operator's control. The only host port belongs
to the API on loopback. PostgreSQL, the worker and maintenance tools
stay on a private network. The model is off by default. Keep the
matching source checkout for [instructions](../guides/demo.md) and
[measurements](../../evals/reports/release-v0.1.md). The smaller kit
contains the application, operator commands and four orders.

For the fastest trial, build the kit in [step 1](#1-assemble-a-clean-kit)
and run the [disposable rehearsal](#disposable-rehearsal) after
[step 2](#2-verify-the-transfer-and-local-dependencies). For an
interactive installation continue with [step 3](#3-build-and-install).

## 1. Assemble a clean kit

Use Bash, Git, Python 3.12 and uv in the source checkout. Select
the reviewed local commit from the [delivery record](release-readiness.md).
Run the following from a checkout containing that commit. The new
worktree and archive live under a fresh private directory. Set
`RELEASE_PARENT` to an existing private parent if you prefer
another location. Use an absolute path without spaces or symlinks.

```bash
set -euo pipefail
umask 077
: "$RELEASE_COMMIT"    # Full Git commit ID from the delivery record
assembly=$(mktemp -d "${RELEASE_PARENT:-$HOME}/mica-source.XXXXXXXX")
git worktree add --detach "$assembly/source" "$RELEASE_COMMIT"
cd "$assembly/source"
test "$(git rev-parse HEAD)" = "$RELEASE_COMMIT"
test -z "$(git status --porcelain)"
uv sync --locked
uv run --offline --frozen busconfig doctor
uv run --offline --frozen python -B -m scripts.package_release --output "$assembly/kit.tgz"
```

Use `uv sync --offline --locked` when the locked development
dependencies are already cached. Save the packaging command's final 64-hex
SHA-256 separately. The kit binds the tracked runtime files, lock,
build files, operator scripts and exact synthetic demo bytes.
Use the checkout's own renderer, layout, source world, templates and
editable application install. A staged change can fail verification
even if the working file has since been restored. Preserve other
work and retry from a fresh detached checkout.
On the same locked assembly toolchain, package a second time with
a different filename and use `cmp` to compare the bytes. A change
of compression or document library can change the digest. Keep the original kit,
digest and build receipt together with the release inventory.
Retain a separate trusted copy of the digest. Never put credentials,
model weights, test answers or application data into the kit.

## 2. Verify the transfer and local dependencies

On the dedicated host use a regular operator account, Python 3.12,
Bash and a local Docker Engine with the Compose plugin. The
[environment record](environment.md#linux-release-environment)
identifies the tested versions. Set `ARCHIVE` to the absolute path
of the private copy of `kit.tgz` and `KIT_SHA256` to the checksum
retained at assembly. Start in a fresh shell. Leave enough space
for two builds, the volumes, an independent backup and a second
installation. Keep `work` and the absolute paths for later sessions.

```bash
set -euo pipefail
umask 077
: "$ARCHIVE" "$KIT_SHA256"
[[ "$KIT_SHA256" =~ ^[a-f0-9]{64}$ ]]
printf '%s  %s\n' "$KIT_SHA256" "$ARCHIVE" | sha256sum --check
work=$(mktemp -d "$HOME/mica.XXXXXXXX")
cd "$work"
tar --no-same-owner -xzf "$ARCHIVE"
cd kit
find . -type d -exec chmod 0755 {} +
find . -type f -exec chmod 0444 {} +
python3 -B -c 'from scripts.release_files import verify_bundle; b=verify_bundle(); assert not b["candidate"]; print(b["commit"])'
df -h "$work"
```

Compare the printed commit with `RELEASE_COMMIT`. Keep the enclosing
`work` directory mode 0700. The non-root smoke client needs read
access inside the read-only mounted demo and scripts subdirectories.
Use `python3 -B` for these commands. An unexpected file, including a
bytecode cache inside the kit, fails the inventory check.

Prepare a separate Linux wheel directory. If the 32 wheels are
already present set `WHEELHOUSE` to their absolute directory. For
an initial connected preparation on an approved machine only,
run `python3 -B -m scripts.release_wheels --download "$work/wheels"`
from its verified kit and use that new directory. The command
validates each filename and SHA-256 against `uv.lock`. Preload
the exact three amd64 image references printed by the verifier on
the local engine. The references are pinned in `deploy/Dockerfile`.
If local copies are missing, obtain the matching dependencies before
entering the offline environment. Do not substitute floating tags.
If you have the private Linux amd64 image archive and an empty
engine, [reload the local images](release-readiness.md#reload-the-local-images)
after setting the engine array below and before the inspection loop.

```bash
: "$WHEELHOUSE"
python3 -B -m scripts.release_wheels "$WHEELHOUSE"
engine=(docker --host unix:///var/run/docker.sock)
access=()
```

For the tested host with noninteractive elevated Docker access
use `engine=(sudo -n docker --host unix:///var/run/docker.sock)`
and `access=(--sudo)` instead. Keep the Python operator process
unprivileged. Do not enable remote Docker access. The scripts
target the local Unix socket even when a different context is set.

```bash
"${engine[@]}" version --format '{{.Server.Version}}'
"${engine[@]}" compose version --short
python3 -B -c 'from scripts.release_wheels import ROOT,pins; print(*pins(ROOT).values(),sep="\n")' |
  while IFS= read -r pin; do
    "${engine[@]}" image inspect --format '{{.Id}} {{.Os}} {{.Architecture}}' "$pin"
  done
```

Expect `linux amd64` for every image. Use the exact verified
wheel directory, containing only the manifest entries.

## Disposable rehearsal

From `"$work/kit"` run the following to test the complete route
without keeping a running installation. Use a new output directory
each time. Allow several minutes.

```bash
python3 -B -m scripts.rehearsal "${access[@]}" --wheelhouse "$WHEELHOUSE" \
  --output "$work/trial" > "$work/trial-result.json"
python3 -B -c 'import json,sys; r=json.load(open(sys.argv[1])); assert r["cleaned"] and not r["credentials_found"]; print(r["build"]["image"], r["recovery"]["recovery_through_export_seconds"])' "$work/trial-result.json"
```

The rehearsal builds twice. In a disposable volume it kills a
child during object writing, order parsing and library parsing,
then retries and verifies both objects after copying them out
and back. Check the `storage` section for all three interruptions.
It also checks the actual application and workbook over HTTP,
restarts the installation and exercises model outage, backup,
refusal and restore. It creates and retires only
its own new Compose projects and generated login files. Retain the
private receipts in `trial/`. The original and reproduced synthetic
workbooks are `trial/demo/approved.xlsx` and `trial/replay/approved.xlsx`.
A failed run needs inspection. Cleanup attempts each verified
installation even after a failure. Inspect all instances named
by the failed rehearsal. A missing success receipt means cleanup
or a preceding check is incomplete. Avoid a system-wide Docker prune.

## 3. Build and install

Continue from `"$work/kit"`. Use a free port on loopback. Leave
the deployment at 8000 for the following examples. The CLI checks
Compose configuration without displaying resolved settings.

```bash
release=(python3 -B -m scripts.release "${access[@]}")
active="$work/active"
"${release[@]}" build --wheelhouse "$WHEELHOUSE" --output "$work/build.json" --repeat
"${release[@]}" create --state "$active" --purpose active --build "$work/build.json" --port 8000
"${release[@]}" up --state "$active"
"${release[@]}" health --state "$active"
```

The separate build definition uses no network for its build steps.
The two cold builds must agree on full image ID, layers and installed
software. Use `--repeat` for every installation. A single build
is useful for diagnosis only. The host compares the receipt with
the local image, including the order of its layers, before
creating a site. `build.json` records the application commit, image,
dependency images, software inventory, prompt hashes, workflow,
export and schema versions. Compose services use this immutable
local ID with pulls disabled. The model identity describes an
optional compatible endpoint. No inference service is installed.

The create step generates a unique project name and three distinct
private files, starts PostgreSQL, checks the database marker and
runs the six migrations once using the same application image.
A recovery project skips those migrations. The API and worker
run as UID 10001 with a shared private object volume. Keep
`active/` with its instance metadata, receipts and `private/`.
Never display the database or reviewer files in logs. Do not
source `server.env` or edit an instance ID to reuse another volume.

Confirm health for db, api and worker, the loopback mapping,
HTTP 200 for liveness, readiness and the authorized session, and
HTTP 401 for an anonymous session. Confirm both application
containers use the same image and artifact volume. Check the free
bytes and directory mode 0700. Monitor model status separately.

## 4. Demonstrate and inspect

```bash
"${release[@]}" smoke --state "$active" --output "$work/demo"
"${release[@]}" monitor --state "$active" > "$work/queues.json"
run_id=$(python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["scenarios"]["E19"]["run_id"])' "$work/demo/report.json")
"${release[@]}" monitor --state "$active" --run-id "$run_id"
```

Use ordinary smoke on a fresh active installation with the model
disabled on both API and worker. The host checks both profiles
before the client writes anything. If the check fails, finish
pending work and run `up` without `--local-model` first.
A successful run writes synthetic orders, approvals and exports. Keep `demo/report.json` for replay.
See [the four expected outcomes](../guides/demo.md#four-orders). To use the
interface open [Mica](http://127.0.0.1:8000/) and supply the value
from `active/private/reviewer` only in the local password field.
Use your approved private file or password manager workflow.
Keep it out of browser addresses, shell history, screenshots
and reports. Sign out after use.

For a local VM, forward only the guest loopback port. For example,
with a configured SSH alias for the dedicated VM, run
`ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:8000:127.0.0.1:8000 "$VM"`
on the workstation. Stop this connection when finished. Keep
browser and service on a single local origin. Sharing the application
requires a separate review of TLS, authentication, roles and proxy
configuration. Do not expose these ports on an external interface.

The monitor reports queued, running and expired work separately.
A failed run can leave a stored checkpoint. A count of zero running
jobs alone does not mean all work is finished. Inspect attempts,
input generation, retry count, unknown or conflicting checks,
search limits, stale responses and export failures. A worker
health check establishes access to its dependencies. Compare
successive attempt records to check actual progress. Never enable
raw request or model trace logging for normal operation.
A served-name match is valid only before the probe deadline,
at most two seconds including decoding and close. A late match
appears as `unavailable`. Inspect the provider and local latency
before relying on the installation for model assistance.

## 5. Back up a running installation

Tell the reviewer to finish or save work before the maintenance
window. A service restart ends in-memory sessions. Confirm
`health` and inspect the queues. Use a new directory outside the
kit and instance state. The command stops API admission, lets both
queues drain, then stops the worker. It verifies each exit, mount
and isolated database identity. Leave the installation untouched
until it returns.

```bash
backup="$work/backup"
python3 -B -m scripts.backup "${access[@]}" --state "$active" \
  --output "$backup" > "$work/capture.json"
python3 -B -c 'import json,sys; r=json.load(open(sys.argv[1])); assert r["resumed"]==200; print(r["archive"]["manifest_sha256"])' "$work/capture.json"
"${release[@]}" health --state "$active"
```

Record the printed manifest digest independently in the operator's
trusted log. Copy the complete backup to approved private storage
without following redirects. Keep the digest separate from that
copy. Restrict access to the enclosing directory to the operator.
The archive is unencrypted and contains synthetic native evidence,
history and workbooks. Keep the original kit and build receipt
for recovery. Keep `demo/report.json` separately for this drill.

Use a local Linux volume with [anonymous file publication](../reference/contracts.md#interrupted-object-publication).
Keep the private 512 MiB `/tmp` mount separate. Run the disposable
exercise to check these facilities on the host before admitting work.

The backup pairs a PostgreSQL custom dump with the complete object
directory. The [maintenance contract](../reference/contracts.md#locked-storage-boundary)
explains the exported snapshot, locks and file checks. The private
manifest identifies every stored object, table and sequence, the
schema, source generations, knowledge snapshots, report hashes,
revision history, approvals and export receipts. An unattached
blob is retained without granting it business authority.

A successful capture stores `backup/receipt.json` and resumes the
previous application profile. Use `capture.json` to read
`drain_seconds`, `capture_seconds` and `maintenance_seconds`. The
last number includes checks and service restart. On any failure
assume the service may still be stopped. **Do not treat a partial
directory as a backup.** Follow the recovery table below.

## 6. Restore beside the original

Use an empty second installation on another loopback port. The
recorded example keeps the original running to prove that the
replacement is separate. The restore command never switches
traffic. Keep an independent trusted manifest digest in `PIN`.
An arbitrary PostgreSQL dump can execute database definitions.
Only use a known backup made by your operator. Never derive trust
from a checksum arriving with an unknown archive.

Set `backup` to the complete saved directory. It must be a private
operator-owned directory (0700), with its receipt and transfer
tree intact. Use an operator-owned location and group for the new
copy. Keep the source still during this step. Copying under
`umask 077` alone can leave the mounted files unreadable by UID
10001. The following [staging step](../reference/contracts.md#operator-backup-and-recovery)
preserves the source, creates a new private parent and grants group
read access inside the read-only transfer mount. Allow space for a
full independent copy. After any error, retain partial copies for
inspection and retry to a different new path.

```bash
: "$PIN"
[[ "$PIN" =~ ^[0-9a-f]{64}$ ]]
staged="$work/restore-copy"
python3 -B -c 'import sys; from pathlib import Path; from scripts.restore import stage_backup; stage_backup(Path(sys.argv[1]), Path(sys.argv[2]))' "$backup" "$staged"
recovery="$work/recovery"
"${release[@]}" create --state "$recovery" --purpose recovery --build "$work/build.json" --port 8001
python3 -B -m scripts.restore "${access[@]}" --state "$recovery" \
  --input "$staged" --manifest-sha256 "$PIN" > "$work/recovered.json"
"${release[@]}" health --state "$recovery"
"${release[@]}" monitor --state "$recovery" > "$work/restored-before.json"
"${release[@]}" smoke --state "$recovery" --previous "$work/demo/report.json" --output "$work/replay"
"${release[@]}" monitor --state "$recovery" > "$work/restored-after.json"
```

The target starts with a distinct identity, credentials, database
volume and artifact volume. Do not initialize its application
schema manually. The maintenance job first validates the manifest,
all files and the empty destination. It imports in one PostgreSQL
transaction and rereads both stores. Only a matching inventory
authorizes startup. The new service uses the recorded image and
the model-disabled profile. Use `recovery/private/reviewer` for
its own session at [port 8001](http://127.0.0.1:8001/).

For the packaged exercise compare the original and new receipts
from the kit directory. The original approved revision must still
be current when running this particular replay. Do not edit that
order before it finishes.

```bash
python3 -B - "$work" <<'PY'
import json
import sys
from pathlib import Path
from scripts.recovery_drill import verify_replay

root = Path(sys.argv[1])
def read(name):
    return json.loads((root / name).read_bytes())

backup = read("capture.json")["archive"]
restore = read("recovered.json")
assert backup == restore["archive"]
assert backup["source"] != restore["target"]
first = read("restored-before.json")
last = read("restored-after.json")
assert first["workflow"] == last["workflow"]
assert first["model"] == last["model"]
assert last["model"]["mode"] == "disabled"
assert last["exports"]["total"] == first["exports"]["total"] + 1
verify_replay(read("replay/report.json"), read("demo/report.json"))
print("All signed sheets match. Restore to ready in seconds", restore["ready_seconds"])
PY
```

Smoke first reopens the **original** export and checks its stored
manifest, bytes, decision and signature. It then requests a different
job without adding a decision, running inference or approving again.
Compare the five typed sheets, their semantic hash and all signed
identities. A fresh ZIP can have different timestamps, bytes and
a different content address. Each file must match its own manifest.

For a different synthetic installation use the original order and
revision identifiers, approved manifest and workbook from that
installation. Do not apply an unrelated demo receipt to an order.
Check the revision and source hashes via the [review API](../reference/api.md#decision-and-review-routes),
then request a fresh export with the matching
[scope and report](../reference/api.md#export-requests).

## 7. Restart, upgrade and roll back

For an ordinary stop, finish work, wait for the queues and use
the same kit and private instance directory. To restart from a
new shell, restore the nonsecret path variables, change to
`"$work/kit"` and rebuild the `access` and `release` Bash arrays
from steps 2 and 3. Never rerun `create` against an existing state.
Allow 60 seconds per service. A nonzero exit, memory kill or
replacement service makes the stop fail. The remaining services
may still be running. Check the exact project and service states
before recovery. A previous stop does not drain pending jobs.

For example, a suspended worker can miss its five-second database
connection timeout. If the worker exits with code 3, the host
command returns 1 and leaves the database available. Check the
project's container status, storage and database health. After
correcting the fault, use `up` with the original profile on the
same complete installation, check `health` and verify any pending
work. Repeat `stop` or start a new backup only after the queues
have settled. Never accept a failed stop as a maintenance window.

If a maintenance shell closes unexpectedly, the container can keep
running. `up` refuses unfinished maintenance and unexpected users of
the storage or internal network. Check the installation identity
and compare the service IDs. Wait for the job to finish and inspect
the receipt. Retain any partial output separately. Never start over
a partially restored database or stop an unknown container.

```bash
"${release[@]}" stop --state "$recovery"
"${release[@]}" stop --state "$active"
"${release[@]}" up --state "$active"
"${release[@]}" health --state "$active"
```

If the optional model was deliberately configured, supply
`--local-model` on the corresponding `up` command. The default is
disabled. Use the [interruption procedure](#optional-real-worker-interruption)
to exercise recovery with a running model. Ordinary stops retain
both data volumes. Do not remove volumes or credentials as a
repair step.

Before changing versions capture a verified backup and prove the
restore on a separate instance. Keep the old kit and tested image
available. This version accepts a matching build for restoration.
It has no automated cross-version restore or traffic switch. For
a rollback, restart the previous compatible installation if its
schema and data are intact. Otherwise recover the pre-upgrade
backup with its matching image, verify the signed contents and
review any intervening work before directing the reviewer to the
replacement. Never apply a guessed reverse migration.

If an order reports `KNOWLEDGE_REVIEW_REQUIRED`, verify the original
receipt, decision, approval and workbook in the restored copy. The
installation may contain releases that passed earlier checks. A
successful restore preserves these records without allowing new work
on them. A damaged record or a missing required object still stops
verification. Keep both installations separate and investigate a
mismatch before admitting users. Use [a reviewed replacement](../reference/api.md#recover-an-order-after-a-knowledge-change)
for further work and check the new generation separately.

The recovery point is the recorded capture boundary. Later
commits can be lost when switching to that backup. No automatic
incremental archive or point-in-time recovery is provided. Schedule
manual backups according to the acceptable data-loss window and
verify each restore before relying on it. The [observed timings](release-readiness.md)
apply to a small synthetic workload with local images present.
Obtaining a host, replacing lost storage and rebuilding images
can take additional time.

## Optional real worker interruption

This is a disposable fault exercise. It kills only the worker it
created. It requires the [pinned local model](../reference/model-endpoint.md#reproduce-the-local-endpoint)
and a private Unix socket on the Linux host that reaches that
model. No model is needed for the ordinary release. Start the
dedicated model on workstation loopback, then use a separate
terminal for the reverse SSH forward to the private VM. On the
VM create `socket_dir=$(mktemp -d /tmp/mica-model.XXXXXXXX)`.
Use the absolute path `"$socket_dir/provider.sock"` as `PROVIDER`
on both sides. Keep the socket path new, owned by the operator
and inaccessible to group and other users.

```bash
ssh -NT -o ExitOnForwardFailure=yes -o ServerAliveInterval=45 \
  -R "$PROVIDER:127.0.0.1:18193" "$VM"
```

On the VM confirm the parent is 0700 and the socket 0600. Run
from the verified kit with the step 2 variables. Keep the model
alive through cancellation, interruption during a real request
and interruption after a checkpoint write. Stop only the dedicated
model when the command prints `Stop the dedicated local model now`.
Leave the forward and the VM running. You have 240 seconds
from the prompt to stop the model and confirm its exit.

```bash
python3 -B -m scripts.drill_worker "${access[@]}" --wheelhouse "$WHEELHOUSE" \
  --provider "$PROVIDER" --output "$work/interruption" > "$work/interruption-result.json"
```

In the workstation terminal that launched the dedicated server,
stop that process and wait until it exits. Verify the forward is
still running. In a second VM terminal restore the same `work`
path. Only after observing the process exit, acknowledge this
specific prompt using the one-time marker.

```bash
python3 -B - "$work/interruption" <<'PY'
import os
import sys
from pathlib import Path

os.umask(0o077)
folder = Path(sys.argv[1])
marker = (folder / "stop-provider").read_bytes()
with (folder / "provider-exited").open("xb") as out:
    out.write(b"exited " + marker)
PY
```

Wait for the exercise to finish before closing the forward. The
drill makes its own pair of cold builds. Check `builds` (2),
`operator_confirmed_exit`, `before_stop.status` (`identity_verified`),
`same_forward_socket`, `unavailable_probes` (3) and `stopped.status`
(`unavailable`) in `interruption/restart.json`. A connection timeout
or broken local listener is inconclusive. Even a partial response
after confirmation invalidates the check. The VM can observe the
forward and responses. Only the operator on the workstation can
confirm that the dedicated server actually exited.

For `during_request` and `after_checkpoint`, require
`recovery_model_error=MODEL_UNAVAILABLE` and one new review
revision per order. A timeout or profile mismatch leaves this
part of the drill unproved.

For `cancel` and `after_checkpoint`, check `model_sample` against
the original worker attempt and model pin. Its two provider counts
must agree with the relay. Require `elapsed_ms` strictly below
`1000 × timeout_seconds`. A relay write or stale count alone is
insufficient. For `during_request`, expect null because the worker
was killed. The provider may still have charged for that call.

For that case also compare `request_window.submit_to_exit_seconds`
with `request_window.timeout_seconds`. The first must be strictly
smaller. This interval includes the initial submission, preflight
and the check that the worker exited. If the check expires, inspect
the host load and provider latency. Repeat in a fresh directory
with the same timeout.

A late reply after cancellation must leave the working revision
unchanged. Each recovered stage retains the input hash and uses
a new attempt. Check the expired
attempt, the new revision count, the unreferenced object and the
readback of the signed workbook after model shutdown. A live model
can fail the semantic checks even when transport succeeds.

## Troubleshooting

| Observation | Check and action |
|---|---|
| Unexpected file or input digest | Preserve the current kit. Compare the external digest and unpack a trusted copy in a fresh directory. Keep logs and cache directories outside it. |
| Missing tools, unsupported image or cold builds differ | Check local Unix socket access, the Linux amd64 pins, the exact wheels, free space and engine versions. Stop before installation. |
| Instance settings or database marker mismatch | Keep all project files. Match the original kit, state, credentials and both volumes. Never point a new ID at the old database. |
| API not ready | Check the selected loopback port, schema, data volume and free space. Use `health` and `monitor`. A missing inference server does not block review. |
| `No actual model reply` or missing worker diagnostic | Preserve the failure. A provider token count alone cannot prove delivery to the worker. Check the dedicated server’s latency, CPU contention, the private forward and local Docker log availability. Rehearse in a fresh directory. Keep the original 30-second budget. |
| `Cannot verify model status through the same provider forward` | Treat the drill as incomplete. Check the initial identity, unchanged socket, confirmed server exit and all three observations. Keep the forward open through the last observation. Preserve the failed run and repeat the entire drill separately. Never combine partial receipts. |
| Login expired or rejected | Use the reviewer file belonging to this instance. A restart invalidates browser sessions. Sign in again and reopen the intended revision. |
| Old decision or validation rejected | Reload the current version. Compare the change and sign only the new validation. Keep the earlier approval as history. |
| Pending queue or expired lease | Watch the attempt ID, number and stage. Give the worker time to reclaim an expired lease. A cancellation can finish before a provider reply arrives. |
| Unexpected object, extra link or old staging directory | Keep admission closed. Preserve a private copy of the entire stopped installation, including PostgreSQL and files. Investigate on a separate copy. Never delete or whitelist an unknown object on the original. Quarantine only proven unreferenced staging material outside the working copy, then require full inventory, capture and a separate verified restore before use. If uncertain, retain the affected site and recover the last trusted backup into a fresh installation. |
| Drain timeout or capture failed | Inspect the original project and capacity. If the API stopped, use `up` with the original profile after resolving the fault. Check queue progress and retry with a new backup path. |
| `TARGET_NOT_EMPTY` or wrong digest | Leave the original and rejected target unchanged. Verify the external checksum, then create an unused recovery instance. Never clear a volume to pass a check. |
| Restore interrupted before readiness | Keep the replacement offline. Missing files and an imported database can coexist. Start again from the trusted backup and a fresh target. |
| Restore passed but startup failed | Check `restored.json`, `ready.json`, the port and health before retrying `up`. Do not repeat the import on this target. |
| Missing source, mismatched workbook or failed export | Preserve the request and manifest. Check the exact content hashes, restore the matched pair of stores and recheck the signed revision. Never edit the exported file to match. |
