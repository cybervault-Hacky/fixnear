"""Phase15 PriceLock invoices, credit notes, pricing rules, and seller disclosures.

Adds audited admin pricing rules (platform fee, tax, permanently disabled
discount reserve), per-service base-price references, immutable invoice records
with credit-note corrections, and Phase15 quote columns: a mandatory revision
reason on revisions, technician-supplied-part seller disclosures, and the
line authorship source. Extends the quote line-type check constraint with the
server-managed platform_fee/discount/wallet_credit categories.

Revision ID: 0026_pricelock_invoices
Revises: 0025_booking_communication
"""

import uuid

from alembic import op
import sqlalchemy as sa

revision = "0026_pricelock_invoices"
down_revision = "0025_booking_communication"
branch_labels = None
depends_on = None

EXTENDED_LINE_TYPES = (
    "inspection",
    "labour",
    "part",
    "additional_fee",
    "tax",
    "platform_fee",
    "discount",
    "wallet_credit",
)
ORIGINAL_LINE_TYPES = ("inspection", "labour", "part", "additional_fee", "tax")
NEW_LINE_TYPES = ("platform_fee", "discount", "wallet_credit")


def _in_list(values: tuple[str, ...]) -> str:
    return "(" + ", ".join(f"'{value}'" for value in values) + ")"


