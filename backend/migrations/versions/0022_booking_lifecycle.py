"""Complete customer/technician booking lifecycle, confirmation and reschedule history.

Revision ID: 0022_booking_lifecycle
Revises: 0021_household_seller_warranty
"""

from alembic import op
import sqlalchemy as sa

revision = "0022_booking_lifecycle"
down_revision = "0021_household_seller_warranty"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("bookings") as batch:
        batch.drop_constraint("ck_bookings_status", type_="check")
        batch.create_check_constraint(
            "ck_bookings_status",
            "status IN ('requested', 'assigned', 'accepted', 'preparing', "
            "'inspection_pending', 'quote_pending', 'quote_rejected', 'approved', "
            "'in_progress', 'completed', 'cancelled')",
        )
        batch.add_column(
            sa.Column(
                "completion_state",
                sa.String(24),
                nullable=False,
                server_default=sa.text("'not_submitted'"),
            )
        )
        batch.add_column(
            sa.Column("cancelled_by_role", sa.String(16), nullable=True)
        )
        batch.create_check_constraint(
            "ck_bookings_completion_state",
            "completion_state IN ('not_submitted', 'pending_confirmation', "
            "'confirmed', 'issue_reported')",
        )
        batch.create_check_constraint(
            "ck_bookings_cancelled_by_role",
            "cancelled_by_role IS NULL OR cancelled_by_role IN "
            "('customer', 'technician', 'admin')",
        )
    op.create_index(
        "ix_bookings_completion_state",
        "bookings",
        ["completion_state", "created_at"],
    )

    op.create_table(
        "booking_progress_updates",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "author_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_booking_progress_booking_created",
        "booking_progress_updates",
        ["booking_id", "created_at"],
    )
    op.create_table(
        "booking_progress_evidence",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "progress_id",
            sa.Uuid(),
            sa.ForeignKey("booking_progress_updates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "attachment_id",
            sa.Uuid(),
            sa.ForeignKey("booking_attachments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "progress_id",
            "attachment_id",
            name="uq_booking_progress_evidence_attachment",
        ),
    )
    op.create_index(
        "ix_booking_progress_evidence_progress",
        "booking_progress_evidence",
        ["progress_id"],
    )

    op.create_table(
        "booking_completions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "submitted_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "state",
            sa.String(24),
            nullable=False,
            server_default=sa.text("'pending_customer'"),
        ),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("booking_id", name="uq_booking_completions_booking"),
        sa.CheckConstraint(
            "state IN ('pending_customer', 'confirmed', 'issue_reported')",
            name="ck_booking_completions_state",
        ),
    )
    op.create_index(
        "ix_booking_completions_state_submitted",
        "booking_completions",
        ["state", "submitted_at"],
    )
    op.create_table(
        "booking_completion_evidence",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "completion_id",
            sa.Uuid(),
            sa.ForeignKey("booking_completions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "attachment_id",
            sa.Uuid(),
            sa.ForeignKey("booking_attachments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "completion_id",
            "attachment_id",
            name="uq_booking_completion_evidence_attachment",
        ),
    )
    op.create_index(
        "ix_booking_completion_evidence_completion",
        "booking_completion_evidence",
        ["completion_id"],
    )

    op.create_table(
        "booking_issue_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "completion_id",
            sa.Uuid(),
            sa.ForeignKey("booking_completions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reported_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column(
            "state",
            sa.String(16),
            nullable=False,
            server_default=sa.text("'open'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IN ('incomplete_work', 'quality_concern', "
            "'damage_or_safety', 'other')",
            name="ck_booking_issue_reports_category",
        ),
        sa.CheckConstraint(
            "state IN ('open', 'resolved', 'closed')",
            name="ck_booking_issue_reports_state",
        ),
    )
    op.create_index(
        "ix_booking_issue_reports_booking_created",
        "booking_issue_reports",
        ["booking_id", "created_at"],
    )

    op.create_table(
        "booking_reschedules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_role", sa.String(16), nullable=False),
        sa.Column("previous_date", sa.Date(), nullable=False),
        sa.Column("previous_start", sa.Time(), nullable=False),
        sa.Column("previous_end", sa.Time(), nullable=False),
        sa.Column("previous_timezone", sa.String(64), nullable=False),
        sa.Column("new_date", sa.Date(), nullable=False),
        sa.Column("new_start", sa.Time(), nullable=False),
        sa.Column("new_end", sa.Time(), nullable=False),
        sa.Column("new_timezone", sa.String(64), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "actor_role IN ('customer', 'technician', 'admin')",
            name="ck_booking_reschedules_actor_role",
        ),
        sa.CheckConstraint(
            "previous_start < previous_end and new_start < new_end",
            name="ck_booking_reschedules_windows",
        ),
    )
    op.create_index(
        "ix_booking_reschedules_booking_created",
        "booking_reschedules",
        ["booking_id", "created_at"],
    )

    with op.batch_alter_table("appliance_service_history") as batch:
        batch.drop_constraint(
            "ck_service_history_completion_status", type_="check"
        )
        batch.create_check_constraint(
            "ck_service_history_completion_status",
            "completion_status IN ('completed', 'disputed')",
        )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT count(*) FROM appliance_service_history "
            "WHERE completion_status = 'disputed'"
        )
    ):
        raise RuntimeError(
            "Disputed service history must be explicitly resolved before downgrade"
        )
    with op.batch_alter_table("appliance_service_history") as batch:
        batch.drop_constraint(
            "ck_service_history_completion_status", type_="check"
        )
        batch.create_check_constraint(
            "ck_service_history_completion_status",
            "completion_status IN ('completed')",
        )
    op.drop_table("booking_reschedules")
    op.drop_table("booking_issue_reports")
    op.drop_table("booking_completion_evidence")
    op.drop_table("booking_completions")
    op.drop_table("booking_progress_evidence")
    op.drop_table("booking_progress_updates")
    op.drop_index("ix_bookings_completion_state", table_name="bookings")
    with op.batch_alter_table("bookings") as batch:
        batch.drop_constraint("ck_bookings_cancelled_by_role", type_="check")
        batch.drop_constraint("ck_bookings_completion_state", type_="check")
        batch.drop_column("cancelled_by_role")
        batch.drop_column("completion_state")
        batch.drop_constraint("ck_bookings_status", type_="check")
        batch.create_check_constraint(
            "ck_bookings_status",
            "status IN ('requested', 'assigned', 'accepted', 'inspection_pending', "
            "'quote_pending', 'quote_rejected', 'approved', 'in_progress', "
            "'completed', 'cancelled')",
        )