"""Owner household profile and explicit seller warranties.

Revision ID: 0021_household_seller_warranty
Revises: 0020_booking_matching
"""

from alembic import op
import sqlalchemy as sa

revision = "0021_household_seller_warranty"
down_revision = "0020_booking_matching"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "household_profiles",
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_household_name_nonempty"),
        sa.Column(
            "customer_user_id",
            sa.Uuid(),
            sa.ForeignKey("customer_profiles.user_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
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
    )
    op.create_table(
        "warranty_revisions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "warranty_id",
            sa.Uuid(),
            sa.ForeignKey("warranty_records.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
        ),
        sa.Column("previous_values", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_warranty_revisions_warranty_id", "warranty_revisions", ["warranty_id"]
    )
    with op.batch_alter_table("warranty_records") as batch:
        batch.drop_constraint("ck_warranty_records_type", type_="check")
        batch.create_check_constraint(
            "ck_warranty_records_type",
            "warranty_type IN ('manufacturer', 'seller', 'extended', 'service', 'part')",
        )


def downgrade():
    # Refuse a lossy downgrade rather than silently relabelling seller coverage.
    if op.get_bind().scalar(
        sa.text("SELECT count(*) FROM warranty_records WHERE warranty_type = 'seller'")
    ):
        raise RuntimeError(
            "Seller warranties must be explicitly migrated before downgrade"
        )
    with op.batch_alter_table("warranty_records") as batch:
        batch.drop_constraint("ck_warranty_records_type", type_="check")
        batch.create_check_constraint(
            "ck_warranty_records_type",
            "warranty_type IN ('manufacturer', 'extended', 'service', 'part')",
        )
    op.drop_table("warranty_revisions")
    op.drop_table("household_profiles")
