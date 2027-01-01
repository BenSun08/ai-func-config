# Shared domain contracts

Schema version: **1.0**. Implementation: `src/busconfig/domain/contracts.py`.
Design references: detailed design §§2, 5, 6, 8, 10.3, 12, 13.2, 14.1 and 20.2.
This is the T01.3 contract baseline, not a parser, planner, model client, database
or independent whole-order validator implementation.

## Validation boundary and compatibility

Use model constructors, `model_validate`, or `model_validate_json` for inputs.
JSON input rejects duplicate object keys before Pydantic can overwrite them.
Unknown fields, type coercions and nonfinite numeric values are rejected.
`model_copy(update=...)` also validates; it cannot silently bypass the hash or
field contracts. Pydantic's explicitly unsafe `model_construct`, direct access to
object internals and `object.__setattr__` are not supported input paths.

T01.2 selection inputs and `validate_selection_rows` retain their interfaces.
That function returns an ordinary typed map; `DecisionPayload` and `SelectionPlan`
take an immutable copy. External bulk selections must enter as a **row list**.
The complete list is validated and duplicate functions rejected before building
the map, including identical rows and different revisions of the same configuration.
Already serialized maps are accepted for validated record reconstruction; they
cannot recover duplicates lost by a caller before this boundary.

The necessary Python-level compatibility change is `FactValue`: validated arrays
are now tuples and objects are `FrozenMap` instances. JSON remains arrays/objects,
and serialization returns detached mutable output data. The existing test caller
was updated to expect an immutable sequence. Instances retain evidence scope and
an optional catalog function reference; they never add selection keys.

## Identity and native provenance

- `Identifier`, `FunctionId`, `ConfigRevisionId`, `DecisionRevisionId`,
  `SourceDocumentId`, `SourceBlockId`, `OrderSnapshotId` and `KnowledgeSnapshotId`
  are strict opaque strings. They reject empty, whitespace-containing and
  comma-separated values. A source location or device label is not a function ID.
- `Digest` is `sha256:` followed by 64 lowercase hex digits. A placeholder such as
  `sha256:example-only` is invalid.
- `SourceDocument` pins declared role, business revision, byte hash, original path,
  parser version and layout profile. Unicode paths are retained without guessing
  the role from the filename.
- `XlsxLocator` retains sheet and native A1 cell references. `DocxLocator` retains
  heading path, zero-based block/table/cell indexes and an OOXML path. Cell lists,
  heading paths and nested table paths retain structural order.
- `TextSpan` uses zero-based Unicode code-point offsets, with an exclusive end
  within the located native text. Negative or reversed spans are invalid. No
  rendered page number substitutes for native identity.
- `SourceBlock` retains the document ID/hash, locator, exact raw text, formatting
  data and `CURRENT | DELETED | SUPERSEDED | UNRESOLVED` effective status.
- `source_block_id(document, locator)` returns `SRC-` plus SHA-256 of the canonical
  object containing schema version, document ID, document byte hash, business
  revision and locator. Same identity inputs produce the same ID. Changed content,
  revision or location produces another ID. Original filename is not an identity
  component, so moving the same source does not manufacture different evidence.
- `validate_source_ids(documents, blocks, assertions)` rejects every reused ID
  across these inputs, even identical repeated rows, before constructing a lookup.
  It also verifies block/document hashes and assertion/block references. For a
  generated ID (`SRC-` and 64 lowercase hex digits), it recomputes the ID from
  the declared document and locator. Opaque source IDs retain the reference checks. Importers
  must include previously registered records when checking reuse across imports;
  this function is not a durable global ID registry.

### Native archive imports

`parse_xlsx(source, profile, *, limits=ArchiveLimits(), previous_results=())`
reads one local source. For a multi-document import, pass the previously accepted
parse results in the same identity namespace. The parser validates document,
block and assertion IDs together before returning the new result. Independent
replay can use the two-argument call.

The shared `read_guarded_archive(source, limits)` verifies the pinned hash and
checks the ZIP directory before opening members. The default inclusive limits
are 16 MiB of input, 2,048 members and 64 MiB of total expanded data. Stored
and deflated entries are supported. Ambiguous or unsafe paths, symlink entries,
duplicate paths, encryption and unsupported ZIP methods are rejected. A bounded
read verifies each member's declared size and CRC before the parser receives
the original bytes. Archive entries are never extracted to disk.

Complete and partial results serialize the effective `archive_limits`. XLSX
preflight budgets worksheet work separately from ZIP expansion. It accounts
for decoded cells, rows, ranges, sparse grid expansion and dense authoring
rows before worksheet decoding. The default budget is 250,000 units. An
explicit override is recorded as `max_worksheet_cells`. An omitted
`archive_limits` field round-trips as omitted for legacy reports.
`ArchiveGuardError` exposes the rejection code, effective limits and offending
member when available. Identity conflicts retain the existing `SourceIdentityError`.
An unmapped header in a readable workbook yields a partial result with native
cell evidence and a `PARSE_INCOMPLETE` issue.

For DOCX, `docx-effective-v2` records the explicit profile policy in
`ParseResult.effective_content_policy`. Use the configuration heading's block ID
with `effective_configuration_body` to read a resolved unit. The full raw body
retains the deleted and unresolved evidence. The optional
`completeness.docx_structure` records the native function and configuration
heading counts and the extracted unit count. Earlier reports can omit it.
A complete report requires matching configuration counts and every block in
each native configuration body. The extracted count
must match the serialized units even on an incomplete report.

