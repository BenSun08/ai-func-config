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
   Missing validation or evidence blocks the action before any write.
   Replay the parent's recorded choices and answers for both the
   preview and the submitted change.
2. Choose a single eligible alternative for a required function or clear
   an existing choice. Its function owns the selection, including every
   instance. Neither the original claims nor the existing decision change.
3. Recompute from all roots. The choice constrains alternatives for an
   active demand. The rest of the family stays visible and all hard checks
   still apply. Clearing leaves the slot empty. A mandatory empty slot
   blocks approval until resolved. When a parent changes, an unsupported
   conditional child disappears. A separately required child remains.
4. Compare the original and fresh selection maps, checks, active rules
   and requirements. Re-evaluate rules on each side, including those
   that demand a function directly. Follow previous and new guarded edges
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
| Confirm gap | A mapped required function, resolved material requirements and an exhaustive family search witnessing a hard failure for each revision. | Incomplete search, outstanding source blockers anywhere in the order, unknown conditions, an eligible revision or residual demands. A confirmed gap is still unconfigured. |

A confirmed connection mode affects only the assertions in that
fact. Check dedicated CAN evidence separately. A Mica scalar marked
`UNKNOWN` or `未知` cannot confirm a value. When correcting one
statement in a multiline cell, use the exact assertion ID to cite
any independent unchanged statement.

For a frame correction, retain the original message ID. Check every
native switch row covered by the fact. A correction that admits the
ID resolves that row's width conflict. Reducing the width below the
ID returns `INVALID_FACT` without advancing the generation. Missing
signal fields and unrelated conflicts remain open. From v5 onward,
make corrections one at a time. When the native fields are present,
correct the frame or another disputed property first. An original
width problem can stay open during another edit. An answer that
introduces or confirms an invalid frame is rejected. Resolve all
remaining issues before approval.

A confirmed mechanism or current connection can settle its own missing
field. An explicit hardwired answer can settle an unknown switch mode
without signal data. Neither operation supplies a missing CAN message ID
or a dedicated signal field. Only the original cell and assertions
covered by the answer are eligible. Earlier input records and problem
lists are immutable.

Starting with v7, a whitespace-only Mechanism or Current connection
on the extended sheet is an unfilled field. Preserve the literal
spaces, tabs, assertion and cell in the source view. A correction
settles the business field, including when prose gives the same
value. It cannot settle another missing cell without citing it.

From v6 onward, two conflicting cells can share an answer if each typed
value matches its original cell. For example, resolve two different
Network ID values once on
`network`. Both cell references remain in the fact. If the mechanism
or current connection is blank but a description supplies a value, the
missing cell remains open until an explicit answer covers it.
A value with a different interpretation keeps its own evidence.

A current exclusion can contradict a positive answer even when it
has insufficient coverage to exclude the function unaided. For Mica,
a current connection on any mapped instance also prevents a negative
answer. A signed exclusion and an explicit binding on the same device
conflict whether that binding comes from a control clause or a pin
column. Recheck both directions from the original claims on every edit.
A conflicting function-level `ABSENT` or a negative claim opposed by
an active dependency needs source repair. Follow the source link,
correct the conflicting originals, upload and run again. A selection
that would introduce a conflict can be rejected during preview.
The parent revision remains unchanged.

If a failure belongs to an alternative, the issue card says
已拒绝的搜索分支. For example, choosing INK.2 could activate a lamp
rule that conflicts with an absence claim. When search stops before
WAX.1, the failure remains visible even though the order has no
current tag choice. Use 确认适用范围 for an unresolved claim if the
source supports your answer. This does not authorize approval.
Recheck any search limit and all remaining issues before signing.

A lamp may already be required when a rejected tag adds a further
driver constraint. 该功能仍为必需项 means the demand survives even
though that particular constraint is inactive. Check the recorded
rule and the choices before changing the lamp. When an exclusion
and a rule share an identifier, confirm the rule from its source
row. The name F-LAMP in a signed exclusion can refer to the
function even when no rule of that name was active. When a
rule carries the ID of its own condition, trace the actual
assertion as well. A row with a matching ID and no part in
that condition must stay out of the issue links.

Under 全单问题, an uncovered requirement marked 全单需求 is outside
the open function's requirement list. Press Enter on 查看原始行 to
inspect the original cell on the decision page. Return to the owning
function for its local evidence. A missing assessment packet does
not expand the current function's scope.

On either review page, use 查看原始行 on a conflict to open a cited
row in the decision. For example, two contradictory actions in a
description can lead to one link with two character ranges. If
they occur on separate rows, follow each link. A source assertion
can identify a cell even when no individual clause is cited. Earlier
decisions keep the evidence from their own uploads.

