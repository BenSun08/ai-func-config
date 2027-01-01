# T07 retrieval baseline

T07 operates on a T06 linked order and a pinned T05 knowledge snapshot.
Pass a snapshot loaded with `load_published_snapshot` and an independently
pinned ID in production. Retrieval applies the T05 release validation to
compiled snapshots. Small in-memory `KnowledgeSnapshot` values can express
synthetic memberships without compiled source materials.

## Discovery and order evidence

`discover_candidates(order, knowledge, policy=..., row_limit=20)` supports
the three T07 controls below and the [native catalog scan](#native-catalog-scan).

| Policy | Query behavior |
| --- | --- |
| `function` | Default. Use required or scoped catalog mappings from the linked order and enumerate their full released families. Retain the root inventory and residual demand references. |
| `row` | Query each substantive current native row or scoped clause. Retain zero-hit dispositions, fixed shortlists and competing link IDs. Expand each resolved family independently of the shortlist. |
| `hybrid` | Run catalog coverage and add row queries for residual demand, competing links, or unresolved mapping. Union the leads. An unresolved query uses 20 lexical results and broadens once up to 100 revisions by default. |

The index uses exact revision and function IDs, catalog headings, effective
configuration text, reviewed attributes and their evidence hints. Reviewed
order aliases and structural identity arrive through T06 links. The broader
pass also looks for parts of compound tokens. Token overlap and revision ID
provide a reproducible display order. A tentative hit carries its owning
function but cannot resolve a mapping or a competing device link.

The trace records each query's source document, scoped native blocks, clauses,
cell locators, and matched clause-to-revision links. It includes pass sizes,
cutoffs, hit counts and raw and expanded revision IDs. The raw IDs describe
row hits, while function leads are recorded as function IDs. When native rows
are reordered, their cell locators and source IDs change. The ranked revisions
and scores are stable for the same observations and policy.

A native function label can contradict a current declaration even
when a separate Function ID is missing or unknown. Keep both claims
visible. Compare both catalog families without assigning the row to
either family. Suppress exact-owner matches and keep an unresolved
row query in hybrid discovery. A literal unknown marker does not
supply a function ID. A label without a competing claim does not
create a dispute.

The row stays unresolved if one owner is outside the catalog.
Retain the residual query for a declaration outside it. This
affects which rows can be scored and which families are prepared.
The numeric weights and the frozen M1 baseline stay unchanged.

On custom schedules a declaration beside a SET clause can
establish a demand while the fact still lacks an owner.
The fact stays unresolved in all three preparations. Its
row gets no exact-owner match and the observation scores
zero. In hybrid discovery the open mapping triggers the
wider search. An independently assigned fact retains its
own score even when both observations name the same field.

`build_order_evidence(order, Function(function_id=...), knowledge)` projects
the requirements, facts, links, source versions and excerpt spans for that
assessment. Contrary evidence is scoped to the conflicting assertion or
clause when available. Competing identities remain unresolved. Historical and
planned observations remain reference excerpts. Questions identify missing
reviewed fields and unresolved current evidence. Native endpoints and signal
identifiers are retained as facts. Directional signal bindings require explicit
engineering evidence about roles and endpoints.

## Comparison and dependency preparation

`retrieve_candidates(context, knowledge)` accounts for every eligible revision
of a known family. The only implemented hard prefilter is a typed, unitless
exact mismatch for a reviewed required configuration attribute with
unambiguous current evidence. Missing or provisional data and unsupported
comparators leave the candidate available with open-comparison metadata.
An uncertain cross-function search returns tentative candidates or
`NO_MATCH_FOUND`, with scope and budget details. Establishing a library gap
requires resolved requirements, verified mapping, complete relevant search and
human confirmation.

`build_comparison_packet(context, candidates, checks)` includes the effective
configuration body and its native function and configuration headings,
reviewed rule revisions with exceptions and effective dates, and relevant
composition templates with their authored obligations. `differences` exposes
the supplied deterministic check rows, including comparator versions,
evidence IDs, and operands when the checker supplies them. The packet checks
that the retrieval and check records bind to the same context hash and that
cited evidence is in scope. T08/T09 supply engineering checks and allocate
actual order requirements to reviewed template obligations.

`expand_frontier(order, knowledge, trace, limit=500)` visits potential
dependency and composition participants reached from retained revisions. It
also exposes dependency edges from tentative leads without promoting those
leads into confirmed mappings. The limit counts function contexts. Within a
visited known context the complete family is still enumerated. The result
carries pending functions, missing functions or knowledge records, and search
completeness. It evaluates no branch and makes no selection. A search-pass
limit applies to the shortlist or materialized revision scope. Building
postings and ranking their matches are local index work outside that limit.

The trace has signed contributions for later offline replay. An exact typed
match is +1 and a comparable mismatch is −1. Missing, conflicting,
inapplicable, display-only and unsupported observations contribute zero with
a reason. A linked observation contributes once per attribute and typed value.
Identical unlinked scoped rows share a conservative scoring bucket. Their
source IDs stay distinct and their device identities remain unresolved. Scores
do not drive candidate checks or planning. The baseline covers exact scalar
values without unit conversion. Structured/behavioral checks belong to T08,
the first paired pipeline smoke to T09.3, and policy adoption to T15.

## Synthetic trace

The local smoke used the released Mica example and a generated XLSX with one
explicit `F-CALL` demand, one unmapped `SEND.1` mention and one unmapped
no-hit mention. The first-pass row limit was one.

| Policy | Queries | Zero-hit rows | Raw revisions | After family expansion |
| --- | ---: | ---: | --- | --- |
| `function` | 0 | 0 | — | `SEND.1`, `STORE.1` |
| `row` | 3 | 1 | `SEND.1` | `SEND.1`, `STORE.1` |
| `hybrid` | 2 | 1 | `SEND.1` | `SEND.1`, `STORE.1` |

The packet contained both call revisions. At a frontier limit of one function,
`F-LAMP` stayed pending and completeness was false. The named unit suite
exercises the same boundaries, opposing current source clauses, three copies
of one observation, 112 known alternatives, and a 120-revision uncertain
search. Run `uv run pytest tests/unit/test_retrieval.py -q`.

## T07 review amendments

The catalog used during interpretation must agree with the pinned inventory.
A named residual function receives one aggregated lexical search with the
20/100 limits under function and hybrid policies. Its search is recorded in
`explorations`, separate from individual row queries. Unnamed residuals stay
visible in the demand inventory. Row and hybrid modes retain individual hits.
The frontier verifies every trace against its inputs. Raw shortlist truncation
is recorded even for a fully enumerated known family. It blocks preparation
when the mapping remains uncertain.

Each device has its own missing fields. Ambiguous joins, link limits and
incomplete parsing cannot justify an exclusion. Historical columns cannot add
score and unrelated functions do not share signed contributions. An order
block can show multiple functions' text while its individual requirements
are scoped to their owners. The shared effective paragraphs between the
function heading and first revision are indexed and retained in
`CandidateSource.function_preamble`. The presence of a paragraph only proves
its source, not automatic verification of its business meaning.

Direct projection and discovery require a linked order with its T06 context
and alias registry. Reinterpret legacy archives before retrieval. The typed
scalar comparator is unchanged. Scoring policy `typed-exact-v2` aggregates
the set of signs for each revision and observation lineage. Zero is neutral,
duplicate signs count once and opposite signs cancel. Use `score_row_hits`
on the preserved queries to replay the result. A v1 trace can be read but
must be regenerated to support v2 frontier expansion.

## T09 preparation

The [assessment contract](contracts.md#assessmentpreparation-v1) connects
the T07 frontier to T08 checks. The public T07 diagnostic identifies empty
retained sets. The preparation step distinguishes fully tested exclusions
from a missing family. Additional roots expose possible rule-driven demand
even without an order row. Template participants are pulled into the
frontier. Only an applicable, uniquely matched template receives actual
allocations. Local traces for the connected Mica request carry the reviewed
lamp input and latched mode plus native interface references. Preparation
never promotes a raw row lead or score into a demand or a choice.

## Native catalog scan

Calibrated desktop orders pin `catalog-v1` and `catalog-lexical-v1`.
The three T07 strategies above remain available on the same linked order
and release. Use `run_pipeline(order, knowledge, policy=..., row_limit=1)`
to compare them with identical preparation and search budgets. The service
and standard desktop inputs still default to `function`.

1. `DiscoveryTrace.families` registers every function, all its revision
   IDs and the required and varying comparison fields. Two references to
   the same typed value do not make it a difference. The linked order
   retains its independent root assessment and original evidence.
2. Search current scoped rows and effective catalog headings, parent text,
   descriptions and fields. Reviewed aliases and device links come from
   the order. The in-memory scan uses case-folded words and identifiers,
   normalized Chinese text, two- and three-character heading fragments
   and three-character fragments in longer prose. A quantity alone cannot
   match a chapter number. Direction, message role, flags and quantities
   stay with their device. The same words in a request remain searchable.
   An unassigned clause may match an intact reviewed text value
   of at least two characters specific to one family. For a compound
   value such as `double flash`, both words must appear together in one
   clause. An isolated word, a partial identifier or the field name
   alone does not qualify. A setting must match the stated field and
   value in the same clause. Check each statement separately, even
   when a cell also contains a request for a different feature. A separator
   inside a reviewed value, quoted string or multiline array belongs
   to that setting. A shared value preserves this boundary without
   identifying a family. An unread setting stays unresolved.
   A visible unparsed request or disputed declaration may supply a
   lead. Its intact clause remains unresolved. Hidden, deleted, historical,
   planned and formula content cannot supply current matches.
3. `matched_function_ids` records the owners before applying the display
   limit. `raw_revision_ids` and `queries` show the ranked shortlist.
   Each hit gives up to four matching examples of at most 128 characters
   and flags further or longer matches with `matches_truncated`. Inspect
   the original referenced clauses for scope, numbers and negation.
   Shortlist incompleteness remains visible in the search passes.
4. `reach` distinguishes demand, observation, potential rule demand,
   active hint, lexical lead, dependency, exclusion and silence. A rule or
   dependency can still reach an excluded group to check a conflict.
   Every reached family expands in full. A tentative lead supplies no
   demand, even for a singleton. Check `preparation.packets` for actual
   comparisons. The function budget can leave whole groups pending.
   A pending group prevents complete selection and approval.
5. `unmatched` preserves each residual demand with its source span,
   original code and the function leads of that clause alone. An open
   mapping has `UNRESOLVED_MAPPING`. A searched clause with no lead has
   `NO_MATCH_FOUND`. A clause without searchable current evidence has
   `UNVERIFIED_SOURCE`. None establishes a confirmed library gap.

Run `uv run --frozen pytest -q tests/unit/test_catalog_retrieval.py tests/desktop/test_native_orders.py`.
The controls include a last-ranked winner, a silent singleton, a signed
exclusion, a lead below the first 100 hits and a negated Word heading
match beside hidden, historical and unresolved content.
