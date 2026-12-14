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

## Entity and demand scope

Use an explicit `Component ID` for a device, or a reviewed alias with an exact
layout profile, label and location. Structural pin links use the complete
`controller/connector.pin` with optional `@hardware-revision`. Structural
signal links use network, frame ID, frame format, and signal ID. Structural
matches require compatible device labels and scope. A bare pin token does
not establish an identity. Ambiguous evidence yields link alternatives and
a blocking question. Joined rows keep every assertion. Incompatible current
assertions yield a conflict rather than a preferred source.

Load the review records in [config/aliases.yaml](../config/aliases.yaml) as an
`AliasRegistry`. They document fictional Mica scope. The trim policy covers
an exact profile and subject and requires the current signer and a typed
Boolean fitment value. An explicit `ABSENT` clause records a negative claim
but cannot substitute for signed Boolean false. An exclusion needs complete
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
surface forms in [mica.py](../src/busconfig/orders/mica.py). The ordinary
controlled grammar remains available in the logic description column.
Only a full registered line may supply fields. Each projected value retains
its clause, native block and original text. The native assertion remains
available separately. These rules never read configuration descriptions.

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
