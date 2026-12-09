"""Phase15 PriceLock pricing rules, base-price references, invoices, and credit notes.

All monetary amounts are stored as non-negative integer paise. Invoices are
internal billing records that reference an accepted PriceLock quote; they are
not claimed to be legally compliant GST tax invoices. Technician-supplied
parts always record the selling technician; FixNear never sells parts.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Line categories a technician may author on a quote. Platform-managed
# categories are created only by the server from audited pricing rules.
TECHNICIAN_LINE_TYPES = ("inspection", "labour", "part", "additional_fee", "tax")
PLATFORM_LINE_TYPES = ("platform_fee", "discount", "wallet_credit")
ALL_QUOTE_LINE_TYPES = (*TECHNICIAN_LINE_TYPES, *PLATFORM_LINE_TYPES)

# Phase 15 never applies discounts or wallet credits; the categories exist so
# the Phase 49 referral/coupon decision can integrate without rewriting history.
RESERVED_LINE_TYPES = ("discount", "wallet_credit")

INVOICE_STATUSES = ("issued", "partially_credited", "fully_credited")


def _sql_string_list(values: tuple[str, ...]) -> str:
    return "(" + ", ".join(f"'{value}'" for value in values) + ")"


class ServiceBasePrice(Base):
    """Admin-published reference base price for one catalog service.

    A base price is an informational estimate shown before a technician quote
    exists. It is never a confirmed charge; the accepted quote is authoritative.
    """

    __tablename__ = "service_base_prices"
    __table_args__ = (
        UniqueConstraint("service_id", name="uq_service_base_prices_service"),
        CheckConstraint(
            "base_price_paise >= 0", name="ck_service_base_prices_nonnegative"
        ),
        Index("ix_service_base_prices_active", "is_active"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    service_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="RESTRICT"),
        nullable=False,
    )
    base_price_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class PricingRule(Base):
    """One audited, admin-configurable platform pricing policy.

    ``rule_key`` is one of ``platform_fee``, ``tax`` or ``discount``. The
    discount policy is permanently disabled in Phase 15: the database check
    below rejects any attempt to enable it, and the API rejects it as well.
    Enabling the tax policy additionally requires a recorded legal-basis note;
    Phase 15 ships with every policy disabled and makes no tax claim.
    """

    __tablename__ = "pricing_rules"
    __table_args__ = (
        UniqueConstraint("rule_key", name="uq_pricing_rules_key"),
        CheckConstraint(
            "rule_key IN ('platform_fee', 'tax', 'discount')",
            name="ck_pricing_rules_key",
        ),
        CheckConstraint(
            "rule_key <> 'discount' OR is_enabled IS NOT TRUE",
            name="ck_pricing_rules_discount_disabled",
        ),
        CheckConstraint(
            "rule_key <> 'tax' OR is_enabled IS NOT TRUE OR "
            "(legal_basis_note IS NOT NULL AND length(trim(legal_basis_note)) >= 20)",
            name="ck_pricing_rules_tax_legal_basis",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    rule_key: Mapped[str] = mapped_column(String(40), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    config: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict, server_default=text("'{}'")
    )
    legal_basis_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class PricingRuleAuditEvent(Base):
    """Append-only record of every pricing-rule or base-price change.

    Each row captures the acting administrator, the required change reason,
    the previous and new state, and the timestamp. Accepted customer quotes
    and issued invoices are never modified by these rules.
    """

    __tablename__ = "pricing_rule_audit_events"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('service_base_price', 'pricing_rule')",
            name="ck_pricing_rule_audit_entity_type",
        ),
        CheckConstraint(
            "action IN ('created', 'updated', 'deactivated')",
            name="ck_pricing_rule_audit_action",
        ),
        CheckConstraint(
            "length(trim(reason)) >= 5", name="ck_pricing_rule_audit_reason_min"
        ),
        Index(
            "ix_pricing_rule_audit_entity_created",
            "entity_type",
            "entity_key",
            "created_at",
        ),
        Index("ix_pricing_rule_audit_actor_created", "actor_user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    entity_type: Mapped[str] = mapped_column(String(24), nullable=False)
    entity_key: Mapped[str] = mapped_column(String(120), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    old_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    new_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class InvoiceNumberSequence(Base):
    """Per-year counter backing unique invoice and credit-note numbers."""

    __tablename__ = "invoice_number_sequences"
    __table_args__ = (
        CheckConstraint(
            "last_number >= 0", name="ck_invoice_number_sequences_nonnegative"
        ),
    )

    year: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    last_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )


class BookingInvoice(Base):
    """An immutable billing record generated from one accepted PriceLock quote.

    Finalized invoices are never edited. Corrections happen through credit
    notes (see :class:`BookingInvoiceCreditNote`) or a new invoice for a
    separately accepted additional-work quote. The invoice totals always
    reconcile with the accepted quote snapshot.
    """

    __tablename__ = "booking_invoices"
    __table_args__ = (
        UniqueConstraint("invoice_number", name="uq_booking_invoices_number"),
        UniqueConstraint(
            "booking_id", "quote_id", name="uq_booking_invoices_booking_quote"
        ),
        CheckConstraint("currency = 'INR'", name="ck_booking_invoices_currency"),
        CheckConstraint(
            f"status IN {_sql_string_list(INVOICE_STATUSES)}",
            name="ck_booking_invoices_status",
        ),
        CheckConstraint(
            "subtotal_paise >= 0 AND platform_fee_paise >= 0 AND tax_paise >= 0 "
            "AND discount_paise >= 0 AND total_paise >= 0",
            name="ck_booking_invoices_nonnegative",
        ),
        CheckConstraint(
            "total_paise = subtotal_paise + platform_fee_paise + tax_paise - "
            "discount_paise",
            name="ck_booking_invoices_reconciles",
        ),
        CheckConstraint(
            "quote_version >= 1", name="ck_booking_invoices_quote_version_positive"
        ),
        Index("ix_booking_invoices_booking_created", "booking_id", "issued_at"),
        Index("ix_booking_invoices_status_created", "status", "issued_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    invoice_number: Mapped[str] = mapped_column(String(32), nullable=False)
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quote_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_quotes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quote_version: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, server_default=text("'INR'")
    )
    subtotal_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    platform_fee_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    tax_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    customer_name_snapshot: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    technician_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    technician_name_snapshot: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    service_slug_snapshot: Mapped[str] = mapped_column(String(80), nullable=False)
    service_title_snapshot: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'issued'")
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    lines: Mapped[list["BookingInvoiceLine"]] = relationship(
        back_populates="invoice",
        order_by="BookingInvoiceLine.position",
        cascade="all, delete-orphan",
    )
    credit_notes: Mapped[list["BookingInvoiceCreditNote"]] = relationship(
        back_populates="invoice",
        order_by="BookingInvoiceCreditNote.created_at",
        viewonly=True,
    )


class BookingInvoiceLine(Base):
    """Immutable snapshot of one accepted-quote line on an issued invoice."""

    __tablename__ = "booking_invoice_lines"
    __table_args__ = (
        CheckConstraint(
            f"line_type IN {_sql_string_list(ALL_QUOTE_LINE_TYPES)}",
            name="ck_booking_invoice_lines_type",
        ),
        CheckConstraint(
            f"line_source IN {_sql_string_list(('technician', 'platform'))}",
            name="ck_booking_invoice_lines_source",
        ),
        CheckConstraint(
            "quantity BETWEEN 1 AND 10000",
            name="ck_booking_invoice_lines_quantity",
        ),
        CheckConstraint(
            "unit_amount_paise >= 0 AND line_total_paise >= 0",
            name="ck_booking_invoice_lines_nonnegative",
        ),
        CheckConstraint(
            "(line_type = 'part' AND seller_user_id IS NOT NULL) OR "
            "(line_type <> 'part' AND seller_user_id IS NULL)",
            name="ck_booking_invoice_lines_seller_scope",
        ),
        Index(
            "ix_booking_invoice_lines_invoice_position",
            "invoice_id",
            "position",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    invoice_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_invoices.id", ondelete="CASCADE"),
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    line_type: Mapped[str] = mapped_column(String(24), nullable=False)
    line_source: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'technician'")
    )
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    line_total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    seller_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    seller_name_snapshot: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    warranty_note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    return_note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    availability_note: Mapped[str | None] = mapped_column(String(240), nullable=True)

    invoice: Mapped[BookingInvoice] = relationship(back_populates="lines")


class BookingInvoiceCreditNote(Base):
    """Audited correction against a finalized invoice; invoices stay immutable."""

    __tablename__ = "booking_invoice_credit_notes"
    __table_args__ = (
        UniqueConstraint("credit_number", name="uq_invoice_credit_notes_number"),
        CheckConstraint(
            "amount_paise > 0", name="ck_invoice_credit_notes_amount_positive"
        ),
        CheckConstraint(
            "length(trim(reason)) >= 10", name="ck_invoice_credit_notes_reason_min"
        ),
        Index(
            "ix_invoice_credit_notes_invoice_created", "invoice_id", "created_at"
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    credit_number: Mapped[str] = mapped_column(String(32), nullable=False)
    invoice_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_invoices.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    invoice: Mapped[BookingInvoice] = relationship(back_populates="credit_notes")