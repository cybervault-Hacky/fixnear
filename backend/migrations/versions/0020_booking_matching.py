"""Persist expiring booking matching rounds and technician invitations.

Revision ID: 0020_booking_matching
Revises: 0019_auth_sessions_language
"""

from alembic import op
import sqlalchemy as sa

revision = "0020_booking_matching"
down_revision = "0019_auth_sessions_language"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "booking_matching",
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "state IN ('offers_pending', 'no_candidates', 'expired', 'accepted', 'closed')",
            name="ck_booking_matching_state",
        ),
        sa.CheckConstraint("attempt >= 1", name="ck_booking_matching_attempt"),
    )
    op.create_table(
        "booking_match_offers",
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
            sa.ForeignKey("technician_profiles.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint(
            "booking_id",
            "attempt",
            "technician_user_id",
            name="uq_booking_offer_attempt_technician",
        ),
        sa.CheckConstraint(
            "state IN ('pending', 'accepted', 'declined', 'expired', 'withdrawn')",
            name="ck_booking_offer_state",
        ),
        sa.CheckConstraint("attempt >= 1", name="ck_booking_offer_attempt"),
    )
    op.create_index(
        "ix_booking_offer_inbox",
        "booking_match_offers",
        ["technician_user_id", "state", "expires_at"],
    )
    op.create_index(
        "ix_booking_offer_round",
        "booking_match_offers",
        ["booking_id", "attempt", "state"],
    )


def downgrade() -> None:
    op.drop_table("booking_match_offers")
    op.drop_table("booking_matching")
