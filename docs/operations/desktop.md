# Offline desktop delivery and recovery

Use a disposable account and public synthetic inputs for rehearsal. This
procedure is separate from the Linux service, its database and its backup
tools. Keep builds, project copies and machine evidence outside Git. No
installer, signing, deployment or release is published by the build.

## Produce a candidate

Use a clean checkout on a Windows x64 build machine with Python 3.12, Git,
the MSVC C++ tools and SDK, rustup with Rust 1.94.0, and the
[locked environment](../guides/contributing.md). The default build needs
network access to populate its cache. Use a new output folder on a trusted
local volume. The cache can be reused.

```powershell
$env:BUSCONFIG_MODEL_MODE = "disabled"
$work = Join-Path $env:TEMP ("BusConfig-" + [guid]::NewGuid())
uv run --frozen python -m desktop.installer.build --cache "$work\inputs" --output "$work\candidate"
uv run --frozen python -m desktop.tests.prepare --output "$work\drill"
```

Keep the printed SHA-256 of each `SHA256SUMS` separately. Verify these
trusted values before using the kit, installer or scripts. Compare every
file to its list. Checksums detect damage. These test binaries are unsigned.
The default installer includes the WebView2 offline redistributable. The
portable ZIP requires an existing WebView2 runtime. To build again without
downloading inputs, keep the Cargo registry, compiler, lockfiles, uv cache
and input cache, use a fresh output and append `--offline`. Use
`uv run --offline --frozen` in that case.

- [Build](../../desktop/installer/build.py) compiles the Tauri 2.13.1 host
  with locked Rust dependencies. [Payload](../../desktop/installer/payload.py)
  limits bundled modules, local UI assets and Windows wheels from
  [uv.lock](../../uv.lock). CPython 3.12.14, NSIS 3.13, extra notices and
  Microsoft Edge WebView2 Runtime 159.0.4402.72 x64 have
  [source and SHA-256 pins](../../desktop/installer/windows-inputs.json).
  The Windows builder verifies the Microsoft Authenticode publisher before
  embedding the offline installer. An unavailable or changed resource fails
  the build. Review a new version, terms, signature and pins before updating.
- `BUILD.json` records the checkout, target, Rust version, lock digests,
  inputs, notices and each payload hash. `CRATES.json` records Rust sources,
  versions, checksums and licenses including build dependencies. See
  `licenses/`, `runtime/LICENSE.txt` and the wheel metadata in
  `runtime/Lib/site-packages`. Review third-party redistribution terms and
  executable signing separately before any release.
- The worker uses its private interpreter with `-I -B` and an explicit
  `python312._pth`. No machine Python, web server or service database is
  required. The MSVC host also has both x64 Visual C++ runtime DLLs from
  the pinned Python distribution beside its executable. The payload excludes
  projects, answer sets, credentials,
  comparison data and test tools. Keep the **drill** folder separate.
  It contains test scripts, synthetic Prism and Quartz inputs and a
  generated v1 project for migration rehearsal. Its project identities and timestamps vary.
  Use the same kit bytes on both machines.
- When adding a worker module, include it in the explicit `MODULES`
  list in [payload.py](../../desktop/installer/payload.py). Run
  `uv run --frozen pytest -q desktop/tests/test_installer.py`.
  This checks package imports and starts a worker from the listed sources
  with local dependencies and the editable checkout disabled. The Windows
  build also starts the embedded interpreter with its bundled wheels.
- For a Linux x64 cross-check, install Rust 1.94.0 with the
  `x86_64-pc-windows-gnu` target, MinGW-w64 and `dpkg-deb`. Configure
  Cargo's linker for that target and the matching C compiler. Use
  `--target x86_64-pc-windows-gnu --separate-webview`. The builder checks
  the GNU WebView2 loader and uses [pinned Debian NSIS 3.11](../../desktop/installer/cross-inputs.json).
  This variant checks for WebView2 first. When absent it requires the exact
  pinned `MicrosoftEdgeWebView2RuntimeInstallerX64.exe` beside the installer.
  It checks the copied component before execution. The separate-component
  and ZIP builds cannot close the bundled installer gate.

## Install on the test machines

The client matrix is Windows 10 22H2 x64 (19045) and Windows 11 x64
(start with 24H2, 26100). Record exact build and update levels, machine type,
WebView2 version and scaling. Keep these targets unverified until both have
passed with identical candidate and kit hashes. A Windows Server 2025 run
supplements these observations. It usually has WebView2 and Python already.

