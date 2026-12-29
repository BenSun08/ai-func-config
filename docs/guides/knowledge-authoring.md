# Authoring configuration attributes

The [Mica attribute workbook](../../templates/configuration_attributes.xlsx) indexes reviewed
facts from the [fictional function library](../../tests/fixtures/anchors/knowledge/function-library.docx).
For example, the Glint revision retains its beacon on clear, while Shade resets it.
The request emitter has a known delay of zero milliseconds. These are properties of
library candidates. An order's required behavior needs its own evidence. Experience
rules belong to the separate T05.2 contract.

## Enter a fact

1. In `AttributeDefinitions`, register a stable field code, type, unit, enum domain
   if applicable, comparison operator, decision role, applicability, evidence hint,
   definition basis and missing policy. Use the text schema version `1.0`.
2. In `ConfigAttributes`, use one row per **configuration revision, attribute code
   and scope**. Use the owner's function ID and the exact catalog revision ID.
   Use `configuration` for the entire revision, or the explicit scope in the native
   label for a scoped field. Header order can change. Duplicates require correction
   even when their values agree.
3. Enter the value with its declared type. A Boolean cell containing FALSE and a
   numeric cell containing 0 are distinct. For `KNOWN`, a blank value is invalid.
   For `MISSING` or `NOT_APPLICABLE`, leave the value empty and cite a native field
   with that state. An empty native field supports only `MISSING`. A known
   conflict or a pending/rejected review blocks the draft.
   The exact native tokens `MISSING` and `NOT_APPLICABLE` are reserved state
   markers. Use a different identifier for a known string.
4. Cite the effective library's document ID, business revision, SHA-256 and the
   DOCX value paragraph's XML path. Review the behavior in its configuration,
   then enter the reviewer and set `review_state` to `CONFIRMED`. After a library
   edit, review the new bytes and locators again.
5. Inspect the import report. Every issue blocks the attribute portion of the
   draft. Valid rows can still be inspected when another row needs correction.
   A zero-issue report covers only the supplied assertions. The workbook can
   describe a subset of the library.

`WideView` is a formula-based display of the example revisions, scopes and
properties across the first 100 input rows. Add display columns or extend formula
ranges for larger authoring sessions. The importer reads all rows of the two
normalized input sheets and ignores the display. A blank intersection in the
display means no matching row in that range. The view does not perform review.

## Visibility and deletion marks

Keep `AttributeDefinitions`, `ConfigAttributes` and `Rules` visible.
Check both the header and the populated rows. Hidden sheets, rows or
columns, zero dimensions and strikethrough need review. This includes
grouped columns, inherited styles, marked parts of a rich-text value
and conditional formats that could strike out an authoring cell.
Check the default column width too. At a zero default, every required
column needs an explicit positive width. Supply finite, positive row
heights and column widths for visible records. The compiler inspects standard
and Office 2010 (x14) conditional formats. It does not run conditional
expressions or infer the author's intention. Bold and color alone do
not mean deletion. Use plain text for identifiers and review marks. Check that
each character remains visible, including colored runs, tints and
possible conditional backgrounds. Choose a simple solid background.
A complex fill may require a new workbook. Use General or a decimal
format with enough places to retain the actual value. Avoid scaling,
rounding and formats that add labels, digits or currency symbols.
Keep units in the declared unit field.

Keep the header and all active input rows unmerged. For example, a
merge of `Rules!N2:O2` can hide the review state from the person
reviewing the workbook. Unmerge the range, confirm the two values
individually and save a new revision. Merges outside the active
table do not supply evidence. Check the whole effective date in
`Rules!E2`, including any trailing text. Keep notes in a separate
field. If the workbook, style or text tables disagree with their
declared locations, use the template to re-enter the confirmed records
and recheck the result against the original.

Use literal header text. A formula or spreadsheet error in a header
is invalid even if cached text matches. Keep rows in ascending order.
Each cell must belong to its row and have one unambiguous value.
Use plain text or a series of rich text runs, each with one text
value. Pronunciation annotations are separate. For native Boolean
cells, the profile accepts the stored values `0` and `1`.
A shared string must decode to exactly its visible text. For example,
some writers store an underscore escape such as `_x005F_`. If the
reader removes any characters, including in such an escape, confirm
the intended text at the source cell. The profile does not guess an
escape convention. Unreferenced pool entries do not supply evidence.

