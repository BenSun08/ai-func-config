# Controlled order language

T06 reads parsed order documents and an order context. Supply the order snapshot
ID, registered order-side signal IDs, exact baseline snapshots available to
the run, and function IDs from the caller's pinned catalog. Only linking and
demand classification consult the function inventory. Behavior extraction uses
the native source and signal vocabulary.

## Registry `order-language-v1`

Use one complete clause per nonblank line in a prose cell. Within a line,
spaces and case in keywords follow the forms below. Unsupported prose stays
in the ledger with its exact text and a blocking `UNPARSED_REQUIREMENT`.

| Template | English | Chinese |
| --- | --- | --- |
| `function-demand-v1` | `FUNCTION F-LAMP REQUIRED` or `FUNCTION F-LAMP ABSENT` | `功能 F-LAMP 必需` or `功能 F-LAMP 缺席` |
| `property-v1` | `SET lens = lilac` | `设置 lens = lilac` |
| `baseline-v1` | `BASELINE MICA-R0` | `基线 MICA-R0` |
| `behavior-v1` | `WHEN BUTTON = TRUE THEN SET LAMP = FALSE POLARITY ACTIVE_LOW AFTER 10 ms RESET WHEN ACK = TRUE` | `当 BUTTON = 真 则 设置 LAMP = 假 极性 低有效 延迟 10 毫秒 复位 当 ACK = 真` |

In a behavior clause, polarity, delay, and reset are optional in that order.
Polarity is either `ACTIVE_HIGH` or `ACTIVE_LOW` in English and `高有效` or
`低有效` in Chinese. Delays are nonnegative integers in `ms` or `s`, or
`毫秒` or `秒`. The typed delay is in milliseconds. An omitted delay stays
unspecified. A reset clause records its trigger. This grammar has no syntax for
a separate reset output assignment.

Predicates use equality against explicitly registered signals. Group them with
`ALL(a, b)`, `ANY(a, b)` and `NOT(a)`, or `全部(a, b)`, `任一(a, b)` and
`非(a)`. The registry recognizes Boolean literals `TRUE`, `FALSE`, `真` and
`假`, signed decimal integers of up to 18 digits, and unquoted identifier
tokens such as `OFF`. A Boolean false, numeric zero and the token `OFF` have
distinct values. A clause may contain up to 4,096 characters and 12 nested
predicate levels. Range or edge expressions, free-form exceptions,
multi-line continuations, and arbitrary paraphrases require review.

The ledger also records typed fields already supplied by the native XLSX
parser, including explicit missing and not-applicable states. Blank cells and
historical or planned observations retain a disposition and basis. Their
native assertions, role, location, byte hash and revision remain available.
Each prose span uses zero-based Unicode character offsets, end-exclusive,
relative to its native source block.

## Multiple actions on one device

Two clauses can have the same effect on the same output even if their
wording differs. For example, `POWER = TRUE` and `NOT(NOT(POWER = TRUE))`
have the same Boolean trigger. Opposite assignments or conflicting
explicit delays or polarities under equivalent or proven overlapping
triggers block approval with `SOURCE_CONFLICT`. Complementary triggers
remain separate. Possible overlap without a supporting domain, or an
unresolved difference in explicit resets, yields `UNVERIFIED_BEHAVIOR`.
Clarify the source and revalidate the order. Separate manual passes for
the two clauses leave this check in force. The same reset comparison
applies to identical and equivalent triggers. For example,
`BUTTON = FALSE` and `NOT(BUTTON = TRUE)` are equivalent on Boolean
inputs. Numeric zero does not establish the same fact. Two explicit
reset predicates that are false on every supported input are equivalent.
Two actions that never trigger together remain independent. This
includes identical triggers that are false throughout their supported
domain. An unsupported predicate still needs verification.

The check has a budget of 256 pairs per order. Each comparison admits
128 predicate nodes, depth 12, up to 12 Boolean signals and 4,096 rows.
A supplied domain may declare at most 64 signals, 4,096 values total and
128 evidence references. Where references are supplied they must belong
to parsed current observations for that device. A conflict, a rejected
value or an observation that disagrees with its reviewed correction
cannot justify excluding a combination of inputs. Unsupported comparisons
and budget exhaustion require review. See [the validation contract](contracts.md).

## Entity and demand scope

