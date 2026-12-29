# Local PostgreSQL and the revision store

The migration command returns 0 on success, 2 for invalid settings
and 3 for a database, filesystem or migration-history failure.

Use PostgreSQL 16 and Docker Compose v2. The development Compose file runs
the database on host loopback. Its initialization script creates separate
application and disposable test owners on **first boot of an empty volume**.
Each owner can connect only to its own project database of the two.
Neither application nor tests use the bootstrap login.

On Linux a restrictive checkout umask can leave the bind-mounted bootstrap
SQL unreadable by the PostgreSQL user inside Docker. Before first boot check
`ls -l deploy/init-dev.sql`. For a private-mode checkout run
`chmod a+r deploy/init-dev.sql` on that tracked, credential-free script only.
Keep the generated environment file owner-only. An interrupted initialization
can leave a healthy server without test roles. Verify with the repository test
below before use. Preserve populated volumes for investigation.

From the project root, in a shell with uv and Docker available, run

```bash
uv sync --frozen
uv run --frozen python -m scripts.dev_env
docker compose --env-file .env.dev.local -f deploy/compose.dev.yaml up -d --wait db
docker compose --env-file .env.dev.local -f deploy/compose.dev.yaml ps
export BUSCONFIG_DATABASE_URL="$(sed -n 's/^BUSCONFIG_DATABASE_URL=//p' .env.dev.local)"
export BUSCONFIG_TEST_DATABASE_URL="$(sed -n 's/^BUSCONFIG_TEST_DATABASE_URL=//p' .env.dev.local)"
uv run --frozen busconfig db migrate
uv run --frozen busconfig db migrate
uv run --frozen pytest tests/integration/test_revision_repository.py -q
```

Use the generator only once. It creates the file exclusively with owner-only
permissions. Never commit it, paste connection strings in command arguments,
or print the resolved Compose configuration. Restart an existing database
using the same environment file and volume. Replacing the file will not
change credentials in a populated database. Stop with
`docker compose --env-file .env.dev.local -f deploy/compose.dev.yaml stop db`.
This preserves the volume. Keep backups before changes.

Tests refuse a missing URL, non-local server, application credentials or
an unmarked database. They verify the database name, actual role and
bootstrap comment, allocate a random schema and remove only that schema.
There is no database reset or fallback to SQLite. When Docker runs in a
private Linux VM, keep its port on loopback and forward a distinct local
port via a private tunnel. Use `scripts.dev_env --port 15432` for the host
URLs in that case. The container still listens on 5432.

## Migrations

The top-level `migrations` link points to the files shipped with the
package. The migration command takes a transaction advisory lock, verifies
the complete ordered prefix of filenames and SHA-256 checksums in
`schema_migration`, then executes the suffix in the same transaction.
A repeat reports `current` with no new rows. A modified, reordered or
newer recorded history halts the command. Preserve released migrations.
Add a numbered file and rehearse it against a restored copy before use.
Restore the matching data and application together if an upgrade must be
reversed. A migration checksum checks history, not a full structural audit.

## Transaction boundaries

`PostgresRepository` is stateless apart from the connection configuration.
Each public method opens a fresh connection. The default READ COMMITTED
isolation lets a waiting writer see the committed root and then check
the winning event in its next statement.

1. Validate the command and immutable values before acquiring the order.
   `create` uses the unique root insertion as its first-write arbiter.
   Publish a verified catalog separately. Insert the sorted inventory
   in bulk and require every pinned configuration to have the same owner.
2. Take `SELECT ... FOR UPDATE` on that order. Check the prior event for
   the same order, action and key before comparing generation and working
   revision. A replay with matching request bytes and decision content
   returns the original revision. A changed actor, reason, expected state,
   typed input or decision payload conflicts. Results, timestamps and
   server-generated IDs are outside the user's command.
3. Insert the immutable decision and its whole selection map. Attach
   a hash-bound report or enqueue a validation record. Change the working
   pointer and append the audit event in the same transaction.
