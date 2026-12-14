# Local PostgreSQL and the revision store

Use PostgreSQL 16 and Docker Compose v2. The development Compose file runs
the database on host loopback. Its initialization script creates separate
application and disposable test owners on **first boot of an empty volume**.
Each owner can connect only to its own project database of the two.
Neither application nor tests use the bootstrap login.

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
