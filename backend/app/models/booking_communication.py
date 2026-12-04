"""Private, assignment-scoped communication; no phone/address snapshots."""

from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    event,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.models.booking_management import Booking


@event.listens_for(Booking.customer_user_id, "set", active_history=True)
@event.listens_for(Booking.assigned_technician_user_id, "set", active_history=True)
def advance_communication_epoch(booking, value, oldvalue, initiator):
    # Every ORM assignment path (manual, matching, removal, return to same tech)
    # invalidates the preceding thread, independent of ordinary booking versions.
    if value != oldvalue:
        booking.communication_epoch = (booking.communication_epoch or 1) + 1


class BookingMessage(Base):
    __tablename__ = "booking_messages"
    __table_args__ = (
        CheckConstraint("epoch >= 1", name="ck_message_epoch"),
        Index("ix_message_thread", "booking_id", "epoch", "position", unique=True),
        Index("ix_message_expiry", "expires_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )
    epoch: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    sender_user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("app_users.id"), nullable=False
    )
    recipient_user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("app_users.id"), nullable=False
    )
    body: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CommunicationReport(Base):
    __tablename__ = "communication_reports"
    __table_args__ = (
        CheckConstraint(
            "state IN ('open','restricted','resolved')",
            name="ck_communication_report_state",
        ),
        Index("ix_communication_report_queue", "state", "created_at"),
        Index("ix_communication_report_thread", "booking_id", "epoch"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )
    epoch: Mapped[int] = mapped_column(Integer, nullable=False)
    reporter_user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("app_users.id"), nullable=False
    )
    message_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("booking_messages.id")
    )
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("app_users.id")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_reason: Mapped[str | None] = mapped_column(Text)