4. Commit, including deferred projection checks. On any exception roll
   back everything. A stale writer receives `STALE_REVISION` or
   `STALE_GENERATION`. Retrieve the current state before proposing another
   edit. A timeout or lost response can be retried with the original key.
5. Attaching a separate report locks the same order and verifies the
   revision owner and payload hash. A duplicate report does not change
   the newest report or any pointer. The report ID is descriptive. Its
   canonical digest, including revision and payload hash, is its unique
   storage identity. Change events, reports and approvals are immutable.

Only trusted services issue these commands. The caller supplies authenticated
identity and action-specific input. The repository enforces identity,
ownership and concurrency. Persisting a decision or a report cannot grant
approval. A verification claim still needs independent validation.

## Generation and restart

`advance` accepts an upload, clarification or active context change for
the current generation and expected working revision. It increments by
exactly one and records the input and event in the locked transaction.
Old working and approved IDs are intentionally retained. Compare a
revision's generation with the order's current value before treating it
as current. A matching revision ID alone is insufficient. A delayed run
cannot move the pointer even when its parent still matches. An old report
may still be attached to its own original immutable revision.

`input_snapshot` keeps native source documents and any separate historical
or submitted decision tables. `RevisionEvidence` keeps the linked order
with source blocks and spans, discovery trace, prepared packets, plan,
resource limits and plan binding. A caller checks these against the
immutable source inventory and compiled knowledge before the root lock.
The decision, evidence bytes, report or validation job and event commit
together. A service restarting after a lost response should

1. Retrieve the event with the original command, order, action and key.
2. Load the recorded revision, retained evidence, knowledge by pinned ID
   and exact report by digest. Avoid a lookup of the latest input in
   place of the historical one.
3. Re-run independent validation over the retained order, plan and
   knowledge, checking both decision and report identities. Reconcile
   the root before any new action. Neither a pending validation job nor
   a replayed draft constitutes an approval.

Review replay uses a read-only, repeatable-read snapshot. For each
replacement or clear, PostgreSQL recomputes the evidence digest and the
reader checks the parent review state against the actions so far.
A repository can reuse up to 128 validated digest pairs. Missing proof,
a bad digest or a broken action sequence blocks replay. Restarting the
service discards these hints without changing the review history.

Run the full database checks after following the setup above.

```bash
uv run --frozen pytest tests/integration/test_repository.py tests/integration/test_concurrency.py tests/integration/test_revision_repository.py tests/integration/test_persistent_identity.py tests/integration/test_input_bindings.py -q
```

## Durable identity registration

Migration 002 checks unique JSON keys on the original UTF-8 input, including
nested selection maps. It registers exact version bytes for each configuration
revision, a stable function owner for each configuration and a single revision
ID per configuration/version pair. The document namespace also covers native
blocks and assertions. Identical source records may reappear across releases,
orders and generations. A different storage path alone is harmless. Byte
hash, role, business revision, parser or layout changes require a new document
identity. The original path remains in every retained artifact.

The original Mica v1 workbooks with `xlsx-values-v2` keep their
three-input document IDs (role, revision, raw SHA-256). Other reader
or layout versions include both version strings. The API checks the
existing registry before parsing. A collision on a compatibility ID
requires a retained document matching all fields except its path and
reader or layout. Only then may the importer use the version-qualified
ID for the same original bytes. The registry still checks the new ID.
A renamed file alone gives no new identity. This exceptional legacy
path can require a scan of historical order snapshots.

A package policy can also change a cell without changing the value
parser. For each incoming order role, compare native block and
assertion IDs with the global registry. Check in batches of up to
1,024 of each kind. For a possible collision, the original SQL
`bindings` function compares the canonical record fingerprints.
On a mismatch, find a retained decision with that document, including
its parser, hash, revision and layout. This exceptional path can
scan snapshot metadata and read a full evidence record.

