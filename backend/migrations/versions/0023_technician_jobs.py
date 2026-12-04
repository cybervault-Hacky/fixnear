"""Structured invitation rejection and technician operational review requests.

Revision ID: 0023_technician_jobs
Revises: 0022_booking_lifecycle
"""

from alembic import op
import sqlalchemy as sa

revision = "0023_technician_jobs"
down_revision = "0022_booking_lifecycle"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("booking_match_offers") as batch:
        batch.add_column(sa.Column("rejection_reason", sa.String(32)))
        batch.add_column(sa.Column("rejection_note", sa.String(500)))
        batch.create_check_constraint(
            "ck_offer_rejection_reason",
            "rejection_reason IS NULL OR rejection_reason IN ('schedule_conflict', 'outside_expertise', 'travel_constraints', 'equipment', 'other', 'not_specified')",
        )
    op.create_table(
        "technician_job_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "technician_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("reason_code", sa.String(24), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("requested_window", sa.JSON()),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("reviewed_by_user_id", sa.Uuid(), sa.ForeignKey("app_users.id")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("review_note", sa.Text()),
        sa.CheckConstraint(
            "kind IN ('cannot_attend', 'cannot_complete', 'reschedule')",
            name="ck_job_report_kind",
        ),
        sa.CheckConstraint(
            "reason_code IN ('schedule_conflict', 'illness', 'equipment', 'safety', 'other')",
            name="ck_job_report_reason",
        ),
        sa.CheckConstraint(
            "state IN ('pending', 'resolved', 'declined')", name="ck_job_report_state"
        ),
        sa.CheckConstraint(
            "(state = 'pending' AND reviewed_by_user_id IS NULL AND reviewed_at IS NULL) OR (state <> 'pending' AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_job_report_review",
        ),
    )
    op.create_index(
        "ix_job_report_booking", "technician_job_reports", ["booking_id", "created_at"]
    )
    op.create_index(
        "ix_job_report_queue", "technician_job_reports", ["state", "created_at"]
    )


def downgrade():
    # Operational reports/reasons are audit records. Refuse silent destructive rollback.
    connection = op.get_bind()
    if connection.scalar(
        sa.text("SELECT count(*) FROM technician_job_reports")
    ) or connection.scalar(
        sa.text(
            "SELECT count(*) FROM booking_match_offers WHERE rejection_reason IS NOT NULL OR rejection_note IS NOT NULL"
        )
    ):
        raise RuntimeError(
            "Preserve technician operational/rejection audit records before downgrade."
        )
    op.drop_table("technician_job_reports")
    with op.batch_alter_table("booking_match_offers") as batch:
        batch.drop_constraint("ck_offer_rejection_reason", type_="check")
        batch.drop_column("rejection_note")
        batch.drop_column("rejection_reason")