Invalid shared-string or style references, repeated rows or cells and
conflicting cell values require correction in the source. For conditional formats, a target can be a
range. The draft retains unaffected attribute rows and reports one
target per affected row, sharing a diagnostic for identical targets.
Resolve each reported issue and recompile to expose any other marks on
the same rows.

For `PARSE_INCOMPLETE`, use the document ID and target, such as
`Rules!G2` or `ConfigAttributes!2:2`. Reconcile the original with the
reviewer. Enter only the confirmed active content in a fresh visible
copy, refresh its revision and digest and compile again. Keep the previous
file. A hidden duplicate cannot make the visible row authoritative.
A marked header or sheet affects the whole table. One unresolved rule
blocks compilation of the rule set. The display and guide sheets carry
no authority. Limits on package size and worksheet work still apply.

## Supported field conventions

The v1 importer checks an exact, two-cell row in the configuration's effective
DOCX body. It requires a single current label paragraph and a single current value
paragraph. Read the whole final label within its cell. For example, an
insertion of `_aux` after `flag` makes `flag_aux`. Inserting `ag` after
`fl` produces another `flag` and blocks a row already indexed as `flag`.
Leave the value in one current block for the precise source citation.
A scoped label has the form `scope/attribute_code`. Neither identifier
can include a slash. For numeric properties the library declares the unit using
a label such as `emit_delay_ms` for `ms`, or `delay [ms]` for code `delay`. Use
`ratio [1]` for a dimensionless quantity. Units are compared without conversion.
The [library profile](../../config/layouts/mica-function-library-v1.json) maps
native headings to owners and revisions and requests the final Word text.
Before indexing rows, the reader checks all units, including uncited
ones, for [body boundaries and conflicting identities](../reference/docx-profile.md#order-checks-on-a-complete-effective-report).
For example, changing the owner of a later revision invalidates the
library even if every cited row concerns the first revision.
Free prose and unresolved, ambiguous or unsupported source structures require
review outside this import profile.

| Definition type | Authoring value | Comparison metadata |
| --- | --- | --- |
| BOOLEAN | Native Excel Boolean | EQ |
| INTEGER, DECIMAL | Native number. Integers require an integer cell value. Decimal body text must retain its precision in the shared numeric contract. | EQ, RANGE_WITHIN |
| ENUM | Text from the definition's JSON array of permitted strings | EQ |
| STRING_ID, BEHAVIOR_REFERENCE | Nonblank text identifier or reference | EQ |
| ORDERED_SEQUENCE | JSON array. Order and repetitions are significant. | SEQUENCE_EQUALS |
| SET, BINDING_LIST | JSON array of distinct members. Bindings are objects preserving their named associations. | SET_EQUALS, SET_CONTAINS |

For `configuration/bindings` declared as `BINDING_LIST`, the current
Mica pins group specifies the comparison fields. Supply each endpoint
as one object with non-placeholder string values for `controller`,
`connector`, `pin` and `hardware_revision`. Use whole objects in
`SET_EQUALS` and `SET_CONTAINS`. Missing or extra fields in this
profile yield an unresolved check. A generic binding list without a
field contract remains unresolved. Declaring a generic `SET` does not
supply an endpoint schema.

Definition roles are `REQUIRED_CONDITION`, `PREFERENCE` and `DISPLAY_ONLY`.
The v1 applicability token is `always` and the missing policy is `UNKNOWN`.
Predicates, behavior references and source text do not execute. Formulas and
spreadsheet error cells in authoritative rows require correction. The reviewer
is an author-supplied attribution. Automating reviewer authentication and checking
arbitrary prose for engineering contradictions are outside this importer.

## Reproduce the example import

Run this Python from the repository root with `uv run python -`. The document
paths are relative so the report can be replayed from another checkout.

```python
from hashlib import sha256
from pathlib import Path

from busconfig.domain.contracts import SourceDocument
from busconfig.ingest.docx_parser import load_layout_profile, parse_docx
from busconfig.knowledge.compiler import import_attributes


def source(path, role, profile, parser):
    return SourceDocument(
        document_id=f"example-{role}",
        original_path=path,
        role=role,
        business_revision="MICA-K1",
        byte_hash="sha256:" + sha256(Path(path).read_bytes()).hexdigest(),
        layout_profile=profile,
        parser_version=parser,
    )


profile = load_layout_profile(Path("config/layouts/mica-function-library-v1.json"))
library = parse_docx(
    source(
        "tests/fixtures/anchors/knowledge/function-library.docx",
        profile.role,
        profile.profile_id,
        "docx-effective-v2",
    ),
    profile,
)
workbook = source(
    "templates/configuration_attributes.xlsx", "attributes", "config-attributes-v1", "attributes-v1"
)
report = import_attributes(workbook, library, profile=profile)
print(report.model_dump_json(indent=2))
assert not report.blocked, report.issues
```

The [saved validation report](../examples/attribute-import-example.json) contains three definitions,
five assertions over three configuration revisions and zero issues. Each assertion
carries its workbook row cells, reviewed value and effective DOCX block with its
native location, text span and raw text. In E22, changing a confirmed Boolean to
the opposite of its source produces `ATTRIBUTE_BODY_DISAGREEMENT` at the edited
row with the source block ID. The full snapshot gate appears below.

## Authoring experience rules

Use the [experience workbook](../../templates/experience_rules.xlsx) for conditional
engineering guidance. The `Guide` sheet describes the authoring fields. Each
`Rules` row has a stable rule ID, revision, revision ID, subject scope, inclusive
effective dates, action type, condition, effect parameters, priority category,
exception references, source reference, engineering rationale, owner, reviewer, review state and text
schema version. Cite the policy or bench record and clause in `source_ref`. Explain the engineering reason in `basis`. Enter a
blank end date for open-ended applicability. The compiler accepts native Excel
dates and ISO date strings. Give successive revisions in the same scope distinct
effective windows.

| Action | Effect parameters | Category |
| --- | --- | --- |
| REQUIRE_FUNCTION | Owning function ID | HARD |
| FORBID_CONFIG | Function and exact configuration revision | HARD |
| REQUIRE_DEPENDENCY | Parent function/revision pair and required target function, optionally an allowed set of target revisions | HARD |
| EXCLUDE_PAIR | Two function/revision pairs from different functions | HARD |
| PREFER_CONFIG | Function and exact configuration revision | PREFERENCE |
| EVIDENCE_HINT | Source lookup instruction | HINT |
| INFORMATIONAL | Inert text with an empty condition cell | INFORMATIONAL |

The [compiled example](../examples/experience-rules-example.json) contains the seven typed
actions, their condition trees, registered fact paths, configuration owners,
native workbook row locators and evidence IDs. To replay from the repository
root with `uv run python -`, use the following example. The supplied registries
come from the calling application. Workbook rows cannot register fact paths or
declare configuration ownership.

```python
from pathlib import Path

from busconfig.knowledge.rules import RuleSet, compile_rules

example = RuleSet.model_validate_json(Path("docs/examples/experience-rules-example.json").read_bytes())
rules = compile_rules(
    example.source,
    fact_paths={"options.assist": "BOOLEAN", "pulse.count": "INTEGER", "trim.code": "STRING"},
    config_owners={"SEND.1": "F-CALL", "STORE.1": "F-CALL", "PULSE.1": "F-LAMP", "DC.1": "F-LAMP"},
)
assert rules == example
```

Use JSON for conditions, effect parameters and the list of exceptions. A leaf
such as `{"op":"eq","path":"options.assist","value":true}` reads one registered
resolved fact. `in` takes a `values` array. `lt`, `le`, `gt` and `ge` accept
numeric paths. Combine expressions with `all` or `any` and an `args` array, or
`not` and one `arg`. Supported scalar types are BOOLEAN, INTEGER, NUMBER and
STRING. False and zero keep their native types. Blanks, missing, inapplicable,
unreviewed, type-mismatched and conflicting facts leave the comparison unknown.
A decisive sibling can settle a combined condition. Referenced source conflicts
still appear in the issues. Formulas, executable expressions, unsupported
operators and unconfirmed rule rows fail compilation.

Evaluate with `evaluate_rules(facts, rules, selections)`. A `FactSet` holds
one subject scope, order snapshot, effective date, resolved facts and any
independent candidate assessments for this context. Re-evaluate each proposed
selection map. A dependency on the announced request sender disappears when
that parent is removed. An empty allowed set means any revision owned by the
target function. The evaluator records the parent guard and derived requirement
without selecting a revision.

The reviewed `RECEIVER.1` example names `DARK.1` as an exception. Its dependency
can override the dark-trim prohibition only when the stated conditions, selection,
scope and dates activate both rules. The result retains both predicate outcomes
and the excepted revision ID. V1 supports direct references between opposing
hard actions. Exception chains require review. Ordinal priorities have no
authority to suppress an effect. Mutually incompatible active demands produce
a blocking issue. An independent failed order check still excludes that
candidate from the proposed branch.

A preference needs sufficient independent candidate evidence, applicable hard
checks resolved, and a compatible branch. The evaluator checks the partial
branch with the preferred revision included and withholds the preference if
that activates a hard blocker or a proposed selection lacks verified checks.
A model check requires independent evidence with the same outcome for each
cited requirement. A hint only guides lookup. The rule compiler produces a draft rule set for the full snapshot gate.

## Authoring cross-function compositions

Start with the [fictional Mica composition](../../templates/composition_templates.yaml).
List each required clause and allocate it to at least one participating function.
If several functions contribute to a clause, give each allocation an explicit
role. Participants are distinct function IDs. Each connection names the
producer's declared output, the consumer's declared input, signal identity,
polarity or encoding, timing and reset. Give each input at most one driver.
Record interface assumptions, the operating domain and any cross-function
dependencies. Cite the source for each allocation, connection and dependency.

Record the verifier reference or reviewed event trace in `verification_basis`.
Record the source reference, owner, reviewer and confirmed review state for the
template revision. A changed contract needs a new revision and review.
Use plain YAML and quote version strings. The compiler validates the contract's
structure and catalog references. T08 owns verification of actual candidate pairs,
including behavior and side effects under the current order.

## Compile and load a snapshot

The compiler reads a directory with a `knowledge-inputs.json` manifest. Each
source entry names a local filename and pins its document ID, business revision,
SHA-256, layout and parser version. Pin the bytes of `library-layout.json` and
register the permitted rule fact paths and types in the manifest. Use distinct
source IDs. After edits, refresh the relevant byte hashes and review the affected
rows and locators. If the library changes, attribute rows must also cite the new
library revision and hash.

The release reviewer records the exact eligible configuration revision IDs in
`release_membership.eligible_revisions`. Each value is the lifecycle seen in the
pinned catalog, including JSON `null` when the source omits it. Record the
reviewer and source reference alongside the map. A withdrawn revision stays in
the source evidence. A historical revision can be explicitly included with its
declared lifecycle. An unknown ID, changed lifecycle, or listed withdrawn revision
blocks release. Resolve duplicate active declarations throughout the source,
including revisions outside the map. Case and surrounding spaces do not
change the meaning of active or withdrawn. Keep the exact text in the map.
Every catalog function remains in the inventory, including a
function with zero eligible configurations.

Render the example into a fresh directory. The renderer includes the native
order evidence, the reviewed workbooks, the layout and the pinned manifest.
It also preserves the original attribute and experience workbooks for ingestion.
For a pre-T05.3 anchor directory, choose a fresh render destination.

```sh
uv run python -m synthetic.renderers.fixtures --suite anchors --output runtime/anchors
uv run busconfig knowledge compile --input runtime/anchors/knowledge --output runtime/knowledge
uv run busconfig knowledge compile --input runtime/anchors/knowledge --output runtime/knowledge-release --publish
(cd runtime/knowledge-release && shasum -a 256 -c snapshot.sha256)
```

Use a fresh output directory for each invocation. The command writes a
`draft.json` and an `issues.json` report and prints the draft ID. A completed
draft compile returns 0 even with blockers. An explicit `--publish` request with
blockers returns 2 and retains the draft and issue report. On a successful
local release, the output also includes `snapshot.json`, `snapshot.sha256` and
the compilation receipt `snapshot.id`.
Invalid bundle metadata returns 2. Output write failures, including exceeding
the inclusive 64 MiB serialized snapshot budget, return 3 and leave the output
destination available for a retry.

The [saved synthetic snapshot](../examples/mica-knowledge/snapshot.json) includes
exact membership and source receipts, with a
[file checksum](../examples/mica-knowledge/snapshot.sha256) and
[issue list](../examples/mica-knowledge/issues.json). Local consumers call
`busconfig.knowledge.snapshots.load_published_snapshot(path, expected_snapshot_id=...)`
with an independently selected snapshot ID. The loader checks the file checksum,
the canonical content ID and the publication gate. During replay it reconstructs
candidate text, lifecycle, attributes and membership from the embedded records.
It checks source references, rule owners, composition participants and known
conflicts. Both disk reads and emitted snapshot files use the same size limit.
Earlier v1 snapshots remain readable as historical compiled records. To use one
in a new release, supply the reviewed membership and recompile its pinned inputs.
Keep the original pinned input files for source replay. The CLI's `--publish`
writes local files only. For an authenticated reviewer and a durable release
receipt, use the [knowledge import and release API](../reference/api.md#native-knowledge-and-order-data).

An earlier v2 release may remain visible in the database even when
the current compiler rejects it. Review active declarations across
the entire library, labels split across Word runs and engineering
values against the shared definitions. Verify the originals and
issue new identities for changed sources and revisions. Do not edit
the installed body, remove old receipts or copy the old ID into a
new draft. Follow [order recovery](../reference/api.md#recover-an-order-after-a-knowledge-change)
once an eligible alternative is available.

The compiler catches a catalog-wide prohibition that overlaps a demand with the
same typed equality condition during any interval without a potential reviewed
exception. A numeric operand of 1 and 1.0 has the same meaning on a NUMBER path.
Exception start and end dates are inclusive. More complex
applicability and selection-dependent contradictions remain checks of the typed
rule evaluator against actual order facts. A released attribute describes a
library candidate. A released rule can derive a demand or guide lookup.
Conflicting current-order facts remain evidence for independent checks.

## Executable composition traces

For the deterministic T08 verifier include the approved event schedule described
in [connected behavior](../reference/engineering-validation.md#connected-behavior).
The authoring fields for the domain, assumptions, allocation and native sources
remain mandatory. Template prose alone preserves the review record and cannot
prove an executable result. Inputs and outputs are named separately. A missing
participant formalization or port leaves the joint check open.

## Reviewed engineering supplement

The inherited example release remains loadable without extra fields. The
[operational Mica example](../reference/synthetic-data.md#reviewed-demo-bundle) supplies
an optional `engineering` record in `knowledge-inputs.json`. It names the
exact DOCX hash, review source and reviewer, and accounts for each eligible
revision once. Each reviewed Boolean interpretation of prose, typed port
and finite behavior cites the full effective source text by block ID.
Only the revision body and its own function preamble are eligible. Adding
a Boolean interpretation cannot replace a normalized workbook entry.
Its code may appear in the global definitions only with the same
comparison contract, a Boolean required condition using `EQ`. This
also applies to codes with no rows in `ConfigAttributes`. For example,
registering the reviewed `awake_step` condition as a preference would
give the same field two roles. Resolve the definition and review it
again before publication.
The compiler and published-snapshot loader repeat the projection and
membership checks. A changed source, mismatched owner or missing revision
requires a new review.

The reviewed enumeration operator `ONE_OF` accepts a single registered
option or a nonempty distinct list of registered options on the order side.
A candidate supplies one member. Unknown members leave an open question.
The Mica counter supports an order allowing either local or announced
operation. Feasibility may narrow that choice.

The demo's CALL-EDGE interpretation covers the released one-press bench
trace from idle. It proves a single count with no retrigger while held
on that trace. It does not model arithmetic accumulation over arbitrary
sequences. Approval of the fictional review record is a synthetic input,
not authentication of an actual reviewer.
