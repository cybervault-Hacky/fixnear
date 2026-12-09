"""Customer booking requests, assignment, PriceLock quotes, and audit history."""

from datetime import date, datetime, time
from typing import ClassVar
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.media import LIFECYCLE, PrivateMediaMetadata


class CustomerAddress(Base):
    """A private saved service address owned by one customer account."""

    __tablename__ = "customer_addresses"
    __table_args__ = (
        CheckConstraint(
            "length(trim(label)) > 0", name="ck_customer_addresses_label_nonempty"
        ),
        CheckConstraint(
            "length(trim(address_line1)) > 0",
            name="ck_customer_addresses_line1_nonempty",
        ),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="ck_customer_addresses_coordinates_pair",
        ),
        CheckConstraint(
            "latitude IS NULL OR latitude BETWEEN -90 AND 90",
            name="ck_customer_addresses_latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR longitude BETWEEN -180 AND 180",
            name="ck_customer_addresses_longitude_range",
        ),
        CheckConstraint(
            "location_accuracy_meters IS NULL OR location_accuracy_meters BETWEEN 0 AND 100000",
            name="ck_customer_addresses_accuracy_range",
        ),
        Index("ix_customer_addresses_owner_updated", "customer_user_id", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_profiles.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    label: Mapped[str] = mapped_column(String(40), nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    address_line1: Mapped[str] = mapped_column(String(200), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(String(200), nullable=True)
    locality: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(12), nullable=False)
    contact_phone: Mapped[str | None] = mapped_column(String(16), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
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


class Booking(Base):
    """A customer request with an immutable address snapshot and explicit lifecycle."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'assigned', 'accepted', 'preparing', "
            "'inspection_pending', 'quote_pending', 'quote_rejected', 'approved', "
            "'in_progress', 'completed', 'cancelled')",
            name="ck_bookings_status",
        ),
        CheckConstraint(
            "completion_state IN ('not_submitted', 'pending_confirmation', "
            "'confirmed', 'issue_reported')",
            name="ck_bookings_completion_state",
        ),
        CheckConstraint(
            "cancelled_by_role IS NULL OR cancelled_by_role IN "
            "('customer', 'technician', 'admin')",
            name="ck_bookings_cancelled_by_role",
        ),
        CheckConstraint(
            "escalation_status IN ('normal', 'escalated', 'resolved')",
            name="ck_bookings_escalation_status",
        ),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="ck_bookings_coordinates_pair",
        ),
        CheckConstraint(
            "latitude IS NULL OR latitude BETWEEN -90 AND 90",
            name="ck_bookings_latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR longitude BETWEEN -180 AND 180",
            name="ck_bookings_longitude_range",
        ),
        CheckConstraint(
            "location_accuracy_meters IS NULL OR location_accuracy_meters BETWEEN 0 AND 100000",
            name="ck_bookings_accuracy_range",
        ),
        CheckConstraint(
            "preferred_start < preferred_end", name="ck_bookings_preferred_window"
        ),
        CheckConstraint("version >= 1", name="ck_bookings_version_positive"),
        CheckConstraint(
            "event_sequence >= 0", name="ck_bookings_event_sequence_nonnegative"
        ),
        Index("ix_bookings_customer_created", "customer_user_id", "created_at"),
        Index("ix_bookings_status_requested", "status", "preferred_date"),
        Index("ix_bookings_technician_status", "assigned_technician_user_id", "status"),
        Index("ix_bookings_service_status", "service_id", "status"),
        Index("ix_bookings_escalation_created", "escalation_status", "created_at"),
        Index("ix_bookings_appliance", "appliance_id"),
        Index(
            "ix_bookings_completion_state", "completion_state", "created_at"
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_profiles.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    service_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="RESTRICT"),
        nullable=False,
    )
    service_slug_snapshot: Mapped[str] = mapped_column(String(80), nullable=False)
    service_title_snapshot: Mapped[str] = mapped_column(String(160), nullable=False)
    appliance_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("appliances.id", ondelete="SET NULL"),
        nullable=True,
    )
    saved_address_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_addresses.id", ondelete="SET NULL"),
        nullable=True,
    )
    address_label: Mapped[str] = mapped_column(String(40), nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    address_line1: Mapped[str] = mapped_column(String(200), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(String(200), nullable=True)
    locality: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(12), nullable=False)
    contact_phone: Mapped[str | None] = mapped_column(String(16), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    problem_description: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_date: Mapped[date] = mapped_column(Date, nullable=False)
    preferred_start: Mapped[time] = mapped_column(Time(), nullable=False)
    preferred_end: Mapped[time] = mapped_column(Time(), nullable=False)
    timezone_name: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=text("'Asia/Kolkata'")
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'requested'")
    )
    communication_epoch: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")

    assigned_technician_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("technician_profiles.user_id", ondelete="SET NULL"),
        nullable=True,
    )
    escalation_status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'normal'")
    )
    escalation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    escalation_updated_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    escalation_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_by_role: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )
    completion_state: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'not_submitted'")
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    event_sequence: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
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

    __mapper_args__: ClassVar[dict[str, object]] = {"version_id_col": version}


class BookingQuote(Base):
    """One immutable PriceLock quotation version for a booking."""

    __tablename__ = "booking_quotes"
    __table_args__ = (
        UniqueConstraint("booking_id", "version", name="uq_booking_quotes_version"),
        CheckConstraint("version >= 1", name="ck_booking_quotes_version_positive"),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'superseded', 'expired')",
            name="ck_booking_quotes_status",
        ),
        CheckConstraint("total_paise >= 0", name="ck_booking_quotes_total_nonnegative"),
        Index("ix_booking_quotes_booking_created", "booking_id", "issued_at"),
        Index(
            "uq_booking_quotes_current",
            "booking_id",
            unique=True,
            sqlite_where=text("is_current = 1"),
            postgresql_where=text("is_current = true"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'pending'")
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, server_default=text("'INR'")
    )
    total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    technician_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    # Phase15: every revision of an existing quotation must record why. The
    # first version of a quote does not require a revision reason.
    revision_reason: Mapped[str | None] = mapped_column(
        String(1000), nullable=True
    )
    decision_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    decision_note: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    booking: Mapped[Booking] = relationship()
    line_items: Mapped[list["BookingQuoteLineItem"]] = relationship(
        back_populates="quote",
        order_by="BookingQuoteLineItem.position",
        cascade="all, delete-orphan",
    )


class BookingQuoteLineItem(Base):
    """Immutable, explicitly-priced line in one quote version; amounts use paise.

    Phase15: lines record who authored them (``line_source``). Technician lines
    carry optional seller disclosures for technician-supplied parts; platform
    lines (platform fee, reserved discount/credit categories) are created only
    by the server from audited pricing rules and never by a technician.
    """

    __tablename__ = "booking_quote_line_items"
    __table_args__ = (
        CheckConstraint(
            "line_type IN ('inspection', 'labour', 'part', 'additional_fee', 'tax', "
            "'platform_fee', 'discount', 'wallet_credit')",
            name="ck_booking_quote_line_items_type",
        ),
        CheckConstraint(
            "line_source IN ('technician', 'platform')",
            name="ck_booking_quote_line_items_source",
        ),
        CheckConstraint(
            "quantity BETWEEN 1 AND 10000", name="ck_booking_quote_line_items_quantity"
        ),
        CheckConstraint(
            "unit_amount_paise >= 0",
            name="ck_booking_quote_line_items_unit_nonnegative",
        ),
        CheckConstraint(
            "line_total_paise >= 0",
            name="ck_booking_quote_line_items_total_nonnegative",
        ),
        CheckConstraint(
            "(line_type = 'part' AND seller_user_id IS NOT NULL) OR "
            "(line_type <> 'part' AND seller_user_id IS NULL)",
            name="ck_booking_quote_line_items_seller_scope",
        ),
        Index("ix_booking_quote_line_items_quote_position", "quote_id", "position"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    quote_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_quotes.id", ondelete="CASCADE"),
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    line_type: Mapped[str] = mapped_column(String(24), nullable=False)
    line_source: Mapped[str] = mapped_column(
        String(16), nullable=False, default="technician", server_default=text("'technician'")
    )
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    line_total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # Phase15 seller disclosures; only technician-supplied part lines carry them.
    seller_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    warranty_note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    return_note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    availability_note: Mapped[str | None] = mapped_column(String(240), nullable=True)

    quote: Mapped[BookingQuote] = relationship(back_populates="line_items")


class BookingEvent(Base):
    """Append-only state, assignment, quote, escalation, and cancellation audit event."""

    __tablename__ = "booking_events"
    __table_args__ = (
        UniqueConstraint("booking_id", "sequence", name="uq_booking_events_sequence"),
        Index("ix_booking_events_booking_created", "booking_id", "sequence"),
        Index("ix_booking_events_actor_created", "actor_user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    target_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reference_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_internal: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BookingProgressUpdate(Base):
    """Technician-authored, customer-visible job progress; never a GPS trace."""

    __tablename__ = "booking_progress_updates"
    __table_args__ = (
        Index(
            "ix_booking_progress_booking_created",
            "booking_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BookingProgressEvidence(Base):
    """Private attachment linked to one technician progress update."""

    __tablename__ = "booking_progress_evidence"
    __table_args__ = (
        UniqueConstraint(
            "progress_id",
            "attachment_id",
            name="uq_booking_progress_evidence_attachment",
        ),
        Index(
            "ix_booking_progress_evidence_progress",
            "progress_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    progress_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_progress_updates.id", ondelete="CASCADE"),
        nullable=False,
    )
    attachment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_attachments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BookingCompletion(Base):
    """Technician completion submission and its customer review outcome."""

    __tablename__ = "booking_completions"
    __table_args__ = (
        UniqueConstraint("booking_id", name="uq_booking_completions_booking"),
        CheckConstraint(
            "state IN ('pending_customer', 'confirmed', 'issue_reported')",
            name="ck_booking_completions_state",
        ),
        Index("ix_booking_completions_state_submitted", "state", "submitted_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )
    submitted_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    state: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'pending_customer'")
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class BookingCompletionEvidence(Base):
    """Private attachment linked to the technician's completion submission."""

    __tablename__ = "booking_completion_evidence"
    __table_args__ = (
        UniqueConstraint(
            "completion_id",
            "attachment_id",
            name="uq_booking_completion_evidence_attachment",
        ),
        Index(
            "ix_booking_completion_evidence_completion",
            "completion_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    completion_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_completions.id", ondelete="CASCADE"),
        nullable=False,
    )
    attachment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_attachments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BookingIssueReport(Base):
    """Customer-reported unresolved completion issue; no automatic fault decision."""

    __tablename__ = "booking_issue_reports"
    __table_args__ = (
        CheckConstraint(
            "category IN ('incomplete_work', 'quality_concern', "
            "'damage_or_safety', 'other')",
            name="ck_booking_issue_reports_category",
        ),
        CheckConstraint(
            "state IN ('open', 'resolved', 'closed')",
            name="ck_booking_issue_reports_state",
        ),
        Index(
            "ix_booking_issue_reports_booking_created",
            "booking_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )
    completion_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_completions.id", ondelete="CASCADE"),
        nullable=False,
    )
    reported_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'open'")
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


class BookingReschedule(Base):
    """Append-only old/new preferred-window history for a rescheduled booking."""

    __tablename__ = "booking_reschedules"
    __table_args__ = (
        CheckConstraint(
            "actor_role IN ('customer', 'technician', 'admin')",
            name="ck_booking_reschedules_actor_role",
        ),
        CheckConstraint(
            "previous_start < previous_end and new_start < new_end",
            name="ck_booking_reschedules_windows",
        ),
        Index(
            "ix_booking_reschedules_booking_created",
            "booking_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_role: Mapped[str] = mapped_column(String(16), nullable=False)
    previous_date: Mapped[date] = mapped_column(Date, nullable=False)
    previous_start: Mapped[time] = mapped_column(Time(), nullable=False)
    previous_end: Mapped[time] = mapped_column(Time(), nullable=False)
    previous_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    new_date: Mapped[date] = mapped_column(Date, nullable=False)
    new_start: Mapped[time] = mapped_column(Time(), nullable=False)
    new_end: Mapped[time] = mapped_column(Time(), nullable=False)
    new_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BookingVisit(Base):
    """One manually updated, visit-specific status/ETA record; stores no live GPS track."""

    __tablename__ = "booking_visits"
    __table_args__ = (
        UniqueConstraint("booking_id", name="uq_booking_visits_booking"),
        CheckConstraint(
            "status IN ('scheduled', 'en_route', 'arrived', 'completed', 'cancelled')",
            name="ck_booking_visits_status",
        ),
        Index("ix_booking_visits_status_eta", "status", "eta_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    eta_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    eta_source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    eta_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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


class BookingLocationAccessEvent(Base):
    """Append-only access audit for private saved-address and booking-location data."""

    __tablename__ = "booking_location_access_events"
    __table_args__ = (
        CheckConstraint(
            "(booking_id IS NOT NULL AND address_id IS NULL) OR "
            "(booking_id IS NULL AND address_id IS NOT NULL)",
            name="ck_booking_location_access_resource_pair",
        ),
        CheckConstraint(
            "actor_role IN ('customer', 'technician', 'admin')",
            name="ck_booking_location_access_actor_role",
        ),
        Index("ix_booking_location_access_booking_created", "booking_id", "created_at"),
        Index("ix_booking_location_access_address_created", "address_id", "created_at"),
        Index(
            "ix_booking_location_access_actor_created", "actor_user_id", "created_at"
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=True,
    )
    address_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_role: Mapped[str] = mapped_column(String(16), nullable=False)
    fields_accessed: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BookingAttachment(PrivateMediaMetadata, Base):
    """Private attachment metadata prepared for a future storage adapter."""

    __tablename__ = "booking_attachments"
    __table_args__ = (
        Index("uq_booking_attachments_storage", "storage_provider", "storage_key", unique=True),
        Index("ix_booking_attachments_cleanup", "status", "purge_after"),
        CheckConstraint(
            f"status IN ({LIFECYCLE})",
            name="ck_booking_attachments_status",
        ),
        CheckConstraint(
            "size_bytes BETWEEN 1 AND 20000000", name="ck_booking_attachments_size"
        ),
        Index("ix_booking_attachments_booking_created", "booking_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    uploaded_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'pending_upload'")
    )
    storage_provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MutationIdempotency(Base):
    """Actor- and operation-scoped request fingerprint for retry-safe mutations."""

    __tablename__ = "mutation_idempotency"
    __table_args__ = (
        UniqueConstraint(
            "actor_user_id",
            "operation",
            "key",
            name="uq_mutation_idempotency_actor_operation_key",
        ),
        Index("ix_mutation_idempotency_created", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    actor_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("app_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    key: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