The service separates acceptance from recomputation. The CLARIFY
transaction records the material change and immediately prevents
current approval of the old decision. Using the retained source-stage
issues and original assertions, the service reconstructs links, facts,
root demands and active rules. The REVIEW transaction commits the child.
A crash in between leaves the prior decision visible as stale. Retry
with the original key to resume. A fresh browser can also retrieve
the accepted event digest and [resume the recorded answer](api.md#decision-and-review-routes)
as the original reviewer. Both paths use the same recorded key
internally. A concurrent input change or another working decision
prevents the old result from moving the pointer.

The conservative invalidation policy recomputes every comparison.
Fact and demand edits invalidate prior manual results. New material
inputs also expire child-specific choices and gap confirmations. A
new manual result applies only when its named check replays exactly
on the same knowledge snapshot. Contact or instance changes cannot
borrow a result from another subject.

### Manual evidence across validator changes

A version change alone cannot transfer a conclusion. Verify a stale
positive result against the new check and cite the new evidence. Saving
the new answer retires its predecessor on that requirement, instance
and configuration. A rollback does not recover the retired answer.
A negative result with a changed check (`STALE_MANUAL_FAILURE`) remains
unresolved. Investigate its cause. Correct the relevant inputs or
publish a reviewed knowledge revision through the normal process
before repeating the assessment.

An unaddressable earlier answer (`UNBOUND_MANUAL_VERIFICATION`) also
blocks the affected candidate. Inspect earlier reports, preserve
competing human evidence and correct the sources with documented
justification. Never resolve the conflict by sorting IDs, changing the
scope label or submitting a generic PASS. A legacy passing report that
did not account for all manual evidence on the selected candidates is
readable for audit but cannot authorize a new approval or reprint.
If it had already been approved, the approval remains in history. The
order no longer presents it as current. A completed file and receipt
continue to document what that earlier application actually produced.

## Approve an exact result

`approve_decision` accepts an authenticated reviewer command naming the
order, current decision, generation, payload and validation digests. The
service verifies the evidence against the exact compiled knowledge snapshot
and order snapshot. It reads recorded actions up to this decision and
reconstructs the active choices and answers from their immutable parents.
Each reconstructed clarification must reproduce the complete next input
snapshot, including the native ledger and context. An answer cannot
switch the parent's pinned knowledge. A separate change of context and
fresh evaluation is required to change that pin during review.
A model response or a self-asserted reviewer digest cannot supply a missing
event. The independent validator replays all required checks and inventory
and must reproduce the complete passing report.

If the decision shows `knowledge_problem=KNOWLEDGE_REVIEW_REQUIRED`,
the report still describes its original validation. Block fresh edits
and signatures. An exact retry can return a signature already on file.
The policy change alone leaves a valid current approval in effect.
Choosing a replacement and saving the new input generation makes that
approval historical. Recheck the order and approve a new result.
[Recover the association](api.md#recover-an-order-after-a-knowledge-change)
before running again.

The expensive operations occur before the short write transaction. The
transaction locks the same order as uploads and edits, checks the key,
rereads the current working revision, input generation and exact payload
hash, then checks the latest report and its eligibility. One immutable
approval, its pointer and an event commit together. A lost response
can be retried with the original command. A second distinct approval
for the same revision is rejected.

| Response | Next action |
| --- | --- |
| `STALE_GENERATION`, `STALE_REVISION`, `STALE_PAYLOAD` | Load the current input and working result. Start or resume a run if the decision predates the input. |
| `VALIDATION_REQUIRED`, `STALE_VALIDATION` | Retrieve the latest complete report and review its findings before submitting the new hash. |
| `APPROVAL_BLOCKED` | Resolve each blocking demand, check and uncovered requirement. A clear action on a required function is blocking. |
| `EVIDENCE_REQUIRED`, `UNVERIFIED_REVIEW`, `REPORT_REPLAY_MISMATCH` | Retain the failed revision. Investigate the missing evidence, action history or validator discrepancy. |
| `ALREADY_APPROVED`, `IDEMPOTENCY_CONFLICT` | Check the recorded decision and event for this key before issuing another action. |

`current_approval` reads the working and approved pointers, generation,
evidence and latest report in one statement. On an upload, a later
decision or a superseding report it returns no current approval. The
original record and the exact report by hash remain available for audit.
If approval wins a race with upload it becomes historical immediately at
upload commit. If upload wins, approval of that old decision fails.
A legacy signature with conflicting manual evidence also becomes
historical. Check the current approval and the export's `current` flag
before using a file. A successful download alone establishes neither.
The historical download preserves its original contents and hash.

Exercise the transitions against the isolated database from
[the PostgreSQL guide](../operations/database.md).

```bash
uv run --frozen pytest tests/integration/test_review_service.py tests/integration/test_review_evidence.py tests/integration/test_review_approval.py tests/integration/test_review_preconditions.py tests/unit/test_review_values.py -q
```
