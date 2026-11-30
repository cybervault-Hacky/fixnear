# PostgreSQL verification — Phase20

**Local migration/concurrency blocker repaired; hosted deployment is NOT certified.** No production or remote database was contacted. Release authority remains `../PHASE20_FINAL_REPORT.md`.

## Isolation and provenance

- PostgreSQL **17.6**, disposable database `fixnear_test_phase20`, local Unix socket `/tmp/phase20-pg-socket`, port 55433, TCP disabled. Trust authentication is for this disposable socket only, NOT a production configuration recommendation.
- Test URL variable: `FIXNEAR_TEST_POSTGRES_URL`. Both PostgreSQL test modules reject remote hosts, non-psycopg URLs, non-`fixnear_test_` database names, and sockets outside `/tmp/`.
- Every new migration test creates a random `phase20_test_<uuid>` schema, runs actual Alembic upgrades in that search path, and drops only its own schema in `finally`. Independent sessions share that migrated schema. No `create_all`, stamp, or shared application data is used by the new migration fixture.
- Existing `test_postgresql_readiness.py` tests still use model-created schemas. They are supplementary concurrency evidence, **not** the migration certification. New `test_postgresql_migrations.py` invokes the queue/idempotency assertions on genuinely migrated schemas too.
- Full backend suites with the disposable PostgreSQL URL: **382 passed, one Starlette/httpx deprecation warning in UTC; 382 passed, same warning in Asia/Kolkata**. New migration module contains **18 tests**, including six upgrade starting-point cases. See report for exact commands/timings.

## Original failure and compatibility repair

Unmodified `alembic upgrade head` failed at 0007: `operations_audit_events.is_internal` is Boolean but `DEFAULT 0` is integer. The error was reproduced before editing, not inferred from SQLite. PostgreSQL transactional DDL rolled the attempted full installation back; the subsequent corrected chain ran from 0001.

See `MIGRATION_COMPATIBILITY.md` for published-history evidence and the explicitly justified **one-expression 0007 correction**, plus forward revision **0018_operations_boolean_default** (parent 0017). Existing true and false audit values are not updated. No other historical revision is changed by Phase20; IDs/dependencies are preserved. The AST inventory handles both normal and annotated assignments and confirms an 18-revision linear chain with no extra dependencies/branches.

## Verified results

| Case                                       | Actual verification                                                                                                                 | Result                                                              |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| Fresh                                      | Empty schema → every revision 0001–0018                                                                                             | PASS                                                                |
| Earliest installed revision                | 0001 → head, existing synthetic account preserved                                                                                   | PASS                                                                |
| Previously blocked predecessor             | 0006 → head, existing synthetic account preserved                                                                                   | PASS                                                                |
| Recent predecessor                         | 0016 → head, account and explicit true/false audit values preserved                                                                 | PASS                                                                |
| Previous supported head                    | 0017 → 0018, account and explicit true/false audit values preserved                                                                 | PASS                                                                |
| Already current                            | 0018 → head twice, no reexecution/data loss                                                                                         | PASS                                                                |
| Existing compatible operator workaround    | At 0017 set default `'0'::boolean`; upgrade 0018; true/false rows unchanged                                                         | PASS                                                                |
| Default semantics                          | Omit `is_internal`; actual PostgreSQL value false; Boolean type/default inspected                                                   | PASS                                                                |
| Schema/model agreement                     | Every mapped table's column names, model index names, FK column sets checked against migrated schema                                | PASS                                                                |
| Constraints/seeds                          | No unvalidated constraints; actual unique violation 23505 and FK violation 23503; six services join their categories                | PASS                                                                |
| Failed incremental transaction             | Inject DDL failure during 0007 after starting at 0006; revision remains 0006, partial 0007 tables absent; normal retry reaches head | PASS                                                                |
| Safe 0018 downgrade                        | 0018 → 0017 keeps valid false default and both stored Boolean values; reupgrade                                                     | PASS                                                                |
| Disposable empty whole-chain downgrade     | Head → base leaves only version table; full reupgrade                                                                               | PASS                                                                |
| Actual application initialization/lifespan | App on migrated schema: health 200, readiness ready, catalog six services, unauthenticated private route 401, debug false           | PASS (local/test configuration, NOT hosted production dependencies) |

A schema-name/column/index/FK comparison is not exhaustive proof of every SQL expression, constraint definition, production row shape or query plan. Destructive old downgrades are **not** approved on real data. Existing 0017 safeguards against destroying operational history remain intact.

## Independent-session races on migrated schemas

- Same idempotency key for competing **actual booking creation**: both callers get the same booking ID; losing mutation is rolled back; one booking and one creation event persist.
- Same technician assigned to overlapping bookings: one assignment, one 409 conflict, one assignment audit; eligibility/coverage checks retained.
- Competing cancellation: one cancelled, one 409; one cancellation event persists.
- Concurrent stale booking writers: one succeeds with version increment, one raises `StaleDataError` and rolls back.
- Queue competing claims, recovery and stale-token fencing: existing assertions rerun against full migrated tables.
- Event idempotency, payload conflict and rollback: existing independent-session assertions rerun against full migrated tables.
- **Newly reproduced defect:** a worker with an expired lease could complete before the recovery job ran. Atomic completion now requires `lease_expires_at > now`, in addition to processing state and token. Regression asserts rejection at the exact 120-second expiry boundary, unchanged processing state, and successful later recovery. Previously failed; now passes.
- Concurrent admin self-revocations: one succeeds; the other receives `last_active_admin`; exactly one active admin role remains. This exercises the existing role-catalog row lock, without weakening the rule.

All run in both process timezones as part of the full suite; database connections use UTC. These bounded races are not load testing, deadlock/failover certification, or proof that every possible interleaving is safe.

## Runtime and recovery observations

Actual runtime engine against the disposable database reports: server 17.6, timezone UTC, statement timeout 15 seconds, lock timeout 5 seconds, pool size 5; migrated public schema has 51 tables including Alembic metadata. `alembic current` reports 0018 head.

A local custom-format dump/restore drill was attempted but **could not run**: the embedded distribution contains `postgres`, `initdb`, `pg_ctl`, but no `pg_dump`/`pg_restore`; no system client is installed. No backup or successful restore is claimed. An empty disposable restore target was created only and removed after verification; no application data was copied. Hosted encrypted backup/PITR, isolation, permissions, retention, deletion propagation, measured RPO/RTO and successful restore remain release blockers. Schema downgrade/reupgrade is not backup verification.

## Reproduction

From `backend/`, with a newly provisioned authorized disposable socket database and the variable supplied privately:

```sh
FIXNEAR_TEST_POSTGRES_URL="$DISPOSABLE_POSTGRES_URL" python -m pytest -q tests/test_postgresql_migrations.py
TZ=UTC FIXNEAR_TEST_POSTGRES_URL="$DISPOSABLE_POSTGRES_URL" python -m pytest -q
TZ=Asia/Kolkata FIXNEAR_TEST_POSTGRES_URL="$DISPOSABLE_POSTGRES_URL" python -m pytest -q
ALEMBIC_DATABASE_URL="$DISPOSABLE_POSTGRES_URL" python -m alembic upgrade head
ALEMBIC_DATABASE_URL="$DISPOSABLE_POSTGRES_URL" python -m alembic current
```

Do not copy local trust/socket/test URL conventions into production. A qualified database owner must rehearse approved hosted PostgreSQL version, pooler mode, privileges, migration lock/time budget, representative data and restore before approving staging or pilot use.
