"""Explicit expiring availability and fail-closed legacy location consent reset.

Revision ID: 0024_technician_presence
Revises: 0023_technician_jobs
"""

from alembic import op
import sqlalchemy as sa

revision = "0024_technician_presence"
down_revision = "0023_technician_jobs"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "technician_presence",
        sa.Column(
            "technician_user_id",
            sa.Uuid(),
            sa.ForeignKey("technician_profiles.user_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("state", sa.String(8), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("state IN ('online', 'offline')", name="ck_presence_state"),
        sa.CheckConstraint(
            "(state = 'online' AND expires_at IS NOT NULL) OR (state = 'offline' AND expires_at IS NULL)",
            name="ck_presence_expiry",
        ),
    )
    op.create_index("ix_presence_expiry", "technician_presence", ["expires_at"])
    # Previous rows used receive-time when capture time was missing. Never guess
    # provenance. Revoke every old fix/consent; a fresh explicit opt-in is needed.
    op.execute(
        sa.text(
            "UPDATE booking_location_sharing SET state='stopped', latitude=NULL, longitude=NULL, accuracy_meters=NULL, location_updated_at=NULL"
        )
    )


def downgrade():
    op.drop_table("technician_presence")
    # Clearing old coordinates/consent is intentionally irreversible.
