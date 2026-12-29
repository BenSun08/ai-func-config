# Mica anchor orders

Mica is a fictional demonstrator with two controllers. Its catalog covers lighting,
stop requests and a multistate shelf dial. The twelve development cases are small
enough to check against the fixed revisions by hand. All engineering values were
invented for this suite.

## Reading an order

Open the [engineering world](../../synthetic/worlds/core.yaml). The keys under each
function's `revisions` are the eligible alternatives in release `MICA-K1`.
Select one versioned entry under `orders` for the order material. Its row IDs
and the table headers identify current, historical and planned statements.
For example, `M32-r1 / P32.B` means the full contents of cell B6 on the
`pins` sheet of that order. D6 on the same row records a historical connection.
Whole cells preserve the original wording and enclosing conditions. The native manifest
records the file hashes. Ingestion assigns parser-generated source block IDs.

The world loader returns the catalog and the requested order. The renderer also
packages the reviewed knowledge templates for local compilation. M38 includes the submitted rows under review. M42 includes the prior
decision that the change request addresses. The [reference file](../../evals/gold/anchors.json)
is a separate, evaluator-only document with source relationships, issue codes,
the acceptable result and the reasoning for each case. A reference result can
specify acceptable complete selection maps, a resolved exclusion, a required
abstention or a rejected submission.

### Loading fixture inputs

The [input manifest](../../synthetic/worlds/manifest.json) pins the catalog ID,
the order IDs and the SHA-256 of the authored YAML. Give the fixture loader the
manifest's directory and one order ID. It returns the shared catalog and that
order's source material, including any submitted rows or historical decision
that belongs to the order.

```python
from pathlib import Path
from synthetic.inputs import load_order_input

source = load_order_input(Path("synthetic/worlds"), "M32-r1")
pin_cells = source["orders"]["M32-r1"]["rows"]["P32"]["cells"]
```

The directory contains exactly `manifest.json` and `core.yaml`. The loader
rejects extra files, symlinks, digest or inventory mismatches, duplicate YAML
keys, evaluator annotations and gold paths. When editing engineering inputs, review the source
change before repinning its digest. The renderer iterates over the scoped inputs
from a single verified read and gives each order its own copy of the catalog.
Use only `CURRENT_ORDER`, `HISTORICAL_REFERENCE` or `PLANNED_USE`
in a worksheet scope band. A policy description has its own text.
Keep evaluator paths out of both property names and values.
Keys, headers, knowledge and function titles are checked for
reserved labels such as `acceptablePlans`, `CorrectAnswer` and
`GroundTruthSelection`, including compact and mixed-case forms.
Keep paths such as `evals/splits.json` out of notes too.
Adding spaces or quoting an assignment does not separate it
from the input. A line in a title, a property such as
`input.answer`, or a label such as `Acceptable plans (M31-r1)`
still gives the evaluator a field. Remove that annotation from
the source before generating the input pack. The same checks apply to
individual lines and to quoted and indexed parts of a field.
For example, keep `input["answer"] = LEVEL-A.1` out of a
description. A heading with `GoldStandard` on a separate line
also needs correction. A period followed by a space can end a
sentence. Review ambiguous punctuation in the source.

Quoted indexes can contain brackets and assignment marks.
`channel["09:00"] = 3 V` is legitimate. Adding a time key to
a field named `answer` still leaves an answer annotation.
Keep a standalone expectation with its unit, for example
`Expected (°C): 3 °C`, `Expected (%): 30 %` or
`Expected (m/s): 3 m/s`. No unit conversion takes place.
The uppercase identifier `GOLDSTANDARD` can remain.
This also applies inside parentheses or brackets. Preserve
`Expected (℃)` and `Expected (m·s⁻²)` as standalone measurements.
A qualified field such as `input[0].Expected` is reserved.
Adding a unit to the field or placing the field and unit
inside an index does not make a path a standalone reading.
For example `input [ 0 ] . Expected (℃)` still names a field.
Spaces in a standalone measurement can include nonbreaking
spaces. An interval in a quoted subscript such as
`channel["[09:00,10:00)"]` stays intact inside parentheses.
Treat a complete quoted key before an assignment as a label.
For example, `{"input['answer'] . value": "LEVEL-A.1"}`
would still insert an answer field. Quoting a whole key or
escaping its inner quotes does not make that field acceptable.
A measurement can follow a decimal or bracketed reading, as
in `Measured (V): 3.5. Expected (V): 3.5.`.
For a JSON key, spacing and line endings before the colon
do not change the name. The literal ℃ and its JSON escape
in a quoted key have the same meaning. The source string and
XLSX cells keep the supplied characters. Word stores a break
for each line ending, whether written as CRLF, LF or CR.
Two consecutive endings still give two breaks. A reading may
consist of a
bracketed range or several decimals separated by commas.
Choose unambiguous wording in notes. The automated check
does not interpret arbitrary prose or expressions.

