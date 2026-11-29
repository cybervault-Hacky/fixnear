# Backup and restore verification — Phase21

## Decision

**Local disposable backup/restore gap resolved. Hosted backup readiness remains UNVERIFIED.** A restore has actually succeeded; this is not inferred from schema downgrade tests. No production/hosted database was accessed. No active hosted backup frequency, retention, PITR or recovery objective is claimed.

## Tools, isolation and provenance

Original embedded PG17.6 installation contains no pg_dump/pg_restore, and no system clients are available. Temporary client executables were obtained from npm registry package **@serve-tools/postgres-linux-x64-gnu@0.1.0**. Registry SHA-512 integrity matches the downloaded archive; provenance recorded in `/tmp/phase21/client-tool-provenance.json`. Package clients report **pg_dump 18.4 / pg_restore 18.4**. Its libpq soname link was recreated locally (`libpq.so.5 → libpq.so.5.18`) because the npm archive lacks that symlink. These are temporary local tools, not a reviewed production dependency/artifact. No package or binary is added to the application/Git.

Source and destination run on **PostgreSQL17.6**, UTF8, disposable socket `/tmp/phase21-pg-socket`, port55434, TCP disabled. For every drill the new test creates two random `fixnear_test_backup_*` / `fixnear_test_restore_*` databases and drops only those generated targets in finally. Fixture refuses remote hosts, non-/tmp sockets, non-disposable database names, non-psycopg URL and connection-query overrides. Local trust authentication is test-only, not a staging recommendation.

## Actual drill

`backend/tests/test_postgresql_backup_restore.py`:

1. Creates dedicated empty source/destination databases, not shared production targets.
2. Migrates source via actual Alembic 0001–0018, no stamp/create_all.
3. Creates a synthetic customer, booking address snapshot, real application booking/event and true/false audit rows; seeded services/roles remain. No payment/ledger records or operational provider jobs are created.
4. Snapshots every public table's canonical row counts + SHA-256 digest, column type/nullability/default metadata, stable constraint/FK metadata and index structure/validity. Assertion output contains hashes/metadata, not row contents.
5. Runs actual pg_dump **custom format**, no owner/privilege restoration; actual pg_restore into the separate empty target, **--exit-on-error --single-transaction**. Both subprocesses must exit0.
6. Compares all table row hashes and stable schema snapshots; verifies head0018 and preserved booking identity. Tests real restored unique/FK/check violations (23505/23503/23514) in rolled-back savepoints, then verifies data snapshots remain unchanged.
7. Repeats upgrade head on restored database (no-op), then actual app initialization/lifespan: health200, ready, catalog six services, unauthenticated private bookings401. This uses local/test dependencies; it does not certify Supabase, Redis, least-privileged production roles or hosted TLS.
8. Writes sanitized evidence (client versions, counts/hash, head, outcomes), disposes connections and drops only the two generated databases.

Whole public schema: **51 tables**, **546 columns**, **301 constraints**, **160 indexes**, including Alembic metadata. Exact row/column/constraint/index counts and archive digest are in the final report's evidence section / `/tmp/phase21/backup-utc.json` and `backup-india.json` after full suite execution. Raw archives are temporary synthetic test artifacts outside Git, not retained customer backups. The drill is included in both full backend timezone runs when tool variables are supplied; otherwise it explicitly skips, and a skipped test must never be reported as backup success.

### Schema comparison limitation and investigated setup failures

An initial test cluster was accidentally initialized SQL_ASCII; psycopg returned byte strings and SQLAlchemy version parsing failed before migrations. A new isolated cluster was initialized explicitly UTF8; no application guard was weakened.

The first restore completed, with equal row hashes, but a raw string comparison of pg_get_constraintdef/index deparser output failed because dump/reparse normalizes array-cast placement. The new comparator uses stable catalog fields and column defaults, retains strict row equality, and verifies real restored uniqueness/FK/check rejections. It does **not** claim every deparsed expression is byte-identical or prove arbitrary expression equivalence. Existing migration/negative tests were not removed. Production representative-schema/role/extension/security policies still require qualified review.

