"""Private assignment-scoped booking communication.

Revision ID: 0025_booking_communication
Revises: 0024_technician_presence
"""

from alembic import op
import sqlalchemy as sa

revision = "0025_booking_communication"
down_revision = "0024_technician_presence"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "bookings",
        sa.Column(
            "communication_epoch", sa.Integer(), server_default="1", nullable=False
        ),
    )
    op.create_table(
        "booking_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("epoch", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "sender_user_id", sa.Uuid(), sa.ForeignKey("app_users.id"), nullable=False
        ),
        sa.Column(
            "recipient_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id"),
            nullable=False,
        ),
        sa.Column("body", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("epoch >= 1", name="ck_message_epoch"),
    )
    op.create_index(
        "ix_message_thread",
        "booking_messages",
        ["booking_id", "epoch", "position"],
        unique=True,
    )
    op.create_index("ix_message_expiry", "booking_messages", ["expires_at"])
    op.create_table(
        "communication_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("epoch", sa.Integer(), nullable=False),
        sa.Column(
            "reporter_user_id", sa.Uuid(), sa.ForeignKey("app_users.id"), nullable=False
        ),
        sa.Column("message_id", sa.Uuid(), sa.ForeignKey("booking_messages.id")),
        sa.Column("category", sa.String(24), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("state", sa.String(16), nullable=False, server_default="open"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(), sa.ForeignKey("app_users.id")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("review_reason", sa.Text()),
        sa.CheckConstraint(
            "state IN ('open','restricted','resolved')",
            name="ck_communication_report_state",
        ),
    )
    op.create_index(
        "ix_communication_report_queue",
        "communication_reports",
        ["state", "created_at"],
    )
    op.create_index(
        "ix_communication_report_thread",
        "communication_reports",
        ["booking_id", "epoch"],
    )


def downgrade():
    bind = op.get_bind()
    if (
        bind.execute(sa.text("SELECT count(*) FROM booking_messages")).scalar()
        or bind.execute(sa.text("SELECT count(*) FROM communication_reports")).scalar()
    ):
        raise RuntimeError("Preserve booking communication before downgrade")
    op.drop_table("communication_reports")
    op.drop_table("booking_messages")
    op.drop_column("bookings", "communication_epoch")
