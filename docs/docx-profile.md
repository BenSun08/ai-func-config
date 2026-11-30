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
building the catalog. The [synthetic profile](../tests/fixtures/docx/hierarchy.profile.json)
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
paragraphs in its cell. The native [fixture](../tests/fixtures/docx/hierarchy.docx)
and its [hierarchy JSON](../tests/fixtures/docx/hierarchy.json) show the result.

Every block cites the document ID and hash. Its locator records the heading
path, zero-based traversal index and main-part XML path. XML sibling positions
are one-based. The table path records zero-based table ordinals within
successive containers, and the cell records its physical row and cell ordinals.
The XML path disambiguates nested tables in different parent cells. Text spans
use half-open character offsets into the preserved block text. A table marker
has no text span. Empty paragraphs retain a zero-length span.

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

The [E21 profile](../tests/fixtures/docx/e21.profile.json) and
[native fixture](../tests/fixtures/docx/e21.docx) show the policy in use.
The parser retains “pulse twice” and the nested-cell “West” as deleted evidence.
The current clause reads “On contact, pulse once.” The following wrapped
paragraph reads “Wait for the return signal.”

## Structural replay in v1

The pinned T04.1 profile and hierarchy JSON replay with `docx-structure-v1`.
All structural blocks retain their original `UNRESOLVED` status. Tracked
wrappers and ambiguous body content yield blocking structural issues. Use v2
for a profile that declares an effective-content policy.
