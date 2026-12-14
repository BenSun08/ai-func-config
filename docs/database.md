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
