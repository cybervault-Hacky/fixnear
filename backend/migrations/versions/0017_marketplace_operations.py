"""Operational refund review, coverage switches and operational notification sources."""

import sqlalchemy as sa
from alembic import op

revision = "0017_marketplace_operations"
down_revision = "0016_private_media"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("technician_coverage_areas") as batch:
        batch.add_column(
            sa.Column(
                "is_active", sa.Boolean(), nullable=False, server_default=sa.true()
            )
        )
    op.create_table(
        "refund_review_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "payment_attempt_id",
            sa.Uuid(),
            sa.ForeignKey("simulated_payment_attempts.id", ondelete="RESTRICT"),
        ),
        sa.Column("amount_paise", sa.BigInteger()),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column(
            "status",
            sa.String(24),
            nullable=False,
            server_default=sa.text("'requested'"),
        ),
        sa.Column(
            "requested_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="RESTRICT"),
        ),
        sa.Column("decision_reason", sa.String(1000)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('requested', 'under_review', 'rejected')",
            name="ck_refund_review_status",
        ),
        sa.CheckConstraint(
            "amount_paise IS NULL OR amount_paise > 0", name="ck_refund_review_amount"
        ),
        sa.CheckConstraint(
            "amount_paise IS NULL OR payment_attempt_id IS NOT NULL",
            name="ck_refund_review_payment",
        ),
    )
    op.create_index(
        "ix_refund_review_booking",
        "refund_review_requests",
        ["booking_id", "created_at"],
    )
    op.create_index(
        "ix_refund_review_status", "refund_review_requests", ["status", "created_at"]
    )
    op.create_index(
        "uq_refund_review_open_booking",
        "refund_review_requests",
        ["booking_id"],
        unique=True,
        sqlite_where=sa.text("status IN ('requested', 'under_review')"),
        postgresql_where=sa.text("status IN ('requested', 'under_review')"),
    )
    with op.batch_alter_table("in_app_notifications") as batch:
        batch.alter_column("booking_event_id", existing_type=sa.Uuid(), nullable=True)
        batch.add_column(sa.Column("operations_event_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_notification_operation",
            "operations_audit_events",
            ["operations_event_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.create_unique_constraint(
            "uq_notification_operations_recipient",
            ["operations_event_id", "recipient_user_id"],
        )
        batch.create_check_constraint(
            "ck_notification_source",
            "(booking_event_id IS NOT NULL AND operations_event_id IS NULL) OR (booking_event_id IS NULL AND operations_event_id IS NOT NULL)",
        )


def downgrade():
    # Refuse lossy downgrade if new operational notifications exist (including queued
    # deliveries). Never silently remove user history or fabricate booking sources.
    connection = op.get_bind()
    if not op.get_context().as_sql:
        if connection.scalar(
            sa.text(
                "SELECT COUNT(*) FROM in_app_notifications WHERE operations_event_id IS NOT NULL"
            )
        ):
            raise RuntimeError(
                "Operational notifications exist. Export/retention review required before downgrade."
            )
        if connection.scalar(sa.text("SELECT COUNT(*) FROM refund_review_requests")):
            raise RuntimeError(
                "Refund review history exists. Export/retention review required before downgrade."
            )
    with op.batch_alter_table("in_app_notifications") as batch:
        batch.drop_constraint("ck_notification_source", type_="check")
        batch.drop_constraint("uq_notification_operations_recipient", type_="unique")
        batch.drop_constraint("fk_notification_operation", type_="foreignkey")
        batch.drop_column("operations_event_id")
        batch.alter_column("booking_event_id", existing_type=sa.Uuid(), nullable=False)
    op.drop_index("uq_refund_review_open_booking", table_name="refund_review_requests")
    op.drop_index("ix_refund_review_status", table_name="refund_review_requests")
    op.drop_index("ix_refund_review_booking", table_name="refund_review_requests")
    op.drop_table("refund_review_requests")
    with op.batch_alter_table("technician_coverage_areas") as batch:
        batch.drop_column("is_active")
