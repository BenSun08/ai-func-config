# Review and approval transitions

## Changing a selection

Start from an immutable working decision and the same input generation.
Supply the server-verified reviewer, reason and a fresh key for each
logical action. A retry with the same command and key returns the
original child, even after a newer revision exists. A different use
of the key conflicts. Refresh a stale base before submitting a new
action.

1. Read the original evidence, knowledge snapshot, report and search
   parameters. Check the input context, native ledger and decision hash.
2. Choose a single eligible alternative for a required function or clear
   an existing choice. Its function owns the selection, including every
   instance. Neither the original claims nor the existing decision change.
3. Recompute from all roots. The choice constrains alternatives for an
   active demand. The rest of the family stays visible and all hard checks
   still apply. Clearing leaves the slot empty. A mandatory empty slot
   blocks approval until resolved. When a parent changes, an unsupported
   conditional child disappears. A separately required child remains.
4. Compare the original and fresh selection maps, checks, active rules
   and requirements. Follow the union of previous and new guarded edges
   to identify other affected functions. Recompute all checks, including
   resources and global coverage, even when a function is outside the
   difference list.
5. A preview stops here. A submission locks the order, rechecks the
   expected state, and commits a new revision, evidence, impact, report
   and audit event atomically. An earlier approval does not transfer.

The audit event records who, when, why, the original parent and the
command parameters. The new evidence includes the previous configuration
and its replacement or explicit clear. An inspection can trace both
records by command digest.

## Clarifications and manual checks

An answer names the expected working decision, generation, reviewer,
reason and evidence basis. Each accepted answer takes a new input
generation. Its command digest points to the exact recorded event,
including the parent revision, reviewer and timestamp.

| Action | Accepted evidence | Remains blocked |
| --- | --- | --- |
| Correct a fact | The pinned fact and a typed value conforming to the released field and unit. A missing Mica field can gain an explicit reviewed value at that device. | Unresolved identity, edits to signatures, invalid units or a different type. |
| Resolve conflicting values | One interpretation with a reason and basis for the exact subject and property. The original values and source assertions stay in the ledger. | Unrelated conflicts, missing sources and parsing issues. |
| Confirm demand | An explicit Boolean with supporting evidence for an unsettled function. | Contrary current evidence, a signed exclusion or a required child conflicting with an exclusion. |
| Supply manual verification | A named unknown behavior check on an exact revision and instance, digest of the original check, tested scope, evidence and PASS or FAIL. | A known failure, unknown type, missing input, unsupported structure, changed check or another configuration. |
| Confirm gap | A mapped required function, resolved material requirements and an exhaustive family search witnessing a hard failure for each revision. | Incomplete search, unknown conditions, an eligible revision or residual demands. A confirmed gap is still unconfigured. |

The service separates acceptance from recomputation. The CLARIFY
transaction records the material change and immediately prevents
current approval of the old decision. Using the retained source-stage
issues and original assertions, the service reconstructs links, facts,
root demands and active rules. The REVIEW transaction commits the child.
A crash in between leaves the prior decision visible as stale. Retry
with the original key to resume. A concurrent input change or another
working decision prevents the old result from moving the pointer.

The conservative invalidation policy recomputes every comparison.
Fact and demand edits invalidate prior manual results. New material
inputs also expire child-specific choices and gap confirmations. A
new manual result applies only when its named check replays exactly
on the same knowledge snapshot. Contact or instance changes cannot
borrow a result from another subject.