Use an explicit `Component ID` for a device, or a reviewed alias with an exact
layout profile, label and location. Structural pin links use the complete
`controller/connector.pin` with optional `@hardware-revision`. Structural
signal links use network, frame ID, frame format, and signal ID. Structural
matches require compatible device labels and scope. A bare pin token does
not establish an identity. Ambiguous evidence yields link alternatives and
a blocking question. Joined rows keep every assertion. Incompatible current
assertions yield a conflict rather than a preferred source.

When supplying a custom layout through Python, give each device a
text label and use the same location spelling as the reviewed alias.
For example, a Boolean false in `Location` needs a correction. It
cannot select an alias with no location. Supply every known
endpoint part. An address such as `UNKNOWN/K2.7` leaves the
device unresolved. If both `Device` and `Item` appear, the
reader checks both claims, including functions missing from the
catalog. A separate `Function ID` cannot silence either one.
On a custom profile a supplied `Current connection` needs a full
address even when a signal is present. For any supplied signal
field, provide the other three. For example, `CTRL/K.` lacks the
pin. A missing signal and a signal marked inapplicable under a
reviewed rule keep distinct cell evidence. Neither establishes
a structural link. For an unfitted device, a reviewed
`blank_inapplicable_if_false` rule can mark a pin or signal
as inapplicable and preserve a valid signed exclusion. If the
rule instead marks a location, component ID, function ID or
device label inapplicable, clarify the identity first, even
for a signed item or a reviewed alias. A blank without the
rule retains its `MISSING` assertion and source reference.
It makes no identity claim.
See [custom order ownership](contracts.md#custom-order-ownership).

Load the review records in [config/aliases.yaml](../../config/aliases.yaml) as an
`AliasRegistry`. They document fictional Mica scope. The trim policy covers
an exact profile and subject and requires the current signer and a typed
Boolean fitment value. An explicit `ABSENT` clause records a negative claim
but cannot substitute for signed Boolean false. For example, a current
`FUNCTION F-LAMP ABSENT` and `SET input = supply` on a call lamp
conflict. Check the function's other instances too. A signed false row
claims only its own device. For example, a signed `Call lamp` row
does not cover an additional logic row labelled `F-LAMP`. A statement
such as `SET Component = LAMP` in that row describes an attribute.
It cannot rename the device or override the trim schedule.
In an extended row compare a label such as `F-TAG` with the separate
Function ID cell. A value of `F-LEVEL` in that cell would dispute
both owners. Correct the workbook and submit a new generation.
These claims also prevent a rule or a
required composition from silently making that function mandatory.
An exclusion needs complete
source evidence, coverage of every observed instance of the function, and no
unresolved identity or fact conflict on those instances. Conflicting fitment
or signer evidence raises a function clarification. An unrelated incomplete
source prevents exclusion but preserves positive demand and outside-catalog
residuals. A missing mention remains undetermined. A
baseline reference links the exact supplied snapshot; inheritance requires a
separate reviewed policy. A missing baseline is blocking.

## Python entry points and JSON output

```python
from pathlib import Path

import yaml

from busconfig.domain.contracts import AliasRegistry, OrderContext
from busconfig.domain.serialization import canonical_json
from busconfig.orders.interpreter import interpret_order
from busconfig.orders.linker import replay_linked_order, resolve_links

# parsed contains ParseResult records from the pinned native order documents.
aliases = AliasRegistry.model_validate(
    yaml.safe_load(Path("config/aliases.yaml").read_text(encoding="utf-8"))
)
context = OrderContext(
    order_snapshot_id="DEMO-R1",
    catalog_function_ids=("F-LAMP", "F-TAG"),
    signal_ids=("BUTTON", "LAMP", "ACK"),
)
interpretation = interpret_order(parsed, context)
linked = resolve_links(interpretation, aliases)
path = Path("linked-order.json")
path.write_bytes(canonical_json(linked))

# Load the registry independently from the pinned, reviewed input.
verified = replay_linked_order(path.read_bytes(), aliases)
```

The linked JSON includes the clause ledger, native source records, assertions,
typed requirements, accepted/rejected/uncertain links, root demand, residual
demand, baseline pins and evidence-backed questions. The contract validates
references across these records when loading JSON. Candidate retrieval,
engineering checks and approval consume this evidence at later stages.

## Replay and compatibility

The ledger checks exact coverage of the native spans, including every
substantive line in multiline prose. Linked orders carry the reviewed
`registry` and the ordered IDs of interpretation issues (`source_issue_ids`).
These identify the original issues at the start of the issue list so derived
conflicts are never fed back as source completeness failures.

Loading a contextual `LinkedOrder` recomputes links, facts, instances,
demand, evidence, residuals, issues and questions using the retained
interpretation and registry. A mismatch fails validation. For downstream
use, call `replay_linked_order` with the independently pinned registry. This
also rejects a substituted registry and legacy context-free records.

Regenerate earlier T06 JSON lacking the registry by rerunning interpretation
and linking from pinned inputs. Older context-free records remain readable
through the domain contract. Replay checks internal consistency and registry
agreement. Authenticating original source bytes and the interpretation
itself still requires trusted inputs. Treat the embedded registry and source
text as part of the protected order artifact.

## Structured operands for T08

`SET sequence = JSON [0,2,4,6,0]` and `SET delay = JSON {"value":3,"unit":"ms"}`
use `property-json-v1`. The same grammar accepts 设置. Each complete clause
must fit the existing 4,096-character bound. Only arrays or objects can be
roots. Duplicate keys, nulls, non-finite values, lossy decimals and depth over
eight remain unparsed. The order ledger retains the entire native span.
The contents are data and cannot execute an expression or choose a comparator.

## Composition request

`COMPOSE ANNOUNCE CLAUSES emit,activate,clear DOMAIN powered INTERFACE dedicated`
matches an entire clause. Each slot uses a case-sensitive identifier. Duplicate
clauses are rejected. This records a requirement before consulting the template
catalog. It gives no authority to select a configuration. See the
[connected behavior contract](engineering-validation.md#connected-behavior).

## Mica native profile

`load_native_order(directory, knowledge)` reads one direct child of the
bundle's `orders` directory. The inventory must list every file in that
directory once. Each workbook must match its hash, role, layout and title
revision. Paths from the inventory never select files outside that directory.
`read_order_sources` accepts an explicit pinned list from a local caller.
The content identity includes the document revisions and hashes, independent
of the staging directory.

`OrderContext.language_profile = "mica-v1"` enables the exact layout and
surface forms in [mica.py](../../src/busconfig/orders/mica.py). The ordinary
controlled grammar remains available in the logic description column.
Only a full registered line may supply fields. Each projected value retains
its clause, native block and original text. The native assertion remains
available separately. These rules never read configuration descriptions.

Both Mica layouts reserve `UNKNOWN` (case insensitive) and `未知`
as scalar placeholders after trimming. A placeholder in a current
connection or a controlled assignment remains in the source and
requires clarification. It cannot name a binding or confirm a property
during review. This also applies to an output value, a condition,
a reset and any scalar inside an array or object. A JSON key is not
a value. For example, `WHEN POWER = unknown THEN SET LAMP = TRUE`
requires source clarification. A manual behavior verdict cannot
supply the trigger. Blank, Boolean false and numeric zero remain
distinct. A complete token such as `UNKNOWN-A` is a different name.

| Column or statement | Order-side meaning |
| --- | --- |
| Current connection | A named binding, or the exact reviewed call interface |
| Mechanism, Switch model | Installed mechanism and the PETAL/CREST dictionary observation. A disagreement retains both assertions. |
| Preferred lens, Socket, Reset on CLEAR | A preference value, socket identity and a typed Boolean respectively |
| Dial or Tide step | Ordered steps, awake behavior and, when explicitly present, asleep behavior |
| Beacon controls | Group of two, contact mechanism where stated, and required reset |
| Continuous illumination | Enabled-state behavior with no driver restriction |
| Counter requests | Count once and permitted mode set. The connected request additionally needs the current interface and a released joint trace. |
| Supply lamp | Independent steady supply requirement |
| Reed collar | Recognized loom annotation. It contributes no hard field. |

Unregistered sentences or suffixes remain unresolved. The alias registry
requires exact label, profile and location. A null location matches only an
absent location. In the separate synthetic fit schedule the trim desk signs
one Boolean per covered component. A missing entry, slash, unsigned value
or blank cannot close the corresponding negative demand. The extended
`complete` example has four explicit exclusions. The original, narrower
orders retain their undecided functions. The `E19` example places two
different current bindings on the same reviewed component.

The profile fixes the rule date to 2026-01-01. Restoring a linked order
checks the scoped registry and document inventory and reconstructs decision
table findings. A positive fitment lacking a reviewed label or signature
stays in the residual queue with its cell reference. An active connection
and a signed exclusion of the same component require clarification. Planned
and historical connections do not establish an active connection. A joined
signal port must respect the declared physical ownership of that identity.

On a v1 sheet a function label such as `F-WATER` can identify a
function that is absent from the release. A label such as `Pond light`
might lack a reviewed mapping. For either case, resolve any current
property on that row before approval. The residual queue cites the
original label and the contributing cells. Each row remains traceable
when several rows have the same label. On the decision page follow
**查看原始行** and expand **来源定位**. Compare the sheet and coordinates
with the file revision. **原文范围与问题编号** separates multiple
questions from the same cell. For missing baselines and descriptions
use **查看原始行** on the decision or function page. Check the cell
and character range beside the link, then expand **来源问题与引用范围**
under **待核对的原始行**. The row can need correction even without
a new demand. A historical connection or
a future plan alone does not create a current requirement.

## Extended Mica workbooks

Choose Mica v2 for each extended workbook under **表格模板**. In a
bundle set `layout_profile` on its entry in `manifest.json`. In an
[HTTP upload](api.md) use `layout_profiles`. The language stays
`mica-v1`. Existing workbooks default to v1. Only the following
three roles have both layouts.

Use the role as the worksheet name. Cell A1 contains the business
revision, two spaces, a middle dot, two spaces and the role, for
example `Pebble-R2  ·  pins`. Row 2 identifies the scope of each
column. Adjacent identical scopes can share a horizontal merge.
Row 3 contains the headers. Give each header exactly once in the
right scope. The columns can move. Rows start at 4.

An extended merge is part of the scope caption, including positions
past the last header. Make the full range visible. An internal link
in an otherwise empty row gives that row missing fields. It does
not supply an answer. Use actual source cells for the business
values and remove unintended trailing links. A scope may start to
the left of the first field. For example, A2:H2 may label B3:H3.
Leave A3 and the cells under it unused in that case. A zero, a
written empty string or a link can make A a real column.

Keep all merged ranges together and all links together on each
sheet. If the generator repeats either collection, rebuild it
from the source. Check the actual `Signed by` field in particular.
A hyperlink target or a formula with no saved result cannot supply
a sign-off.

All three sheets include `Component ID`, `Function ID` and `Location`
under `CURRENT_ORDER`. Use exact identifiers made of ASCII letters,
digits, hyphens and underscores. Repeating `UNKNOWN` cannot link a
component. With exact component and function IDs, a genuinely blank
location or standalone slash supplies no location. A supplied location
must be a valid identifier. False, zero and placeholders require review.
A row with current observations and a function outside the catalog
stays in the residual queue, even without an explicit demand.

Add these current fields, including each label column.

| Layout | Additional headers under CURRENT_ORDER |
| --- | --- |
| [mica-pins-v2](../../config/layouts/mica-pins-v2.yaml) | Device, Controller endpoint, Current connection, Direction, Port role, Logic description |
| [mica-logic-v2](../../config/layouts/mica-logic-v2.yaml) | Item, Control description, Change indicator, Baseline revision |
| [mica-switches-v2](../../config/layouts/mica-switches-v2.yaml) | Component, Functional logic, Physical positions, Mechanism, Controlled state sequence, Indicator color, Backlight color, Switch type, Rocker switch ID, Network ID, Frame format, Signal ID, Decoding |

On `pins`, also supply **Prior order connection** under
`HISTORICAL_REFERENCE` and **Planned use** under `PLANNED_USE`.
Both keep their source locations. Only current wiring contributes
a product binding. For example `CTRL-A/K2.7@R1` connects a controller,
connector, pin and optional hardware revision to the product in
**Current connection**. Give `IN` or `OUT` and the port role. Use
`|` to join up to 16 distinct endpoints with the same product,
direction, role and logic. A group compares as whole binding records.
Reordering whole endpoints preserves the binding set and the original
text. Swapping pins between controllers changes the result.
The released Mica `BINDING_LIST` comparison needs all four fields
on each endpoint, including the hardware revision. Missing details
remain visible but the grouped comparison stays `UNKNOWN`.

Use registered Mica statements or the controlled grammar for each
description. Give complete conditional actions on separate lines.
In v1, v2 and mixed workbooks, any statements after an unresolved
parent and deeper continuations after a behavior require review.
For example, do not indent an independent mechanism assignment
under a condition. On `logic`, the change markers `No change`, `Changed`,
`New`, `无变化`, `变更` and `新增` preserve the current text. A
**Baseline revision** or `BASELINE` clause must match a pinned
snapshot ID or yields `BASELINE_MISSING`. The link alone transfers
no requirements. Missing current text yields
`CURRENT_DESCRIPTION_MISSING` even with a matching baseline.

For `switches`, enter 1–999 physical positions as a native integer,
`momentary` or `latching` as the mechanism and 2–16 ordered
states in the range 0–999, for example `0/2/4/6/0`. The three facts
are independent. Record both colors separately. Use the following
values for **Rocker switch ID**.

| Value | Interpretation and required evidence |
| --- | --- |
| `硬线` or `HARDWIRED` | Hardwired. Leave all four CAN fields empty or use a standalone slash. Supplying CAN facts creates a conflict. |
| Decimal or hexadecimal CAN ID such as `0x123` | Retain the original, normalize a separate hexadecimal ID and require the network, `STANDARD` or `EXTENDED` frame, signal and decoding identifiers. Use at most 11 bits for standard and 29 for extended. These identifiers support exact comparison. |
| `CAN` alone, or a valid ID with incomplete fields | `SIGNAL_DEFINITION_MISSING`. No inferred signal or decoding. |
| Other or blank | Unknown mode, a typed missing value and `CONNECTION_MODE_UNKNOWN`. |

If any sheet uses an extended layout, the field domains also apply
to controlled `SET` and `设置` statements in the order, including
descriptions on legacy sheets. For example, `SET positions = 2`
and `SET sequence = JSON [0,2,4,6,0]` can corroborate the same
native switch. Zero positions and a state of 1000 require review.
Use the native fields for endpoint groups and message identifiers.
A description cannot replace a dedicated signal cell. CAN claims
must refer to a switch on the same linked device. A CAN claim
and a hardwired declaration on that device require clarification
even when they appear on separate sheets.

These field limits also apply to reviewed corrections. Check the
effective signal fields on the same device and use the original
message identifier. A confirmed mode supersedes only the declarations
covered by the answer. For example, confirming `EXTENDED` for an
original `0x800` can resolve that row's frame width conflict. The
original ID, frame cell and prior decision remain available. The
same correction cannot remove a different row's conflict. Since v5
the reviewer can correct a native frame and a disputed network,
signal, decoding or mode in either order. The original width issue
stays open until corrected. All open disputes still block approval. A switch
that needs CAN still needs its own
native declaration and all dedicated signal cells. A switch with current CAN or hardwired evidence
cannot be signed away as absent. A signed negative for that device
yields `UNDETERMINED` with `SOURCE_CONFLICT`. Investigate the switch
row and the fitment record together. Planned use and old connections
cannot settle the question.

In `mica-logic-v1`, keep the explicit function declaration and its
Item on the same row. For example, `Route tag` identifies F-TAG.
Adding `FUNCTION F-LEVEL REQUIRED` on that row conflicts with this
identity. A separate shelf-light row cannot reconcile them. Current
signal details in a description can also contradict an exclusion,
even when they do not form a complete signal. The same applies to
terminal properties and structured `bindings`. On the Route tag row,
`SET connector = J7` contradicts an exclusion without having to name
a particular pin. Preserve the reference for the reviewer. It does
not prove that any particular Route tag configuration fits.

### Reproduce a review with Pebble

From the repository root, use the frozen development environment.

```sh
example=$(mktemp -d)
uv run --offline --frozen python -m synthetic.renderers.pebble --output "$example/source"
uv run --offline --frozen busconfig run --order "$example/source/orders/pebble" \
  --knowledge docs/examples/mica-knowledge \
  --knowledge-id sha256:bfce479dbd0f599ed41bc801fd7ed884dd8c123b092197e63e373c9dc48f8f10 \
  --model disabled --output "$example/result"
```

Inspect `order.json` and `validation.json` in `$example/result`.
All three source rows describe one roof control with two physical
positions and a five-step sequence. The supplied legacy knowledge
lacks reviewed definitions for the additional observations.
Expect a draft ineligible for approval. To repeat in the browser,
use the three files under `$example/source/orders/pebble` with
business revision `Pebble-R2` and the v2 template on all three.
The generated directory stays separate from the earlier example
bundles and evaluation inputs.
