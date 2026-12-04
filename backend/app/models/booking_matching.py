"""Booking-linked matching rounds and private, expiring technician invitations."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class BookingMatching(Base):
    __tablename__ = "booking_matching"
    __table_args__ = (
        CheckConstraint(
            "state IN ('offers_pending', 'no_candidates', 'expired', 'accepted', 'closed')",
            name="ck_booking_matching_state",
        ),
        CheckConstraint("attempt >= 1", name="ck_booking_matching_attempt"),
    )
    booking_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True
    )
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class BookingMatchOffer(Base):
    __tablename__ = "booking_match_offers"
    __table_args__ = (
        UniqueConstraint(
            "booking_id",
            "attempt",
            "technician_user_id",
            name="uq_booking_offer_attempt_technician",
        ),
        CheckConstraint(
            "state IN ('pending', 'accepted', 'declined', 'expired', 'withdrawn')",
            name="ck_booking_offer_state",
        ),
        CheckConstraint("attempt >= 1", name="ck_booking_offer_attempt"),
        CheckConstraint("rejection_reason IS NULL OR rejection_reason IN ('schedule_conflict', 'outside_expertise', 'travel_constraints', 'equipment', 'other', 'not_specified')", name="ck_offer_rejection_reason"),
        Index("ix_booking_offer_inbox", "technician_user_id", "state", "expires_at"),
        Index("ix_booking_offer_round", "booking_id", "attempt", "state"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False
    )
    technician_user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("technician_profiles.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    rejection_reason: Mapped[str | None] = mapped_column(String(32))
    rejection_note: Mapped[str | None] = mapped_column(String(500))
