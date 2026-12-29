# DOCX function-library hierarchy

`parse_docx(source, profile, *, limits=ArchiveLimits()) -> ParseResult` reads the
main body of a pinned local DOCX. Supply a `SourceDocument` with parser version
`docx-effective-v2` for effective content or `docx-structure-v1` for structural
replay. Load its declared `DocxLayoutProfile` with
`busconfig.ingest.docx_parser.load_layout_profile(path)`. The shared archive guard
checks the hash and limits before Word decoding. The result records the applied limits.

## Mapping a library

The JSON profile declares the role, profile ID, built-in function and
configuration heading levels, and a catalog keyed by exact heading text.
Configuration labels are local to each function. Each entry declares a
configuration ID, configuration revision ID, revision and optional lifecycle.
An omitted lifecycle stays unknown. Duplicate JSON keys are rejected before
building the catalog. The [synthetic profile](../../tests/fixtures/docx/hierarchy.profile.json)
maps two revisions under Beacon and one under Latch.

A same-level or shallower heading closes the corresponding section. Deeper
headings remain in the configuration body. A category, title, or function
preamble has its own source evidence. A page break preserves the open section.
An unmapped configuration heading ends the preceding body and produces a
blocking issue. Its subsequent paragraphs remain available at their source
positions. Each mapped revision is returned in document order.

## Reading a configuration

In `ParseResult.configurations`, resolve `function_heading_id`,
`configuration_heading_id` and the ordered `body_block_ids` against
`source_blocks`. A table contributes a structural block followed by its physical
cells' content in row order. A nested table appears between the surrounding
paragraphs in its cell. The native [fixture](../../tests/fixtures/docx/hierarchy.docx)
and its [hierarchy JSON](../../tests/fixtures/docx/hierarchy.json) show the result.

Every block cites the document ID and hash. Its locator records the heading
path, zero-based traversal index and main-part XML path. XML sibling positions
are one-based. The table path records zero-based table ordinals within
successive containers, and the cell records its physical row and cell ordinals.
The XML path disambiguates nested tables in different parent cells. Text spans
use half-open character offsets into the preserved block text. A table marker
has no text span. Empty paragraphs retain a zero-length span.

For a complete effective library, attribute import and release replay
verify every block against the ordered region list and its native
XML address. The document part, table ordinals, nearest cell, block
kind, text span and enclosing revision must agree. An inline run
names its physical paragraph, even when a revision wraps the run.
An insertion containing a whole paragraph still owns a paragraph.
These checks include uncited and deleted evidence. They check the
stored representation. Verifying the choice of snapshot still
requires the separately reviewed pin.

## Effective content in v2

Set `effective_content_policy` to `"WORD_FINAL"` in the declared profile to
request the final-text view of each catalog revision. The result records the
policy. Missing policy yields a blocking `REVISION_POLICY_MISSING` issue and
unresolved evidence. Revision author, ID and date are retained when supplied.
They have no role in choosing a revision or interpreting a conflicting mark.

| Native source feature | Extraction in the final-text view |
| --- | --- |
| Ordinary heading, paragraph, table, nested table, tab or break | Preserves native order, location and ownership. |
| Inline `w:ins` or `w:del` containing runs | Keeps each run and its raw text. Supported inserted text is `CURRENT` and supported deleted text is `DELETED`. Runs from a mixed paragraph share `formatting.paragraph_path`. Concatenate their text in order to recover that paragraph. |
| `w:ins` or `w:del` wrapping plain paragraphs in the body or a cell | Retains each paragraph, its revision metadata and its location inside the wrapper. |
| Direct strike, double strike, hidden text or manual run color | Requires review. A strike explicitly set to off is supported. Style or theme colors do not establish lifecycle. |
| Strikes or hidden-text marks inherited from a document default or applied style | Requires review of the library. The issue cites the marker in the styles part. The parser follows base styles and checks applicable table styles. |
| Nested revision marks, tracked structural headings, paragraph-mark edits, moved ranges, row/cell changes, fields and other unsupported structures | Preserves available raw Word text and its native location. A blocking issue identifies the affected region. |

`body_block_ids` is the audit trail and includes deleted evidence.
`result.effective_configuration_body(unit.configuration_heading_id)` returns
only current blocks for the complete, resolved unit in native order. A blocking
issue raises `ValueError` for the affected unit. A direct ambiguous mark in a
known body can be scoped to that configuration. An uncertain structural boundary
or inherited-style issue blocks the whole import. The result's completeness
flag covers the whole document. The catalog lifecycle stays separate from the
final-text view. Knowledge approval and publication belong to T05.

The [E21 profile](../../tests/fixtures/docx/e21.profile.json) and
[native fixture](../../tests/fixtures/docx/e21.docx) show the policy in use.
The parser retains “pulse twice” and the nested-cell “West” as deleted evidence.
The current clause reads “On contact, pulse once.” The following wrapped
paragraph reads “Wait for the return signal.”

### Order checks on a complete effective report

At attribute import and snapshot readback, check the retained
Word paths in block order. A table marker precedes its contents.
The next paragraph, run, table or revision of the same kind under
one parent has the next numbered position. Empty rows or cells
can leave gaps. Closing a paragraph or cell ends that subtree.
A complete paragraph cannot also be a stream of runs. The reader
emits such a stream only for an inline revision.

