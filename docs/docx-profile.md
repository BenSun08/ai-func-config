# DOCX function-library hierarchy

`parse_docx(source, profile, *, limits=ArchiveLimits()) -> ParseResult` reads the
main body of a pinned local DOCX. Supply a `SourceDocument` with parser version
`docx-structure-v1` and load its declared `DocxLayoutProfile` with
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

## Structural completeness

This version reads built-in Word heading styles, plain paragraphs and runs,
tabs, breaks, and ordinary tables and nested tables. Unmapped or unsupported
body content produces a blocking `PARSE_INCOMPLETE` issue with its location.
For example, an inline deletion makes its paragraph unresolved. A revision
wrapper around a paragraph is recorded at the wrapper. Its Word text remains
available alongside the native source for review.

Completeness describes structural extraction for the declared profile. All
blocks carry `UNRESOLVED` effective status and the parser emits zero assertions.
T04.2 owns effective-content policies for tracked and styled text. T04.3 owns
the independent inventory and duplicate active-identity checks.
