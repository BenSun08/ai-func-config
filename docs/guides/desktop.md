# Desktop development and evidence

This guide covers the [workstation](../design/desktop-implementation-plan.md)
and [original input formats](#original-document-walkthrough).
See the [current handoff](../status.md) for active work. Use Python 3.12 and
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
uv run --frozen python -m synthetic.renderers.desktop --reviewed --output runtime/prism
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
Use the [offline scoring procedure](../operations/desktop-quality.md) to
reproduce eligibility, exercise the four controls and inspect exclusions.

## Worker protocol v1

Start `uv run --frozen python -I -m busconfig.desktop` with private stdin and
stdout pipes. The [command schema](../../src/busconfig/desktop/commands.py)
declares the full vocabulary. Generate JSON Schema with
`uv run --frozen python -c "from busconfig.desktop.commands import Request; import json; print(json.dumps(Request.model_json_schema()))"`.
Unimplemented commands fail closed. No output other than protocol frames
belongs on stdout. Each request has one response, in order.

Each frame starts with a 4-byte unsigned big-endian length of the UTF-8 JSON
body. A zero, truncated or oversized frame ends the session. The initial
limit is 1,048,576 bytes. A single hello negotiates 1,024 through 1,048,576
bytes and 1 through 8 read queries per request. Each query has a zero-based
cursor and a page size of 1 through 100 (default 25). Use the returned
`next_cursor` until null. For a large result lower the page size. IDs use 1
through 80 ASCII letters, digits, underscores or hyphens. Set `expires` to
a Unix time in milliseconds up to 300,000 ms in the future. Replace the
example timestamp for every call.

```json
{"v":1,"id":"a","expires":1800000000000,"body":{"op":"hello","frame":1048576,"batch":8}}
{"v":1,"id":"b","expires":1800000000000,"body":{"op":"read","queries":[{"resource":"systems","limit":3}]}}
```

Responses echo `v` and `id` (null for an invalid envelope) and have a result
object or a bounded error code. Reject duplicate keys, non-finite numbers,
unknown fields, unknown operations and unsupported protocol versions.
Discard stale or unmatched replies. A timeout can happen after commit.
Correlate by request ID, recover by durable command key. A mutation binds
project, expected input generation and expected working revision, including
explicit null before the first revision. Use `run.status` and `run.cancel`
with the run ID. Multi-operation frames support reads only.

Only the trusted host may use `host.grant` after a native picker. A window
gets a random, purpose-bound handle, never authority to pass an arbitrary
path. Each worker holds up to 128 handles for 15 minutes. Project close,
switch or worker termination revokes them. Do not put handles, source paths
or file contents in diagnostics.

## Windows host

Use an x64 Windows development machine with Visual Studio 2022 C++ Build
Tools and Windows SDK, Rustup, WebView2 Runtime and the locked Python
environment in the checkout. On a connected build machine run these commands
from PowerShell at the repository root. The first build fetches dependencies.

```powershell
python scripts/check_repo.py setup
rustup toolchain install 1.94.0 --profile minimal --component rustfmt
cargo +1.94.0 fmt --check --manifest-path desktop/src-tauri/Cargo.toml
cargo +1.94.0 test --locked --manifest-path desktop/src-tauri/Cargo.toml
cargo +1.94.0 build --locked --manifest-path desktop/src-tauri/Cargo.toml
powershell -NoProfile -File desktop/tests/host.ps1
```

Run the debug binary from `desktop/src-tauri/target/debug/` on a disconnected
machine with its original checkout in place. It launches the locked
`.venv/Scripts/python.exe` by build-time path. Release builds look only beside
the executable in `runtime/python.exe`. Both use isolated Python mode, discard
stderr and pass the project directory under local app data. No dev server,
shell plugin, file plugin or URL argument is needed.

The [window](../../desktop/src-tauri/src/window.rs) accepts only its local
entry point. A [capability](../../desktop/src-tauri/capabilities/workstation.json)
limits the main window to picking a file or folder, sending a named business
command and reconnecting. The host owns the envelope and path grants.
A suspended worker joins a kill-on-close Windows Job Object before its first
instruction. The one active request has a 30-second handshake or a 120-second
command deadline including writes. A transport failure invalidates the
session. Reconnect uses a fresh handshake and health query. Check durable
command status after an ambiguous result. Never replay a mutation blindly.

At startup the centered host requests 1280 × 840 logical pixels, asks
Tauri to fit the monitor work area with a 24-pixel logical margin and
allows resizing down to 640 × 420. Check actual window placement, scale
and taskbar clearance on each client. A compact view moves the connection
setting from the sidebar into the header. The project name stays visible.
This setting applies to the next run. Read the R0 trace for the effective
mode of an earlier selection.

On **each** client OS, disconnect and run the [host check](../../desktop/tests/host.ps1).
Record the printed OS, WebView2 and executable versions and SHA-256. The
test starts in a Unicode path, waits for a nine-system page in WebView2,
checks for listeners, kills the interpreter, reconnects and checks for
orphans after both graceful close and forced host exit. A Windows Server
CI run is supplemental. Portable `cargo test --locked` in `desktop/src-tauri`
exercises the real pipe, timeout and allowlist without opening a window.

## Project persistence

The host sets `BUSCONFIG_WORKSTATION_HOME`. Without a home, the worker can
still negotiate the wire and exercise the stateless system directory.
[Workstation](../../src/busconfig/desktop/application.py) lists local slots
via `read` of `projects`. Use `project.create` with a new command key, name and
local actor or `project.open` with a returned project ID. Read `state` for the
current project, generation and revision before a write. A switch, restore,
upgrade, create or close revokes outstanding grants.

- One slot holds one [SQLite schema](../../src/busconfig/desktop/schema.py)
  and a writer lock. Only Python writes it. Revision membership references
  the run's bound library. A revision can select at most one row per function.
  The object directory uses verified SHA-256 names. Files are synchronized
  and published before the database references them. A crash can leave
  unreferenced files. Leave those and incomplete staging alone.
- A journal key identifies one exact command, including opaque handles.
  Query `{"resource":"command","target":"<key>"}` after reconnect.
  `committed` returns the original result. `prepared` means there is no
  committed database result yet. Check any external destination before a
  retry. `unknown` means no intent was recorded in this slot. A different
  payload with the same key is rejected. An interrupted provider intent is
  uncertain and cannot be sent again automatically.
- Pick a local folder for `backup`, pass its handle to `project.backup`, then
  pick the returned subdirectory for `restore` and invoke `project.restore`
  with a fresh key. The [backup reader](../../src/busconfig/desktop/backup.py)
  checks the database hash, schema, integrity, inventory and every object.
  The restored copy is verified in staging before any migration and again
  before switching. It keeps the original identity with a **new** project
  ID. Keep the old slot until recovery is verified. A newer schema is refused.
  Hash checks detect corruption. Retain backups in trusted local storage
  because they contain the project's data and are neither signed nor encrypted.
- If a row in `projects` shows `upgrade`, choose **备份并升级**.
  `project.upgrade` takes a fresh `key`, the old slot as `project` and a
  `backup` picker handle as `destination`. It returns the new project and
  backup and restore receipts. An old slot, a new slot and the verified
  backup remain separate. After reply loss look up the command key in
  `projects` before retrying. See [upgrade and rollback](../operations/desktop.md#manual-upgrade-and-rollback).
- For backups, restores and upgrades the worker stores a local
  [copy receipt](../../src/busconfig/desktop/copies.py) under the project home.
  It binds the operation, source and selected directory to the staged
  directory IDs and allowed file digests. Reauthorizing the same location
  lets the worker check the remaining files before cleanup. A mismatched
  receipt or unrecognized entry stops the retry. The old project or backup
  stays read-only during migration. Restore and upgrade use an in-memory SQLite
  copy, so allow memory for the database and its serialized image. The
  normal workstation continues to use a file-backed database.
- Use `uv run --frozen pytest -q tests/desktop/test_store.py` for synthetic
  abrupt process loss, lock, migration, stale write, disk error, dispatch
  and recovery cases. Verify Windows filesystem behavior again during D12.

## Host rehearsal record

[PR #12, Windows job](https://github.com/BenSun08/ai-func-config/actions/runs/52489551813/job/162383959912)
at `457bf73` passed 22 Python protocol and 5 native tests, then both real
window rounds. Microsoft Windows Server 2025 Datacenter x64 10.0.26100,
WebView2 158.0.4370.61, debug host 0.1.0 SHA-256
`02E62B855884C5B6F481BEB4BD09194CAC54D921DED1E31E44850579B5938833`.
This records server behavior only. Both client targets are outstanding.

## Library and order profiles

The first desktop reader accepts the explicit single-sheet XLSX profiles in
the [synthetic exercise](../../synthetic/renderers/desktop.py). It does not
guess the meaning of unfamiliar columns. Keep the four order files separate.
The native archive budget is 16 MiB compressed and 64 MiB expanded, 2,048
members and 250,000 cells. Use literal text for metadata and authoring.
The [profile reader](../../src/busconfig/desktop/workbooks.py) checks native
coordinates, visibility and headers before accepting authoring rows.

For [native readers](../design/selection-implementation-plan.md#d15-native-inputs),
apply [passive package checks](../../src/busconfig/ingest/passive_ooxml.py)
to the same ZIP-guarded bytes before interpreting any table or chapter.
Unsupported binary parts, macros, external or ambiguous relationships, DTDs
and embedded objects stop the import. Embedded raster images are inert evidence.
Cell formulas require separate review and must never supply an evaluated value.
This gate applies to new readers only. Keep older pinned imports reproducible.

1. Pick `library`, call `library.import`, inspect `read` of `library`, then
   `library.publish` with the returned draft digest. Sheet 功能配置 starts with
   功能库, the business version and `library-v1`. Row 2 names 系统、功能编号、
   功能名称、配置版本、配置说明、适用条件、选用. Leave 选用 blank. Use one system
   and name per function, a distinct opaque version key per row and all nine
   systems. The business version prefix before the first dot scopes experience.
2. Write one supported literal comparison per line, such as
   `设置 lamp = pulse`, `设置 count = 0` or `设置 enabled = FALSE`.
   Integers, Boolean values and identifiers keep their types. `UNKNOWN`
   or a missing field retains missing proof. `NOT_APPLICABLE` is distinct.
   The full family determines the fields to check. Unsupported expressions,
   mixed field types, unsafe formatting or duplicate owners block publication.
   Native B–F cell locations, raw bytes and ordinal stay attached to every
   candidate. No service attribute workbook is required.
3. Pick each role below and call `order.bind` with the four purpose-bound
   handles. In each sheet A1 through D1 hold the same order name, revision,
   the role's profile and the same ISO effective date. A2 through C2 use
   `CURRENT_ORDER`, D2 uses `HISTORICAL_REFERENCE`. Row 3 is
   `Item`, `Component ID`, 要求, 历史记录. Use a function ID such as `F-SKY`,
   a device ID and one clause per line, for example `功能 F-SKY 必需` followed
   by `设置 sky = cloud`. History cannot supply current proof.

| Handle | Sheet | C1 |
| --- | --- | --- |
| vehicle | 车型配置 | vehicle-v1 |
| pins | 引脚定义 | pins-v1 |
| switches | 开关布局 | switches-v1 |
| logic | 逻辑表 | logic-v1 |

[Extraction](../../src/busconfig/desktop/intake.py) saves an independent
ledger before linking exact function IDs. `read` of `inputs` returns document
pins. Use targets `issues`, `links`, `root_demands` and `residual_demands`
to distinguish source problems, resolved links and unmatched demand.
Read `requirements` with target `clauses` for text spans, then `evidence`
with a block ID for the native cell. Hidden, struck, formula-dependent
or blank required cells stay visible as blockers. Publishing a different
library resets experience and the current order. Rebinding advances the
generation and clears current run, working and confirmation pointers.
Earlier files, generations and revisions remain available for replay.

### Calibrated schedules

[Original schedules](../../src/busconfig/desktop/layouts.py) have a separate
reader, `calibrated-schedules-v1`. The existing four single-sheet files keep
their own parser. Neither reader falls back to the other. The
[Quartz generator](../../synthetic/renderers/quartz.py) contains invented
inputs only. Exercise both readers with
`uv run --frozen pytest -q tests/desktop/test_native_orders.py`.

Each XLSX contains one visible data sheet and optionally 填表说明, which the
profile records as ignored. A1 identifies the role. In row 2, alternate
订单号, 修订, 生效日 and 明细数 with their literal values. Use ISO dates and
a numeric count of consecutive detail rows. Start the scope band in rows
3–10 after any blank rows. Place the field labels immediately below.
Each field must occur once under its exact parent. Horizontal scope merges
and actual vertical merges of the vehicle project or pin controller carry
the original address. An unmerged blank never inherits from the row above.

| Role and A1 | 本单 fields | Other paths retained separately |
| --- | --- | --- |
| vehicle · 选装清单 | 项目、设备号、选配、数量（件）、位置、限定条件、订货要求 | 基础订单 → 订货要求 |
| pins · 端子分配 | 控制器、端子、方向、对端、设备号、极性、复用条件、功能编号、接线要求 | 规划 → 对端 and 基础订单 → 对端 |
| switches · 操作面板 | 部件、入口类型、位置、报文角色、通道、使能、设备号、操作要求 | 改前 → 通道 |
| logic · 低压控制 | 主体、功能编号、前态、事件、守卫、动作、时窗（毫秒）、复位、例外、控制要求 | 原修订 → 控制要求 |

Use literal identifiers, including leading zeros. 项目、部件 and 功能编号
identify the function. 设备号 and 主体 identify a device. Use Boolean cells
for 选配 and 使能, nonnegative integers for counts and milliseconds,
输入、输出 or 双向 for direction and 标识、事件 or 反馈 for a message role.
Only the current 要求 columns accept controlled clauses. Selection of an
option alone cannot activate a function. The reader retains negation,
multiline wiring and repeated actions. It does not infer behavior from
arbitrary prose. Unrecognized conditions, ambiguous wording, formulas
(including array followers), obscured text and pictures require review.
A picture retains its anchor and digest without pixel decoding. For a
two-cell anchor every cell in its inclusive range requires review. A drawing
can overlap current content even when it starts in a planned column. Text
referring to a missing figure also requires review. Unknown, blank, slash
and explicit 不适用 retain their spelling. False and zero retain their types.
Every original cell, including historical and planned text, must fit the
32,767 UTF-16 code units of one audit cell. Preview identifies overlong
cells by role and address before binding. Use the returned cursor to read
long evidence pages in full.

`intake.extract_native` returns the order metadata, independent ledger and
four reusable layout descriptions. Passing `profiles` checks the calibrated
sheet, exact scoped positions, units, merge policy and ignored regions, then
rechecks the values and extent. A changed order may reuse the structure.
A changed mapping needs new calibration. All four order identities, revisions
and dates must agree. A structural failure returns a bounded role and
location code where available. Uncertain current content remains in the
ledger with its cell and blocks confirmation. An unreadable value in a
verified historical or planned column stays unresolved in the audit and
provides no current evidence or blocker. Drawing overlays still require
review. Keep independent H out of this path.

### Device evidence

New bindings of the original schedules use
[scoped-schedules-v2](../../src/busconfig/domain/schedule_facts.py).
The four agreeing F2 dates certify that day alone. Reopening rechecks the
original bytes, layout, reading and date. The original calibrated reader
and `scoped-schedules-v1` remain available for historical replay. Standard
four-sheet projects keep their original mapping.

When the project view reports `rebind_required`, a historical pass
describes only what the original revision established. Inspect its
evidence, decisions and receipts without changing it. If an export was
interrupted, first recover the pair in its original directory under
**交付与对照**. Then choose **重新绑定**, preview all four originals
and start a new run. Earlier native bindings cannot start or resume a
run, edit or confirm a revision, authorize another export or serve as a
verified publication comparison. A new reading gives the ledger and
decision new identities even when all four files are unchanged.

Open **比较 → 查看设备证据** for a function. The worker query is
`read` with resource `scopes`, the revision and an optional function ID
as target. Follow the cursor and open a cell to inspect its original text.
Each value retains the device, source, effective date, unit, branch, supporting
references and competing values in that branch. A cell with disagreeing
clauses appears on both sides. The issue list also links contradictions
across sources. Only current, readable cells supply evidence.

- Keep leading zeros and device IDs. Read pin direction at the named
  controller. Invert the observation only at an exact reciprocal
  `controller/pin` endpoint. Horizontal spaces and a full-width slash are
  allowed. The current reading accepts Chinese controller names. For
  example, 前门控制器／017 refers to pin 017 of that controller.
  Pin 17 stays separate. A shared signal name proves no connection.
  Two named multiplex modes can separate different directions.
  If only one mode is known and
  directions disagree, verify both rows before using that terminal.
  Event, feedback and identifier messages on one channel remain distinct.
- Keep the prior state, event, guard, time window, action, reset and
  exception together. 再按, 再次按下 and 第二次按下 refer to the same
  later press. Compare their actions within one branch and keep every
  source spelling accessible. A missing condition cannot separate competing
  actions, resets or exceptions. Verify both rows unless another known
  condition separates them. A prohibition on a separate later event needs
  no second configuration setting. A parsed composition request also
  activates its branch. Active or unresolved branches still need consistent
  settings. A controlled setting cannot replace a dedicated column.
  Rules that need one scalar cannot borrow it from the only device whose
  value happened to be visible or use a setting with an unresolved
  prerequisite, even when there is no explicit demand.
- Explicit negatives such as 未选装, 未接 or 无提示 on the applicable
  branch can contradict a positive claim. A double negative, an ambiguous
  endpoint such as NC or N.C., an unrecognized exception or a missing
  prerequisite needs review.
  A rule cannot override either.
  A negative without signed coverage remains pending. An unknown in the
  same row cannot erase that negative or establish exclusion.
- In a current cell, a direct prohibition such as 请勿提示, 禁止安装
  or 不得接线 can contradict a requirement even when its setting matches
  a version. A question such as 需要提示吗, a quotation such as 旧版提示
  or an ambiguous prohibition needs review. Check **待核实** in the
  device or rule view and open the original cell. The raw text stays
  available but supplies neither a current scalar nor a competing value.
  A same-device rule cannot use a different field of that unresolved row
  to establish its premise. This handling covers a limited vocabulary.
  Resolve mixed historical and current wording in the source before
  binding again. The candidate evidence packet marks the
  observation as unresolved, even when another cell on that row
  contradicts a current demand. On a rule, check the first linked cells for
  missing or opposing evidence, including a disabled switch or reserved
  terminal on another sheet.
- A single question in 动作 can stay local to its row. Examples include
  是否提示？, 报警还是静默？ and 显示图标。是否提示？保持背光。
  The [supported forms](../../src/busconfig/domain/schedule_facts.py)
  allow at most one short display statement on each side. All other
  current fields must be clear. 控制要求 must begin with a positive
  demand for this function. Only simple settings with distinct keys
  may follow it. They cannot redefine native columns. Both cells stay
  unresolved and supply no demand, setting or action value. Inspect
  both links and correct the source. A separate, explicit demand for
  the same function remains in force.
- A second question, another instruction, an uncertain qualifier,
  a formula or a missing identity prevents local handling. A quotation
  or an unclear prohibition cannot be treated as an active connection.
  The reader keeps the original spelling, even for full-width or spaced
  markers such as ＮＣ and 未 接 线.
- Keep device names and messages separate from instructions about
  them. In 对端, 未接来电指示灯/001 names a missed-call indicator
  with a numbered terminal. In 动作, 播放“请勿倚靠”提示音 instructs
  the device to play a warning. The quoted words describe the message.
  These readings require the whole cell to match. A trailing reservation,
  an earlier quotation or a prohibition on playing the message still
  blocks the claim. The original value stays intact for rule matching.
- In 例外, use 无 when there is no exception or 不适用
  (`NOT_APPLICABLE`) when the field does not apply. Either answer can
  keep a single action question local. A blank, slash or 未知 requires
  review. Marking another qualifier such as 复位 as 不适用 cannot
  establish a complete branch. An explicit absence of exceptions does
  not supply a missing configuration for a second event. Independent
  choices can remain visible on a blocked draft. Confirmation still
  requires the entire order to pass.
- For an editable catalog condition, clarify a missing field on its
  own device and branch. Revalidation checks the value against the
  calibrated column and rechecks exceptions and reciprocal direction.
  If the action was missing, answering it can reveal a conflict with
  a ban on the first press. A ban specific to the next press leaves
  the first response intact. A question or unclear exception still
  needs evidence. Check the updated issues before confirming.
  The answer cannot fill another device's field or a scalar spanning
  different branches. The device view keeps the original cells. The
  revision and audit retain the reviewer's correction and reason.

Run `uv run --frozen pytest -q tests/desktop/test_schedule_facts.py` for
paired devices, mixed evidence, legacy recovery and synthetic R0 controls.

### Word chapter libraries

Use [chapters-v1](../../src/busconfig/desktop/chapters.py) for the
[synthetic Word format](../../synthetic/renderers/quartz_word.py).
Run `uv run --frozen pytest -q tests/desktop/test_chapters.py` to check
the published inventory, invalid inputs and reopening both library formats.

1. Start a DOCX with one ordinary paragraph such as `功能库 Q.1`. Use an
   uppercase scope and a revision separated by one dot. Each token can
   contain letters, digits, underscores and hyphens, up to 32 characters.
   Begin each with a letter or digit. Include each of the nine system
   names once as a Heading 1. Chapter order is display order.
2. Use numbered Word headings for optional categories, functions and
   versions. Separate the dotted numeric prefix from the name with spaces
   or a tab. In `08.2 4路展示` the original number is `08.2`, including
   the leading zero. A category contains only child sections. A function
   starts with `版本数 2` for two versions and may add paragraphs such as
   `共用说明 展示模式下使用`. Its child headings, such as `08.2.01 1号图案`,
   each extend that function number by one segment. Heading levels can
   skip a level. The numeric and Word parents must agree.
3. Supply each version's own behavior in ordinary paragraphs or table cells.
   Nested tables retain their order and coordinates. Add the separate
   paragraph `适用条件`, then one literal comparison per paragraph using
   the same types as library-v1. A line ending at the equals sign can use
   the immediately following paragraph for the value. A missing or
   `UNKNOWN` field remains unproved. Keep the effective description and
   conditions within 2,048 characters each. Each source block, including a
   deleted run, and its full heading path must fit an audit cell of 32,767
   UTF-16 code units. An oversized block stops import at its location.
4. The Word final view retains insertions and excludes deleted runs from
   evidence. The audit inventory keeps both. Ambiguous revisions, lost
   boundaries, misplaced comparisons, missing figures, hidden text,
   incomplete groups and duplicate ownership stop publication. In a
   diagnostic, `B6` means native source block 6, counting from one, including
   headings, table boundaries and tracked fragments. Two positions
   identify both sides of a conflict.
5. The scope, fixed system key and local number determine the function
   and configuration identities. For example, `F-Q-S1-08_2` owns
   `C-Q-S1-08_2_01.1` in Q.1. A change to a published inventory, name,
   description or condition requires a new business version. Publishing
   reads the pinned original and invalidates dependent current bindings.
   Earlier releases retain their original parser, evidence and identities.

### Original document walkthrough

Generate the public Quartz controls outside the checkout, in a new directory.
The command prints `Quartz documents created` after writing all ten
files. It keeps Unicode directory names out of the console output.

```sh
uv run --frozen python -m synthetic.renderers.quartz --reviewed --output ../quartz-demo
uv run --frozen pytest -q tests/desktop/test_native_workstation.py
```

1. Create a project with the model disabled. In **功能库** choose
   `library.docx`. Use **查看章节** to inspect the function, version,
   tracked changes and nested tables. Expand **原件位置** for the full heading
   and XML path. Publish the library, import `experience.xlsx`, test the
   rule and publish it. Import pins the Word bytes before publication.
2. In **订单资料** select `vehicle.xlsx`, `pins.xlsx`, `switches.xlsx` and
   `logic.xlsx` from `orders/complete`. Choose **核对原件版式**. Use the four
   tabs to inspect sheet names, row counts, ignored sheets, header paths,
   units, scopes and first-row samples. Cancel once and check that the
   current order and its generation have not changed.
3. Preview again and choose **确认版式并绑定**. This saves the four originals,
   layouts, ledger and links. Read the issues and open **定位** for original
   cells, inherited values or drawing anchors. Run the whole order, compare
   versions and open **查看章节** from a candidate. Check the nine selections
   before confirming and exporting both workbooks.
4. Repeat with `orders/alternative`. Inspect **复用已核对版式** before binding
   the new order. For a changed sheet name, check the files and use
   **重新校准** to review the new layout. An unsupported column or a mixed
   order still fails. Keep H outside the project.

For the pipe, send `order.preview` with project, generation, revision and the
four purpose-bound handles. This read creates no project objects or events.
Only the latest preview in that open project can authorize a fresh native
`order.bind`. Supply its `calibration` digest, the same handles and a new
mutation key. The worker rechecks the bytes and layout before committing.
Use `recalibrate: true` on the preview to inspect a replacement layout.
A lost commit reply is recoverable by its original key even after reopening.
Omitting `calibration` selects the standard reader.

Use `read` of `chapters` with the version key as `target`. Follow
`next_cursor` even on short pages. Large fragments can limit the number
of blocks per frame. Pass a revision when reading historical chapters,
library, experience, inputs, requirements or evidence. The worker follows
that run's releases and original input binding across later imports and
order changes. New runs with either original format use manifest v2.
Earlier v1 runs, including Word with standard orders, retain their pins.

## Experience authoring

Use the 经验 sheet in a generated `experience.xlsx`. Pass `--reviewed` to
either sample generator for the 15 literal headers, in order from 编号
through 反例. The metadata row contains 经验草稿 and `experience-v2`.
The [compiler](../../src/busconfig/desktop/experience_rules.py) and
[release commands](../../src/busconfig/desktop/experience.py) use one
validation path for workbook and UI data. Each draft has 1–500 rows.

The original 14-column `experience-v1` workbooks remain readable.
The sample generators keep the D00 bytes by default. Import an old
workbook as a draft and add a counterexample for each row. Use a new
version number for previously published rows. You can edit a batch
one row at a time. Incomplete batches cannot pass the publication tests.
Older releases keep their original test receipts, existing order bindings,
confirmations and exports. Migrate before publishing again, binding
a new order or starting another R0, even on a previous binding.
Existing interrupted runs can resume only with their original compatible
inputs and reader.

1. Publish a library first. Pick `experience` for `experience.import` or send
   `experience.edit` with the current draft digest (null for the first edit)
   and the full list of row objects keyed by the Chinese headers. Use null for
   absent optional fields. Both commands create a draft. Read `experience`
   to inspect the rows. Use `experience.export` with a destination grant
   and draft digest to write and reopen a literal, formula-free workbook.
2. Use a stable 编号 and 版本 of ASCII letters, digits, hyphens or underscores.
   范围 must equal the library scope. 触发证据 is a registered, typed equality,
   for example `F-CALL.call = blink`. Only released property values are
   accepted. In 反例 give a different registered value for that exact
   field, such as `F-CALL.call = text`. A changed subject, an unknown
   value or the positive value repeated cannot distinguish the rule.
   Order IDs, free-form code and direct answer actions are outside
   this grammar. These four scalar effects use 证据缺失 set to 阻断.
   For conditions on individual devices see [same-device rules](#same-device-rules).
   Supply 依据, 作者 and an inclusive ISO 生效日期. 截止日期 is optional.
   An exception lists the opposing revisions it suppresses as comma-separated
   `编号.版本` IDs. A rule cannot act while an applicable exception is
   unresolved. The test receipt distinguishes a true predicate from a
   rule that actually took effect. It also names any suppressing rule.
   A trigger must be compatible with both pinned versions in a dependency
   or mutual exclusion. Exception chains, overlapping versions of one rule
   and dependency cycles with intersecting dates are invalid.
3. Use `experience.clone` with draft, rule, new_id and version, or
   `experience.retire` with draft, rule and inclusive through date. A change
   of meaning to a published row needs a new version. An earlier retirement
   can shorten a window in a new release. Retain the original release.
4. Submit `experience.test` for the exact draft. Each rule runs positive,
   counterexample, missing-evidence and out-of-window regression checks
   against the whole rule set. For each distinct group of active rules touching
   the same functions, combine compatible predicates and parent choices at
   every effective boundary, including the day after an exception expires.
   For named exceptions, check missing evidence and known values that
   exclude every exception on the field. An order can contain a typed
   string or integer outside the library, even if the exceptions use
   all the registered values. A boolean has only two known values.
   When the field controls a version, try each registered alternative.
   A fixed parent or target cannot use an opposing value to avoid an
   exception in its positive example. Each group must admit a full
   assignment respecting explicit field values and exclusions. A missing
   library field alone cannot rule out a version. The order must still
   pass independent checks before confirmation.
   A contradiction or more than 4,096 search steps blocks publication.
   Read targets `receipt` and
   `cases` for results. Publication recomputes the receipt with the pinned
   library and rejects failed or stale results. A single engineer can call
   `experience.publish` with the tested digest.
5. Read `experience` with target `releases` for available versions and
   `published` for active rules. Restore a prior library and its compatible
   experience with `library.select` and `experience.select` using a release
   digest. Rebind the four inputs after a change. An untested working draft
   cannot replace the published rules of an existing run.

| 作用 | 目标功能 | 目标版本 | 前提版本 |
| --- | --- | --- | --- |
| 要求 | Required function | Empty | Empty |
| 禁止 | Owner | Forbidden revision | Empty |
| 依赖 | Required function | Allowed revision | Triggering revision of another function |
| 互斥 | Owner | First excluded revision | Incompatible revision of another function |

### Same-device rules

Use the reviewed workbook with calibrated original schedules. Select an
owner from the published library. In 触发证据 put the owner, a colon, then
one to 16 equalities separated by `&`. Each equality uses a [registered
field and value](../../src/busconfig/knowledge/schedule_rules.py). Use
`TRUE` or `FALSE` for a boolean, whole pieces such as `1件` for a count
and milliseconds such as `0ms` for the time window. Labels and numeric
message IDs cannot stand in for a verified device or direction.

For example, use the following test clause for the synthetic Quartz
function. Keep it on one line in the cell.

```text
F-Q-S1-08_2:vehicle.option_selected=TRUE & vehicle.count=1件 & pins.direction=输入 & switches.message_role=事件 & switches.enabled=TRUE & logic.window_ms=0ms
```

1. For `ENTRY.1`, set 作用 to 推导 and 目标功能 to `F-Q-S1-08_2`. Leave
   both revision columns blank. Set 例外 to `pins.multiplex=维护`,
   反例 to `pins.direction=输出` and 证据缺失 to 待核. A positive result
   establishes this predicate for one device. It cannot select a function.
2. To require an operating interface, use a separate 要求 row with
   `F-Q-S1-08_2:derived.ENTRY.1=TRUE` and target `F-Q-S4-08_2`. Use
   阻断 and repeat the original distinguishing counterexample. Enter
   无 if there is no additional field exception. The parent's exception
   still applies. A hard rule can remove choices across a blocked order.
3. For a non-binding question, set 作用 to 提示, target the group to inspect
   and put the question in 依据. Leave both revision columns blank and use
   待核. The suggestion appears in candidate comparison only on a match.
   It cannot satisfy a requirement, block approval, prove a catalog gap
   or justify selecting a particular revision.

[Verification](../../src/busconfig/validation/schedule_rules.py) requires
one device across the referenced sheets and one row per role. A fitment
condition must combine an explicit selection with a positive count.
If the device has pins or switches, each of those sheets must supply at
least one available branch on the device, even when the rule names only
the other sheet. A disabled switch, a reserved pin or an unconnected
endpoint cannot be that branch. The evidence links identify the active
branch. On a logic row, enter 无 for no exception or 不适用 when the field
does not apply. A blank or slash leaves the exception unresolved.
For a scoped rule, 无连接 on the peer and 仅预留 on the switch entry
both indicate an unavailable branch. A standalone NC marker in 对端
needs review even in a note, such as 端子 NC, （ＮＣ） or LIGHT/001（NC）.
NC/001 names an endpoint. The name still belongs to that endpoint
in 接到 NC ／ 001. A note cannot prove a reciprocal connection.
A missing input type on a disabled switch cannot make
it a possible match. The current native reading checks these physical
markers even if the workbook has no device rule.
The rule view marks a reviewed input as 人工补证 and keeps the original
cell link. Its review request stays in the decision evidence. A clarified
action can determine which press an exception refers to. The rule view
and candidate excerpts use that revision's interpretation. Opening the
source still shows the original input.
Missing evidence or an unresolved exception cannot create a derived fact.

On a new native binding, a single direct instruction such as 不得接线
in 对端 or 禁止提示 in 动作 can rule out a trigger while the demand for its
owner remains disputed. Check all of the following before interpreting a
negative result on a disputed demand.

- The only hard rule in force adds a demand. This check cannot set
  aside a ban, dependency or exclusion.
- The only conflict is between one explicit prohibition and the owner's
  current declarations. Each row for this owner has one positive demand
  and at most simple settings. No open clause, manual review, disputed
  physical value or second prohibition can enter this check.
- Every device has the required sheets and readable operands. Use the
  same sheets as for a positive match. For example, a switch and timing
  rule also needs an available pin if that device has pin records.
  On each device, at least one required sheet has no possible matching
  row. A possible match on any branch of any device prevents this proof.

For example, an input on one device cannot supply a trigger when its
only peer is marked 不得接线 and a second device has only an output.
不必接线 leaves a choice open. 禁止重复 can still allow the first action.
Neither settles this dispute. Even with a disproved trigger, the worker
keeps the conflicting evidence and refuses confirmation.

Check exceptions on every alternative. If the prohibited input is in
maintenance mode and the rule excludes maintenance, the trace can show
`EXCEPTED`. A usable second input keeps the disputed trigger open.
If a condition explicitly tests `logic.action=提示`, 禁止提示 can rule out
that action. 禁止闪烁 gives no answer about 提示. Neither prohibition
supplies a value for a rule's exception field.

A missing hard prerequisite always blocks confirmation. A ban, dependency
or unresolved conflict can leave the entire draft empty. The workstation
can retain choices for **one pending requirement** under strict conditions.
Candidate lists must be complete and the search must finish within budget.
Disputed requirements, other hard rules in force on the order date,
shared resources, ports or joint behaviors rule out retention. Each
retained group needs one version verified by independent field comparisons
and a refutation of every alternative. The comparisons cannot depend
on a schedule field used to activate the rule.

If a device has a vehicle entry or a rule tests fitment, all participating
devices need verified fitment. A function may be described entirely on
one other sheet, such as the pin list. In that case the order must
explicitly require the function, all of its devices must appear only on
that sheet, and the condition must use only that sheet. The worker can
then keep independent choices without inferring installation. No row
may be disputed. A missing polarity cannot make the rule fire.

- If only the target lacks an explicit demand, all sheets used by the
  condition must cover every device of the trigger's owner. The target
  stays pending and empty.
- If the order already requires every group, the rule can only repeat
  an existing demand. All verified choices can remain. Compare eligibility
  even when removing the rule leaves the choices unchanged.
- A rule can also repeat a demand while exactly one other function
  awaits a decision. The order must explicitly require both the rule's
  subject and its target. On the current native reading, the separate
  question must trace to one unsigned absence or one isolated action
  question. Every version of that function must lack the necessary
  evidence. It stays unselected. The rule view names it and shows the
  retained count. Removing the rule still leaves the order blocked.

The [proof](../../src/busconfig/validation/pending_demand.py) covers
requiring or not requiring the target with the **same order evidence**.
Independent validation reconstructs the proof and the blocking questions. A correction
or change to a source needs a new evaluation. No pending rule can count
as applied, and the draft has no certified whole-order optimum.

Use a field on a tested sheet for a local exception. A derivation must
have the same owner and cover the consumer's effective dates. Circular
references and conflicting inherited fields fail at compilation. The
counterexample must change one of the underlying tested fields.
The publication check expands inherited conditions and rejects a fixed
parent or target revision that contradicts the trigger on the same
function. For example, an event cannot come from a switch that the
parent revision explicitly requires to be disabled. A demand must
leave a compatible version after applicable bans. A test receipt checks
these predicates and obligations. The current order still needs its
own candidate and whole-order checks.

The workstation shows the tested inputs and results for missing evidence,
the counterexample, the effective period and a second device. Additional
checks cover split evidence and present or unresolved exceptions when
applicable. See the [paired examples](../../tests/desktop/test_scoped_experience.py).

## Compare a draft with a prior order

In **经验规则**, choose **运行测试** on an unpublished draft. When the
tests pass, the workstation opens a comparison with the latest first
run (R0) under the same library in this project. Select another R0 and
choose **历史回归** to inspect it. Rerunning the tests keeps that selection.
Check the business date and count of rules in scope. A retained rule
can apply while a new or edited one falls outside the scope or date.
For each such warning, inspect the listed rules and select another
R0 covering the missing period or scope. Only rows in the draft count.
For a shortened period, an adjusted scope or a removed rule, check
orders on both sides of the change. An April order cannot test a
May retirement. A project with no matching R0 says so. The comparison
is read-only. The R0 selector stays locked while a comparison or
publication is pending. To repeat the check after reopening the
project, choose the same R0.

Look for a loss of validation eligibility, a previously selected group
left empty, a different revision or a new demand. Check the named rules
that lacked required fields. A draft can pass its examples yet drop all
nine Quartz choices when the condition for a ban is unresolved. A rule
that repeats an explicit order demand can leave all nine choices intact
and still prevent confirmation. Check both warnings before
publishing. The publication notice also flags lost choices, lost
eligibility and gaps in scope. **原版本当时通过核验** refers only to the
selected R0 on its original date. If the reply is lost or the screen fails
to refresh after publication, reconnect before doing anything else.
The workstation checks the original command and restores the warning
from its receipt. A successful reply displays the warning even if the
subsequent refresh fails.
The preview replays the order with the entire draft. It cannot isolate
one rule's effect or establish which choice is correct.

For IPC, read `revisions` with target `baselines` to list initial runs
from the active library in descending order of completion events.
A null revision marks an inconsistent completion record. A run
missing its completion event comes first because its position is unknown.
An interrupted or cancelled attempt without a revision does not count
as history. An inconsistent latest run prevents automatic comparison.
Inspect the backup or explicitly choose another intact R0.

Read `release_checks` in a single-query request at cursor zero.
Use the full 1,048,576-byte frame for the comparison. It returns
one atomic row. If a smaller frame yields `RESPONSE_LIMIT`,
reconnect with the full limit and repeat the read.
Supply the current tested draft digest as `target` and optionally the R0 as
`revision`. The worker replays the stored generation and verifies the
publication, sources and manifest. It keeps the policy and budget fixed.
A completed check reports `lost_eligibility` separately from changes to
demand and choice. It returns up to 20 changed groups, prioritizing
lost choices, and up to 20 rules missing evidence, both with totals.
`revised_count` counts new or edited rows against the R0 workbook.
`inactive_change_count` counts those outside the order's scope or date.
`inactive_changes` lists up to 20 of their IDs when present. A superseded
or untested draft and a different library are rejected. An earlier
native reading, a manual edit, ambiguity, truncation or an
exhausted budget leaves impact unverified. The preview does not read reference
answers, change bindings or call a model.

At publication, `experience.publish` repeats the comparison. Its optional
`baseline` pins the selected R0. Omit it to use the latest matching R0.
The local command receipt stores a compact `regression` result and the
digest of the full comparison. Read `command` with the command key
as `target` to recover this receipt even with a 1,024-byte frame.
The reusable rule set contains no historical choices or order IDs.
A mismatched manifest, an inconsistent completion record or a manual
baseline stops publication. No history or an inconclusive comparison
is recorded as unverified. The author must judge intentional
changes before publishing. See the [regression cases](../../tests/desktop/test_release_checks.py).

## Check a rule's effect

Choose **核对经验规则** on the latest result or open a historical R0.
In **复核确认**, choose the initial, working or last confirmed version
first. Open **核对经验规则** under **版本记录** and check the revision
in the dialog. The evidence follows that version, including reviewed
values. Opening it leaves both the working copy and prior receipts intact.
**当时通过核验** describes a read-only result. On **当前工作版**,
choose **确认整单** when the status is **可确认**. Delivery requires
**已确认**.

Each row shows the author, release test receipt, rule location, effective
date, candidate groups that retrieved the rule and source cells behind its
evaluation. **已检索** means a candidate packet included that revision.
The final branch can still miss its prerequisite, fail the predicate, lack
evidence or be subject to a reviewed exception. **已触发** describes the use
of a binding effect on the final branch. Derivations show the matched
device and supporting assertions. Hints show review questions. A redundant
requirement can trigger without changing any choice.

Choose **核对影响** for a single rule on R0. Later manual revisions
can show their evidence but cannot establish a single rule's impact.
A simulated pass reflects the original run's conditions. It grants no
permission to confirm a historical result. The worker verifies the original
generation by replaying all four pinned sources and the library. It
recomputes the original publication receipt and manifest, checks the
completion command and event against R0, then runs a local comparison
with exactly that rule removed. The four files, library, other rules,
input generation, preparation policy and search budget stay fixed.
The worker checks these pins against the returned decision and validates
both sides independently. This comparison never calls a model, publishes
an experience version or saves a new decision.

It reports both validation results and counts changes to a function's
demand or selected revision. Changes limited to diagnostic labels appear
separately. A rule can affect a rejected branch even when it is absent
from the final branch. The display distinguishes its targets from other
changes. In particular, a conflict that stops a whole order can hide
otherwise selectable functions.

For IPC, read `rule_checks` with a revision. Rows include the first eight
source locations and first 64 evidence IDs with their totals. For device
rules, the summary puts disputed cells first, followed by the exception
values that excluded a matching branch. When a field exception blocks
the rule, `matched_exception` marks the corresponding sources. The
workstation shows **命中例外** on those cells. A maintenance label on
an output cannot explain an exception on an input. Choose **全部设备证据** to
inspect the remaining cells on the selected revision. Add one
rule revision as `target` in a single-query request to compare, starting
at cursor zero. The comparison shows up to 20 changed groups with targets
first. It inspects up to 32 recorded rejected branches for evidence of
activation. Their reasons come from the saved search. A missing witness,
a dependent exception or derivation, a manual edit, incomplete preparation,
an ambiguous optimum or a limit on either side leaves impact unverified. Use the original
R0 and keep unresolved cases out of improvement claims.


## Whole-order run

With all four inputs bound to the selected library and published experience,
call `run.start` with the current mutation envelope and optional `max_nodes`
(0–10,000, default 10,000). Retain the returned run ID and manifest digest.
Retry a lost response with the same envelope. A new key starts a different
run even for identical content. The service's file-based draft ID is unchanged.

- Poll `run.status` with `run`. Stages cover discovery, assessment, planning,
  validation and saving. Reads remain available during computation. Use
  `run.cancel` before publication. Switching or closing the project abandons
  unfinished work. On reopening, only explicit `run.resume` can restart an
  interrupted current run, with the same pins. Cancellation cannot be resumed.
- Completion commits one root revision, including a blocked or exhausted
  proposal. Check `r0.eligible` and the issues before review. A failed run
  has a safe stage code and no root. Reopen or retry never creates another R0.
- Page `runs`, `revisions`, `coverage`, `issues` and `choices`. Set `revision`
  for history. Choices can filter by function or revision key in `target`.
  For `trace` use target `manifest`, `model`, `discovery`, `facts`, `rules`,
  `dependencies`, `rejected`, `claims`, `alternatives` or `search`. Manifest pins include
  native input and mapping hashes, release IDs, link and discovery policies,
  reader and validator versions, budgets and connection mode.
- On calibrated inputs the [catalog scan](../reference/retrieval-baseline.md#native-catalog-scan)
  gives each coverage row a `registered_count`, primary `reach` and
  `comparison`. Compare the registered versions with `candidate_count`,
  which counts versions actually checked. `PENDING` indicates unfinished
  preparation. `NO_CLUE` means no order lead. `EXCLUDED` requires evidence.
  Inspect the `families` and `unmatched` sections of the discovery trace
  for field differences and unassigned demands. A lexical hit, including
  a negated mention, supplies no proof of applicability.
- Resuming an interrupted attempt checks the original `run.start` receipt.
  Completed projects keep their original policy on reopen, review and
  export. A fresh run on the current calibrated inputs uses `catalog-v1`.
  Standard projects keep `function`. Both policies retain the existing
  checks on reader compatibility and publication evidence.
- Discovery and search traces page each `section` by `offset` (up to 32
  items per block). Concatenate array `values` in order and combine map
  entries by key. Scalars have one block. For an oversized block, join
  its `json` fragments in `part` order before parsing. A single nested
  search pass may itself exceed the negotiated frame size.
- Before recording decisions the worker reopens the source and release pins
  and recomputes the independent report. An invalid binding aborts the entire
  write. The background thread never owns a second database connection.

Run `uv run --frozen pytest -q tests/desktop/test_r0.py`. With the model off,
the complete and alternative Prism runs select nine exact revisions each.
Missing proof and conflicting assertions leave blocked roots with no complete
selection. Both remain inspectable, including all 18 candidate rows. These
development fixtures measure behavior only.

## Review and confirmation

Read `issues` on the current or a historical revision. Order is stable by
hard conflict, missing proof, possible omission, information, then decreasing
affected alternative count and issue ID. Use the returned function keys,
candidate IDs, dependency paths and block IDs. Read `evidence` with the same
revision and a block ID as target to inspect the original sheet, cells and
text span even after another order has been bound.

1. Page `targets` for addressable facts. Clarification requires a typed
   value and a source-backed fact ID. An absent source cannot be created
   here. A replacement requires an eligible version of a required function.
   A clear requires an existing selection and no replacement value.
2. Send `review.preview` with project, generation, revision and a change
   containing action (`clarify`, `replace` or `clear`), target, value and
   nonblank reason. This read recomputes the entire order without a journal
   entry. Inspect both selection maps, affected functions, rule and check
   differences and eligibility. Submit `review.commit` with the same fields,
   the returned preview digest and a fresh mutation key. A changed request
   needs a fresh preview and key. The stored change is on `trace` target
   `review`. Corrections preserve the input generation and append a child.
3. Send `review.confirm` with the current revision, payload and report
   digests. The worker reopens the original input and release pins, rebuilds
   R0 and every correction, verifies the event results and rejects unresolved
   blockers. Self-confirmation of an unchanged R0 is supported. A receipt
   binds actor, run, releases, full chain, selections and checked decision.
   Read `confirmations` for history. After a correction only a new confirmation
   restores delivery eligibility. Retry a lost reply with the original key.

Run `uv run --frozen pytest -q tests/desktop/test_review.py` on synthetic inputs.

## Confirmed workbook pair

The proposed D1 title is `state.binding.title`, from the order and business
revision. Present it before export. Submit `export.pair` with the current
confirmed revision, a fresh mutation key, a `destination` folder grant and
an optional `title` (1–2,048 characters). A literal edit survives reopening.
The worker never evaluates spreadsheet formulas.

By default delivery uses the pinned library layout. For a separate `template`
grant use the same seven-column specification with A1 `交付模板` and G blank
below the header. Version, complete set of keys and all six data fields must
agree. Rows may be shuffled. The renderer rebuilds this supported layout
from validated data and preserves the template's row order. Custom styles,
macros and active content are outside the profile.

- `审核明细.xlsx` covers every candidate and a yes/no flag, candidate checks,
  original blocks with sheet, cells and text spans, open items, system
  coverage and revision history for the confirmed run. For original inputs,
  follow a check's 证据编号 through **证据关联** to its assertion and native
  block. **版式定位** gives schedule header and merge coordinates.
  **章节证据** lists every Word block in source order, including withdrawn
  text. Look for the two distinct device records in 整车项目 G5 and G6.
  For a corrected fact, follow 生效补证摘要 to **运行记录** for the revision,
  engineer, reason and typed JSON value. Superseded changes keep their
  submitted values. The original order text remains unchanged.
- `交付配置.xlsx` marks only chosen rows with `是` in G and writes D1 as text.
  Both files reopen and reconcile to exactly the same verified selections.
  Neither includes a reference sheet or comparison. Export needs no H.
- The worker pins both file hashes, template, confirmation, destination digest
  and title, stages the files together, checks the current revision and
  publishes one new directory by rename. Select a parent folder outside a
  prior pair. Never replace a workbook in a published directory.
- Read `exports` for completed pairs. For a lost reply, check the original
  key using `command` before doing anything else. If `exports` with target
  `pending` lists the request, select the same folder again, then submit
  `export.recover` with a new key, the old key as `original` and the new
  destination grant. The same confirmation must still be active. New
  requests pin the destination and staging directory identities before
  writing. Recovery verifies each existing workbook in write order and
  writes only the missing ones. Never move or edit a pending directory.
  A changed identity, link, extra entry or digest mismatch stops recovery.
  Missing or altered files in an already published directory stop recovery.
  A request that failed before
  the pair was pinned can be corrected and submitted with a fresh key.

Exercise the complete publication path with
`uv run --frozen pytest -q tests/desktop/test_exports.py`.

## Independent comparison

This optional operation runs only on an already confirmed order. Use the
project slot and current revision with a `destination` grant. Neither operation
changes the project or requires a service.

1. `compare.template` creates `人工对照空表.xlsx` with an empty G column
   and no computed results. Keep this original and edit a separate copy.
   The first row binds the order, its source snapshot, library version
   and actual release digest. Keep the original metadata, headers and
   all rows. Complete rows may be reordered.
2. In G enter `是` for one exact revision of each required function.
   Enter `否` on every other row, or on every row to label a function unneeded.
   A single blank excludes the entire group even if another row says `是`.
   H is reserved for optional literal notes. Notes are never forwarded.
3. `compare` takes a separate `reference` file grant in addition to the
   destination. It verifies R0 and the confirmed Rn before opening H,
   then writes `独立差异.xlsx` to a separate content-addressed folder.
   R0 and Rn each have their own sheet. F1 identifies `strict-comparison-v2`.
   Totals use the strict result in F. Columns I–J reproduce the v1 diagnostic
   which accepted a single positive with blanks. Earlier reports, the input
   template and the frozen study scorer are unchanged. Compare exact versions, missed
   choices and extras. Ambiguous, duplicate, missing and incompatible
   groups have a reason and row location. A mismatched order or release,
   unsafe workbook or unknown function rejects only the comparison.
   Never place a comparison inside a released workbook pair.

The project, command journal, model inputs and both delivery workbooks
remain independent of H. Comparison is a local diagnostic. It does not
qualify a blind cohort. Verify with
`uv run --frozen pytest -q tests/desktop/test_comparison.py`.

## Optional model connection

Every new or restored project starts with the model disabled. In this mode
the worker performs no provider lookups, credential reads or network calls.
Restoring preserves past manifests, decisions and receipts. Select and save
a connection on the new machine before using an optional provider.

- `connection.set` takes the normal mutation preconditions and a `mode`.
  Send only `mode=disabled` to disconnect. For `intranet` or `external`
  set the endpoint, model, optional credential alias and `allow_redacted`.
  Leaving redacted comparisons off produces a zero-dispatch fallback.
  Each save creates a new settings version, even when returning to a
  previous address. A new run pins that version, destination, adapter,
  prompt, schema, policy and budgets.
- Use an OpenAI-compatible Chat Completions HTTPS endpoint with a base of
  `/v1` or `/api/v1`, or the full Chat Completions path. No user information,
  secret parameters, query strings or redirects. External peers must have
  global addresses. Intranet peers must resolve exclusively to loopback,
  RFC 1918 or IPv6 unique-local addresses. Only intranet loopback may use
  HTTP. The adapter connects directly to one validated address, retaining
  the host name for certificate checks. There is no proxy or network retry.
- Use a short non-secret alias starting with a letter, followed by letters,
  digits, underscores or dashes, up to 32 ASCII characters. Copy the returned
  `credential_name` into **Windows Credential Manager → Windows Credentials
  → Add a generic credential** as the network address. Enter any local
  label as username and the token as password there. An external connection
  requires the credential. For an unauthenticated intranet service the
  alias may be empty. Never enter a token as an alias, model or URL.
- The policy sends the configured model, static instructions and only
  temporary candidate/check IDs, eligibility and independently verified
  states. It allows one POST per run, up to 48 candidates, 160 checks,
  16 KiB of request bytes, 4,096 output tokens and 64 KiB of response bytes.
  Resolution and the exchange each have a 15-second wait limit. The worker
  checks every expected ID and verdict. The accepted comparison is advisory.
  Whole-order choices and blockers come from local computation.

Read `trace` with target `model` on R0 for intended and effective mode,
dispatch count and fallback. Enabled profiles include elapsed exchange time,
uncertainty and validated local comparisons. Cancellation, failed validation,
changed settings and lost replies never cause an automatic repeat of a
possibly billed request. A complete receipt survives an interrupted save.
An uncertain dispatch resumes through the disabled path. Confirmation,
export and historical replay use stored receipts offline.

Run `uv run --frozen pytest -q tests/desktop/test_providers.py` for synthetic
transports, payload and credential boundaries, fallback parity, cancellation
and interrupted dispatches. No live provider quality or latency is measured.

## Workstation walkthrough

Use the [Prism inputs](#prism-development-orders) on a test account. Open
BusConfig and leave **连接设置** at **禁用模型**. No database, server, CLI,
network connection or human reference is needed in the application.

1. In **项目中心** enter a project and local engineer, then **创建项目**.
   Projects stay in local application data. **备份项目** writes a verified
   copy to a selected directory. **还原备份** opens a separate local copy.
2. In **功能库** import `library.xlsx`, inspect all nine systems and choose
   **发布功能库**. In **经验规则** import `experience.xlsx` or enter rules
   with **新增规则**. Run **运行测试**, inspect **查看测试**, then publish.
   Editing, copying and retiring a rule create drafts. Switching a release
   requires a new order binding. A draft alone leaves the active run intact.
3. In **订单资料** choose the four workbooks under `orders/complete/` in
   vehicle, pins, switches and logic order. Choose **绑定标准表**. Inspect
   source issues and **定位** to see original sheet, cells, text and scope.
   A new binding moves earlier runs into history.
4. In **整单选配** choose **开始选配**, or cancel or resume an interrupted
   run. Review R0 coverage, alternatives, checks, dependencies and effective
   connection mode. The full R0 remains available after corrections.
5. In **复核确认** inspect the risk queue. Historical views are read-only.
   On the working revision, clarify `F-CALL · call` to the literal text
   `text` with a reason. **预览影响** shows the prior and proposed choices,
   affected functions and changed rules. Apply the change and verify
   `CALL-B.1`. **确认整单** and **确认并保存** generate a separate receipt.
   A new edit requires fresh confirmation. Try `orders/conflict/` separately
   and check that unresolved fan evidence prevents confirmation and export.
6. In **交付与对照** edit D1, optionally select `template.xlsx` and choose
   a local output directory. Reopen the [pair](#confirmed-workbook-pair).
   For an interrupted export use **恢复导出** with its original directory.
   Optional [human comparison](#independent-comparison) has separate controls
   and output. The latest confirmed title returns after restart.

Use Tab, Shift+Tab and Enter. Escape closes dialogs. Alt+1 through Alt+8
switch sections in sidebar order. Unsaved review text survives navigation
within the window. Reload or reconnect clears it, the preview and file grants.
The worker reopens the project and the window checks any pending key against
the command journal before offering further work. For lost create, restore or upgrade
replies, `read` of `projects` with the command key as `target` resolves only
matching installation slots. Other `projects` reads omit the target.
The `coverage` resource also returns function names, `candidate_count`
and inline IDs up to 100 per function. Larger lists return null. Page
`trace` with target `alternatives` for all IDs and eligible replacements
by function in blocks of 32, in offset order. A `targets` query may
restrict to a function. The worker rechecks all
actions regardless of which UI controls were enabled.

The order table, evidence dialog and new audit workbooks distinguish
statement scope (current order, historical reference or planned use) from
cell status. Audit schema 2 adds the separate status column. Schema 3
adds evidence links and the applicable schedule and chapter sheets for
original inputs. Recovery checks older prepared pairs against their
original columns and hashes.
History navigation never changes D1. Reopen defaults to the latest
committed title for the current revision.

### Workstation checks

```sh
uv run --frozen pytest -q tests/desktop/test_workstation.py
uv run --frozen pytest -q desktop/tests/test_ui.py
```

The first command runs actual isolated Python children and terminates test
workers at durable write boundaries. The second uses local Chromium,
intercepts the local asset origin with the same CSP and simulates the Tauri
bridge and file picker only. Set `BUSCONFIG_CHROMIUM_PATH` to select Chromium
and optionally `BUSCONFIG_UI_SCREENS` to a fresh temporary folder for
synthetic screenshots. It covers keyboard completion, compact viewports,
long Chinese evidence, inert markup, interruption after a commit, recovery
after pair publication, comparison isolation and independent file readback.
The compact test repeats the full keyboard workflow at 640 × 420 CSS pixels
with a device scale factor of 1.5. It checks project and connection labels
through resize and verifies the single published pair. Its screenshots
have a `compact-` prefix.

On a disposable Windows test account run
`powershell -NoProfile -File desktop/tests/workstation.ps1` from the checkout
root after the [host build](#windows-host). This uses Windows UI Automation
against WebView2, the real pickers and the isolated worker. It cancels a
replacement picker, waits for the **已取消选择。** message and verifies that the previous
filename is still displayed before opening the next picker. It also tests
an incompatible workbook, checks that the output directory is empty and
retries with the matching blank template. It
reopens the result, checks the saved D1 and reconciles both files to the
local Rn. A second project checks that a conflicting order cannot be
confirmed or exported. A third opens a Word chapter, cancels the four-file
preview, binds the originals and checks the exported Quartz R0 against the
project. When supplying an installed build use `-Binary`, `-Python`, `-Sample`
and `-Quartz` for the executable, interpreter and the two sample directories.
The script keeps the disposable projects and workbooks. Record native
and portable results separately. Chromium viewport tests do not verify
Windows display scaling.

For an isolated release-mode rehearsal follow [Windows delivery](../operations/desktop.md).
Run `uv run --frozen pytest -q desktop/tests/test_installer.py tests/desktop/test_recovery.py`
for the allowlist, component pins, inventory, invalid backups, read-only
compatibility checks and interrupted migrations. The [separate kit](../../desktop/tests/prepare.py)
repeats recovery using real child exits without any application test switch.
