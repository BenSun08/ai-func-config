# Authoring configuration attributes

The [Mica attribute workbook](../templates/configuration_attributes.xlsx) indexes reviewed
facts from the [fictional function library](../tests/fixtures/anchors/knowledge/function-library.docx).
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

## Supported field conventions

The v1 importer checks an exact, two-cell row in the configuration's effective
DOCX body. It requires a single current label paragraph and a single current value
paragraph. A scoped label has the form `scope/attribute_code`. Neither identifier
can include a slash. For numeric properties the library declares the unit using
a label such as `emit_delay_ms` for `ms`, or `delay [ms]` for code `delay`. Use
`ratio [1]` for a dimensionless quantity. Units are compared without conversion.
The [library profile](../config/layouts/mica-function-library-v1.json) maps
native headings to owners and revisions and requests the final Word text.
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
library = parse_docx(source("tests/fixtures/anchors/knowledge/function-library.docx",
                            profile.role, profile.profile_id, "docx-effective-v2"), profile)
workbook = source("templates/configuration_attributes.xlsx", "attributes",
                  "config-attributes-v1", "attributes-v1")
report = import_attributes(workbook, library)
print(report.model_dump_json(indent=2))
assert not report.blocked, report.issues
```

The [saved validation report](attribute-import-example.json) contains three definitions,
five assertions over three configuration revisions and zero issues. Each assertion
carries its workbook row cells, reviewed value and effective DOCX block with its
native location, text span and raw text. In E22, changing a confirmed Boolean to
the opposite of its source produces `ATTRIBUTE_BODY_DISAGREEMENT` at the edited
row with the source block ID. Snapshot compilation and publication belong to T05.3.
