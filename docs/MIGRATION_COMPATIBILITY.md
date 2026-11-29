# Migration compatibility decision — Phase20

## Decision and release provenance

Revision `0007_operations` is present in merged base commit `b34d9c9bbbf8acccf499d792960f70fd435cd10d` (blob `52cd59ef747ecf468c20ee04a9f0b3087542009b`). GitHub release listing returned no releases; this is NOT evidence that no installation applied the revision. No hosted database or deployment inventory was supplied or contacted. Treat the revision as published. Local SQLite migration tests have applied it; Phase19 PostgreSQL reached 0006 only.

The unmodified fresh PostgreSQL chain was reproduced before editing: `operations_audit_events.is_internal BOOLEAN DEFAULT 0 NOT NULL` is rejected with `DatatypeMismatch`. Intended model default is SQLAlchemy `false()` and Python `False`. On SQLite integer zero is the equivalent false value; on PostgreSQL integer expressions are not Boolean defaults. All later revisions descend from 0007. A forward revision cannot run before this failure; stamping past it or creating tables from models is not a migration repair.

## Narrow historical compatibility exception

Phase20 makes exactly one historical DDL correction: 0007 `server_default=sa.text('0')` becomes `server_default=sa.false()`. IDs, dependency edges, column type/nullability, audit visibility semantics and all existing rows are unchanged. No financial migration is changed. SQLite compiles this portable Boolean expression to zero; PostgreSQL compiles it to false. This exception is unavoidable for the existing fresh-install path and is explicitly documented rather than silently rewriting published history.

New forward revision `0018_operations_boolean_default` (parent `0017_marketplace_operations`) normalizes only the same column default for installations that already applied 0007 or used a reviewed local PostgreSQL workaround. No UPDATE/backfill, table truncation, ledger action or data deletion is performed. Existing true/false rows must be preserved. Alembic does not re-execute corrected 0007 on an already-versioned database.

## Installation classes and safe recovery

- **Fresh / failed transactional PostgreSQL install:** inspect actual schema and `alembic current`; confirm failed DDL was fully rolled back. Run the corrected supported chain normally. Never stamp or assume a failed install is empty without inspecting it.
- **Existing 0006 database:** take a verified backup/checkpoint and review schema drift, then controlled `upgrade head` executes corrected 0007 and subsequent revisions. Preserve application data; test this class separately from fresh installation.
- **Existing 0007–0017 database:** do not downgrade or rerun 0007. Compare actual Boolean type, nullability and default with the expected schema; investigate drift rather than casting arbitrary types. Normal upgrade reaches 0018 and changes the default only.
- **Already current 0018:** repeat upgrade must be a no-op with preserved data and version.
- **SQLite:** portable historical correction retains false/zero semantics; the forward revision uses batch alteration because SQLite cannot directly alter a default. Backup and validate all related records before a real SQLite upgrade. PostgreSQL is the intended production path; historical SQLite service-seed foreign-key formatting defects remain separately documented, not concealed by this correction.
- **Unexpected/manual partial schema:** stop. Export/backup and obtain qualified database review; no automated stamp, data-clearing workaround, or unreviewed repair is provided.

Downgrading 0018 to 0017 deliberately retains the valid false default: it is a semantic no-op and must not recreate invalid PostgreSQL `DEFAULT 0`. Earlier destructive downgrades remove fields/tables and require explicit approval/backup. Existing 0017 downgrade refuses to destroy operational notification/refund-review history; that protection remains. Test downgrades only on disposable databases unless a qualified operator approves a recovery plan.

If migration fails, stop writers, retain the error metadata and inspect revision/schema state. PostgreSQL transactional DDL should roll back; verify it rather than assuming success. Do not run old artifacts with a new schema without compatibility review. Restore into a new isolated target from the approved checkpoint if necessary, reconcile intervening writes, validate and explicitly approve reopening. See `DATABASE_BACKUP_AND_RECOVERY.md` and `POSTGRESQL_VERIFICATION.md` for evidence and limits. No production database was connected, migrated or backed up by Phase20.

## Immutable-history boundaries

Only the Boolean default in 0007 is historically corrected. All other original revision bytes and dependencies must match the Phase20 initial hash inventory. Revision 0018 is additive migration history. Phase13 remains parked. Verification must include real fresh/head, earliest/predecessor/current upgrades, both Boolean values, omitted-column default, FKs, unique indexes, rollback and app readiness—not just offline SQL compilation. Record actual results in the Phase20 report; this decision document alone is not proof of success.