def upgrade() -> None:
    with op.batch_alter_table("booking_quotes") as batch:
        batch.add_column(
            sa.Column("revision_reason", sa.String(1000), nullable=True)
        )

    with op.batch_alter_table("booking_quote_line_items") as batch:
        batch.add_column(
            sa.Column(
                "line_source",
                sa.String(16),
                nullable=False,
                server_default=sa.text("'technician'"),
            )
        )
        batch.add_column(
            sa.Column(
                "seller_user_id",
                sa.Uuid(),
                sa.ForeignKey(
                    "app_users.id",
                    ondelete="SET NULL",
                    name="fk_booking_quote_line_items_seller_user_id",
                ),
                nullable=True,
            )
        )
        batch.add_column(sa.Column("warranty_note", sa.String(240), nullable=True))
        batch.add_column(sa.Column("return_note", sa.String(240), nullable=True))
        batch.add_column(sa.Column("availability_note", sa.String(240), nullable=True))
        batch.drop_constraint("ck_booking_quote_line_items_type", type_="check")
        batch.create_check_constraint(
            "ck_booking_quote_line_items_type",
            f"line_type IN {_in_list(EXTENDED_LINE_TYPES)}",
        )
        batch.create_check_constraint(
            "ck_booking_quote_line_items_source",
            "line_source IN ('technician', 'platform')",
        )
        batch.create_check_constraint(
            "ck_booking_quote_line_items_seller_scope",
            "(line_type = 'part' AND seller_user_id IS NOT NULL) OR "
            "(line_type <> 'part' AND seller_user_id IS NULL)",
        )

    op.create_table(
        "service_base_prices",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "service_id",
            sa.Uuid(),
            sa.ForeignKey("services.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("base_price_paise", sa.BigInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "updated_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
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
        sa.UniqueConstraint("service_id", name="uq_service_base_prices_service"),
        sa.CheckConstraint(
            "base_price_paise >= 0", name="ck_service_base_prices_nonnegative"
        ),
    )
    op.create_index(
        "ix_service_base_prices_active", "service_base_prices", ["is_active"]
    )

    op.create_table(
        "pricing_rules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("rule_key", sa.String(40), nullable=False),
        sa.Column(
            "is_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "config",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("legal_basis_note", sa.String(500), nullable=True),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "updated_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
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
        sa.UniqueConstraint("rule_key", name="uq_pricing_rules_key"),
        sa.CheckConstraint(
            "rule_key IN ('platform_fee', 'tax', 'discount')",
            name="ck_pricing_rules_key",
        ),
        sa.CheckConstraint(
            "rule_key <> 'discount' OR is_enabled IS NOT TRUE",
            name="ck_pricing_rules_discount_disabled",
        ),
        sa.CheckConstraint(
            "rule_key <> 'tax' OR is_enabled IS NOT TRUE OR "
            "(legal_basis_note IS NOT NULL AND length(trim(legal_basis_note)) >= 20)",
            name="ck_pricing_rules_tax_legal_basis",
        ),
    )
    # Every Phase15 policy ships disabled; administrators must explicitly
    # enable and justify each one. The discount policy is a Phase49 reserve.
    # The config column is rendered as a JSON document literal ('{}'), which
    # both PostgreSQL and SQLite accept for the JSON column.
    rules_table = sa.table(
        "pricing_rules",
        sa.column("id", sa.Uuid()),
        sa.column("rule_key", sa.String(40)),
        sa.column("is_enabled", sa.Boolean()),
        sa.column("config", sa.Text()),
    )
    op.bulk_insert(
        rules_table,
        [
            {
                "id": uuid.uuid4(),
                "rule_key": key,
                "is_enabled": False,
                "config": "{}",
            }
            for key in ("platform_fee", "tax", "discount")
        ],
    )

    op.create_table(
        "pricing_rule_audit_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("entity_type", sa.String(24), nullable=False),
        sa.Column("entity_key", sa.String(120), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("old_state", sa.JSON(), nullable=True),
        sa.Column("new_state", sa.JSON(), nullable=True),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column(
            "actor_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "entity_type IN ('service_base_price', 'pricing_rule')",
            name="ck_pricing_rule_audit_entity_type",
        ),
        sa.CheckConstraint(
            "action IN ('created', 'updated', 'deactivated')",
            name="ck_pricing_rule_audit_action",
        ),
        sa.CheckConstraint(
            "length(trim(reason)) >= 5", name="ck_pricing_rule_audit_reason_min"
        ),
    )
    op.create_index(
        "ix_pricing_rule_audit_entity_created",
        "pricing_rule_audit_events",
        ["entity_type", "entity_key", "created_at"],
    )
    op.create_index(
        "ix_pricing_rule_audit_actor_created",
        "pricing_rule_audit_events",
        ["actor_user_id", "created_at"],
    )

    op.create_table(
        "invoice_number_sequences",
        sa.Column("year", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column(
            "last_number",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.CheckConstraint(
            "last_number >= 0", name="ck_invoice_number_sequences_nonnegative"
        ),
    )

    op.create_table(
        "booking_invoices",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("invoice_number", sa.String(32), nullable=False),
        sa.Column(
            "booking_id",
            sa.Uuid(),
            sa.ForeignKey("bookings.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "quote_id",
            sa.Uuid(),
            sa.ForeignKey("booking_quotes.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("quote_version", sa.Integer(), nullable=False),
        sa.Column(
            "currency", sa.String(3), nullable=False, server_default=sa.text("'INR'")
        ),
        sa.Column("subtotal_paise", sa.BigInteger(), nullable=False),
        sa.Column("platform_fee_paise", sa.BigInteger(), nullable=False),
        sa.Column("tax_paise", sa.BigInteger(), nullable=False),
        sa.Column("discount_paise", sa.BigInteger(), nullable=False),
        sa.Column("total_paise", sa.BigInteger(), nullable=False),
        sa.Column("customer_name_snapshot", sa.String(120), nullable=True),
        sa.Column(
            "technician_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
        ),
        sa.Column("technician_name_snapshot", sa.String(120), nullable=True),
        sa.Column("service_slug_snapshot", sa.String(80), nullable=False),
        sa.Column("service_title_snapshot", sa.String(160), nullable=False),
        sa.Column(
            "status", sa.String(24), nullable=False, server_default=sa.text("'issued'")
        ),
        sa.Column(
            "issued_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="RESTRICT"),
            nullable=False,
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
        sa.UniqueConstraint("invoice_number", name="uq_booking_invoices_number"),
        sa.UniqueConstraint(
            "booking_id", "quote_id", name="uq_booking_invoices_booking_quote"
        ),
        sa.CheckConstraint("currency = 'INR'", name="ck_booking_invoices_currency"),
        sa.CheckConstraint(
            f"status IN {_in_list(('issued', 'partially_credited', 'fully_credited'))}",
            name="ck_booking_invoices_status",
        ),
        sa.CheckConstraint(
            "subtotal_paise >= 0 AND platform_fee_paise >= 0 AND tax_paise >= 0 "
            "AND discount_paise >= 0 AND total_paise >= 0",
            name="ck_booking_invoices_nonnegative",
        ),
        sa.CheckConstraint(
            "total_paise = subtotal_paise + platform_fee_paise + tax_paise - "
            "discount_paise",
            name="ck_booking_invoices_reconciles",
        ),
        sa.CheckConstraint(
            "quote_version >= 1", name="ck_booking_invoices_quote_version_positive"
        ),
    )
    op.create_index(
        "ix_booking_invoices_booking_created",
        "booking_invoices",
        ["booking_id", "issued_at"],
    )
    op.create_index(
        "ix_booking_invoices_status_created",
        "booking_invoices",
        ["status", "issued_at"],
    )

    op.create_table(
        "booking_invoice_lines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "invoice_id",
            sa.Uuid(),
            sa.ForeignKey("booking_invoices.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("line_type", sa.String(24), nullable=False),
        sa.Column(
            "line_source",
            sa.String(16),
            nullable=False,
            server_default=sa.text("'technician'"),
        ),
        sa.Column("description", sa.String(240), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("line_total_paise", sa.BigInteger(), nullable=False),
        sa.Column(
            "seller_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="SET NULL"),
        ),
        sa.Column("seller_name_snapshot", sa.String(120), nullable=True),
        sa.Column("warranty_note", sa.String(240), nullable=True),
        sa.Column("return_note", sa.String(240), nullable=True),
        sa.Column("availability_note", sa.String(240), nullable=True),
        sa.CheckConstraint(
            f"line_type IN {_in_list(EXTENDED_LINE_TYPES)}",
            name="ck_booking_invoice_lines_type",
        ),
        sa.CheckConstraint(
            "line_source IN ('technician', 'platform')",
            name="ck_booking_invoice_lines_source",
        ),
        sa.CheckConstraint(
            "quantity BETWEEN 1 AND 10000",
            name="ck_booking_invoice_lines_quantity",
        ),
        sa.CheckConstraint(
            "unit_amount_paise >= 0 AND line_total_paise >= 0",
            name="ck_booking_invoice_lines_nonnegative",
        ),
        sa.CheckConstraint(
            "(line_type = 'part' AND seller_user_id IS NOT NULL) OR "
            "(line_type <> 'part' AND seller_user_id IS NULL)",
            name="ck_booking_invoice_lines_seller_scope",
        ),
    )
    op.create_index(
        "ix_booking_invoice_lines_invoice_position",
        "booking_invoice_lines",
        ["invoice_id", "position"],
    )

    op.create_table(
        "booking_invoice_credit_notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("credit_number", sa.String(32), nullable=False),
        sa.Column(
            "invoice_id",
            sa.Uuid(),
            sa.ForeignKey("booking_invoices.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("app_users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("credit_number", name="uq_invoice_credit_notes_number"),
        sa.CheckConstraint(
            "amount_paise > 0", name="ck_invoice_credit_notes_amount_positive"
        ),
        sa.CheckConstraint(
            "length(trim(reason)) >= 10", name="ck_invoice_credit_notes_reason_min"
        ),
    )
    op.create_index(
        "ix_invoice_credit_notes_invoice_created",
        "booking_invoice_credit_notes",
        ["invoice_id", "created_at"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    guarded = {
        "booking_quote_line_items (platform-managed lines)": bind.execute(
            sa.text(
                "SELECT count(*) FROM booking_quote_line_items WHERE line_type IN "
                f"{_in_list(NEW_LINE_TYPES)}"
            )
        ).scalar(),
        "booking_invoices": bind.execute(
            sa.text("SELECT count(*) FROM booking_invoices")
        ).scalar(),
        "booking_invoice_credit_notes": bind.execute(
            sa.text("SELECT count(*) FROM booking_invoice_credit_notes")
        ).scalar(),
        "pricing_rule_audit_events": bind.execute(
            sa.text("SELECT count(*) FROM pricing_rule_audit_events")
        ).scalar(),
    }
    if any(count for count in guarded.values()):
        raise RuntimeError(
            "Preserve Phase15 invoices, credit notes, platform quote lines and "
            "pricing audits before downgrade"
        )

    op.drop_index(
        "ix_invoice_credit_notes_invoice_created",
        table_name="booking_invoice_credit_notes",
    )
    op.drop_table("booking_invoice_credit_notes")
    op.drop_index(
        "ix_booking_invoice_lines_invoice_position",
        table_name="booking_invoice_lines",
    )
    op.drop_table("booking_invoice_lines")
    op.drop_index(
        "ix_booking_invoices_status_created", table_name="booking_invoices"
    )
    op.drop_index(
        "ix_booking_invoices_booking_created", table_name="booking_invoices"
    )
    op.drop_table("booking_invoices")
    op.drop_table("invoice_number_sequences")
    op.drop_index(
        "ix_pricing_rule_audit_actor_created", table_name="pricing_rule_audit_events"
    )
    op.drop_index(
        "ix_pricing_rule_audit_entity_created", table_name="pricing_rule_audit_events"
    )
    op.drop_table("pricing_rule_audit_events")
    op.drop_table("pricing_rules")
    op.drop_index("ix_service_base_prices_active", table_name="service_base_prices")
    op.drop_table("service_base_prices")

    with op.batch_alter_table("booking_quote_line_items") as batch:
        batch.drop_constraint(
            "ck_booking_quote_line_items_seller_scope", type_="check"
        )
        batch.drop_constraint("ck_booking_quote_line_items_source", type_="check")
        batch.drop_constraint("ck_booking_quote_line_items_type", type_="check")
        batch.drop_column("availability_note")
        batch.drop_column("return_note")
        batch.drop_column("warranty_note")
        batch.drop_column("seller_user_id")
        batch.drop_column("line_source")
        batch.create_check_constraint(
            "ck_booking_quote_line_items_type",
            f"line_type IN {_in_list(ORIGINAL_LINE_TYPES)}",
        )

    with op.batch_alter_table("booking_quotes") as batch:
        batch.drop_column("revision_reason")