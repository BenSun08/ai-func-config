# Vehicle function configuration

One order identifies the vehicle to be configured. An engineer reviews the
proposed functions and confirms an exact set of versions for that order.

## Selection

**Function group (功能组)**:
One independently selectable capability within one system and published library.
All alternatives compete for the same choice, even with multiple device instances.
_Avoid_: Device, search hit

**Configuration revision (配置版本)**:
One complete, identifiable alternative in a **function group**, with its
effective behavior, applicability and constraints.
_Avoid_: Title, paragraph, row number

**Applicability (功能适用性)**:
Whether the order calls for a **function group**, independent of which
**configuration revision** could satisfy it.
_Avoid_: Similarity, availability

**Independent group (独立组)**:
A **function group** whose decision is proven unaffected by unresolved
choices, shared resources or conflicting evidence elsewhere in the order.
_Avoid_: Different system

**Unresolved demand (未归属需求)**:
A request evidenced in the order for which no reliable **function group**
has been identified.
_Avoid_: No demand

## Evidence

**Order fact (订单事实)**:
An observation with a source location, subject and effective scope in the order.
A historical statement alone does not establish a current fact.
_Avoid_: Assumption, mention

**Engineering experience (工程经验)**:
Reusable knowledge about interpreting or applying **order facts** under
specific conditions, with exceptions and limits.
_Avoid_: Past order answer

**Candidate hypothesis (候选假设)**:
A possible interpretation or match whose supporting evidence still needs
verification.
_Avoid_: Confirmed fact, choice

## Assessment

**Pre-review result (R0)**:
The first frozen set of choices, abstentions and blockers for a run, before
the engineer changes any decision.
_Avoid_: Final delivery

**Confirmed result (Rn)**:
The exact reviewed revision that has passed the whole-order confirmation checks.
_Avoid_: Automatic result

**Human reference (H)**:
An independent record of human choices used for comparison only.
_Avoid_: Input library, selection rule

**Strictly comparable group (严格可比组)**:
A **function group** with an unambiguous, compatible set of alternatives
and complete independent labels for the order.
_Avoid_: Title match

**Coverage gap (覆盖缺口)**:
Demand or reference material that cannot be assessed within the strictly
comparable groups, with its reason preserved.
_Avoid_: Confirmed algorithm miss