1. Use clean client images without Python, BusConfig, application services
   or a preinstalled WebView2 Runtime. Keep a separate image with an existing
   runtime for the reuse case. Do not remove shared runtimes on a live host.
   Copy only `candidate` and `drill` from trusted storage. Verify both
   `SHA256SUMS` digests. Disconnect before starting and remain disconnected
   through readback. Record isolation separately. Adapter counts alone
   cannot prove it.
2. From the directory containing both folders run the command below with
   Windows PowerShell on a disposable user desktop. This installs only the
   named build for that user, leaves previous builds in place, tests refusal
   to overwrite, then exercises the actual host and engineering window. On
   a checkout the script can instead take `-Kit` with the prepared drill path.
   A second clean rehearsal requires a new disposable profile.

```powershell
powershell -NoProfile -File .\drill\rehearsal.ps1 -Candidate .\candidate -Evidence .\observations -Repeat 3
```

3. Check [host](../../desktop/tests/host.ps1) startup in Unicode paths, one
   Python worker, status and nine systems, absence of an application listener,
   forced child death, reconnect and both clean and forced shutdown. Check
   [native order](../../desktop/tests/workstation.ps1) publication, four
   inputs, selection, clarification, confirmation, D1, both workbook hashes
   and restart. That script also cancels an input replacement, recovers from
   an incompatible template and checks the conflict in another project.
   A separate Quartz project exercises the Word picker, preview cancellation,
   calibration and the audit evidence for both vehicle devices.
   Also complete the [keyboard walkthrough](../guides/desktop.md#workstation-walkthrough)
   manually at 100% and 150% scaling, including the conflict, long Chinese
   evidence, cancelled picker, lost reply and failed export paths. Record
   clipped controls, loss of the project or connection label, focus loss or
   inaccessible evidence as failures. Check the initial window fits the
   usable screen above the taskbar at both scales.
4. [Worker rehearsal](../../desktop/tests/rehearse.py) starts actual child
   processes against the installed modules. A test-only parent exits children
   at write boundaries for import, planning, confirmation, mock dispatch,
   delivery, backup, migration and first project publication. Interrupt
   one delivery after each workbook write, before the rename and after
   the rename. Reopen the same request with a new grant each time.
   The drill checks the entire disposable destination for leftover files,
   including hidden staging directories. Check one R0
   per run, a single confirmation, one simulated attempt, a single complete
   workbook pair, rejection of a damaged copy and restoration of the valid
   one. Reconcile source and release identities, events, revision and export
   receipts, D1 and workbook hashes. After retrying the interrupted upgrade,
   verify every published backup and check that the only project folders
   are the original and its upgraded copy. The fixture has no live provider.
5. Retain sanitized `machine.json`, `host.json` and `runs/metrics.json`
   with the candidate and kit checksums, scaling, manual notes, failed
   attempts and any missing rows. The host records two time-to-ready samples
   and host peak working set at readiness. For each repetition, measure
   interpreter startup through handshake, ten health round trips,
   selection through completion, project creation through export, worker
   peak working set and reopening after each fault. Each repetition now has
   11 forced child exits. The first three export reopen times use the fault
   names `audit_written`, `delivery_written` and `before_pair_publish`.
   `export_reopen_ms` still measures the post-rename case. Recovery times
   stop at state readback. Restore includes replay. The distributions show sample
   count, minimum, nearest-rank median and p95, maximum and raw observations.
   No combined process-tree peak or client performance is inferred.
   Preserve incomplete records too. A completed script alone cannot establish
   the [full client matrix](../design/desktop-implementation-plan.md#d12-offline-delivery-and-rehearsal).

## Client walkthrough details

Use separate synthetic projects and retain only sanitized notes. Keep the
same kit bytes for both disconnected clients. No spreadsheet editor is
needed to create a long field or an invalid template.

1. At 100% and 150% scaling, use Tab, Shift+Tab, Enter, Escape and the
   sidebar shortcuts in the [walkthrough](../guides/desktop.md#workstation-walkthrough).
   Cancel a file picker with Escape before making a choice. The former
   selection and the current project must stay intact.
2. For the conflict case use `drill/conflict-long-vehicle.xlsx` as the
   vehicle file and the other three sheets from `drill/sample/orders/conflict`.
   In 订单资料 locate D4. Check that the text from `<历史记录>` through
   `末尾` is readable and tagged 历史参考. The unresolved fan conflict
   must still prevent confirmation and delivery.
3. For a confirmed complete order, select `sample/experience.xlsx` as
   the blank template on purpose. Select a fresh output folder. Check for a
   warning, no published workbook and no completed export. Use 恢复默认,
   select `sample/template.xlsx` and verify one pair after retry.
4. For the lost confirmation reply inspect the [fault drill](../../desktop/tests/rehearse.py)
   and its retained project in `runs/<round>-演练-fault_drill/本机 项目`.
   The child exits after commit. The drill checks the committed command and a
   single confirmation before the paired export. Inspect a *copy* of the
   valid backup from that round with 还原备份, check the confirmed history
   and verify the pair in the original destination. Keep the damaged and
   intact backup cases separate. Do not retry an action with unknown outcome.
   Record a missing observation as such, including any unverified UI behavior.

## Check both client records

Keep manual evidence outside the candidate and kit. On each disposable client
save sanitized walkthrough notes in `notes.txt` in its evidence directory.
Use UTF-8 or BOM-marked UTF-16, at most 4 MiB. Include visible text.
Blank, undecodable and NUL-containing notes fail validation. Hash the
original bytes, including any byte order mark.
Include build and update levels, evidence or screen digests, scaling, failed
attempts and the observed outcome at each step. Copy `manual.template.json`
from the kit to that directory as `manual.json`. Record true only for
observations actually verified, false for failures and null for missing
checks. Set `notes_sha256` to the lowercase SHA-256 of the retained notes.
If a Windows App Execution Alias reports a Python path, check whether an
interpreter was actually installed and record the distinction.

On the trusted build computer supply the same **full** candidate and kit,
the two evidence directories and an unused output path. Keep the printed
hash independently for [D13](../design/desktop-implementation-plan.md#d13-blind-quality-decision).

```powershell
uv run --frozen python -m desktop.tests.acceptance --candidate .\candidate --kit .\drill --win10 .\observations10 --win11 .\observations11 --output .\clients.json
```

The [checker](../../desktop/tests/acceptance.py) verifies both inventories,
the installer and machine record pins, client builds, cold WebView2 setup,
host samples, all requested worker repetitions and distribution summaries.
Use integer host rounds 1 and 2 in order, positive integer byte counts
for peak memory, and integer repetition and sample counts. Repeat older
rehearsals with the updated kit to collect all four export timings.
It rejects Server runs, warm-only installs, partial work and incomplete
manual checks. Missing evidence leaves the gate open. The resulting JSON
contains measured distributions and evidence hashes. Check its provenance
against the retained files. Hashes alone cannot attest to physical isolation,
a clean client or an operator's observations. Use
`uv run --frozen pytest -q desktop/tests/test_acceptance.py` for the
synthetic rejection tests.

## Manual upgrade and rollback

The [installer](../../desktop/installer/installer.nsi) writes to a fresh
sibling, verifies every payload file, checks isolated worker imports and
provisions WebView2 if needed. The application is published only after
verification at `%LOCALAPPDATA%\Programs\BusConfig\BusConfig-<version>-x64-<build>`.
Each build gets its own Start menu entry. Installation leaves project storage
alone. Exit codes 10–14 indicate unsupported OS, existing build, WebView2
failure, file or verification failure, and shortcut failure respectively.
A failed shortcut can leave a fully verified installation.

1. Finish, cancel or recover active work in the compatible version. Resolve
   outstanding exports and uncertain model intents. Use **备份项目** to a
   separate trusted directory. Preserve its entire folder and manifest.
   Backups are sensitive. Shut down the old application. Keep its binary,
   old project and verified backups available.
2. Open the new application. Select **备份并升级** beside a legacy project and
   choose a backup directory outside project storage. To rehearse a legacy
   install, copy only the synthetic folder under `drill\prior` into a fresh
   disposable profile's `%LOCALAPPDATA%\org.busconfig.workstation\projects`
   with its original 32-character name. Never replace an existing slot.
3. The application locks the source, reads it without migration and verifies
   its database and objects. It refuses a newer schema, a busy source,
   outstanding run or journal that needs recovery. It verifies an independent
   backup, verifies a fresh copy again, migrates just the copy, replays its
   active revision and checks any confirmation before switching. Connection
   authorization resets to disabled. Inspect the new slot ID, R0, Rn, title,
   releases and export history. Reopen both files at their original location.
4. After interruption, reconnect first and look up the project and command
   status. Use a committed copy once. If none exists, inspect backups before
   retrying. For an interrupted backup or upgrade, retry from the original
   project and select the same backup directory again. After an interrupted
   restore, reselect the original backup. A fresh request key
   is allowed. The worker uses its local receipt to verify the unpublished
   copy before removing it. It never searches other destinations. Earlier
   versions left no ownership receipts. Preserve any unidentified files
   for operator review. Incomplete staging is never a project. If verification fails,
   leave the failing bytes untouched. Close the new version and use the
   previous Start menu entry with the original slot, or **还原备份** into
   another slot with a compatible version. Never copy a database over a live
   slot or downgrade a migrated database. Retain new work separately.
   Confirm data and workbook hashes before resuming engineering work.
   Do not delete projects, earlier builds or the shared WebView2 Runtime.

## Supplemental installer rehearsal

[PR #22 at `4b0bb53`](https://github.com/BenSun08/ai-func-config/actions/runs/52525184818/job/162504500831)
ran an unsigned MSVC installation on a disposable Windows Server 2025
Datacenter x64 VM (10.0.26100, AMD EPYC 9V45, two cores, four logical
processors, 16,771,836 KiB visible memory). It had active adapters, Python
on PATH and WebView2 158.0.4370.61 already installed. The bundled worker
reported Python 3.12.14. The installer included the verified x64 WebView2
offline component. This run exercised the existing-runtime branch only.

The first attempt on `e3412af` failed at PowerShell security module loading
and the debug window had a readiness timeout. The builder now uses the
system module explicitly. The UI exposes a named connection status. The
subsequent installed build passed inventory checks before and after use,
rejected a second install in the same slot, completed the native order,
verified Rn, D1 and both files, then passed all three recovery repetitions
with 24 worker exits. Model dispatch was simulated.

| Input or artifact | SHA-256 |
| --- | --- |
| Installer | `c40ddd543c0c56880d4d3a1a0b7f8c78a8c43483214296ff2ce47fd03166d8d0` |
| Build manifest | `453cbe18492db37c9257dfffd04d75da7b72b8e30085ef062faee38a4a4eadae` |
| Candidate checksum list | `04d3a2188c76af23d9aa080a9e992bdc8a3d3916fc5a350bfe3be984477f0ed3` |
| Kit checksum list | `acfd2361a58a60903abc3dfa3ffd7c4ac5253e60e7c588b8d64cdfddf5204a7d` |
| Prism manifest before D13 normalization | `ee0a7658607d9d2d00a5096a6faec48464915e9b662c559e32a478507b823be4` |

Installation took 6,023 ms once. Two launches reached a visible ready
state in 9,094 and 1,920 ms. The host's peak working sets at those points
were 34,033,664 and 33,165,312 bytes. Worker durations below are milliseconds.
Each round trip is one request. The worker peak has its own unit.
Nearest-rank p95 with three samples is the maximum. These are observations
on this runner only. Repeat the complete matrix on each target client.

| Observation | n | Min | Median | p95 | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Private Python through handshake | 3 | 1170.47 | 1222.55 | 1281.01 | 1281.01 |
| One health round trip | 30 | 0.058 | 0.067 | 0.285 | 0.286 |
| Selection | 3 | 1962.73 | 2003.82 | 2024.3 | 2024.3 |
| Project creation through workbook pair | 3 | 6060.27 | 6076.66 | 6222.33 | 6222.33 |
| Worker peak bytes | 3 | 146534400 | 146780160 | 146800640 | 146800640 |
| Reopen after import loss | 3 | 1227.43 | 1264.94 | 1273.44 | 1273.44 |
| Reopen after selection loss | 3 | 1508.15 | 1518.29 | 1692.23 | 1692.23 |
| Reopen after confirmation loss | 3 | 1512.72 | 1559.37 | 1611.24 | 1611.24 |
| Reopen after export loss | 3 | 1591.41 | 1600.84 | 1651.83 | 1651.83 |
| Restore with replay | 3 | 4023.49 | 4095.62 | 7332.11 | 7332.11 |
| Reopen after simulated dispatch loss | 3 | 1645.38 | 1662 | 2554.61 | 2554.61 |
| Interrupted database backup | 3 | 1218.7 | 1299.71 | 1341.63 | 1341.63 |
| Interrupted migration | 3 | 1210.19 | 1259.88 | 1288.85 | 1288.85 |
| Interrupted first publication | 3 | 1716.98 | 1724.06 | 1760.24 | 1760.24 |
