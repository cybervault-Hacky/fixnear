"""Normalize the audit visibility default without changing stored values.

Fresh PostgreSQL needs the documented one-expression 0007 compatibility correction.
Existing installations receive this forward-only default normalization.
"""

import sqlalchemy as sa
from alembic import op

revision = "0018_operations_boolean_default"
down_revision = "0017_marketplace_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("operations_audit_events") as batch:
        batch.alter_column(
            "is_internal",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.false(),
        )


def downgrade() -> None:
    # Keep the valid, semantically identical false default. Reintroducing integer
    # zero would break PostgreSQL; no data or schema needs to be removed here.
    pass