All children of one physical revision share the supplied ID,
author and date. Distinct wrappers may reuse the same ID. A
heading may keep an existing prefix of the preceding title path
and append its own text. It cannot add unseen ancestors.

A configuration must cite the actual open function heading.
Two identical titles in different paragraphs have distinct IDs.
A child has a larger native level number than its parent.
Sibling level numbers can stay the same or decrease as the
reader encounters them. An increase would instead start a child.
The numeric level need not equal path length. For example, with
functions at level 2 and configurations at 4, a level 3 heading
after a configuration closes it but keeps the function open.
With functions at 1 and configurations at 2, a level 3 addendum
remains part of the configuration.

A repeated title does not reopen the earlier occurrence. For
example, when DC.1 has style Heading 3, a subsequent Heading 2
also called DC.1 closes the configuration. The following note
belongs outside its body. A Heading 4 in the same position
remains inside it. Only headings outside a table can end a unit.

A complete configuration needs nonblank current text in a
paragraph or run. A section title, table marker, deleted text
or whitespace alone cannot supply it. This condition also
applies to configurations with no cited attributes and to
versions outside release membership.

Use the declared levels and exact catalog entries at publication,
on reload and when passing `profile=` to
[`import_attributes`](../guides/knowledge-authoring.md). Require the
reported number of function headings when present. A mapped
function can have an empty occurrence. Every configuration
heading must have its own unit. Earlier standalone reports
have paths without numeric styles. Without a profile, the
importer checks whether at least one of the 36 possible level
pairs fits the **whole** document. An ambiguous path alone
cannot establish a specific numeric style. Keep the layout
and original document with the report.

These checks detect contradictions inside a report. Ordinals
of different element types alone cannot determine their relative
order. Keep the pinned original for native inspection.

## Structural replay in v1

The pinned T04.1 profile and hierarchy JSON replay with `docx-structure-v1`.
All structural blocks retain their original `UNRESOLVED` status. Tracked
wrappers and ambiguous body content yield blocking structural issues. Use v2
for a profile that declares an effective-content policy.

## Structural loss and identity conflicts

The effective parser records source function headings, source configuration
headings and extracted configuration units in `completeness.docx_structure`.
It counts the declared heading styles in the main Word body before comparing
them with the mapped units. This includes physical headings inside revision
wrappers. Cell paragraphs, text-box paragraphs and inline paragraphs cannot
create configuration boundaries. A count mismatch raises
`CONFIGURATION_COUNT_MISMATCH`. Equal counts can still contain a duplicate.

Each occurrence of an ambiguous catalog identity gets a blocking
`DUPLICATE_CONFIG_ID` issue at its own heading. Conflicts include a repeated
revision ID, repeated configuration ID and revision pair, multiple owners of
one configuration, or two definitions explicitly declaring the same
configuration ID `active` (ignore case and surrounding whitespace only for
status recognition). Retain the exact lifecycle spelling for release review.
Check all parsed units before filtering membership. Both bodies stay in source
order for inspection. Distinct revisions may coexist. An omitted lifecycle
remains unknown. Neither heading order nor dates select a winner.

A drawing, legacy picture/text box, embedded object or imported content
chunk in the body produces `UNSUPPORTED_EMBEDDED_CONTENT`. Its resolution
target locates the outer opaque element. The evidence ID cites the enclosing
source block, including its table and cell when applicable. The importer
retains available Word text for review. Embedded payloads require native
inspection. Content uncertainty at such a boundary blocks the effective import.

### Extraction completeness report and visual review

Reviewed the [synthetic loss fixture](../../tests/fixtures/docx/structural-loss.docx)
with the [E21 profile](../../tests/fixtures/docx/e21.profile.json). Its SHA-256 is
`567f0504701a71e65094e7e49784bebca232a6886f13c2f6698bd3d236656a0f`.
The independent inventory uses native paragraph positions in
`word/document.xml` and the rendered heading labels. The integration test
compares them with the parser's counts, revision IDs and body evidence.

| Native body paragraph | Function | Configuration heading | Extracted result |
| --- | --- | --- | --- |
| 3 | Beacon | Pulsed output | BEACON-PULSE-R2, 15 body blocks, duplicate |
| 7 | Beacon | Pulsed output | BEACON-PULSE-R2, 2 body blocks, duplicate |
| 10 | Beacon | Unmapped bench mode | Mapping issue. Its following clause remains unassigned. |
| 12 | Beacon | Earlier pulse | BEACON-PULSE-R1, 1 body block, historical |
| 15 | Latch | Latched output | LATCH-HOLD-R3, 1 body block |

**Result.** Nine styled headings comprise one category, two functions, five
configuration headings and one body subheading. Extraction retained four
mapped occurrences across three distinct revision IDs and 28 source blocks.
The import is incomplete. Its six blocking issues cite the two duplicate
headings, the unmapped heading, the heading-count mismatch, the unsupported
paragraph and its embedded picture at `w:p[9]/w:r[1]/w:pict[1]`.

**Visual review.** On the single LibreOffice-rendered page, the repeated
heading starts a separate body and the yellow text box reads “Wait for amber.”
The nested North/South table stays under the first occurrence. “West” and
“pulse twice” are visibly struck and remain deleted in the raw extraction.
The renderer omitted the wrapped insertion “Wait for the return signal.”
The native `w:body/w:ins/w:p` and the first unit's raw body both contain it.
