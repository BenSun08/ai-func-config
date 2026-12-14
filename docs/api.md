# Local application and worker

Synthetic Mica orders only. Follow [database setup](database.md) to
prepare PostgreSQL and supply `BUSCONFIG_DATABASE_URL` in the process
environment. Run `uv run --frozen busconfig db migrate` before starting
any process from a newer build. Set `BUSCONFIG_DATA_DIR` to the same
private directory for every process serving one database.

## Durable order execution

An enqueue request pins the order, input generation, expected working
decision, released knowledge, search policy and budgets. An exact retry
finds the original run even when the working pointer has changed.
A different payload with the same order and key conflicts. The queue
is bounded. Cancellation names a run and records its actor and key.

| Checkpoint | Work outside the write transaction |
| --- | --- |
| INGEST | Read only the pinned workbook bytes. Check hashes, roles and revisions. Rebuild the linked ledger with the reviewed context and compare the complete snapshot. |
| ASSESS | Discover candidates, gather all evidence and check each alternative, including reachable children. |
| PLAN | Compute one proposal from the prepared evidence under the pinned search budget. |
| VALIDATE | Reproduce decision content and independently validate every selection, exclusion and outstanding obligation. |

PostgreSQL commits a stage attempt and its database-clock lease before
work starts. A worker can claim a queued stage or recover an expired
one. The system records expiry and allows up to three attempts per
stage. A recovered attempt uses the same input digest and a new token.
A late worker cannot attach an output or failure to that token.
Concurrent workers skip locked jobs.

Each checkpoint is a content-addressed private file. A worker flushes
a temporary file and renames it in the destination directory before
attaching the digest. A rollback can leave an unreferenced object.
Retain such objects until an operator has a verified inventory and can
rule out a concurrent writer. No reader locates an artifact from a
filename supplied by a browser.

Final publication takes the order lock, checks the current generation
and parent, then writes the decision, evidence, report, working pointer
and audit event in the same transaction as completion. A final token
and expiry check rolls back the entire operation on a lost lease. A
completed job with unresolved obligations enters WAITING_REVIEW.
SUCCEEDED means that the proposed decision passed validation. Approval
remains a separate action.

```bash
uv run --frozen busconfig worker --once
uv run --frozen busconfig worker --drain
uv run --frozen busconfig worker
```

The first form processes at most one stage. The second stops when no
stage can be claimed. The last polls until shutdown. Restart a worker
against the same database and artifact directory to resume. A crash
may repeat computation or inference. Durable business effects are
committed once.

One worker process handles one stage at a time. Defaults are 64
admitted runs, a 180-second lease, 500 prepared assessments, at most
10,000 search nodes and 30 seconds of search. The queue uses the
database clock. A worker restart can claim a previously running stage
after that lease expires. A stopped process cannot renew its right to
publish by resending the old response. A worker logs IDs, stage,
attempt number, status and a short error code. A one-shot or draining
worker exits 1 after observing a failed stage, 2 for startup or service
failure, and 0 for normal completion including an empty queue.

### Reproduce restart and cancellation

Use the [dedicated test database](database.md) in a synced checkout.
The following creates isolated schemas and fresh temporary storage.

```bash
uv run --frozen pytest tests/integration/test_workflow_api.py -q \
  -k 'worker_cli_resumes or crash_after_stage or cancel_prevents_commit'
uv run --frozen pytest tests/integration/test_worker_advice.py -q
```

The restart test queues a complete native synthetic order and launches
the worker CLI in three fresh Python processes, substituting only the
isolated connection factory. With `--once` the next stage is ASSESS.
With `--drain` the remaining three stages finish and the decision selects
`LEVEL-A.1`. A second `--once` returns IDLE. The order audit contains
one creation and one decision event. The crash test also resends a
completed stage and checks the resulting selection directly.

### Optional comparison

Keep `BUSCONFIG_MODEL_MODE=disabled` by default. For the [M2 local
endpoint](model-endpoint.md) use the same HTTP settings for the application
and worker. The application pins the effective profile, prompt,
schema and weights before enqueue returns. ASSESS can compare the
first active candidate of one function with requirements, in stable
ID order. The cap is one model call per attempt and at most 30 seconds
with no transport retry, repair or follow-up. Preflight requests to
check the model and tokenizer are separate from inference. An outage
is recorded on the run, even when preflight fails before inference.
A changed profile produces `MODEL_PROFILE_MISMATCH` without contacting
a changed endpoint. A valid comparison is retained with the checkpoint
as advice. The planner and independent validator only consume their
deterministic input. Cancelling the job can discard a late response
while the HTTP request itself is still in progress.