Engineering expectations such as `Expected input voltage` and
`Expected planetary ratio` remain valid, as do instructions like
`Press to answer`. Check prose and unusual names during author review.
An automatic name check cannot tell whether a paragraph gives
away the answer.

The evaluator, tests and this answer-bearing guide
live outside the application distribution. T16 owns the application image and
its build-context exclusions.

### Inspecting the native files

From the repository root, run:

```sh
uv run python -m synthetic.renderers.fixtures --suite anchors --output runtime/anchors
```

The [canonical pack](../../tests/fixtures/anchors/manifest.json) contains 24 workbooks, one Word
library, and the layout, composition and knowledge-input files used by T05.3. The command writes the same engineering material to the
requested directory. An identical existing pack can be reused. If a pack was
edited or contains other files, render to a fresh directory to preserve those edits.
On retry the renderer compares the full directory and file bytes and checks
file identities and timestamps before and after the comparison. For subsequent
reads the manifest supplies the hashes. Each pinned order needs at least one
native source and its own directory. Oversize Excel cell text stops the render
before publication so a trailing condition or exception cannot disappear.

Use decimal numbers with a point, for example `0.0`, `1.25` or
`1.0e-27`, for floating readings. Use `0` for integer zero and
`false` for a Boolean. A quoted number is text. For an unquoted
floating reading in scientific notation, include both the point
and an exponent sign. With the locked PyYAML version, `1.25e+2`
is the number `125.0`. The spellings `1.25e2`, `1e-400` and
`1.0e400` remain text. The loader does not infer a number from
a string. A float must be finite and round-trip to the same decimal
value. The loader rejects `1.0e-400`, `.nan` and `.inf` before
writing any cells. Integers are written as integers. The writer
also rejects magnitudes outside the finite range supported by
the native reader. To verify a large number, reopen the original
file with the reader. Editing and saving it in a spreadsheet
application can change the stored number.

The manifest pins each file's SHA-256, role, business revision and layout profile.
For an order table it also maps authored row IDs to native rows and locates the
column headers. The scope band sits immediately above those headers.
Use uppercase physical columns A through XFD, including for the
keys in each row's cells. For example, the renderer rejects
`b` even if there is no other `B`. Enter whole row numbers
from 4 through 1,048,576, leaving space for a title, a scope
band and the headers. Row numbers within a sheet must be unique.
Every cell needs a declared column. Column widths follow the text
actually written. A sparse order can still have a wide merged
title. The coordinates do not ask the renderer to populate the
rectangle between a title and a distant source row.

| Open | What to inspect |
| --- | --- |
| [M32-r1 pin sheet](../../tests/fixtures/anchors/orders/M32-r1/pins.xlsx) | B6 is the current DIAL-A connection. D6 records historical DIAL-B. E6 is planned use. |
| [Logic sheet](../../tests/fixtures/anchors/orders/M32-r1/logic.xlsx) and [switch sheet](../../tests/fixtures/anchors/orders/M32-r1/switches.xlsx) | B8 keeps the awake-only 0/2/5/0 cycle and the sleep exception in one multiline cell. The momentary mechanism and PETAL switch model occupy B5 and D5 on the switch sheet. |
| [Function library](../../tests/fixtures/anchors/knowledge/function-library.docx) | Each function heading owns its revision headings and field/value tables. |
| [Attributes](../../tests/fixtures/anchors/knowledge/attributes.xlsx) and [experience](../../tests/fixtures/anchors/knowledge/experience.xlsx) | Inspect the typed candidate values, decision roles, hardware catalog, reviewed rules and timed composition trace. Sequence and mapping cells use JSON. |

Give a consumer the shared `knowledge/` files and one `orders/` directory.
The plan's public demo path `orders/E01` contains business revision `M31-r1`.
The other directories use their business revision IDs. M38 includes both original
submission rows. M42 includes the historical parent decision and its separate
current change request. Keep answer lookups in the offline evaluator.