## Reproduction: isolated local tests only

From backend/, with a newly created **authorized disposable** socket database (never change the fixture guards to point at hosted production):

```sh
export FIXNEAR_TEST_POSTGRES_URL='postgresql+psycopg://fixnear_test@/fixnear_test_phase21?host=/tmp/phase21-pg-socket&port=55434'
export FIXNEAR_TEST_PG_BIN=/tmp/phase21/pg-tools/bin
export LD_LIBRARY_PATH=/tmp/phase21/pg-tools/lib
export FIXNEAR_BACKUP_EVIDENCE_PATH=/tmp/phase21/backup-utc.json
TZ=UTC python -m pytest -q tests/test_postgresql_backup_restore.py
```

The test's actual child commands use generated database names, PGHOST/PGPORT/PGUSER environment and trusted local test identity, not credentials on the command line:

```sh
pg_dump --dbname "$GENERATED_SOURCE" --format=custom --no-owner --no-privileges --file "$TEMP_DUMP"
pg_restore --dbname "$GENERATED_TARGET" --exit-on-error --single-transaction --no-owner --no-privileges "$TEMP_DUMP"
```

Use an approved PostgreSQL client/toolchain matching the actual hosted target's compatibility/security policy for release work. This local PG18-client→PG17-server success does not certify other major-version combinations. Avoid roles/ACL restoration mistakes; local --no-owner/--no-privileges deliberately does not certify production grants/extensions/RLS. Supabase Auth and private object storage are separate recovery domains, not backed up by this application database dump.

## Proposed operating policy — NOT enabled or approved

For the qualified database/privacy/business owner to approve before staging stores meaningful records:

- Encrypted logical backup at least daily; proposed retention seven daily and four weekly copies, adjusted for lawful deletion/holds and actual policy. Managed PITR if approved, with retention explicitly chosen and demonstrated. No cron/cloud schedule is installed here.
- Define written RPO/RTO from actual operating needs; do not infer them from a tiny local drill. Record latest successful backup age, verify checksums, test decrypt access, and alert on age/failure. Prefer provider-managed encryption/KMS and a separate restricted backup destination/role.
- Restore before first controlled staging, after significant migrations/provider changes, and on a documented periodic schedule (proposed monthly). Measure real elapsed recovery and data loss on representative synthetic records against approved objectives.
- Keep vault-managed least-privileged credentials/CA and keys out of shell history/Git/logs. Use private service/pgpass configuration or platform secrets, not literal URLs/passwords in scripts. Never list customer data into verification logs.
- Include object-store metadata/bytes, active claims/legal holds, audit records, auth identities and session invalidation in an approved cross-system recovery plan if those services are enabled. A DB restore alone is insufficient.

## Hosted recovery acceptance and procedure

1. Obtain explicit target/backup/restore authorization; confirm environment identity and written RPO/RTO. Pause writers/intake or use a consistency/checkpoint strategy. Retain immutable artifact/migration and safe incident evidence.
2. Create approved encrypted snapshot/PITR/logical checkpoint; record safe backup identifier, versions, time, hash/size and retention owner. Do not perform destructive verification on the source.
3. Provision a **new isolated** restore target, correct server/client/extensions/CA and owner/runtime grants. Restore with an approved error-stopping command; never drop a live database to make room.
4. Compare counts/digests/state and real constraint/ownership tests; verify Alembic current/history0018, bookings/events/quotes/customer approvals and true/false audit flags. Run actual API + authorized synthetic HTTPS user journeys and media/auth consistency where in scope.
5. Reconcile writes since checkpoint, assess deletion/holds and backup retention, rotate/revoke affected sessions/credentials if needed. Record measured time/data loss and independent approver before repointing services/reopening.
6. Test backup-age/failure alerts and designated incident escalation. Preserve old target safely for reconciliation; deletion only through approved policy.

Until this succeeds on the approved hosted services, **do not claim hosted backup readiness**, regardless of the successful local drill.