An alternate reading requires the same native positions, text and
physical source identity. For a visibility change, allow differences
in display metadata, effective status and associated scope or
controlling-field availability. A conflicting assertion must cite
a block with that display change in one of the readings.

There is one independent correction for an earlier linked formula
output. The old block must be unresolved and contain a link record,
formula coordinate and an explicitly null cache with type `n`.
Require the exact same block except for a restored type of `b`,
`str`, `d`, `e` or, on a follower, `inlineStr`. A link can have
an empty target. This correction alone permits no change in any
assertion. Compare the full set of original claims citing a
type-corrected block, including their canonical contents and
identities. A second display correction elsewhere cannot permit
a different reference, insertion, replacement or omission here.
Exclude later text projections from this native comparison.
A conflict on another assertion, differing
original text or missing historical proof fails with HTTP 409
`IDENTITY_CONFLICT`. The importer reparses the affected role with
its [alternate document ID](../reference/contracts.md#native-workbook-identities).
Compare the resulting block and assertion identifiers against
the registry again before storing any new input. The alternate
reading gets no further renaming. A mismatch returns HTTP 409
`IDENTITY_CONFLICT` and preserves the prior generation and approval.
The existing transactional triggers still arbitrate every document
and evidence registration. No historical rows are changed.
Moving a trailing table out of the current scope is not a
permitted display correction. A conflict on such evidence still
refuses a replacement with the same bytes. Correct the source
layout under a new digest. Do not remove the old registration.
Stop older API and worker processes together during an offline
upgrade. A read-only preflight cannot reserve an identity against
a competing version of the software.

The projection triggers and registry are part of the writing transaction.
When upgrading from 001, the migration replays all existing snapshots and
evidence with the same checks. A collision aborts the whole migration.
Retain that database and its backup. Investigate which source or catalog
ID was reused and reconcile the conflicting records in an isolated copy
with an explicit migration. Never edit checksums to force an upgrade.

Migration 003 checks unique configuration IDs before aggregation. It
registers source IDs from the attribute and rule workbooks and from
baseline documents. A rule or composition revision ID retains the same
meaning across releases. A changed predicate, action, verifier or
obligation needs a newly reviewed version. Changing a rule's cell
locator alone does not change its engineering meaning. Continue to
name the knowledge snapshot alongside individual references.

Native inputs also pin the active order context and the linked ledger.
Use `input_snapshot` on the actual linked order. The optional `context`
argument can confirm the same native context. In particular, changing
a baseline, rule scope or effective date requires a new generation.
A native revision must carry its matching evidence. The low-level
repository also supports abstract snapshots without native bindings
for storage tests. Those drafts cannot establish an approval. An old
snapshot with no active-context binding remains readable for historical
inspection. Re-ingest and revalidate before using it as a current native
input. An upgrade does not rewrite history to guess a context.

The `baselines` key in an older, free-form context may contain ordinary
metadata. Only a matching native context with structured snapshots and
documents participates in baseline registration. Migration 003 preserves
other values without conversion. For a development volume used with an
unmerged migration candidate, keep the volume stopped and start a fresh
Compose project using a distinct `-p` name. Never replace migration
history in a populated volume.

## Durable validation work

Application runs enqueue VALIDATE after PLAN. The worker performs
validation before opening the final order transaction and commits
the completed report with its decision. Human review commands also
finish validation outside the lock and write a complete report.
A programmatic `Repository.commit_revision` with no report leaves
a separate T11 `validation_job` obligation. Its caller must supply
the verified matching report through `attach_report`. These low-level
fixtures can lack linked evidence. The worker never converts a missing
report into approval or retargets it to another revision.

Migration 004 adds the workflow queue, attempt history, cancellation
and publication constraints. Migration 005 stores knowledge import
receipts and reviewed release metadata. The application and worker
require matching migration checksums and private object storage. See
[the application guide](../reference/api.md).

Migration 006 registers immutable export requests and their queue.
A composite foreign key restricts approved labels to a real approval
with the same decision and hashes. An export cannot replace the
working decision or change approval state.