### Independent evaluation

The offline [split manifest](../../evals/splits.json) assigns whole families to
partitions. The suite loader checks every case's declared split against that
assignment. Reusing a pinned order under a new family ID fails validation.
It also compares M31-r1 with M32-r1 and M35-r1 with M36-r1
when both members of a pair are present. Keep the same family ID
within each pair even in development. When adding an equivalent
variant, declare the relationship in the family check and add
a test that changes the family and the split together.
All four current families are public development examples. The
validation and test partitions are empty until independent families are authored.
Add a paraphrase or related order to its existing family.

| Case | Engineering question | Hand-checked outcome |
| --- | --- | --- |
| E01 | Which dial revision meets the binding, contact and full cycle? | LEVEL-A.1 alone. |
| E01.three-table | Does the same revision meet the clauses spread across the pin, logic and switch sheets? | LEVEL-A.1 alone, despite ranking second on each row. |
| E02 | Does a signed, explicitly false trim entry exclude the tag? | Exclude F-TAG under FIT.1. |
| E03 | Does a slash on the signed form establish fitment? | Leave F-TAG empty and ask whether it is fitted. |
| E04 | Can the beacon accept momentary contacts and reset on CLEAR? | Abstain. The two clauses are covered by different alternatives of F-BEACON. |
| E04.positive | Can a lens preference compensate for a failed reset? | Abstain. Both revisions fail a necessary condition. |
| E05 | Can the two beacon endpoints use different mechanisms? | Abstain. The fixed harness applies one mechanism to both. |
| E06 | Can one submission select two revisions of INK? | Reject the duplicate function rows before constructing a map. |
| E07 | Can the order distinguish the two eligible chalk-socket drivers? | Abstain for review. Both remain candidates. |
| E08 | Can the detector and lamp jointly implement a timed request? | SEND.1 and PULSE.1, one per function, through released template RELAY.1. |
| E09 | Can the counter coexist with an independently required steady lamp? | Choose STORE.1 and DC.1. SEND.1 would require an incompatible lamp. |
| E10 | What lamp demand survives the change to local-only counting? | Select STORE.1 alone. No active dependency or derived lamp demand remains. |

## Checking the two comparison cases

For **E01.three-table**, start with `M32-r1`. Its pin row specifies DIAL-A as
the current binding. Its logic row requires the awake-only 0/2/5/0 cycle. Its
switch row specifies a momentary contact. B fails the contact, C fails the
binding and D skips level 2. The hand-authored rank lists use a small diagnostic
policy, `literal-catalog-terms-v1`. Within the shelf-dial family, count each
distinct catalog term appearing in the lowercased current cells of one row once.
Sort by decreasing count and then by revision ID. At a cutoff of one, the three
rows return B, C and D respectively. These ranks are fixture expectations for
the stated policy. The [T09.3 development report](../../evals/reports/m1/summary.md)
shows how family expansion recovered the missing revision in the checked runs.

For **E04.positive**, compare the four current cells identified in the reference
against each beacon revision. Each observation contributes once under
`signed-typed-v1`: an exact typed match scores +1 and a confirmed mismatch
scores −1. GLINT matches three observations and fails reset, yielding +2.
SHADE matches two and fails contact and lens, yielding 0. Lens is a preference.
Reset and contact are required, so the checked draft leaves F-BEACON empty.

Run `uv run pytest tests/acceptance/test_anchor_integrity.py -q` for the
reference integrity checks. Offline callers can load the hand-authored cases
with `from evals.types import build_anchor_suite`. The loader reads the
reference file without invoking retrieval, scoring or planning.

## Reviewed demo bundle

Use fresh output directories in the following example.

```sh
uv run python -m synthetic.renderers.demo --output runtime/demo
uv run busconfig knowledge compile --input runtime/demo/knowledge --output runtime/demo-release --publish
```

The demo preserves all original order workbook bytes. It adds a separate
engineering review to the knowledge inputs, supplies the complete typed
Mica field index, and authors FOLLOW.1 and the RELAY.1 trace from the
input-only world. The original T05 example with its smaller review sample
and other bench rules remains a separate historical release. The demo
manifest records file hashes and distinct review revisions. The renderer
refuses to replace an existing directory. The `--publish` flag creates a
local validated knowledge artifact. It sends no data to a service.
