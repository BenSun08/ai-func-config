# Deterministic engineering verification

## Candidate fields

Call `check_candidate(context, candidate)` on a projected order context and an
exact member of the released family. A hash binds each revision, snapshot ID
and comparison definitions. Rebuild evidence from retained inputs when a source
or definition changes. At a persistence boundary, derive the context again.
A hash supplied by the caller alone cannot authenticate the source.

One difference row covers one field of one device against the complete
configuration. An uncovered second device produces a separate unknown. A
required failure prevents eligibility, however many preferences pass. A
required unknown, a blocking issue or a complete lack of applicable checks
also prevents eligibility. The difference rows preserve the underlying
order facts, assertion and definition block IDs and typed operands. Follow
them through the packet for document hash, business revision and native span.
Only current, supported native evidence or explicitly confirmed human evidence
can establish an order operand. Historical values and model proposals cannot.

The T05 attribute workbook supplies released field definitions. Small in-memory
catalogs can declare `ConfigRevision.conditions` directly. Definitions with
the same scope and code must agree across the entire family. A missing field
on one alternative remains visible. Each definition has one decision role.
A false reviewed `applies_when` predicate permits an explicit inapplicable row
only when no conflicting or positive operand is present.

| Operator | Interpretation |
| --- | --- |
| EQ | Same scalar type and value, exact case and enumeration domain. Controller, endpoint, pin, signal, direction and interface are separate, scoped conditions. |
| RANGE_WITHIN | Closed order interval [lower, upper] containing the candidate scalar in the identical unit. |
| SEQUENCE_EQUALS | Same typed entries, order and repetitions. Physical positions are an independent integer. |
| SET_EQUALS / SET_CONTAINS | Equal distinct typed members, or candidate includes every requested member. A binding is one complete object with the declared role and endpoint fields. |
| Behavior reference | Requires separate behavior verification. Equal labels alone leave an unknown. |

For quantities declare the order unit in the operand or through a reviewed
field suffix such as `delay_ms`. Dimensionless quantities use `1`. There is
no implicit unit conversion. Missing or incompatible units leave an unknown.

The E15 native test supplies two physical positions and the five-entry sequence
`[0,2,4,6,0]`. Both pass independently. Changing the position count to five
and swapping the middle entries causes two separate failures with both
operand pairs retained. Run `uv run pytest tests/unit/test_candidate_validation.py
-q` to generate and verify these rows from synthetic XLSX.