Before consuming a complete effective library, check the physical
cell, table, paragraph or run and its revision against each locator.
Check the full body in order, including uncited blocks. A discrepancy
blocks attribute import with `LIBRARY_UNRESOLVED` and invalidates
the snapshot even if the supplied pin matches its serialized data.
Require a single traversal of the reported XML tree. Check sibling
positions within each tag and parent, heading ancestry and the
metadata of each physical insertion or deletion. A run stream
requires an inline revision, even in the final paragraph. See
[order checks on effective reports](docx-profile.md#order-checks-on-a-complete-effective-report)
and [DOCX profile and feature support](docx-profile.md).

Check the open function occurrence by its source block ID.
Require one consistent assignment of levels for all headings and
any reported counts. `import_attributes(workbook, library, *,
profile=None)` accepts a layout for the same exact level, label,
owner and revision checks used in the knowledge bundle. Supply
it whenever available. A standalone call without a layout can
rule out impossible outlines but cannot recover a missing style.
A complete published snapshot always requires the layout.

Check the entire configuration inventory before filtering by
release or joining an attribute row. A sibling closes the previous
unit even if the title repeats. Require a nonblank current body
paragraph or run and one owner per configuration. Check unique
revision IDs, unique configuration and revision pairs and at most
one active revision per configuration. The same function title and
ID must agree across occurrences. Within a function each exact
configuration title can map only once.

## Values, issues and evidence

Facts use exactly `KNOWN`, `MISSING`, `NOT_APPLICABLE`, and `CONFLICT`. `KNOWN`
requires a non-null value. Unresolved/inapplicable states cannot carry a resolved
value. Booleans, integers, finite floats, strings and nested structures retain
their types. Assertions, resolved facts and attribute values also preserve those
types in equality and set membership, including inside nested values.

Raw source text retains the difference between absent text, an observed empty
string and `/`. These contracts do not infer a value state by inspecting arbitrary
strings. T03 owns standalone-slash normalization; `0/1/2/3` is preserved.
Numeric unit/decimal normalization belongs to the explicit typed producer contract,
not to a heuristic inside the hash encoder. Schema 1.0 accepts finite JSON numbers,
and requires the original decimal text to round trip in value.
When calling `model_validate_json`, an integer remains exact.
A decimal or exponent token must produce a finite float whose
shortest round-trip decimal denotes the same number. Thus
`125.00e-2` can represent `1.25`, while `1e-400` cannot stand
for `0.0`. Python facts accept the native scalar types, lists,
tuples, dictionaries, immutable maps and permitted nulls. They
reject Decimal, Fraction and other objects offering numeric
conversion. The check applies recursively. A caller that has
already rounded a value must recover the original source.
The encoder never guesses unit equivalence.

The synthetic fixture loader applies the same decimal check to
YAML float nodes before conversion. The writer gives XLSX numeric
cells the shortest round-trip spelling of the typed Python value.
A whole-valued float keeps a decimal point or exponent. Booleans
use their own cell type. The in-memory writer holds numeric XML
payloads as strings with cell type `n`. Read typed values from
the original input or the saved file. [Fixture authoring](synthetic-data.md#inspecting-the-native-files)
describes the supported form.

`SourceAssertion` retains source block IDs, current/historical/planned scope,
origin and review status. The default origin is `UNSPECIFIED`, not an invented
native/human origin. `ResolvedFact` pins the order snapshot, contributing assertion
IDs, resolution method and review state. Configuration `AttributeValue` records
also require explicit value state, evidence IDs and review status.

The XLSX parser version `xlsx-values-v2` emits one unreviewed native assertion
per structurally mapped, visible data cell. Single and grouped hidden columns
carry `column_hidden` in the retained unresolved block. `scope_hidden` marks
a hidden origin in the header band. These cells do not emit current assertions.
The parser bounds the work of expanding column intervals before loading.
Its subject identifies the row in
the pinned document revision. Its property and scope come from the validated
field and scope headings. The first cited block locates the observed value.
An empty cell or a whole-cell slash token yields `MISSING`. Whitespace around
the slash is allowed, and the block retains the original text and span.

The native package check `xlsx-package-v26` runs before worksheet
decoding. Both importers require the file's content types, relationships
and the reader's choices to identify the same workbook, sheets,
styles, theme, shared strings and Excel tables. A relocated string table can qualify
if all three agree. The supported reader expects styles and theme
at their fixed paths. A file with literal colors may omit the theme.
A competing or relocated theme cannot authorize an import.
Each worksheet has one grid and each sheet has its own name, numeric
ID and target. The authoring tables reject merged headers and merges
that intersect populated rows in the input columns. Each native date
must parse in full, including in rule approval data.

Keep native integers on the integer path. For a decimal or exponent,
compare its exact decimal value with the decimal representation
returned by the scalar reader. Reject invalid or unrepresentable
numbers before using a rounded result. Apply this to order cells,
their formula caches and knowledge fields. Formula evaluation is
never part of this check. A bad knowledge field blocks the row at
its original address.

For orders, reject duplicate cells, mismatched rows, merges that lose
values, altered shared or inline text and partially decoded dates.
Validate each formula anchor and its owned cells. Shared groups need
a single master and the declared followers. Array and table outputs
cannot overlap another formula. A formula and its optional cache remain
distinct. Hyperlink work includes the combined bounds of distant links.

The Mica title must be a literal string matching the declared revision
and role. Read the original A1 cell before hyperlinks can supply any
text. A link cannot create a missing title. Keep an ordinary linked
blank missing. Reject overlapping link targets, links that would
collide at a merged anchor and targets that exceed the 32,767 character
cell limit. Keep link metadata inert.

For a native title row, consider all originally occupied positions,
linked targets and merged members, including followers. Ignore
visibility markers confined to unlinked, unmerged, unoccupied
decoration beside the title. Retain the checks on mapped data
blanks, scope and header positions. This rule does not authorize
extra title text or a synthesized revision.

Apply hidden dimensions, default widths, inherited styles,
conditions and table regions to this same set. Include a merged
or linked title position beyond the data columns on row one only.
For a mapped blank or merge follower check the inherited or
explicit style and possible conditional ink and paper. A missing
payload has no number section, graphic scale or link text to
paint. Keep the actual affected scope coordinate in the draft
along with the original merge anchor and field header.

In the native order layout, derive the table rows and columns from
the original values, effective link positions and declared formula
outputs below the title.
A1 does not make column A part of a table starting in B. A link can
put an otherwise empty row inside the table. Keep its target as
metadata and treat its mapped fields as missing when their cells
are empty. Apply style, dimension, condition and named table
checks to this same grid at intake and at approval.

The first row of this grid below the title carries the scopes.
Retain empty rows contributed by links and formula outputs.
To detect a second table, use the cells with content. An empty
cell, whitespace or a slash cannot bridge a separator or disprove
a new row of scope names or headers. Zero and Boolean false are
content. Only literal content can establish continuity.
An adjacent scope caption followed by a wider record can also
introduce a new table. Preserve the earliest such caption and the
remaining positions as unresolved even when a later heading
repeats a known field. Keep native hidden row and column markers,
formatting review reasons, formula evidence and cell addresses in
this region without issuing assertions. A caption can carry adjacent
notes. Only a complete leading scope token counts, allowing for
presentation whitespace. A substring in prose is insufficient.
An ordinary adjoining one-column note can still remain in the
first table when there is no structural evidence of a second one.
These checks withhold authority. The first scope and fields must
still match the exact reviewed profile.
For formula outputs, a cached scope or header can warn of a
second table. No expression or unverified result can overrule
that boundary or authorize a field. Keep the cache as evidence.
Respect every position covered by an array or data table.
A cached follower that looks like a literal can never supply
a scope, a field name or current evidence. Structural reports
retain the original text and mark the affected data unresolved.
Only the value reader adds cache metadata and value assertions.
For every owned first-table scope or field position, retain
one UNRESOLVED value-reader block with its original text, span,
formula owner and cached value and type. Scope and field
positions have no value assertions. A cache issue points to
the block. It also carries the anchor and the stored type and
JSON value into the import preview and draft. This applies
even when the affected column has no data.
Use this rule in structural extraction, value extraction and
the strict original check. When detecting a later scope or header, compare its
entire text without whitespace or case distinctions. A manual
line break can split a word or fall next to a scope underscore.
Keep punctuation and reject partial matches as boundary evidence.
This comparison can only stop extraction. The first scope and
its header still require an exact match. Preserve the original
text. Keep a later table as
unresolved blocks without field assertions. Recheck the profiled
boundary on the original before a first signature.

Check the additional members of a merged scope there,
including positions outside the data columns. If one of these
extra members is obscured, report its exact location and withhold
the affected group's scope. Keep unrelated groups and do not add
fields. In addition to archive preflight, limit the total number
of projected positions across worksheets to `max_worksheet_cells`
before visiting the expanded grid. Count the title and additional
scope positions on their own rows only.

If a header inherits a merged caption, the caption's first cell
can itself be one of those additional positions. A real header,
value or effective link below it still contributes a column. An
orphan caption still needs mapping. Keep historical, planned and
current groups separate.

For order links and merges check the original reference through
column XFD. Refuse an out-of-bounds range with `INVALID_XLSX`.
Charge the original link coordinates before expanding the grid.
For a single link redirected by a merge, restore missing values
only at effective linked positions. Distinguish a linked blank,
explicit empty text, zero, false, an absent cache and literal text
matching the target. The reader never follows a link.

An order worksheet may have at most one direct `mergeCells`
element and one direct `hyperlinks` element. Require the correct
member, a unique local range and no nested properties. Check
a declared merge count against the distinct members. Reconcile
the resulting effective link positions with the editable view,
and with the saved-result view when reading formula outputs.
A range skips merged followers. A single link on a follower
can move to the anchor. The original formula cache type survives
even when the cache is absent and the decoder filled in link
text. Keep the assertion missing and the formula unresolved.

For linked content, include both saved theme link colors and the
navy ink observed in the offline viewer. Compare each to the base
background and to conditional alternatives. Unresolved link colors
need review. Check a single link on a merged cell at its anchor and
a range link at the original addressed cells the reader uses. Keep
the target inert even when it is an external URL.

An Excel table is a separate part. Bind it to one worksheet through a
single internal relationship. Verify the declared identities, ranges,
headers and column counts. Reject missing or competing references and
overlaps. Charge metadata to the worksheet limit before projecting
ranges onto the bounded grid. A named style can change ink and paper
even with no cell style. Treat the full table as uncertain. Without
a named style, check separate differential formats, named cell styles
and extensions on their affected bands or columns. A workbook default
for new tables and stripe switches alone do not select a style.

The original header and data coordinates remain available on ordinary
order drafts, including a blank under a mapped field. Identify the
affected region too. A knowledge row with several visibility issues may
show its first remedy only. Correct it and check the new import.
A strict selection read or an approval requires readable evidence.
These checks do not apply a viewer's table theme or execute a rule.

An OOXML escape of the form `_xHHHH_` with four hexadecimal digits
can introduce different text in the reader and on the worksheet.
Check the whole literal, including across rich text runs. Treat both
cases of X as ambiguous, even on `t=str` readers that leave the text
unchanged. Apply this rule to used inline and shared strings and text
caches. An unused shared string or a formula expression is not a
literal vote. Do not decode an escape into a guessed scalar.

Inspect default, row and column visibility, including zero
sizes, and the original style references. Possible strikes, obscured
number or text formats, and numeric zeros suppressed by a sheet view
require review. A custom format must preserve the value in the applicable positive,
negative, zero or text section. Permit plain decimal positions with
standard thousands grouping and sufficient precision. A separate
negative section needs a minus sign. Optional zero positions, scaling,
rounding, conditional numeric sections, added characters and unsupported
decorations require review. Require a plain text placeholder or General
for an explicit text section. Keep numeric zero separate from text zero
and false. A date style inherited by an ordinary number cannot turn
the original count into an authoritative calendar value. Retain the
raw scalar and native locator.

Examine the effective cell, row and column styles, including the
row's custom-format flag. Inspect conditional target lists on the
bounded grid without executing expressions. A conditional solid fill
can expose either saved color. Require readable contrast against each
explicit foreground and background for every text run or number.
A conditional font can also leave the cell's original background in
place. Include that background if no color survives in a conditional
solid, or if a pattern without a type has no background. Check at
each cell that uses the rule. A writer can omit a six-digit black
foreground when saving a solid. A solid with only an explicit
background can still require review because the other possible
rendering uses the default black. The offline viewer alone cannot
resolve that ambiguity. Keep ordinary static solid fills on the
normal foreground rule.

Check color declarations in the saved XML. Reject ambiguous style
tables or palette indexes before assigning styles to cells.
A color must select a single source. Repeated font colors, repeated
fill foregrounds or backgrounds, incompatible color channels and
ambiguous referenced theme slots cannot establish readable contrast.
Inspect rich text and conditional styles at their original addresses.
For a static solid use the foreground. For no pattern check the default
white paper and any exposed named background. Check uniqueness even for unused static colors, without
applying them or requiring the host to resolve an unused system color.
An affected ordinary input remains blocked for review. A strict
source, selection table or new knowledge release cannot proceed on
that evidence.

Check complete readings at each address. Keep the saved indexes
(zero for a missing field) and a reading with absent or disabled
fields inherited from the base. If a `cellStyle` names that base,
also check saved fields over the named style. An omitted field
can come from that base and a fill with no pattern can expose
its background. If no name binds the base, disabled and absent
fields can revert to index zero. Compare each complete reading
with the cell value, rich runs, links and conditional formatting.
Charge repeated run comparisons to the same worksheet budget.
Require unique number format fields on a style reference, a
custom definition and an applicable conditional format.

An explicit cell style including zero overrides a default on
either kind of workbook. A row with an active `customFormat` and
`s` supplies that default. Without the active flag use the column
if present. Otherwise check the built-in Normal style, index zero
and any saved row index. If the flag is set but `s` is absent,
check zero and any column default. An unknown flag requires all possible
readings. Reject inconsistent overlapping column defaults and a column style
appearing after row data. An unused row or column color or number
format alone cannot invalidate a knowledge field with its own style.
Hidden dimensions, strikes on authoring dimensions and invalid
references keep their independent checks.

Distinguish the built-in Normal style (`cellStyle` with
`builtinId="0"`) from the first entry in `cellXfs`. Follow its
`xfId` to the named base, even after a rename. An explicit cell
index zero, a column set to zero or an enabled row with an index
still supplies a style. An unreadable, unused zero cannot by
itself block a different active style. Keep original cell values
and addresses on blocked drafts.

An ordinary condition without a differential format can activate
Normal, even on an explicitly styled field. Inspect each rule
without running its formula. Check the default font against the
original paper and any solid default fill. A transparent default
can preserve the original background. Check strikes and the actual
number format for the value, including a zero or a text section.
If the built-in style is missing, also check plain black on the
original paper. A dark cell can therefore require review even when
a particular viewer retains white text. Save an explicit, contrasting
differential format or remove the condition. Competing effects or an
ambiguous default require review. Preserve
separate handling of explicit differential styles and graphics.
Check affected fields under the same worksheet work limit.

A directly stored RGB color uses its color channels. For a referenced
indexed entry (0–63) with high byte 80–FF hex, compare the saved
RGB and the default rendering (black ink or white paper). Include
the underlying paper for a conditional fill. A high-bit index with
a nonzero tint or an active numeric color graphic requires review.
Do not charge an unused entry against a cell. Rich text runs can
also change ink according to the background. Keep the conservative
ink check even if a viewer chooses legible white on dark paper.
The separate rich text meaning check still applies to native orders.

A required worksheet is an ordinary data sheet. A chart sheet cannot
stand in for that table, even if the name matches. Data bars and icon
sets that suppress values require review, including native Office
2010 extensions. A date placeholder and a text placeholder in the same
format section can prefix an identifier. Flag that combination on
text. Preserve native dates and separate, plain text sections.
A calendar display must retain the year, month and day of the
month. A month initial or weekday alone is insufficient. Keep
the nonzero time components at the precision of the input. Accept
a supported full date such as `yyyy-mm-dd` or `yyyy/mm/dd;@`.
A mixed `yyyy/mm/dd@` may show only a serial. General can also
display an ISO calendar date as a number. Native ISO date-times
with fractional seconds can lose the fraction on display. Require
review in these cases. Distinguish an elapsed duration from a
clock time and check the text section for literal ISO times.

For literal RGB, palette entries and the colors saved in the theme,
apply the tint to HLS lightness before comparing foreground and
background. Use the local 3:1 minimum contrast. Compute luminance in
linear RGB with weights 0.2126, 0.7152 and 0.0722. Add 0.05 to each
luminance and divide the lighter by the darker. Inspect named format
colors and rich runs at the cell where they appear, even when a
conditional rule supplies both foreground and background. Competing
conditional formats require review. For a numeric color scale or
data bar, include its saved colors and the original background.
Bound every intermediate color by the channel minima and maxima
and compare each foreground with the nearest possible luminance.
Apply the same rule to Office 2010 extensions. A plain text label
does not acquire a numeric color scale. This conservative bound can
flag a readable cell when one viewer draws a short bar away from
the digits. Use contrasting colors or remove the bar and resubmit
the confirmed original. Charge visited positions and rich
run comparisons against the worksheet cell budget. Do not expand
absent rows.

This profile does not render the workbook, evaluate conditional
expressions or reproduce display preferences. Require review for
unresolved colors, gradients and nonconstant patterns. A conservative
warning can require simplifying a visible style. Never infer deletion,
acceptance or a business value from color.

Ordinary order sheets retain obscured evidence as `UNRESOLVED` with
a blocking issue. Visibility can invalidate a heading or the preamble
as well as an observed value. External selections and every sheet of
a historical decision must be readable before inclusion.
`check_stored_workbook(data, limits, *, require_visible=True)` rechecks
digest-verified originals under the same work limits. Only ordinary
intake and ineligible draft publication may relax visibility. New
web approvals always recheck the originals in strict mode.

A layout may declare `blank_inapplicable_if_false` within a statement scope.
A blank field becomes `NOT_APPLICABLE` only when its named flag in the same
row and scope contains native Boolean false. The assertion also cites that
flag's block. An authored nonblank value keeps its own assertion.

Formula results stay `MISSING` pending review. The source block retains its
native text, the formula anchor cell, the cached value exposed by the reader
and its XLSX type. `FORMULA_CACHE_MISSING` and `FORMULA_CACHE_UNVERIFIED`
are blocking issues with the affected block ID. Range-formula outputs also
identify their anchor. The validated worksheet owner map, rather
than the presence of a local expression, determines which cells
are formula outputs. An empty `<v/>` in a Boolean output has
the same meaning as an absent cache. This exception never applies
to an ordinary Boolean cell or a nonempty invalid Boolean value.
An ordinary `<c t="b"/>` has no value element and is blank.
An ordinary `<c t="b"><v/></c>` explicitly supplies an empty
Boolean payload and is invalid. Neither encodes false.
A shared-string cell still requires a valid index into its table.
Reject a merge whose follower would replace a formula output.
A declared position without its own cell still receives the
reader's default numeric type and null cache. This type does
not imply an authored number. An explicit empty Boolean retains
its Boolean type. Count the expanded source grid, including
these rows and columns, before constructing the evidence.
Sources pinned to `xlsx-structure-v1` still produce
the T03.1 structural report.

An interpretation, linked order or evidence context accepts facts and requirements
only for its pinned order snapshot. Within a knowledge snapshot, all revisions
of a stable configuration ID must belong to the same catalog function.

Every block cited by a proposed assertion needs a supporting span. A proposal
that contains requirements or links (including alternative links) also needs
source spans. Checking those spans against actual source text requires the
producer's source lookup.

`Issue` contains ID, code, severity, scope, evidence IDs, resolution target and a
message. The initial conservative policy is fixed: `METADATA_NOTE` is informational;
every other code is blocking, including unknown codes. Callers cannot downgrade a
blocking code. A future policy change must be explicit, versioned and tested.

### Diagnostic categories and detailed reasons

Use `busconfig.domain.diagnostics.public_issue_code` on an existing detail.
The category identifies the user-facing problem in design §16.3. The
original code identifies the exact check in historical data, model logs
and evaluation. Unlisted codes pass through.

| Stable category | Recorded detail | Action |
| --- | --- | --- |
| `ATTRIBUTE_BODY_CONFLICT` | `ATTRIBUTE_BODY_DISAGREEMENT` | Reconcile the indexed assertion with its effective DOCX evidence. |
| `MODEL_SCHEMA_INVALID` | `INVALID_SCHEMA` | Discard the invalid reply. Check the original evidence after any bounded repair. |
| `MODEL_EVIDENCE_INVALID` | `INVALID_EVIDENCE_ID` | Reject the unsupported citation. Review the referenced order and definition. |
| `UNSUPPORTED_BEHAVIOR_CHECK` | `UNVERIFIED_BEHAVIOR` | Keep the check unresolved. Use the displayed manual path only if eligible. |

`Issue`, `ModelFailure` and the model client's `Attempt` expose a
read-only `public_code` property. Persisted issue bodies, response
statuses, canonical check digests and the workflow summary retain the
original spelling. Knowledge receipt projections and candidate check
views add the category. The run page translates the recorded failure
for the reviewer. No diagnostic category supplies evidence or changes
approval eligibility.

## Immutable decision and independent report hashes

`DecisionRevision` is an envelope with a revision ID, a `DecisionPayload`, and a
separate `payload_hash`. The payload contains:

- schema version, pinned order/knowledge snapshot IDs, input generation and parent;
- one scalar selected configuration revision per function;
- typed facts, function assessments, issues and evidence references.

The payload cannot contain lifecycle status, a validation report, export timestamp
or its own hash. A revision cannot parent itself. Facts must belong to its pinned
order snapshot. All nested values are immutable through supported public APIs.

Canonical encoding version 1.0 is Python JSON serialized as UTF-8, with sorted
object keys, `ensure_ascii=False`, separators `,` and `:`, and no NaN/infinity.
No Unicode normalization or whitespace trimming is performed. Numeric type is
preserved (`false`, `0`, and `0.0` differ); this is a project encoding, not a claim
of RFC 8785 conformance.

ID-indexed payload facts, assessments and issues are sorted by their IDs; duplicate
IDs are rejected. Evidence IDs, contributing assertion IDs, candidate memberships
and check reference sets are sorted. Semantic sequences (for example a controlled
state sequence, source fragments, questions or counterexample traces) retain order.
`payload_hash = sha256(canonical_json(payload))`; the revision envelope ID and its
hash field are outside that hash input. Changed facts, snapshots, generation,
parent, assessments, issues or selections change the payload hash.

`ValidationReport` is a separate immutable record with decision ID, payload hash,
validator version, typed checks, issues, verification evidence, eligibility and
its own report hash. Check/issue records and reference sets are canonicalized.
`report_hash` covers the complete report except `report_hash` itself. Constructing
a later report cannot alter the decision. Blocking issues or FAIL/UNKNOWN checks
cannot be labeled approval-eligible.

Constructors compute omitted hashes. Supplied hashes are checked and a mismatch
raises `HASH_MISMATCH`. `validate_report_binding` checks both decision ID and exact
payload hash, rejecting stale reports. Hashes detect changed content; they do not
authenticate its author, validate all engineering claims or replace T09/T11
whole-order/persistence checks. Approval binds both hashes; no approval service is
implemented here.

## Typed result inventory from design §20.2

These are data contracts. Their producer algorithms remain in the tasks named by
the implementation plan. Required completeness/search fields have no optimistic
default. Schema validation is not evidence that a result was correctly produced.

| Boundary | Result and preserved content |
| --- | --- |
| Native parsing | `ParseResult`: document, blocks, assertions, issues, `Completeness`; validates source references and ID reuse. |
| Knowledge compilation | `compile_knowledge(KnowledgeInputs)` returns a `KnowledgeCompilation` with a content-addressed draft and typed issues. The v2 compiled snapshot includes source receipts, reviewed eligible revision IDs and their source lifecycles, the complete function inventory, the profile, parsed library, attribute report, rules and compositions. Disk replay reconstructs candidate and membership projections and enforces the inclusive 64 MiB snapshot limit. `validated_snapshot()` enforces the local release gate. |
| Rule evaluation | `RuleEvaluation`: three-valued rule outcomes, derived requirements, branch guards, issues, typed active effects, unresolved applicability questions and excepted rule revision IDs. Empty extension fields are omitted so earlier payloads replay. |
| Interpretation/linking | `OrderInterpretation`, `LinkedOrder`: facts, requirements, instance scopes, unresolved items, issues and explicit links. |
| Evidence gathering | `OrderEvidenceContext`: pinned order/knowledge/function, requirements, facts, links, bindings, source excerpts and questions; no candidate-check field. |
| Retrieval/checking | `CandidateSet` holds full `ConfigRevision` records and search metadata. `CandidateAssessment` holds checks and evidence sufficiency, never selections. |
| Comparison input | `EvidencePacket`: context, full candidates, assessments, full `RuleRevision` records including exceptions, and obligations. |
| Verification | `BehaviorCheck`, `CompositionCheck`: outcomes, counterexamples, verification scope, allocated obligations, connection checks and remaining unknowns. NOT_APPLICABLE requires explicit false applicability. |
| Model extraction/linking | `OrderExtractionProposal`, `LinkProposalSet`: exact source spans, alternatives, issues and unreviewed proposals. They cannot claim human confirmation. |
| Model adapter/comparison | `ModelRequest`, `ModelResponse`, `SemanticComparison` are separate. Semantic outcomes are AGREEMENT/DIFFERENCE/INSUFFICIENT_EVIDENCE; recommendations SUPPORT/REJECT/REVIEW are advisory, not candidate check outcomes. See [the T10 client](model-endpoint.md). |
| Assessment preparation | `AssessmentPreparation`: assessments keyed by context hash, guards, obligation allocations, completeness and issues. |
| Selection | `SelectionPlan`: scalar map, assessments, coverage claims, active derived requirements, dependency edges, issues and search-completeness metadata. Budget exhaustion cannot imply complete search. |
| Validation/revision | `ValidationReport`, `DecisionRevision`: independent hashed records as described above. |
| Approval/export | `Approval` binds decision/payload/validation hashes and reviewer/time; `ExportManifest` pins those hashes, destination, file hash and DRAFT/APPROVED label. No file generation or approval execution. |

`Requirement`, `SignalBinding`, `EntityLink`, `ObligationAllocation`, `BranchGuard`,
`CoverageLink`, `DependencyEdge`, `SourceSpan` and the snapshot types provide typed
supporting records. Source behavior and legacy `RuleRevision` expressions remain
inert text. The [T05.2 compiler](../guides/knowledge-authoring.md#authoring-experience-rules)
validates a restricted, typed condition tree and action before evaluation. Input commands, verifier ASTs and execution policies are
completed in their owning tasks before consumers are implemented, with schema and
caller updates where necessary.

Generate JSON Schema from a model with `Model.model_json_schema()`. The schema
version must change for incompatible serialization/hash changes; existing stored
hashes must not be silently recomputed under a different convention.

## Serialized synthetic examples

The following records are shape-valid illustrations, not a complete released
order/knowledge dataset. Their pinned IDs and assertion references illustrate the
boundaries. The source byte hash is computed from `b"synthetic document bytes"`,
not from a real workbook. Decision and report hashes are computed from these exact
records. The draft has a required unresolved function and no selection.

### SourceDocument

```json
{
  "schema_version": "1.0",
  "document_id": "DOC-DEMO-PINS-R1",
  "role": "PIN_DEFINITION",
  "business_revision": "R1",
  "byte_hash": "sha256:cd0ae5ea7c937481dba1c94d53e3fc764d0c052760463b7eb24a73c88e2fe050",
  "original_path": "synthetic/合成引脚.xlsx",
  "layout_profile": "demo-pins-v1",
  "parser_version": "demo-parser-v1"
}
```

### SourceBlock

```json
{
  "schema_version": "1.0",
  "block_id": "SRC-3692f31f1ba069fd155910c544facd7d04a2d19c68f4a7777306347d75fcd96c",
  "document_id": "DOC-DEMO-PINS-R1",
  "document_hash": "sha256:cd0ae5ea7c937481dba1c94d53e3fc764d0c052760463b7eb24a73c88e2fe050",
  "locator": {
    "kind": "xlsx",
    "sheet": "Pins",
    "cells": [
      "G12"
    ],
    "text_span": {
      "start": 0,
      "end": 4
    }
  },
  "raw_text": "demo",
  "effective_status": "CURRENT",
  "formatting": {}
}
```

### DecisionRevision

```json
{
  "schema_version": "1.0",
  "decision_revision_id": "DECISION-DEMO-1",
  "payload": {
    "schema_version": "1.0",
    "order_snapshot_id": "ORDER-DEMO-R1",
    "knowledge_snapshot_id": "KNOWLEDGE-DEMO-R1",
    "input_generation": 1,
    "parent_revision_id": null,
    "selections": {},
    "facts": [
      {
        "fact_id": "FACT-DEMO-1",
        "order_snapshot_id": "ORDER-DEMO-R1",
        "subject_id": "DEVICE-DEMO-1",
        "property": "observed_state",
        "value_state": "KNOWN",
        "value": {
          "enabled": false,
          "count": 0,
          "sequence": [
            0,
            1
          ]
        },
        "assertion_ids": [
          "ASSERT-DEMO-1"
        ],
        "resolution_method": "SYNTHETIC_FIXTURE",
        "review_state": "UNREVIEWED"
      }
    ],
    "assessments": [
      {
        "function_id": "FUNC-DEMO-1",
        "demand_state": "REQUIRED",
        "resolution": "NEEDS_EVIDENCE",
        "candidate_revision_ids": [
          "CONFIG-DEMO-1-R1"
        ],
        "preferred_config_revision_id": null,
        "unresolved_questions": [
          "Which synthetic binding applies?"
        ]
      }
    ],
    "issues": [
      {
        "issue_id": "ISSUE-DEMO-1",
        "code": "UNKNOWN_REQUIRED_FIELD",
        "severity": "BLOCKING",
        "scope": "FUNC-DEMO-1",
        "evidence_ids": [
          "SRC-3692f31f1ba069fd155910c544facd7d04a2d19c68f4a7777306347d75fcd96c"
        ],
        "resolution_target": "Confirm the synthetic binding",
        "message": "Synthetic evidence is incomplete."
      }
    ],
    "evidence_ids": [
      "SRC-3692f31f1ba069fd155910c544facd7d04a2d19c68f4a7777306347d75fcd96c"
    ]
  },
  "payload_hash": "sha256:441c7ec11fa7023dea24a7b1721595217f8422c022afeef556d84d8a231862bf"
}
```

### ValidationReport

```json
{
  "schema_version": "1.0",
  "report_id": "REPORT-DEMO-1",
  "decision_revision_id": "DECISION-DEMO-1",
  "payload_hash": "sha256:441c7ec11fa7023dea24a7b1721595217f8422c022afeef556d84d8a231862bf",
  "validator_version": "demo-validator-v1",
  "checks": [],
  "issues": [
    {
      "issue_id": "ISSUE-DEMO-1",
      "code": "UNKNOWN_REQUIRED_FIELD",
      "severity": "BLOCKING",
      "scope": "FUNC-DEMO-1",
      "evidence_ids": [
        "SRC-3692f31f1ba069fd155910c544facd7d04a2d19c68f4a7777306347d75fcd96c"
      ],
      "resolution_target": "Confirm the synthetic binding",
      "message": "Synthetic evidence is incomplete."
    }
  ],
  "evidence_ids": [
    "SRC-3692f31f1ba069fd155910c544facd7d04a2d19c68f4a7777306347d75fcd96c"
  ],
  "approval_eligible": false,
  "report_hash": "sha256:d19b92f1ea5d62bafd28ac97b1e2e18fd59ce43eedb45bc0949c68c9de6dceb4"
}
```

## Retrieval extension

New known-family contexts carry a `family_hash` over full revision and native
source projections, including effective function preambles. Each retrieved set
adds a `material_hash` for its comparison and search records. Both hashes use
the existing canonical encoding. Legacy data-only records remain readable.
Regenerate T07 traces from the pinned sources before downstream use. An
untrusted checksum cannot substitute for a trusted snapshot or input replay.
Open comparisons carry the instance needing evidence. Identity sources reference
the reviewed alias or completeness policy. The [retrieval guide](retrieval-baseline.md)
describes completeness and discovery replay.

Require T06 context, registry and matching function inventory when projecting
or discovering order evidence. Legacy `LinkedOrder` archives remain readable.
Current retrieval checks the known-family digest before making exclusions.
`DiscoveryTrace.scoring_version` defaults to `typed-exact-v2`. See
[replay and migration](retrieval-baseline.md#t07-review-amendments).

## Engineering comparisons

`OrderEvidenceContext.conditions` and `revision_hashes` pin family comparisons
to released definitions. `ConfigRevision.conditions` is additive for explicitly
typed fixture catalogs. Omitting the new fields keeps existing v1 snapshots
readable. `CandidateCheck` adds method, role, reason, optional instance and scope.
`ComparisonOperands` can retain both states and units. The derived
`CandidateAssessment.eligible` property requires positive verification of all
applicable hard conditions, including at least one applicable pass. Independent
support needs an explicit evidence reference and a non-model method. Only such
a required failure can remove a branch. `OrderEvidenceContext.signal_ids` pins
the native grammar for replay. `projection_hash` detects changes between
source replay and use of the projection. Reconstruct the order and knowledge
from retained inputs at a trust boundary. See [engineering validation](engineering-validation.md).

`BehaviorSpec` groups typed `Transition` rules, defaults, evidence, comparison
mode and unsupported features. `InputDomain` declares allowed values,
restrictions, material outputs and timestamped inputs. The optional
`OrderContext.behavior_domain` is projected before checking a
`ConfigRevision.formal_behavior`. Existing unformalized records remain
readable and cannot confirm a behavior requirement on their own. See the
[finite verification boundary](engineering-validation.md#truth-tables-and-event-traces).

`Requirement.composition` records the requested pattern, clauses, domain and
assumptions. A released `CompositionTemplate.trace` carries typed inputs,
expected changes and clause witnesses. Each `ObligationAllocation` records the
clause and template revision alongside its source assertions. Ports on selected
revisions retain their native evidence. In-memory synthetic catalogs can
supply typed `KnowledgeSnapshot.composition_templates` matching their membership.
A compiled release takes its templates exclusively from its hashed contents.
[Connected verification](engineering-validation.md#connected-behavior) describes
which revisions can be verified and when review remains necessary.

For new checks use the explicit verification method to evaluate a rule.
Legacy checks with no method retain their named comparator. An independent
required pass with evidence is necessary before applying preferences. Keep
preference and display differences in review reports without counting those
as failed hard conditions. A model method cannot supply the required pass.

## Reviewed engineering material

`KnowledgeInputs.engineering` optionally binds a complete reviewed revision
list to the library hash. `ConfigRevision.parent_block_ids` identifies
effective parent material separately from `source_block_ids`. The
`definition_ids` union is used by evidence checks. Both formal behavior
and each port retain their own citations. Legacy snapshots omit the new
fields. The [authoring contract](../guides/knowledge-authoring.md#reviewed-engineering-supplement)
also defines `ONE_OF` on an enumerated property.

The supplement and retrieval use the same `AttributeDefinition.comparison_spec`
for a given scope. A supplement can introduce a Boolean required field.
Where its code has a global definition, the projected contracts must
agree even when no workbook value references that definition. A mismatch
blocks compilation with `ENGINEERING_REVIEW_INVALID` and prevents disk
replay. A matching definition still cannot replace a workbook value.

### Native handoff to assessment preparation

- `OrderContext.language_profile` selects an opt-in order language.
  `ReviewedAlias.location` can explicitly be null for a location-free
  layout. The Mica registry has exact scopes and named review references.
- `Requirement.property_keys` records every obligatory typed comparison
  from one span. The check includes that requirement and the actual device.
  A missing reviewed definition is unresolved. `CompositionRequest.interface_property`
  additionally requires a matching current, replayed interface fact.
- `OrderContext.selection_sources` retains the separate submitted or
  historical decision rows in native order. Each row maps to columns A–C
  starting at row 2 of the recorded sheet. The versioned document carries
  its byte hash. A historical parent also keeps its Decision sheet row 2,
  including order, knowledge, root demand and active rules. It creates no
  current choice. Duplicate submissions are detected before map conversion.
  Submitted rows require independent review and have no authority to select.
- The [native profile](source-language-templates.md#mica-native-profile)
  supplements the original grammar. The original optional fields remain
  absent from legacy serializations.

### AssessmentPreparation v1

`prepare_assessments(order, knowledge, limit=500, *, discovery=None)`
verifies a supplied discovery trace by replay. With no explicit trace it
uses function discovery. Preparation pins the order and knowledge content
hashes, discovery hash, settings, pending functions and evidence packets.
The assessment map includes each tested revision, including hard exclusions.
Each packet presents its retained candidates, exclusions, local obligations
and checks. Context hashes bind the order, family and allocation. A separate
preparation digest covers the inventory, checks, issues and limits.

Discovery, preparation and plan name the same policy. The
[native catalog scan](retrieval-baseline.md#native-catalog-scan) adds
`catalog-v1` alongside `function`, `row` and `hybrid`. It binds the
complete family inventory and unmatched clause dispositions through
`discovery_hash`. Earlier traces omit these fields. Only `row` accepts
a diagnostic fixed pool. Each policy replays against its own pins.

Completeness measures the search context. A completely checked family can
have zero eligible alternatives. An absent family, an unprepared reachable
function, unavailable rule or unmatched required allocation blocks a
completeness claim. Source conflicts can exist in a fully prepared context
and still block selection and approval. The limit counts functions and is
independent of the planner's node and elapsed-time budgets.

The Mica profile declares scope `mica` with synthetic effective date
2026-01-01. Only a single verified subject can supply a scalar order fact
to a reviewed rule. The effective date is pinned in the order, never read
from the wall clock during replay. Every branch evaluates effects from the
original facts. A guarded parent alone does not activate a dependency.

A released composition may allocate exact typed `required_fields` on an
obligation. These require a confirmed native candidate field plus matching
definition evidence. They never replace a conflicting order fact. Template
and order references travel with each allocation. The local check verifies
a participant's own fields, inputs, outputs and port contract. Success is
provisional until the independent joint trace passes with the actual pair.

A checked participant with a known fact that conflicts with a
single required field value receives `ALLOCATION_FIELD_CONFLICT`
for that instance and field. Its target is the owner. It cites
the actual field checks, fact, assertion IDs, current clause IDs,
any applicable reviewed edit, the template revision and the joint
requirement with its interface assertions. The issue remains
blocking. The planner carries its question to unresolved participants
in the same request. The validator repeats the preparation.
When several facts share a field, the review pages can identify
the device using the unique fact reference in that finding. Show
the same shortened subject identifier as the correction menu.
If the question identifies the device, retain its label on the
exact fact in the menu, even when the other instance belongs to
another function. Keep the full issue, fact ID and clause references
intact.
In the workbook, preserve the hard exclusion and distinguish its
summary from an independent proven failure when an allocated
field remains unresolved.
A missing family and an exclusion that can no longer be established
both prevent preparation completeness. The latter calls for
reconciliation when allocated field conflicts are present.

### Single-choice planning

`plan_selection(order, preparation, knowledge, budget)` accepts only the
whole pinned preparation. The default `SearchBudget` is 10,000 nodes
and 30 seconds. The empty root counts as one node. An explicit zero
budget explores nothing. `SelectionPlan` binds the inputs and records
the settings, required and unresolved inventory, selected scalars, active
rule demands and dependency edges, coverage claims, rejected branches,
best-plan count and whether preference optimality is established.

Every branch starts with root demands and active template participants.
Only selections reachable from those roots may fire dependencies. The
planner explores the smallest local domain first, with IDs for repeatable
traversal. Hard failures prune before reviewed preferences count. Local
ties remain open through global checks. Consensus is intersected across
equally preferred feasible plans and checked again without orphaned
selections. A partial result or an exhausted budget cannot certify a
complete order. Rejected branches retain choices and reasons separately
from the draft's current blocking issues.

A cited `ResourceClaim` declares physical direction and exclusivity,
permission to share an input, or the exact output arbitration policy.
A common pin or a port label alone grants no permission. Material actions
outside the assigned behavior surface for review. Connected ports require
a matching released connection. Device counts never change the number
of selection slots.

### Independent order validation

`decision_from_plan(order, plan, knowledge)` creates an immutable draft
from the selected map, inventory, source facts, issues and cited IDs.
The default offline revision ID is a UUID derived from the canonical payload.
Persistence may supply a revision ID, input generation and parent. Validation
content and search telemetry stay outside the payload.

`validate_order(order, plan, knowledge, *, decision=None)` rebuilds
the native comparisons, rule context, applicable allocations and connected
checks without importing the planner. Its report binds to that exact
decision payload. Supplying a different revision's content fails. Injected
duplicate rows receive a rejection report with a separate rejected-input
digest, never an authoritative selected map.

An automatic complete proposal must survive an independent search for an
equally good or better feasible alternative, with at most 10,000 visited
states and 30 seconds. Missing demand, unknown applicability anywhere in
the pinned catalog, unexplained selections, incomplete search, stale evidence,
uncovered requirements and conflicting resources block approval. The
`approval_eligible` field records only the validation result. An approval
requires a separate authorized transition.

### Diagnostic fixed candidate pool

For a paired decision experiment, `prepare_assessments(..., discovery=row_trace,
freeze_row_pool=True)` uses the unique IDs actually returned by row queries.
It cannot accept an arbitrary subset. The full retrieval records remain
available to diagnose omissions. The checks eligible for search are limited
to the recorded pool. Both preparation and plan carry its IDs. Missing
family members or dependencies produce `INCOMPLETE_CANDIDATE_POOL` and
an incomplete search, even if a partial draft can be formed. The validator
reconstructs the pool from the pinned row trace. Every diagnostic branch
carries `REPLAY_ONLY` and cannot authorize approval. The CLI exposes only
normal, family-completing discovery. Score-only choices live in the offline
runner and never enter a decision payload.

An incomplete pool does not waive the allocation checks. If a required
participant has a pending negative, keep the raw hits, the assessed
inventory and the blocking dependency evidence. Set `nodes_visited`
to zero and leave the search incomplete. A missing family member
alone still permits a diagnostic traversal.

### M1 draft binding

`run_pipeline` returns a frozen `Draft` with the validated plan's digest.
`markdown` and `write_draft` check its order content, discovery, preparation,
decision selections, facts, assessments, issues and validation binding.
A digest confirms consistency with its trusted producer. To verify the
underlying engineering claim, resolve the original order and knowledge and
run independent validation again. A received directory cannot establish its
own authenticity.

For an arbitrated resource, a declared output port's logical name denotes
its `signal_identity`. Compare the drive conditions and default commands
using the common physical identity. Matching policy names cannot authorize
opposite commands, unresolved formal definitions or mismatched encodings.

## T10.1 · Model boundary

Construct one `ModelClient` per order. Pass a trusted versioned `Contract`
and data to `client.request`, then call `complete(request)` once on that
client. The request binds the schema, instruction hash, generation settings,
source packet hash, obligation coverage and optional follow-up function.
Replayed or changed requests are rejected. A response carries the local
request ID, a fresh response ID, pinned model revision and schema-validated
content. It still needs independent adapter validation against the supplied
evidence. `ModelFailure` carries a safe reason code, with a request ID for
dispatch failures. See [budgets and failure semantics](model-endpoint.md).

### T10.2 · Source-side adapters

`propose_order_interpretation(parsed, context, client)` interprets native
order files with the registered grammar first. It sends only unresolved
current text, complete source text, row context, locators and permitted
function/signal vocabulary. It excludes candidates and submitted or parent
selections. Every referring slot maps to one native clause. The quote must
equal the entire span. Preserve every original issue and every unsupported
clause. A proposed REQUIRE or CONTROL interpretation is a PROPOSED
requirement. EXCLUDE and ATTRIBUTE are hypotheses. Every such assertion is
UNREVIEWED with MISSING value. No proposed fact establishes a binding or
exclusion. UNPARSED explicitly records uncertainty.

`propose_links(order, aliases, client)` asks about the uncertain pairs from
independent linking. Include current identity blocks, position clues and
applicable reviewed references. Each pair belongs exactly once in proposed
or alternatives, with the full pair-specific evidence set. Reject duplicate
use of a device in the proposed set, missing or foreign citations, and
attempted resolution of conflicting identities. Retain the pair IDs and
spans. Every pair remains UNCERTAIN with UNREVIEWED state. Proposals stay
outside the linked order. Invalid sets return a blocking issue and no
partial proposals.

The [source prompts](../../prompts) link to the packaged resources under
`src/busconfig/prompts`. Each trusted contract has a versioned name and
content hash. Source strings in the user JSON cannot create new message
roles or invoke tools.

### T10.2 · Candidate comparison

`compare_with_model(packet, client)` checks one whole revision. Pass
`revision_id` to name it explicitly. The default is the first ID in
canonical order, with no score or decision meaning. `followup=True`
charges one of two targeted evidence follow-ups for that function.
`compare_family(packet, client)` requires a complete set of individual
comparisons of the retained family. Each call includes all allowed IDs.
A request too large for the context window may split by whole revision.
Every part retains the complete order context, parent and local clauses,
bindings, conditions and deterministic differences for its target. No
partial result escapes an exhausted split. An unfit single revision,
missing obligations or unsupported connected allocation remains unresolved
with a typed `ModelFailure`. The separate composition validator still runs.

R, O and D numbers are local handles for requirements, corresponding order
citations and full candidate definitions within a packet. The adapter
expands both citation groups to pinned IDs. It requires the same function,
the requested revisions and an exact-once finding for each requirement,
then checks the claims against independently regenerated candidate checks.
Only supported comparisons can yield AGREEMENT. DIFFERENCE needs a proven
failure. SUPPORT requires every finding to agree and an eligible candidate.
REJECT requires a verified difference. REVIEW retains unresolved questions.
Generate concise summaries from validated findings. Free-form assertions
and approval fields are outside the wire schema. Advisory labels cannot
alter a packet, search result or validation report.

### T10.3 · Corroborating an advisory link preference

Even if its citations are complete, a model preference needs a unique
shared location. A current location value can be repeated in the
counterpart's location field or explicitly named in a current control
description or loom note. Recognize only literal English `at` or `in`
location phrases here. Block the supported negation, conditional and
alternative markers, mismatched positions and rival matches. This limited
filter supplies a cue for human review only. It cannot prove natural
language equivalence or resolve a link. Returning all possibilities as
unreviewed alternatives is valid. No change to domain link resolution.

Both order-side operations replay the native ledger before dispatch.
If a projected value, its location or its scope disagrees, retain a
`SOURCE_REPLAY_MISMATCH` and send nothing. Carry deterministic identity
conflicts and oversized link groups through linking, including failed
calls. A disputed pair can only be listed among the alternatives.

Before any comparison the adapter replays the typed incompatibilities
for excluded revisions against the same evidence and dictionary. Every
claimed exclusion must also match a hard independent field failure
including the operands and native evidence. A rebuilt packet digest
alone cannot prove those exclusions.

A previously linked order binds the reviewed alias and completeness
registry. Passing a different registry to `propose_links` produces
`REGISTRY_MISMATCH` without contacting the model. A change of registry
requires a new independent resolution.

The explicit Function ID column uses the resolver's native identifier
grammar. Labels retain their narrower F-prefixed grammar. Check both
cells independently. For example, a row with Item F-TAG and Function
ID F-LEVEL makes a claim on each, even if its description never names
a function. A valid but unknown ID still prevents a unique match.
A placeholder supplies no ID. Extraction row
context carries known scalars directly. A non-known field carries its
value state, original text, locator and native evidence, including the
cited false flag for a not-applicable blank. Check flag type, row and
scope during replay. The mapping from a header to its controlling field
remains the parser profile's responsibility.

Only actual order columns contribute identity metadata. SET projections
remain facts without rewriting the parent row. Extraction and linking
accept only the four order roles. For a multiline cell, the first
included clause carries the full cell and row context. Later clauses
cite it through `context_ref` and retain their own text, ID and span.

For layouts with an applicability mapping, the parser records the
controlling header in `SourceBlock.formatting.blank_inapplicable_if_false`.
Replay uses this additive metadata to reconstruct the applicable flag,
including when an assertion has lost its second reference. Reparse older
inputs with such mappings before relying on them for assistance.

A joint behavior check still decides whole-option eligibility. An
individual explanation of a collective failure re-evaluates the cited
condition in its original input domain. This allows a matching member and
a failing member to be reported separately. Preserve a collective pass
intact because testing each rule alone can lose material output coverage.
An individual match cannot overrule a failed joint obligation.
Engineering conditions are checked
independently and cannot supply or replace a dictionary exclusion.

## T11 · Persistence contract

`persistence.repository.Repository` defines the T11.2–3 protocol.
`PostgresRepository` implements it. See [the transaction sequence](../operations/database.md).

The application opens an explicit PostgreSQL URL. Each public write owns
one short transaction. Migrations take a transaction-scoped advisory
lock and verify the checksum and version of every applied file. Every
test uses a separate schema in the marked disposable database. IDs are
opaque text. They include UUIDs, external identifiers and prefixed
content digests. Ownership never follows from an ID prefix.

### Repository operations

- `create(snapshot, actor, key) -> OrderSnapshot` registers an initial
  immutable input and creates the order root. Its generation is zero.
  `state(order_id) -> OrderState` reads generation, working revision and
  historical approved pointer in one query. `snapshot(order_id, generation)`
  returns the original input. `install(release)` accepts a validated
  compiled snapshot, pins all configuration owners and memberships and
  returns its ID. `knowledge(snapshot_id)` reconstructs the release and
  verifies current eligibility. A binding at creation, an advance and
  new decision publication all require this check, including for an
  order without native documents.
- `advance(command, snapshot) -> OrderSnapshot` installs the next input
  generation under the root lock and records its change event. Previous
  revisions stay readable. Generation mismatch prevents current approval
  or export even before a replacement run finishes.
- `commit_revision(command, revision, *, evidence=None, report=None)
  -> DecisionRevision` checks the expected parent, generation and snapshot,
  inserts the complete scalar map and updates the pointer atomically.
  Native orders require immutable supporting evidence with the linked order,
  discovery trace, preparation and plan. The proof can be omitted only
  for abstract storage examples with no native binding or documents.
  Recompute the active context and linked evidence digest from the actual
  order at submission. Keep the proof separate from decision content. Attach a supplied validation in the same write or enqueue
  durable validation. `revision(id)`, `evidence(id)` and
  `report(id, report_hash=None)` read the retained artifacts.
- `attach_report(order_id, report)` appends a report bound to its
  revision and payload digest. Exact repetitions do not duplicate
  records. This operation never moves a working or approval pointer.
  `events(order_id)` returns the ordered audit trail.
- A `Mutation` carries order, action, actor, idempotency key, expected
  working revision (including explicit null), expected generation,
  reason and action-specific inputs. `prior(command)` checks an earlier
  result for service retries before expensive work. A locked writer
  repeats the check. Keys are scoped by order and action. The canonical
  request includes the authenticated actor and command inputs. A retry
  returns the recorded result even after later changes. A changed request
  returns a conflict. Generated IDs, server timestamps and computed
  results do not change the user command.

For an exact CREATE retry the repository returns generation zero,
even when that release can no longer be used. Run admission checks
for a prior result and verifies immutable knowledge before it takes
the order lock. Under the lock it rechecks the command identity,
generation and expected parent. Replaying an existing run returns its
identity. It does not restart the worker.

No file parsing, inference, planning or independent validation runs
inside the root lock. Recheck version pins and authorization for every
mutation. Read methods close their own transactions. A returned revision
is a record of a draft or review edit. Only the separate T12 transaction
can approve it.

## Human decisions and review constraints

`ReplaceSelectionCommand` and `ClearSelectionCommand` carry the order,
function, authenticated actor, nonblank reason, expected decision ID,
expected input generation and idempotency key. Replacement requires one
scalar configuration revision ID. The API translates an explicit null
into the separate clear command. `preview_selection` derives a read-only
`ChangeImpact`. `replace_selection` and `clear_selection` take a command
and a repository and return the committed child `DecisionRevision`.

An optional `OrderContext.review` retains human instructions apart from
source assertions. Each reviewed choice records the original choice,
the new scalar value or deliberate clear, parent, actor, reason and
authenticated command digest. The append-only audit event supplies
its timestamp. No review is encoded on historical, unreviewed orders.
A decision includes the active review and command digests as evidence.

Both search and independent challenge honor a reviewed alternative for
an active function while retaining its whole candidate family and replaying
hard checks. Clearing a required function creates an unresolved result.
The service supplies the optional `authorized_review_hash` to
`run_pipeline` and `validate_order`. Without a matching independent pin,
validation blocks a reviewed proposal. The pin binds instructions to
a trusted invocation. It is not an authentication mechanism. A caller
must derive it from verified review inputs. An order upload or model
output cannot supply review credentials.

### Material answers and manual verification

Use `ClarifyFactCommand` with a fact ID, typed value and evidence
basis. `ConfirmDemandCommand` requires a function and strict Boolean.
`ManualVerificationCommand` requires a check ID and digest, configuration
revision, scope, basis and PASS or FAIL. They share the reviewer, reason,
parent, generation and key fields of selection commands. All three use
the CLARIFY action. An accepted answer creates a new input generation
before recomputation. The REVIEW event records its immutable child.
A retry reconstructs the same answer from the same parent if the worker
stopped after the first transaction. Later input changes win.

A `ConfirmGapCommand` records the exact complete family search hash
and function. Like a choice it creates a decision without changing
the input generation. The confirmed gap remains a blocking, unfilled
function. A material edit discards choice and gap instructions and
requires a fresh decision. Fact or demand edits also invalidate manual
tests. Competing assertions remain discoverable through the source fact,
the original assertion IDs, the parent revision and the review event.

For a named, instance-scoped behavior check, the v1 check ID denotes
the subject across comparator versions. The required `expected_check_hash`
also commits to the actual comparator. Changes to the check require new
verification. A newer result for the same subject replaces the active
result even if its free-text scope differs. Retain the original in the
source revision and events. Separate instances and requirements keep
separate checks on the same single-choice configuration.

A check's effective method is its explicit method or, on older records
with that field absent, its comparator. This derived property does not
alter the stored document or hash. Checks referencing a manual request
must be genuine scoped results. A manual reference cannot count again as
automated evidence.

Even on an ineligible report, verify each claimed manual result against
the recorded request, outcome, applicability, reason and tested scope.
Partial drafts can omit checks. For an eligible report, each manual PASS
and each active answer on a selected configuration must correspond one
to one. To check the
original digest, remove just that request hash and restore the unanswered
behavior check (UNKNOWN, null applicability and scope, original reason
`UNVERIFIED_BEHAVIOR`). All other fields come from the displayed row
unchanged. The same digest check applies to the signed report independently
of any supplementary report. Neither read reruns the planner or rewrites a
receipt.

### Transactional approval

`approve_decision(ApproveDecisionCommand, repo) -> Approval` requires
a reviewer, order, current decision ID, input generation, exact payload
and validation hashes, reason and idempotency key. A report alone grants
no authority. The repository verifies review history and independently
replays the decision against the stored evidence and published knowledge.
The order transaction verifies the current generation, revision,
payload, latest report hash and eligibility before recording one approval,
the order pointer and the audit event.

`repo.approval(revision_id)` reads a historical record.
`repo.current_approval(order_id)` returns an approval only while the
approved decision remains the current working revision at the current
generation with the same latest passing report and all manual results
on the chosen configurations supported by that report. A successful retry
returns the original approval without granting current status again.

### History reads

`Repository.history()` opens one PostgreSQL repeatable-read,
read-only transaction. Its reader provides `revision`, `events`,
`snapshot`, `knowledge`, `evidence` and `parent_review_hashes` for the
lifetime of the context. Review replay consumes these together. The
hash lookup checks all requested evidence records and their current
bytes before a choice can reuse a previously validated digest. A cold
lookup validates the complete parent record. The subsequent write
transaction still locks the order and checks the expected pointers.

## T13.1 · Durable execution

### Private worker comparison evidence

The worker's optional HTTP profile is `worker-comparison-v1`. Its
pin includes the model settings, generation options, server version,
weights, chat template, comparison prompt and response schema. Compare
only with the same pin. The public `RunStatus` keeps the pin, failure
count and last failure reason. The typed `Advice.telemetry` on the
committed ASSESS checkpoint records the complete effective profile,
the request and attempt IDs, packet, rendered prompt, instruction and
schema hashes, obligation IDs, client timings, verdict, usage and
limits. It omits raw prompts, raw replies, endpoint URLs, lease tokens
and backend error text. Model weights identify the bundled tokenizer.

Only dispatched attempts consume the input and output reservation.
HTTP dispatch occurs at handoff of a serialized inference request after
the final deadline check. Unsent attempts retain their measurements
when available, count as blocked and cost no tokens. An empty sum over
sent attempts is zero.
Unknown provider counts for a sent request remain null. Client timing
includes preflight and response decoding. A response completed at or
after the deadline supplies no proposal. Timing excludes queuing, waiting
for the inference lock and adapter semantic checks. Disabled comparison,
no packet, pre-client rejection and older records can have no telemetry.
An incompatible report suppresses the advice and records `MODEL_ERROR`.
One successful worker attempt records at most one model call. A worker
reclaim after expiry can incur a new call. Expired and cancelled work
cannot attach results. Their uncommitted inference costs are unknown
to the stored workflow.

When `finish` has already rejected a late result, `Runner.execute`
can return a diagnostic for one dispatched ASSESS call. It rechecks
the output identity, model pin and authenticated attempt binding.
Any failure to form the diagnostic leaves the original rejection
intact. Other execution paths still return `None`. The worker can
append [the seven technical fields](api.md)
to the step log. `run_once` still returns a boolean. The log cannot
grant a lease, alter a decision or recover an unfinished stage.

For a fresh ASSESS attachment the trusted worker authenticates the
canonical advice with the active private lease, run, attempt, input,
profile and preparation digest. On restart the immutable object hash
and committed attempt identify the checkpoint. Older serialized advice
remains byte-compatible. A previously enqueued job reaching ASSESS
with a different profile takes `MODEL_PROFILE_MISMATCH` without a
model call. An earlier committed ASSESS output resumes unchanged.
Neither the binding nor any proposed comparison enters the selection
plan, decision, independent validation or export.

### Queue and lease protocol

The v3 worker separated mixed-row retrieval and composition
evidence from work in flight at v2. The `workflow-v4` worker also
separates citations on active rule conflicts. The `workflow-v5` worker
requires the joint field explanations on new assessments. A completed run
retains its original evidence. A fresh run uses the current policy,
including when the original imports have not changed.

`Runner.enqueue(StartRun)` returns a `RunStatus` with an immutable
run ID. `claim()` commits one active attempt with a private lease token
before returning. `process` reads only the pinned inputs and the prior
successful checkpoint. `finish` validates stage and attempt identity
and compares the active token and expiry again in the transaction.
`execute` turns a computational failure into a typed outcome.
`run_once` consumes at most one claim. `cancel` records actor and key.
A returned attempt ID identifies history without exposing a claim token.
A status read observes the run and its ordered attempts in one database
statement, without taking a row lock that would exclude a claim.
`claim(include_failure=True)` may also return `ClaimFailure` for
a terminal run transition without a new lease. Regular callers keep
the attempt-or-none interface. Direct enqueue compares the whole
`StartRun`. The HTTP adapter selects `server_budgets=True` to reuse
the server-owned budgets on retry. Cancellation serializes on the
order before locking the individual run. A successful cancellation
binds that key to one run and actor within the order.

`finish` compares the stage's inherited typed values to the pinned
predecessor by canonical bytes. The order envelope, trace, preparation,
budget and final revision identity must match admission. Native
document digests and current workbook package policy are checked
again before workflow publication and new web approvals. The worker
execution version binds `PACKAGE_VERSION`, `PARSER_VERSION` and both
current link policies. Change the package version when workbook
admission rules change. Before the worker sees a particular order,
its executable must support `order-link-v9` and `order-link-v11`, in
that order in the version string. Resubmit unfinished runs missing
any of these pins.

### Native workbook identities

`orders.native.native_document_id` includes the byte hash, business
revision, role and reader/layout profile, preserving the existing v2
Mica v1 identifiers described in [database identity](../operations/database.md#durable-identity-registration).
Each of `mica-pins-v2`, `mica-logic-v2` and `mica-switches-v2` pins
the layout explicitly in its document ID, alongside `xlsx-values-v2`.
These independent role versions use the existing `mica-v1` language.
Extended source admission and replay reserve `DOC-` followed by
64 lowercase hexadecimal digits for that derivation. Opaque external
IDs remain supported. The caller must not reuse an opaque ID for
different evidence.

The web importer reserves `DOC-READ1-` plus 64 lowercase hexadecimal
digits for a [proven change to the native reading](../operations/database.md#durable-identity-registration).
Hash the source metadata excluding the path and ID, and all native
blocks in parser order excluding their generated block and document
IDs. The resulting document ID also changes row, block, assertion
and order identities. Recompute it on native read and independent
evidence replay. Unaffected documents keep their original IDs.
Directory imports have no shared registry. Reconcile an existing
registration through the web importer.

The [native field rules](source-language-templates.md#extended-mica-workbooks)
define which cells supply current facts and which require clarification.
Restore replays source blockers as well as clause and assertion identities.

#### Custom order ownership

The Python interface accepts profiles other than the fixed Mica
schedules. Select `order-link-v11` if a current clause names a
function or projects properties, or if the current assertions include
a dedicated function ID, multiple labels for a row, an unusable
identity, or one of the native observation fields in
`domain/order_sources.py`. Select the reader before linking or
catalog lookup. The same version applies at validation. Supported
orders replay under their own policies. Rebinding and partial uploads
must reproduce the entire previous input with its original catalog,
filenames and active answers. A current policy name alone cannot
establish that the reader still produces that input. If a new interpretation
needs v11, replay alone cannot authorize a fresh report on an
old link. Read the [two provisional v10 builds](../history/decisions.md#t06-link-07--development-receipts)
only at the original commit. Never relabel their output.

For a custom row compare all native labels, reviewed references,
function claims and the scoped component ID. Keep distinct
outside-catalog claims when testing agreement. A blank location
or the profile's missing marker permits an alias without a
location. Preserve whitespace, Boolean, number and unknown
assertions. An unusable device or location leaves the row
unassigned with `IDENTITY_INCOMPLETE`. A marker in a signal
identity or part of a pin address also blocks a structural match.
Keep each affected cell in the question. Compare the sets of
device labels when relating two rows through an endpoint or a
signal. A common label alone creates at most an alternative.

Check current native observations and projected properties even
on a row with no label column. Preserve a residual with its clause
and source evidence when it has no catalog owner and no existing
demand question explaining it. A disputed row remains searchable
without a resolved owner or an exact match credit. A fact conflict
and an unmapped observation can each require a separate answer.

Check the declarations on the complete linked component. A
declaration cannot claim another function's component. A demand
on an unassigned ID, location, endpoint or signal needs an owner.
An unassigned label cannot use an observation assigned to the
same function on another instance. Function-only statements
without physical evidence can name several functions. Suppress
exact owner credit across a disputed component while preserving
comparisons on independently valid observations.

An alternate signal or connection must itself have a usable
identity even if the other key is complete. Check every part of
a supplied controller/connector.pin and the optional hardware
revision. Any supplied signal field needs all four identity
fields. Preserve missing values and explicit non-applicability
with their distinct source evidence. A row with neither key
can still have a scoped component ID. On an unlabelled row
keep the selected fact separate from other lines of the same
cell, including baseline and unknown text. Check each distinct
label against its own reviewed fitment policy and signer. Retain
all contributing policy references. A second column cannot erase
a signed false or turn a different signer into an accepted one.

For identity, cite a matching completeness policy only when
the same row includes a current native Fitted assertion. A
cited blank can locate the row. It cannot assert presence or
absence. Historical and planned fields and values derived
from SET clauses do not supply this identity evidence.

A v11 function declaration identifies its own demand. If a
neighbouring fact has no linked owner, retain its native span,
assertion and question. Mark that excerpt unresolved in the
saved packet. An assertion for a different device cannot
support the declared function.

On a custom schedule, an explicit `NOT_APPLICABLE` is a typed
assertion with a basis. If an unfitted device needs no connection
or signal, those inapplicable fields supply no structural match.
An otherwise valid signed exclusion can still hold. If a location,
component ID, function ID or device label is marked inapplicable,
the identity itself needs clarification. Preserve both the cell
and the controlling fitment reference. Withhold the assignment and
any signed exclusion, including a location-free alias. Ordinary
missing cells provide no claim. An exclusion still requires the
reviewed subject, signer and Boolean false.

#### Mica order ownership

The optional `OrderContext.link_policy` field is absent on earlier
receipts. A new order uses `order-link-v9` for repeated behavior
outputs, multiple explicit resets and the following Mica inputs.

- Any extended sheet, explicit demand or signal declaration. Include
  the connection mode, message ID, network, frame format, signal and
  decoding. Test these fields independently of indentation or the
  presence of a message ID.
- Terminal data such as a controller, connector, pin, hardware
  revision, port role, direction or structured bindings. Explicit
  `SET call_interface` and `SET input` statements also select v9.
  Check the lamp's current input as a connection on F-LAMP. A
  field called input on another function has no such implication.
- A parsed current negative demand. Also select v9 if a current
  false fitment names a registered policy subject and another
  current row names that owner through its ID or reviewed alias.
  Count other negative rows too. Read the original `Item`, `Device`
  and `Component` cells with their layout-specific aliases. A v1
  schedule has no location column. Only unqualified aliases apply.
  Ignore similarly named properties projected from descriptions.
  This check chooses the reader.
  It grants neither identity nor exclusion.
- Competing known values under a native scalar header eligible for a
  missing-field correction. This selects the reader before linking.
  Only the same device and property can share an answer.
- An explicit demand must agree with the function on the same
  original row in both layouts. Where a label, reviewed alias or
  dedicated Function ID names a different owner, show both sources
  in both catalog assessments. Do not reassign the other facts.
- A current v1 Control description with multiple nonblank lines
  and either an indented continuation or an unresolved clause
  followed by further nonblank text. A final unparsed line still blocks
  approval without changing the scope of earlier statements.
- A current scalar unknown marker or a saved review value with
  that marker. This includes values inside structured operands,
  conditions, actions and resets.
- A current v1 property projection whose label fails to identify
  a catalog function directly or through the reviewed alias registry.
  Check the original label cell. A similarly named property in prose
  cannot assign ownership.

When a current row has both a known device owner and a contradictory
function declaration, retain the device's full family for comparison.
Leave the mixed row unresolved for ranking even when only one
of the named functions exists in the catalog. Hybrid discovery keeps
a row query for that unresolved mapping. For each affected catalog
owner retain the source conflict and show the opposing source block.
Do not copy another owner's requirement into the packet. Correct the
native source before answering applicability. No new demand follows
from discovery.

A native function label can contradict a current declaration even
when a separate Function ID is missing or unknown. Keep both claims
visible. Compare both catalog families without assigning the row to
either family. Suppress exact-owner matches and keep an unresolved
row query in hybrid discovery. A literal unknown marker does not
supply a function ID. A label without a competing claim does not
create a dispute.
For v9 inputs, a function-level conflict can explicitly cite a label
on an `IDENTITY_INCOMPLETE` row. Associate the dispute by the
source block ID of that label. Scope it to that row, including when
another row names the same function. A function outside the catalog
remains outside it.

In v9 a disagreement between the native owner fields alone has the
same effect. Count all distinct owners before filtering by catalog
membership and before assigning an instance. Retain both original
cells in each affected catalog packet. A new demand answer requires
an undetermined function. On replay a previously accepted exclusion
can coincide with a signed exclusion restored by correcting another
field. Retain the signature evidence and answer hash. A conflict,
an opposing claim or current wiring still prevents exclusion.

Since v7 a current `ABSENT` applies to the function. It conflicts with
current wiring on any instance. Signed false applies to its own
instance. Both types of negative claim can be insufficient for
exclusion and still contradict a newly required participant.
Where an undisputed, undetermined root cites such evidence,
an active dependency, hard demand or required composition must
return `DEPENDENCY_CONFLICT` with the negative and activating
evidence. A missing mention has no such basis. A guarded rule
that did not fire cannot impose a conflict. If a rule requires
an already excluded function, the same code cites the function
ID, the signed demand evidence, and the revision and evidence
of each active rule requiring that function.

When a known composition instead encounters an already excluded
participant, preserve `UNSUPPORTED_COMPOSITION`. Include the source
of the request and the recorded demand evidence for the excluded
participants. The issue does not activate another function.
Direct verification retains the excluded participants' evidence
on the unknown behavior and its obligation results.

Earlier v2 through v8 link snapshots remain readable. The immutable
input snapshot binds the version. Direct validation returns a blocking
`SOURCE_REPLAY_MISMATCH` on a retired link ledger. The historical
decision and its bound report still describe the original reading.

A change of interpreter requires a fresh upload before a run or a new
web signature. The worker and API use `WORKBOOK_READER_CHANGED`.
A new request cannot silently reinterpret retained documents. Replaying
the exact request of a completed upload or signature keeps its receipt.

`decision_summary(artifacts, store)` preserves the recorded eligibility
and checks the recorded link policy, document readers and reviewed
Mica alias registry for a current revision, even after signature.
Review and order scope share the Mica source test. Any native Mica
layout, native selection table or Mica language setting makes this
check applicable, including v11 orders with the language unset.
Independent Python layouts retain their own registry.
A mismatch sets `source_problem` and the function view's
`review_problem`. Suppress new changes and approvals. A signed
revision retains its approval and exact command retries. Check the
original files before offering a new signature on an eligible draft.
Expose unresolved clauses as `residual_evidence` grouped by native
subject, falling back to the source block when there is no subject.
Keep clause spans and related issue IDs. Include the original label
and current supporting cells even when there is no catalog match.
Keep each additional row issue in `source_issues` with its issue ID,
cited block IDs and any explicitly cited clauses. Resolve the actual
row from those references and the source assertions. A row issue
does not imply a residual demand. A conflict in the subject of one
block leaves that block separate. Keep the original statement scopes.
Resolve direct clause, block and source assertion IDs from both
decision and validation issues in the pinned ledger. Keep all cited
rows even when the intake ledger itself has no issues. Return spans
in reading order within a cell. A configuration or function ID alone
cannot identify a source row. Replay the same links after replacement.
The server rechecks at submission. A committed receipt can be recovered
without access to the source filesystem.

The run version includes the canonical hash of the reviewed Mica
registry, including authority and completeness policies. Compare it
at claim and during lease verification, including the final write.
Return `VERSION_MISMATCH` on drift even if workbook and link versions
agree. Preserve the prior decision, signature and completed receipts.

The worker opens `PostgresRepository.publishing(...)` for the final
decision, proof, report, pointer and audit entry. Failure of any later
statement, including lease expiry, rolls back all of them. The ordinary
`commit_revision` method closes the same transaction itself.

A new `read_order_sources` call can receive `signal_ids`, a server-derived
`review` and a `display_names` mapping by role. A label stays in provenance
only. Private content addresses and operator directories determine
filesystem access. A caller that omits all three options retains the
original Mica loader behavior. See [worker operation](api.md).

### Mapping and knowledge intake

`inspect_order_sources` accepts the arguments of
`read_order_sources` and an optional server-derived `prior_context`.
With this argument the active signals, rule scope, effective date,
language profile, behavior domain and baselines come from that typed
context. A second nonempty signal inventory is invalid. Parse document
identities and selection sources anew. The worker supplies a separately
verified review. Return the linked order and native parse receipts.
`link_order_receipts` allows a release change to replay the old ledger
from the same parse with its previous catalog and accepted evidence
before the service persists any new inputs. Separate selection sources remain scoped in
the order context. `input_snapshot` and the canonical source digest
bind the order ledger. A web upload or context event adds its command
fingerprint, mapping object digest, affected functions and explicit
knowledge pin. A null pin requires binding before execution.

`catalog.install_on(connection, release)` installs the checked snapshot
without owning the transaction. The web publisher uses it to commit
the reviewer receipt with the release. `repo.install` still owns its
own transaction for an operator installation. See [request shapes](api.md).

An upload may supply `replacement_knowledge_snapshot_id` only to
replace a recorded release marked `KNOWLEDGE_REVIEW_REQUIRED`.
Require explicit `replace_all=true`, a nonblank reason and a complete
new set of roles. The editor chooses the set. Omitted roles do not
carry over. Recheck the selected release, rebuild the ledger and
commit the UPLOAD with one new generation. Include the replacement
in the command fingerprint. An absent or null option leaves earlier
fingerprints unchanged. See [the recovery steps](api.md#recover-an-order-after-a-knowledge-change).

### Installed knowledge across upgrades

`catalog.read_recorded` accepts only a stored body at its original
ID. Verify typed parsing, canonical bytes and the content digest.
`SnapshotCompilation.recorded_problem()` returns null for an
eligible snapshot. If current checks fail, require the complete
earlier v2 interpretation of active spelling, DOCX labels and
engineering fields together. Retain the common checks on structure,
source pins, effective blocks, native locations, declared owners,
values, rules, projections and membership. Only a verified earlier
record receives `KNOWLEDGE_REVIEW_REQUIRED`. A mismatch under both
policies prevents readback and inventory. The recovery path never
installs a file, publishes a draft or changes a release.

### Decision projections and outputs

`load_artifacts(repo, revision_id, report_hash=None)` reads one order,
decision, generating event, evidence, native source snapshot, knowledge,
requested or latest report, approval and effective approval together.
It verifies the decision and evidence binding. Historical approval,
currency and report eligibility are different predicates. A subsequent
write always checks the current order state in its own transaction.

For recorded decisions use the exact verified installation.
`replay_composition` checks the original selection, template and
recorded verifier version. New validation uses `verify_composition`
with current publication checks. For a function without a packet,
display its linked requirements and facts directly. Do not synthesize
a search result or a new candidate list.

`ExportRequest` identifies one decision's generation, payload, report,
label and scope. The route supplies the decision ID and the server
supplies actor and key. `exports.enqueue` owns one order transaction.
Status and authenticated download use the export ID. The order history
and single-export read distinguish creation scope from current validity.
An approved copy is current only for the exact effective approval in the
same read snapshot. A successful attachment response returns the
same predicate as `X-Export-Current` alongside its immutable ETag.
The demo, restart and recovery checks require `true` on the signed
workbook transfer. The review interface compares the value with the displayed status
before handing over the bytes. Any disagreement requires a fresh
view and an explicit choice. A historical receipt never grants authority to sign
or generate a new copy. See
[the application guide](api.md) for the HTTP contracts.

### Application reads

The HTTP and UI adapters use the same reversible function segment
and domain configuration identifiers. See [path encoding](api.md#decision-and-review-routes).
`can_confirm_gap` uses the domain predicate shared with gap confirmation
and the read view also checks that the decision is current.
The reviewer returned by the knowledge imports list belongs only
to the exact published import. The separate `released_import_id`
refers to the import that owns that snapshot's release receipt.

The collection and detail projections expose both `working_revision_id`
and `current_revision_id`. The former is the last working pointer
and remains the expected parent for processing newer inputs. The
latter is null until the working revision matches the current input
generation. Neither identifies an approval. `current_approval`
requires the separate, matching approval and latest report.

An order detail, each release in the release list, a decision and a
function detail carry `knowledge_problem` for their own association.
Null means there is no recorded restriction, including when an order
is unbound. A historical decision can therefore have a different
value from its current order. `approval_eligible` belongs to a report.
`can_approve` also requires an eligible release.

The API and server-rendered release lists use a single repeatable-read
snapshot per request. An application may reuse a displayed
`knowledge_problem` from its last successful page of at most 50 records
only for the same ID, SHA-256 of the stored bytes and the same
installed knowledge checks. The active lifecycle reader, Word and
attribute evidence checks, engineering enrichment and publication
and history checks including the compilation verifier define this
interpretation. A change during a read or an invalid installation
on the list gives `KNOWLEDGE_CONTENT_CONFLICT`. All reviewer metadata is
fresh. A failed read cannot populate the page. Restarting the
process clears it. The listing never grants a right to use a release.
A document generation can predate the web mapping receipt. Project a
non-null `import_id` only for an event with a recorded mapping reference.
A missing object keeps its reference and does not erase the inventory or
imply that parsing succeeded.

Server-rendered pages consume those projections and the same verified
decision and function views as API clients. Radio choices and previews
carry only IDs, input generation and reason. Eligibility on a preview
describes the anticipated whole-order report. A signature additionally
requires a current decision, report and valid native originals. Manual verification
requires the exact check digest, and gap confirmation the recorded
search digest. All requests are independently authorized and checked
at the HTTP and command boundaries. See [browser replay](../guides/review-demo.md).

A function detail without an assessment uses the same evidence
projection as an assessed function. Review entries in the view are
restricted to the requested function. The underlying proof is unchanged.
Browser fact answers preserve JSON numeric types and integer precision
on the wire, including array items. They use the comparison operator
for ranges and sets of permitted values. A dimensionless integer count
uses a bare JSON integer, including `positions` on Mica switches.
Measured values still carry their declared units. See [session and evidence
recovery](api.md#session-and-evidence-recovery).

`transactions.clarification` reads the original CLARIFY event for
one order generation. `resume_clarification` accepts only a recorded
mutation. It reconstructs the same strict command used by history
replay and reuses the REVIEW receipt on duplicate requests. The HTTP
adapter binds the digest, actor, parent and advanced generation.
See [the recovery route](api.md#decision-and-review-routes).

`jobs.execution_version()` pins retrieval and validation settings in
the workflow row, stage digest and RUN event without changing the
StartRun command hash. Old completed receipts remain readable.
Actual row limits, discovery passes, preparation and plan controls
and validation versions must match before a checkpoint is attached.

Decision views expose `approval_superseded` and `validation_outdated`.
The latter compares the recorded validation version with the running
whole-order validator. `report_version(order)` binds the order, typed
candidate, finite behavior and connected trace implementations. For two
or more typed source actions it also binds `source-actions-v2`. For
a versioned link ledger append the required policy (for example
`order-link-v9` or `order-link-v11`) after any action component. Derive the required policy from the retained evidence
as specified above, including when a retired receipt omitted it.
For orders with a typed behavior and explicit input domain citations,
finally append `domain-evidence-v2`.
This also applies when the device has a single action. Supply
the actual linked order for checkpoint, approval and display checks.
The no-argument form identifies the base component set.
`whole-order-v1` denotes the original tuple. Other tuples include a
canonical digest. A mismatch disables new approval. The recorded
verdict and existing approval remain unchanged. The worker always
pins the source-action checker at admission, before it knows the
number of requirements. It also pins the link and domain evidence
policies at admission.

`DELETE /session` requires a cookie session. A valid Bearer header,
including a mixed request, gets HTTP 403 `COOKIE_SESSION_REQUIRED`.

A current working decision with a newer, unapproved report stays a draft.
Export currency also depends on the exact latest report. Function views
include `excluded_checks`, `correctable_facts` and
`fact_corrections_blocked`. The same source identity and condition
policy governs the correction form and the review command.

## Workbook projection

`busconfig.export.workbook.render_workbook(decision, report, destination,
*, repo=None, kind="DRAFT", scope="CURRENT") -> ExportManifest` resolves
the exact records in the configured PostgreSQL database or the supplied
`PostgresRepository`. The caller supplies a local Path. Export is a read
of the revision. It never changes the order, review state or signature.
A matching persisted report, selection rows and linked evidence are
required. `APPROVED` additionally requires that report's signature.
`HISTORICAL` is explicit. CURRENT cannot silently follow a new pointer
or validation. The receipt identifies the destination by its file name,
exact SHA-256 with prefix, decision revision ID, both business hashes
and label. See the [column dictionary](export-columns.md).

Labels, physical Boolean selections, every catalog revision and each
source reference have separate fields. Workbook-local keys are lookup
aids. A text status determines the disposition. An issue with an
unresolved evidence reference blocks file creation. No workbook field
can add a selection slot. The same issue ID requires matching code,
severity, scope, target and evidence. Two producers can use different
descriptions of that finding. The single Open Issues row preserves both
messages by origin without changing either pinned record.

A validation row must bind to the exact typed candidate comparison
or a connection or joint trace reconstructed from the selected
participants in the pinned composition. Reusing a check ID with changed
operands, requirements, instance, owner or counterexample is an error.
A report check cannot be its own evidence or cite another check as its
source. On a mismatch the export fails before publication. Replay
supplies an identity check only. It cannot fill in missing report rows.
The report's recorded eligibility is displayed as such. A selected row
can earn COMPLETE_SUPPORTED only with all its required independent
checks. Coverage cannot credit a participant missing one of those
checks. A partial connected proof preserves the other participants.

The evidence index preserves rejected combinations separately from open
issues. A rejection is specific to the choices in the recorded branch.
Residual issues follow the clause ID and its recorded owner. Each input
and knowledge document has an `original_filename` manifest value with no
local directories. Identical text in the same field on a sheet can use
one continuation ID. These additions belong to the initial workbook-v1
format before local integration.

### Reload, publish and replay

The writer accepts an existing local parent directory. A successful
return replaces the one named file, only after checking the private
same-filesystem copy and locking the pinned order again. The destination
field is the file name for this operation. A symlink, short read or
version conflict fails closed.

`verify_workbook(path, decision, report, manifest, *, repo=None,
scope="CURRENT")` in the same module returns the verified revision,
hashes, label, scope and counts or raises a conflict on disagreement.
Pass the original export scope, including after a decision becomes
historical. It verifies an existing copy and never confers new export
or approval authority. A local copy keeps its recorded file name.
A queued export has a stable destination of `objects/<SHA-256 hex>`.
The downloaded copy can have a different name when backed by the exact
completed queue receipt.

Connected checks use the version recorded by the immutable plan for
the exact requirement and all selected participants. Each participant
must have a matching local check in the original preparation. Replay
the corresponding supported verifier and compare the complete typed
trace and recorded report rows. Neither the running version nor an
attached report can relabel the evidence. An unknown verifier fails
closed. A partial draft with no complete joint selection requires no
successful joint trace.

New jobs pin `workbook-v5`. In Open Issues, Configuration Results
and both review pages, preserve the decision, validation, severity,
references and original messages. When the search found no feasible
witness, identify a dependency failure from a rejected branch only
if its code and target occur in the rejection history. Keep source
and preparation findings current.

A target outside the final required inventory and active edges can
have a historical conflict without an identified parent. Name the
parent only when its rejected configuration matches a saved guard
through the cited source block of the rule. A matching string
alone may be the function or an exclusion policy. Omit currently
selected parents and active rule edges from this lookup.
When the target is still required, distinguish a rejected parent's
condition only with this positive evidence. Preserve the current
demand and all controls for real conflicts.

In Match Evidence a rule revision has a distinct key even when
its original ID also identifies another record. Preserve the
original ID in both rows. Link actual rule edges to the rule.
For a negative demand against an active requirement, use the
saved rule source and the original negative references to
recover both roles. The same string in a signed exclusion can
justify two links. A pending claim alone does not establish a
signed exclusion. Open Issues counts the distinct workbook
keys in `link_count`. Repeated entries of the same identity and
kind still fail export.

In an order-level dependency conflict, match the saved issue ID
and the cited rule source and target. For an active rule with a
condition, recover a projected fact and its assertions only
when the path belongs to that condition and the issue cites
the whole group. Each such record has a link even if its ID
also identifies the rule. Both review and export ignore a
same-name row outside the evidence. An empty configuration
domain can cite a rule's source without citing the rule ID.

For the v5 evidence table the untyped report alone cannot establish
that a projected rule fact was used. Require a rule source, a
matching path and the cited fact with its supporting assertions.
Visit every branch of the stored predicate, including negated
operands. Continue to honor direct row references. Resolve only
the scalar facts that validation can project from this saved
order and knowledge. Multiple subjects, disputed ownership,
scope limits and missing native support can disqualify a path.
An independently cited exclusion keeps its own links.

For a supplementary report, consider each decision and validation
issue separately as well as the summary. A complete citation on
an issue can establish the link without a full summary. A
summary-only reference to a projected fact without its source
and assertion group cannot establish that fact for a new v5
workbook.

When an unknown condition cites its original rule row, use
its revision as the resolution target and the effect for the
function and configuration columns. An applicability question
with the same issue code retains its function as the target.
Treat a missing rule context as an order-wide question.

A receipt binds the file digest without a separate format field.
For verification only, reproduce earlier copies at their original
format. `workbook-v4` used the original negative evidence alone
to identify a second role. Its link count may omit a supporting
assertion or fact. When both roles need separate index keys, v4
is the oldest possible writer. `workbook-v3` recognized either a rule ID or its source
block and used one index for both roles. A collision could prevent
export. `workbook-v2` used only rule identifiers and left a
required target's message unchanged. `workbook-v1` had no added
branch explanation. Check each older format even if a newer
projection exceeds the output limit. A v5 UNKNOWN_EVIDENCE
while constructing a view can also leave an exact v4 or earlier
copy verifiable at its own version. Preserve the original hash,
scope, evidence and byte checks. If a canonical file differed,
an older representation missing a cited fact cannot replace
the mismatch with a source error. The bounded check for
two selected rows for one function still applies.
No file-provided version
chooses the reader. Unfinished old requests follow the
[queue upgrade rule](api.md#export-requests).

The verifier compares the complete saved bytes to the locked writer's
expected package. Only matching content is opened as a workbook.
It checks the five sheets, every header and typed value, filters,
freezes, wrapped rows, source and issue links, label, counts and the
entire selected-row list against normalized storage and the immutable
decision. Validate all selected rows before projecting to a mapping.
Even a repeated identical selection fails. Treat a re-saved workbook
as a derivative. Regenerate from the pinned records to obtain a new
verified file.

`ExportWorker.claim` returns an Attempt, a terminal preclaim Outcome
or None. One lease owns one job attempt. `process` computes bytes and
`finish` checks the request, regenerates from the pinned evidence,
checks the stored private object and locks the order before attaching.
The final conditional write requires a matching attempt number, token,
state and a live lease after locking the row. There is no mutable
latest-file alias. A failure after the private write can leave an
unattached object. It has no download route. Recovery inventory must
still include the entire object store.

## T16 · Private Linux release

The application image runs under UID and GID 10001. Compose supplies
`BUSCONFIG_ENV=production`, `BUSCONFIG_ACCESS=loopback`, a lowercase
32-hex `BUSCONFIG_INSTANCE_ID`, a local `BUSCONFIG_IMAGE` SHA-256 ID
and `BUSCONFIG_DATA_DIR=/var/lib/busconfig`. The default model mode is
disabled. An explicit HTTP profile requires the existing exact model
name and loopback endpoint. The server does not accept fake mode,
an arbitrary host or an alternate database URL in this profile.
Health checks test the schema and writable objects independently of
inference. They cannot establish queue progress or host reachability.

Database access uses the `database` credential file under
`/run/secrets` for `busconfig` at `db:5432/busconfig`. The database
must be PostgreSQL 16 with the configured marker and a nonadministrative
role. API sessions use a different `reviewer` file. Each contains
one generated 64-character lowercase hex value, optionally followed
by a newline. Only the database service gets `bootstrap`. Never place
the values in a URL passed on the command line, image, report or
versioned file. Existing development and disposable test environments
continue to use their own configuration. The release profile does
not inherit these connection strings.

### Read-only diagnostic report

Run `python -m busconfig.operations.monitor`, optionally with
`--run-id RUN-<32 lowercase hex characters>`, in the same environment
as the worker. Use stdout as JSON. Exit 0 means the report was read.
Exits 2, 3 and 4 indicate invalid arguments, unavailable diagnostics
and an unknown run respectively.

`workflow` and `exports` give queue counts in one read-only
repeatable-read snapshot. Expired leases are included in running
jobs. Queue depth adds expired leases to queued jobs.
Workflow retries count attempts after the first for each
stage. See `recent_runs` and `recent_exports` for up to 20 jobs each.
`checks` covers the prepared candidates of completed runs including
excluded candidates. Unknown and conflicting counts may overlap.
With a run ID, `run` includes the stage attempts, their hashes,
the original verdict and up to 100 checks with a truncation flag.
`run.issue_codes` gives distinct recognized codes from that first
report, including `ALLOCATION_FIELD_CONFLICT`, `RESIDUAL_DEMAND`,
`MISSING_ASSESSMENT_CONTEXT` and `INCOMPLETE_PREPARATION`.
Return `OTHER` for any code outside the fixed list. A later
review report does not replace this workflow observation.
Compare stable hashes to correlate private order, function and
configuration labels. The working scope can change after review.
Keep these reports private. Preserve original attempt timestamps.
A negative wall-clock interval has null elapsed milliseconds.

`model` is sampled after closing the database snapshot. HTTP mode
uses the smaller of the configured timeout and two seconds.
A matching name earns `identity_verified` only if setup, read,
decode, client close and comparison all finish strictly before
the monotonic deadline. A late match is `unavailable`. This
bounds acceptance of the result. A synchronous call can return
later. A verified identity does not establish inference availability. Disabled mode
does not open a connection. Use the health endpoints for regular
polling. Historical aggregation here scales with stored evidence.

### Synthetic smoke receipt

Operators use `scripts.release smoke` against the selected
installation. The lower-level client below runs in its private
client container **after** the host command has checked the
profiles. Running it directly cannot verify the worker settings.

`python -B -m scripts.smoke --url http://127.0.0.1:8000 --input /demo
--token-file /run/secrets/reviewer --output /handoff/report.json`
requires an existing private output directory and new report and
`approved.xlsx` paths. Exit 0 follows the workbook hash readback.
Keep both outputs private. The `busconfig-smoke-v1` JSON receipt
contains the order, knowledge, source and approval identities,
the export manifest and the typed sheet digests. Demo mode includes
a blocked approval for each unresolved example, two approvals of
successive revisions on the tie case and rejection of stale requests.
The earlier approval stays in history.

Add `--reproduce /previous/report.json` to verify an existing approved
revision, its original manifest and its workbook before asking for
a new export. This requires the original to be current. The input
directory is unused in this mode. Require a different export ID and
identical typed contents across all five sheets. Each download must
match its own file and manifest hashes. ZIP timestamps may differ.

### Deployment bundle

From a reviewed checkout, `python -B -m scripts.package_release
--output /private/kit.tgz` requires a new file. Record stdout
as the independent SHA-256 expectation for this transfer. After
checking that digest on the receiving host, extract into a fresh
private directory. Compare every regular file with `kit/origin.json`
and reject redirects or unknown files before building. The
`busconfig-bundle-v1` receipt separates the runtime, operator and
demo inputs. The native files, tar entries and gzip header use
fixed timestamps. Gzip omits the output path. Compare bytes on
the same locked assembly toolchain. A different native file or
compression library can change the archive. Only a match with
committed application, operator, packager, demo inputs, templates,
library layout and renderer files can use `candidate: false`. The
Git index and disk must both agree with the named tree. Run from
that same checkout with its own application and renderers. Assembly
inputs are checked before and after rendering, but the original
renderer sources and templates stay outside the kit. An unpublished
acceptance candidate records the base commit and the digests of
the included files. A candidate still requires tracked inputs.

### Local installation and deployment checks

Run `python3 -B -m scripts.release` from the verified kit on Linux.
Use the optional global flag `--sudo` for noninteractive Docker
access. Every action targets the local Unix socket. Use absolute
paths in a private directory outside the kit. The CLI never evaluates
a shell environment file. Use `build --wheelhouse DIR --output FILE
--repeat` to require two identical image IDs, layer sequences and
installed software records, with independent temporary tags.
Keep the resulting `busconfig-build-v1` JSON with the exact kit.
Omitting `--repeat` gives a diagnostic build only. Before
installation, require an integer build count of two. Recheck
the ordered layers on the local engine together with the
installed software and kit hashes. The worker interruption drill
also builds twice. Stopping a site never depends on a build
receipt passing a new installation check.
Export the frozen production lock without the project. Install
only the verified binary wheels with the pinned base Python's
isolated pip, hash checking enabled and compilation disabled.
Run offline frozen synchronization without installing the project,
build the application wheel, install it without dependencies and
check the installed environment. Preserve the RECORD files.

Use `create --state DIR --purpose active --build FILE --port PORT`
once. The directory must be new. Retain the state directory, private
credentials, database volume and artifact volume. A `recovery`
instance omits migrations. It cannot serve the application before
successful recovery. `up`, `stop`, `health`, `monitor` and `smoke`
all take `--state DIR`. Stop keeps persistent data. It requests
up to 60 seconds for each present service and checks the original
container ID for a zero exit, no OOM kill and no running replacement.
An absent service in a partially installed project can be skipped.
A failed stop can leave subsequent services running.

Under the instance lock, `up` first compares active project members,
private network participants and users of each persistent volume
with the normal service IDs. An unfinished one-off, foreign user
or ambiguous identity blocks the start. This guards against a
maintenance task left behind by a terminated host command. Exclusive
operator access is still required. A successful `up` checks the
mounted volume, loopback-only API mapping and
authenticated responses. The default configuration disables the
model. `up --local-model` pins the optional local endpoint at
127.0.0.1:18193 inside each service's own network namespace.
No model, model port, host bridge to a provider or credentials for
inference are supplied. Start again without the flag to switch back.

`smoke --output DIR` creates a new directory and verifies the
download as the operator. Ordinary demo mode checks the live
API and worker configuration via their settings loaders before
creating the destination or starting the client. Both must have
model access disabled. `--previous FILE` selects reproduction of
an existing approval and never starts inference.
`monitor --run-id RUN-ID` reads durable state in the worker container.
The separate `scripts.rehearsal` command owns only new temporary
instances. It checks the generated credentials against the reports.
Only after tearing down the project and confirming its resources
are gone may it retire those generated files. If one teardown
fails, the rehearsal still checks and retires other verified
targets independently and withholds the successful receipt.

### Optional worker interruption exercise

Use `python3 -B -m scripts.drill_worker` on the operator host.
It accepts a wheel directory, a new output directory and the
private model socket. It creates its own installation and refuses
an existing output directory. Run it only with a dedicated local
model process that can be stopped at the prompt. Keep the provider
on loopback. The temporary relay holds a real reply in memory
while the driver cancels a run, interrupts the worker or verifies
a file not yet attached to the database. The receipt identifies
the attempt and provider usage separately from its business
outcome. An abandoned object has no database attachment. An
expired attempt cannot publish its output. Reclaimed attempts
keep the input hash and take a new attempt identity. For both
interrupted attempts the successful retry must record
`model_error_code=MODEL_UNAVAILABLE` and exactly one new review
revision. A different model failure cannot prove this outage. A late
reply after cancellation increments the stale counter. The
prior working pointer and revision list must remain unchanged.

The counter also advances for discarded failures. Require cancellation
of the same active ASSESS attempt before its lease expires, zero
stale results at cancellation and no matching worker result before
releasing the reply. Read only the disposable worker's last 16 stdout
lines. Exactly one matching cancelled assessment must carry the
verified `model_sample`. For an interrupted checkpoint write, validate
the new object's attempt binding with the active row locked and use
its sample. For a worker killed during the request, the sample is
null. The provider can still finish that request.

Only `during_request` has a non-null `request_window`. Record
`submit_to_exit_seconds` from just before the run POST through
inspection of exit 137 on the disposable worker. This includes
ingestion, preflight and process control. It bounds the time the
client spent on the call. Use the previous verified cancellation
sample's `timeout_seconds` only with the same model profile and a
different attempt. The profile covers the client's timeout. Check
that the interval is positive and strictly below that deadline,
that the relay is still holding the response and that no ASSESS
result for the run appears in the stopped worker's log. Otherwise
the interruption phase is uncertain. Withhold the receipt.

For delivered responses the relay must finish its write within
30 seconds of dispatch.
A worker sample must independently match the attempt, profile, both
positive provider token counts and a received-response verdict.
Client elapsed time must be positive and strictly below the configured
deadline, at most 30 seconds. An invalid proposal can prove delivery.
A timeout, transport error or missing diagnostic cannot. Keep the
sample in the exercise receipt without copying logs or model text.

For the outage check, keep a new worker relay attached. The
monitor must first verify the pinned model name through that
relay. At the prompt the operator has 240 seconds to stop the
dedicated process, verify exit on the workstation and use the
[one-time confirmation](../operations/runbook.md#optional-real-worker-interruption).
Use the operator's own new, single-link, 0600 regular file.
Three spaced probes must each connect to the same private forward
and observe closure without receiving a single response byte.
A partial status line or interim HTTP reply counts as a response.
The probe inspects the first byte without saving its contents.
Require a
healthy application, the approved revision and the same workbook
between the second and third probes. A timeout, a missing or changed
socket, any HTTP response after confirmation, or an invalid marker
withholds the successful receipt. The VM reports the operator
attestation separately from its transport observations. It cannot
determine why the far end closed.

### Recovery inventory

`busconfig.operations.inventory.inventory(db, root)` reads the
existing object store under a caller-held maintenance window.
It returns private JSON for every order and input generation,
compiled release and knowledge import, revision, approval, run
and export. It compares both identity projections, replays the
events against the stored pointers and checks the bindings of
successful checkpoints even on failed or cancelled workflows.
Workbook verification uses the stored manifest for the original
scope. A later approval does not replace an earlier signature.
The sorted `referenced_objects` list includes only objects traced
to the stored inputs and outputs. A compiled snapshot installed
without native intake has no native intake receipt. Never infer
one from a matching blob. Failure raises `INVENTORY_MISMATCH`
without the offending data. Include the physical file directory
and all database rows separately.

#### Review continuity and interrupted runs

For a linked CLARIFY event, read the evidence of the current
parent. Recover the recorded fact, demand or verification from
the command, including its author, basis, assertions, owner and
the original check where applicable. Relink with that generation's
policy and registry. Compare the complete typed input with the
stored next generation, even if there is no REVIEW child yet.
Require a corresponding REVIEW to preserve the request and the
knowledge snapshot. A replacement or clear must describe the actual
previous selection. A gap confirmation must match the original
search. Keep all active answers and invalidate the superseded
parts of the review. These checks grant no new authority.

For a worker retry, verify which choices and gaps could have
survived from the parent in the same input generation. Check
INGEST → ASSESS → PLAN → VALIDATE in order up to the last
successful stage. For ASSESS, bind both search passes to their
recorded limits along with the index and scoring versions.
The original `workflow-v1` format omitted those four settings.
Check its retained evidence across stages without assigning
values to missing execution settings. Require the original
policy, preparation, budget, order and knowledge bindings even
if the workflow subsequently failed or was cancelled.

Verify the answer against the conditions and demand state of
the parent. When a correction gives a missing native field a
different effective ID, later edits must target that effective
ID. Keep the original assertion IDs and source field. For
example, after filling the blank `Socket`, retain that blank
and submit subsequent changes against `socket`. A manual result must refer to a scoped, unresolved
behavior check with confirmed requirement evidence and no
disqualifying parent failure. Do not reparse a historical
document using a different current reader to grant authority.

If the ASSESS result includes bound comparison advice, verify
that binding using the original successful attempt, even if a
later stage never finished. A shared model profile alone cannot
identify the attempt. Binding and telemetry arrived together
during `workflow-v2`. The original v1 and early v2 format may
lack both. The private lease and binding stay out of the
inventory. No model is called.

#### Historical originals and pre-ledger sources

An old approval can remain part of the audit history after a
manual evidence conflict has removed its current authority.
For a READY attachment the inventory resolves the original
revision, typed report, selection rows and any signature event.
It matches the content-addressed destination and actual bytes to
a stored receipt for the same scope. It then reconstructs the
**recorded** writer version, including local and connected check
bindings, compares all bytes and reopens the workbook. The file
can preserve what an earlier writer printed about a verification
that is no longer acceptable. This check can neither issue a
workbook nor validate that verification for a new action.
The normal verifier, renderers and current-approval rules still
apply their independent manual evidence checks.

A native `linked_order_v1` snapshot requires its typed context.
Pre-ledger metadata can contain a field named `baselines` with
another meaning. Preserve that metadata through the snapshot
digest. Follow well-formed snapshots and every complete source
identity recognized by migration 003, including a document in a
mixed metadata list. For pre-ledger records, match the original
JSON text projection used by migration 003. SQL null cannot
match a text identifier. Keep unrelated fields in the snapshot
hash and check the declared document fields and bytes separately.
Do not claim incomplete metadata as a file.
Missing or damaged referenced bytes still fail the inventory.

### Interrupted object publication

In the Linux profile, the artifact volume must support
`O_TMPFILE`, same-directory hard links from the process's
`/proc/self/fd`, and directory synchronization. A parser uses
private temporary directories on the container's separate
`/tmp` filesystem. A writer fills an unnamed inode, flushes and
syncs it, rereads its hash, then links it to the final digest.
It syncs the directory and checks the winner's content, including
when a concurrent writer already published it. The losing writer
cannot replace the winner. No named temporary object survives a
pre-publication process kill in this profile. A kill after linking
can leave a complete unattached object, which is preserved on
backup. Host power loss remains untested.

Development systems without Linux anonymous file publication use
a named temporary file and support normal exception cleanup only.
On any platform, capture still refuses extra files, old temporary
directories and multiple links. Never guess which files to delete.

### Locked storage boundary

Stop admission and drain workflows and exports before taking the
table locks. `locked_snapshot` requires the installed migration
chain, all 21 tables and two sequences. It refuses pending work
or any unfinished workflow attempt. The stored validation queue
is part of the snapshot. It does not hold worker leases.
The maintenance client exports the transaction snapshot and
holds SHARE locks through readback. Every table has a row count
and SHA-256 of the sorted fixed-width row digests. These are
storage comparisons on this PostgreSQL version. They confer no
domain authority. Compare both last value and initial-call state
for each sequence. Sequences require an idle database even when
tables are locked.

Inventory uses the [installed knowledge check](#installed-knowledge-across-upgrades)
for every release, including unused releases. It still checks native
web release objects, decision proofs, approvals and export bytes.
Installation history grants no permission to skip a missing object.

The volume must contain only `objects/`. Each name is the raw
SHA-256 of one regular single-link file up to the existing object
limit. Reject surprises, including unfinished writes and links.
Copy every object, reopen the new copy, and compare byte counts
and digests independently of the business references. Import
requires an empty dedicated database and empty volume. Never
initialize either by deleting existing data.

### Maintenance image commands

Use `busconfig backup --output /transfer/archive` and
`busconfig restore --input /transfer/archive --target-env
/run/maintenance.json` only through the isolated maintenance
service with the model disabled. The JSON directive identifies
the operation, immutable target installation, purpose, build
commit, input hash, candidate flag and image. It never contains
a database URL. Backup uses the fixed read-only control mount
`/run/maintenance.json`. Restore requires the independent
64-hex manifest digest, a different installation and purpose
`recovery`. A backup of an already restored installation
requires a new destination.

The private `busconfig-backup-v1` directory contains just
`database.dump`, `files/objects/` and `manifest.json`.
Keep the kit, build receipt and digest independently. Reuse the
exact kit since the pin includes the rendered demo inputs.
The PostgreSQL 16 custom archive excludes identities and grants
for database administration. Application roles come from the
fresh, marked installation. The inventory includes the migration
checksums and schema definition hash, every row digest grouped
by table, sequences, domain evidence, object lengths by digest
and archive checksum. The manifest limit is 128 MiB. The CLI
returns aggregate counts and hashes only. Invalid profiles or
directives return 2. A failed operation returns 3 and a fixed
diagnostic. Reject unrecognized
files, mismatched proofs and populated targets. Reopen and
recheck the dump immediately before single-transaction import.
Do not activate a project until all post-import comparisons pass.
An interrupted attempt can leave private files or a loaded
database offline. Use a new target for the next attempt.

### Normal stop and unexpected loss

In continuous CLI mode SIGTERM requests an exit after the current
worker step. The handler only sets a flag. The usual transaction
and lease checks still determine whether publication succeeds.
Never treat a stop request as queue completion. Stop API admission
and wait until both queues have zero queued and zero running jobs
before requesting this stop for backup. A forced termination or
an expired lease still needs ordinary recovery. A pending SIGTERM
does not mask a connection failure. If the worker exits 3, the
operator's `stop` command fails and does not proceed to stop
PostgreSQL. The single-step and drain commands retain their exit
semantics.

### Operator backup and recovery

From the verified kit run `python3 -B -m scripts.backup --state
ACTIVE --output NEW` or `python3 -B -m scripts.restore --state
RECOVERY --input NEW --manifest-sha256 PIN`. Add `--sudo`
for the same noninteractive local Docker access used at install.
Use separate absolute paths. The host commands take the instance
lock, verify the kit and build receipt, and invoke the maintenance
entry point from that image with no model access.

Backup needs an initialized healthy project. It stops the API
first, waits up to ten minutes for both queues and requests a
normal worker stop. The last poll and service shutdown can take
additional time. Require successful exits, the dedicated volumes
and the database alone on the private network. After validating
the archive, persist `NEW/receipt.json`. Only then restart the
prior application profile. Record the full `manifest_sha256`
independently. Retain the complete `NEW` directory. Its owner
is the operator, mode 0700. On the same Linux filesystem,
`transfer/` shares the operator group with the one-shot service.
The service stays UID 10001. Keep the outer directory private.

For an independent recovery copy, `scripts.restore.stage_backup`
takes the saved directory and a new separate directory, both
absolute paths. The saved directory must belong to the operator
with mode 0700. The helper accepts only the backup layout, refuses
redirects and multiple links, and makes new files. It sets 0700
on the new enclosing directory, 0600 on its operator receipt and
0750/0640 on directories/files inside the transfer tree, including
`transfer/` itself. The operator's effective group is added to the
read-only maintenance mount's process. No original permission
changes. Staging does not establish authenticity. Restore still
requires the independent pin and checks every object and the dump.

For recovery, first create a separate instance with purpose
`recovery` using the same build. A changed manifest, an active
installation, a previous import or an attached writer prevents
recovery. Mount the backup read-only. Save `restored.json` and
only then `ready.json` after complete readback. Start with the
model disabled and require authenticated health. If capture
aborts after shutdown, inspect the failure and start the
original project explicitly when safe. If recovery fails, keep
the replacement offline. Check for a completed restore receipt
before diagnosing a subsequent service startup failure.

### Rehearsal and recovery proof

From the verified kit, `python3 -B -m scripts.rehearsal
--wheelhouse WHEELS --output NEW` accepts a new private
directory only. Add `--sudo` when needed. It creates and
owns four disposable installations and removes their containers,
volumes and credentials. It does not attach to an existing
instance. Retain the resulting archive privately. Distribute
only inspected synthetic evidence. `rehearsal.json` records
the build, restart, model outage, live observations, negative
controls and recovery. Failed checks prevent a success receipt.

Compare current and superseded approvals through the API.
Recover the original workbook and manifest unchanged. Require
a new export job with the same revision, validation, approval,
source and knowledge hashes. Compare typed cells on every sheet
and both manifests against their own bytes. A replay may change
its file hash. The source instance keeps its original exports.
Time fresh creation through readiness and through checked
reproduction, excluding cold builds and refusal controls.

## T15 · Offline evaluation

The independent [protocol](../evaluation-protocol.md) and frozen inventories
live outside the application. A case carries one order ID, family,
whole acceptable plan maps, the demand partition and evidence relationships.
The observer supplies individual decision rows before any collapsing into
a map, complete catalog assessments, retrieved revisions, scoped locations,
accepted links, residuals, scoped issue codes with severity and targets,
required checks, active dependencies and actual eligibility. A checked
candidate list cannot replace discovery evidence. Every accepted component
link needs two observed current endpoints. Population summaries require
the complete expected case list, including failed runs. The evaluator does
not grant approval. Counts are integer numerator and denominator pairs.
Missing human measurements are null. An operational scenario receipt
requires all phases of each pinned node and the successful process exit.
Changing a frozen reference or split is a new experiment version.

For the committed v0.1 study, run `python -m scripts.check_artifacts`
from the locked project environment. The command binds the
[final receipt file](../../evals/reports/v0.1/receipts.json) and the
advice acquisition commit independently. It also checks the
[report](../../evals/reports/release-v0.1.md) against its rendering.
The three population commands use recorded evidence when the
archives exist. A missing or damaged file invalidates verification.
Never remove a test directory or test seal to obtain a fresh score.
Later changes need their own build identity and must disclose any
use of these orders, even if that earlier measurement failed.

The standalone report binds the current protocol, decision,
manifests and advisory summary to the same receipt file. Compare
digests before decoding, including the summary and case files in
each manifest and the required test evidence in the protocol.
Compare the entire control set and lock with the first registration.
Show both runtime digests. The report checks its own inputs. The
full archive check separately binds the receipt root and reconciles
raw observations against the measured outcomes.

A finished search may still produce a blocked or incomplete draft.
Show search completion, approval readiness and whole-order credit
separately. The readiness fraction covers reference-disqualified
orders only. List any failed dependency and readiness checks outside
that denominator too. Partition advice opportunities by no packet,
preflight rejection, blocked client attempt and actual dispatch.
A dispatched timeout counts once, among sent requests.

Measurement version 2 binds the original registration, receipts
and both earlier manifests in `first_attempt`. Check the complete
[earlier inventory](../evaluation-protocol.md#measurement-history-and-reuse).
Absent `required_issues` means no additional paper codes for the
replay diagnostics. It never waives the per-function issue test.

A direct mismatch names an instance through its source fact. On a
checked revision, reconcile the exact field and citations with any
allocated value. A different allocation requires an unknown result
for a conflicting operand. Without another proven required failure
that exclusion contributes its owner to the preparation stop. Include
any unresolved retrieval in the same issue. Count only revisions
actually assessed in the fixed replay.

For the corrected application, `ALLOCATION_FIELD_CONFLICT`
must describe a checked native value and the unique different
value assigned to the same field. The observation reader verifies
the order of the messages, the complete evidence set and the
questions on the unresolved participants. This extra blocker does
not by itself imply a preparation stop. Only the archived first
runtime lacks the new findings. The comparison binds the runtime
digest to the software record before interpreting the issues.

An offline audit arm also carries `native_receipts` from the unlinked
input documents. Each normalization arm binds its own interpretation to
that common digest. Verify the retained spans, native references, unresolved
items and unique requirements before counting them. The disabled control
removes only the registered Mica vocabulary. Source material and ordinary
controlled statements stay in scope. This observer-only contract is
separate from the application API and from the historical M1 smoke report.

The evaluator requires recorded comparison operands, revision definitions
and search priorities. A digest alone can establish the identity of a
record without establishing the validity of what was measured. See
[measurement checks](../evaluation-protocol.md#what-an-observation-must-establish).

Each observation carries an exact `components` map. Its `package`,
`link_policy`, `source_actions` and `domain_evidence` identify the
available checks. The report version names only the applicable ones.
For Mica development captures require the current package vector.
Pin v0.1 readback to its historical controls by verifying the stored
manifest digest first. Fail on interchange in either direction.
Verify the link field against the original context, including repeated
outputs and resets, extended source fields, scope and negative claims.
For a versioned report, hash the candidate, behavior and composition
versions followed by each applicable policy in action, link and domain
order. Use the base validator alone when no policy applies. Rebuild
the report identity and verify the actual checks and issues.

A recorded composition refusal must match its original request,
eligible template, negative claims, scope and interface. A
preparation conflict precedes the first search node. An active
rule's contradiction of a signed exclusion keeps both sets of
citations. Reconcile rule-domain failures separately.

Each order's measurement pins include `cells` with typed and displayed
digests and `sources` with original roles, versions and decision tables.
The table records use ordered rows and preserve the parent metadata.
Read the original files before examining application output. A revised
parser report cannot change the identity or type of an input.
See the [frozen profile and search bounds](../evaluation-protocol.md#what-an-observation-must-establish).

The first automatic revision has no parent or human edit. The recorded
preference must match the selected member of that function's actual
assessed set. Check potential dependency packets even when no active
edge results. A participant's local contribution, a connected trace
and a physical identity link are separate observations. Every required
field retains its comparison, requirement references and actual typed
operands. Missing or ill-typed operands cannot become proven failures.

The comparison receipt binds each native clause and any resulting
requirement to one exact primary field and span. Measured v1 identity
pairs name both rows, the applicable alias or endpoint, the current
cell references and the original unreviewed state. An uncovered
requirement cites its original assertions. A failed family cites its
obligations and every failed or unknown check. Rejected search paths
retain ordered choices, reasons and affected functions. The measured
node count includes the empty prefix when search starts.

An accepted structural match must survive all current alternatives
within the group. A contested match has method
`COMPETING_IDENTITY_SCOPE` and both rows' evidence. The rule
`FOLLOW.1` has scope `mica`. Its unresolved guard cites the rule
source, without a projected operand if two subjects supply the field.
A `CALL-EDGE` conflict has order scope and cites both chosen revisions
and both port definitions. Record every reason when a prefix has both
failures. Only catalog function IDs go in `affected_functions`.

Validate instance ownership on singleton rows and after grouping.
Match signed schedule citations in pairs on each native trim row.
Each unsettled assessment must retain its own complete blocker evidence.
For the frozen Mica catalog, only the registered exact field comparison
with typed, confirmed and fully cited values can exclude a candidate.
Keep any later engineering failure at its own stage. Record every open
comparison and keep identical contexts consistent across arms.
Derive complete demand support from the current native rows, including
the owner, signed policy and original evidence. Reject missing,
extra and foreign support. Reconcile every packet's issues, pending
questions and signal scope before crediting a candidate. Reconstruct
each native dispute and its exact citations. Check the order,
preparation, plan and report for missing, extra or retargeted disputes.
A raw input blocker must come from the original interpretation.
Bind the full set of original questions and residual demands to
their native clauses, function, reason and text. For the four
registered layouts, require a complete parse and the full original
column and cell map. Derive the header from each original's first
data row. Verify both vocabulary controls against the same receipt.
A submitted table's blocker stays separate from the parser output.

For automatic discovery and its paired controls, verify the additions
to the ordinary validation report after checking the plan. Derive
each issue ID from its code, snapshot, target and original references.
Account for unresolved applicability, uncovered requirements, residual
clauses, incomplete preparation and search, and missing participants.
An incomplete joint trace cannot cite an unchecked interface. A
mismatch with the measured snapshot, assessments, candidate eligibility,
dependencies or coverage invalidates the comparison, including a
comparison that was already blocked. Only the deliberate removal
control expects a separate `COVERAGE_REPLAY_MISMATCH` report.
That discrepancy prevents the final independent search. An
otherwise valid report's sole verification timeout stays on
the original. All earlier blockers must survive the control.
For an exhausted selection, preserve its blocking issue ID, scope
and empty references. The planner records
`The search limit was reached. Preference optimality is unproven.`
and the validator records `Exhausted selection budget.` for that ID.
The planner checks its deadline before the root visit. Zero visits
are possible at that point. Count the result and fail the gate.
A branch can leave a `DEPENDENCY_CONFLICT` in the plan and report
when there is no feasible witness. Rebuild the set from the visited
prefixes. For a rule with no compatible revision use the rule scope
and the SHA-256 key over the canonical array of code, scope, owner
and sorted distinct evidence IDs. Include the active rule rows, fact
assertions and `RULE-FACT` IDs, plus every proven failing check on
that owner and its evidence. An explicit exclusion conflicting with
a demand uses the order snapshot, the order issue ID and that owner
as evidence. Reject a substitution even if the code and target agree.
Require exact new issues at preparation, selection and validation.
Derive preparation stops from unresolved retrieval or a fixed pool.
During selection check empty families against all failed and unknown
checks and requirement IDs, outstanding device applicability against
the instance IDs, and ties against all checked revisions of each
disputed function. Only an exhausted planner can add a selection
timeout, once and without evidence IDs. Independent verification may
add only its own timeout on an otherwise clean report. Require a
canonical message as well as the ID, scope, target, severity and proof.
The coverage removal control requires exactly one additional
`COVERAGE_REPLAY_MISMATCH` when verified claims were removed.
Compare its entire record, including the canonical message. Reject
unknown fields and preserve unrelated blockers on that order.

Measured input, application, process and interpretation intervals are
positive integer nanoseconds. The input, application and both sequential
interpretations must fit within the enclosing audit process. The
ordinary run has no interpretation controls.

Only the audit capture includes `normalization`, `native_receipts`
and `order_check`. A comparison packet with no recorded attempt
requires the same preflight failure when preparing its model frame
offline. An absent packet requires `NO_COMPARISON`.

The unique ascending candidate order also fixes the optional advisory
target. `confirmed` counts sent attempts with positive provider input
and output and a non-transport outcome. `valid` separately counts
usable proposals. The two counts can differ even with complete usage.

The separate advice run retains a synced journal and replaces only its
own partial compressed observations. A prior attempt directory stays
immutable on restart. Before writing the summary, reopen the
compressed record and check its exact canonical content against
every captured result. Check the journal against this persisted
copy. Limit compressed and decompressed observations to 64 MiB
each. Only complete advice records enter the summary.

The deterministic comparison also bounds each compressed and
uncompressed observation at 64 MiB. Read it back before grading.
The manifest keeps per-order measurement errors. A failed check
of the completed journal or the saved case files records
`publication_error` and leaves the gate false. Neither failure
can produce passing summaries.
