# Database backup, migration safety and recovery

**Not a verified hosted backup plan.** No managed PostgreSQL account, encrypted backup destination, backup job, PITR service, restore credentials or real data has been supplied. A release owner/database professional must approve and rehearse this plan before real records. Proposed objectives below are decision fields, not achieved guarantees.

## Current evidence and hard stop

A disposable sandbox PostgreSQL **17.6** Unix-socket server was used. Fresh `alembic upgrade head` fails at historical `0007_operations`: `operations_audit_events.is_internal BOOLEAN DEFAULT 0` is invalid PostgreSQL DDL. The transaction rolled back all fresh public tables. A separate database upgraded through `0006_homepassport`, downgraded to `0005_location_visits` and re-upgraded to 0006; a subsequent head upgrade failed at 0007 and retained 0006 without a partial operations table. Six seeded services correctly reference categories on PostgreSQL; all constraints at that prefix are validated. The six SQLite seed FK violations noted in older reports are **not evidence that PostgreSQL has the same problem**.

Historical revisions were not changed. A forward revision cannot fix DDL that fails before it is reached. Obtain explicit approval for a minimal reviewed bootstrap/compatibility repair rather than editing history silently, stamping past it, suppressing constraints or using model creation as a release migration. Full fresh/head/upgrade/rollback evidence beyond 0006 remains blocked.

Independent-session queue, assignment and idempotency tests use temporary schemas created from current SQLAlchemy models. They are bounded service/transaction evidence, not migration or production backup evidence. Never use their `create_all()` fixture against a production schema.

## Ownership and objectives to approve

| Item                                         | Required decision before real records                                                                                 |
| -------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Accountable restore operator + backup deputy | Named qualified adult/operator, least-privilege access and 24h incident escalation arrangement                        |
| RPO                                          | Business-approved maximum tolerable committed-data loss; choose PITR/WAL frequency to meet it                         |
| RTO                                          | Business-approved outage tolerance including provisioning, validation and reopening                                   |
| Retention                                    | Separate DB snapshots/WAL, media, audit, location and deletion-request policy; legal review and immutable/hold policy |
| Storage location                             | Approved region, encryption/KMS custody, restricted off-account/off-instance destination, costs and expiry            |
| Restore cadence                              | Scheduled isolated restore drill and post-schema-change drill; record actual timings and row/constraint checks        |

## Backup design (not configured)

1. Use managed automated encrypted snapshots plus continuous WAL/PITR if approved by the selected provider. Confirm actual WAL archive lag and restore window, not merely a dashboard toggle.
2. Add least-privilege logical exports where appropriate. Use a matching supported PostgreSQL client, secret-manager/service credentials, a protected `.pgpass`/service definition rather than passwords on command lines, restrictive filesystem permissions, and encrypted restricted output. Never check dumps or WAL into this repository.
3. A future operator command pattern is `pg_dump --format=custom --file="$ENCRYPTED_WORKDIR/db.dump" --dbname=service=fixnear_backup`; the encryption wrapper/mount and service credential must be real and approved. This command has **not** been run or verified here. Inspect exit codes and `pg_restore --list`; archive existence alone is not restore validation.
4. Record application artifact ID, Alembic revision, DB engine/extensions/locale, snapshot timestamp and object-storage inventory/version checkpoint. Database backup alone does not preserve private media; document object versioning/replication and metadata reconciliation. Production object storage is not yet implemented.
5. Monitor job failures, age of latest restorable checkpoint, WAL gaps, storage exhaustion and key expiry; send an actual tested alert to a named human. Do not log DSNs, dump contents, private addresses, GPS or identity documents.
6. Test access separation: runtime role cannot drop schema/read backups; migration role only during release job; restore credentials/KMS available to approved recovery operators, not in application runtime.

## Isolated restore drill

- Obtain authorization; restore only into a new isolated database/network/storage namespace, never over the source. Disable all external sends/workers/payment simulations and public ingress before restoring.
- Verify artifact/dump integrity, decryption keys, version/extension compatibility and restore into an empty target. Use `pg_restore --exit-on-error --no-owner` with the approved service and restore-role grants; restore roles/ownership explicitly as reviewed. Test large-object/extension handling if used by the selected provider.
- Check Alembic revision, validated FKs/checks/unique indexes, sequence/identity values, row counts and domain invariants: active admins, owner links, assignment/event order, quote revisions/approvals, warranty/claim links, private media manifests, audit continuity, notification recipient/source uniqueness and processing leases. Do not invent expected business row counts.
- Run read-only staging smoke followed by authorized synthetic mutations, UTC/India-day boundary checks and restore-compatible application tests. Verify denied-role/ownership paths as well as success.
- Resolve interrupted queue leases with approved recovery rules; idempotency keys must survive restore. No notification simulation against customer jobs, real financial execution or unreviewed replay of provider events.
- Reconcile restored metadata with private objects/deletions/holds; avoid resurrecting objects that should be deleted or releasing quarantined evidence. Ensure retention/deletion requests remain enforceable across backups.
- Record actual recovery point, elapsed restoration/validation time, failures and approver. Compare to approved RPO/RTO; schedule fixes and repeat. No hosted restore completion is claimed by Phase19.

## Migration/release rollback

Before release: verify source revision and target revision, review generated SQL on the real dialect, backup checkpoint, table size/lock budget and application/schema compatibility. Use bounded runtime pools and timeouts; migrations use their separate controlled role/connection and are **not** governed by runtime statement timeout settings. Monitor locks and stop instead of leaving an uncontrolled DDL wait.

Prefer expand/contract migrations and application rollback with compatible additive schema. A downgrade may drop data: do not run it casually on customer data. The local 0006→0005→0006 drill used disposable data only and does not certify whole-chain downgrade safety.

If an incompatible migration or integrity incident occurs: stop intake, isolate writers and external jobs, preserve the failed state and logs, choose reviewed forward-fix versus isolated checkpoint/PITR restore, evaluate writes since the checkpoint, restore to a **new target**, validate, then atomically redirect approved application instances. Retain old data for authorized reconciliation. Backups do not justify silently losing customer edits. A named operator and qualified incident/business owner must authorize reopening.

## Reproducing the local concurrency tests

`tests/test_postgresql_readiness.py` accepts `FIXNEAR_TEST_POSTGRES_URL` only for `postgresql+psycopg`, a Unix socket under `/tmp/` and a database named `fixnear_test_*`. It creates and drops only randomized `phase19_test_*` schemas. Never loosen the guard to point it at a hosted or production database. Run from `backend/`:

```sh
# Supply the actual disposable local URL privately in the environment.
TZ=UTC python -m pytest -q tests/test_postgresql_readiness.py
TZ=Asia/Kolkata python -m pytest -q tests/test_postgresql_readiness.py
```

Without that environment the four tests skip explicitly. Ordinary backend tests remain primarily SQLite/offline. The local server is not exposed on TCP; it is not a hosted migration/backup/availability claim.
