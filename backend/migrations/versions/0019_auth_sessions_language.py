"""Durable hashed logout revocation and explicit technician language preference.

Revision ID: 0019_auth_sessions_language
Revises: 0018_operations_boolean_default
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019_auth_sessions_language"
down_revision: str | None = "0018_operations_boolean_default"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "auth_session_revocations",
        sa.Column("session_key", sa.String(64), primary_key=True),
        sa.Column(
            "revoked_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    # Nullable preserves existing professionals without inventing their preference.
    op.add_column(
        "technician_profiles",
        sa.Column("preferred_language", sa.String(2), nullable=True),
    )
    with op.batch_alter_table("technician_profiles") as batch:
        batch.create_check_constraint(
            "ck_technician_profiles_language",
            "preferred_language IS NULL OR preferred_language IN ('en', 'hi', 'mr')",
        )


def downgrade() -> None:
    with op.batch_alter_table("technician_profiles") as batch:
        batch.drop_constraint("ck_technician_profiles_language", type_="check")
        batch.drop_column("preferred_language")
    op.drop_table("auth_session_revocations")
