"""Extend existing document and booking metadata without duplicating records."""

import sqlalchemy as sa
from alembic import op

revision = "0016_private_media"
down_revision = "0015_notification_delivery"
branch_labels = None
depends_on = None

STATES = "'pending_upload', 'receiving', 'uploaded', 'validated', 'available', 'failed', 'rejected', 'quarantined', 'deleted'"
STRINGS = {
    "sanitized_filename": 160,
    "detected_mime": 120,
    "file_extension": 12,
    "checksum_sha256": 64,
    "source_checksum_sha256": 64,
    "upload_token_hash": 64,
}
DATES = ("intent_expires_at", "deleted_at", "purge_after")
TABLES = ("appliance_documents", "booking_attachments")


def upgrade():
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"ck_{table}_status", type_="check")
            batch.create_check_constraint(f"ck_{table}_status", f"status IN ({STATES})")
            for name, length in STRINGS.items():
                batch.add_column(sa.Column(name, sa.String(length), nullable=True))
            for name in DATES:
                batch.add_column(
                    sa.Column(name, sa.DateTime(timezone=True), nullable=True)
                )
            batch.add_column(
                sa.Column(
                    "scan_status",
                    sa.String(24),
                    nullable=False,
                    server_default=sa.text("'not_scanned'"),
                )
            )
            batch.add_column(
                sa.Column(
                    "retention_status",
                    sa.String(24),
                    nullable=False,
                    server_default=sa.text("'retain'"),
                )
            )
            batch.add_column(
                sa.Column(
                    "updated_at",
                    sa.DateTime(timezone=True),
                    nullable=False,
                    server_default=sa.func.now(),
                )
            )
            batch.create_index(
                f"uq_{table}_storage", ["storage_provider", "storage_key"], unique=True
            )
            batch.create_index(f"ix_{table}_cleanup", ["status", "purge_after"])
        # Legacy uploaded records deliberately remain NOT available: they have no
        # server validation/checksum. No legacy bytes are trusted or backfilled.


def downgrade():
    for table in reversed(TABLES):
        op.execute(
            sa.text(
                f"UPDATE {table} SET status = CASE WHEN status IN ('available', 'validated') THEN 'uploaded' ELSE 'failed' END WHERE status NOT IN ('pending_upload', 'uploaded', 'failed')"
            )
        )
        with op.batch_alter_table(table) as batch:
            batch.drop_index(f"ix_{table}_cleanup")
            batch.drop_index(f"uq_{table}_storage")
            batch.drop_constraint(f"ck_{table}_status", type_="check")
            batch.create_check_constraint(
                f"ck_{table}_status",
                "status IN ('pending_upload', 'uploaded', 'failed')",
            )
            for name in (
                *STRINGS,
                *DATES,
                "scan_status",
                "retention_status",
                "updated_at",
            ):
                batch.drop_column(name)
