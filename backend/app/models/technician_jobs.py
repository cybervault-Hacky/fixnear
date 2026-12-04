"""Technician operational requests; never an automatic cancellation/reschedule."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TechnicianJobReport(Base):
    __tablename__ = "technician_job_reports"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('cannot_attend', 'cannot_complete', 'reschedule')",
            name="ck_job_report_kind",
        ),
        CheckConstraint(
            "reason_code IN ('schedule_conflict', 'illness', 'equipment', 'safety', 'other')",
            name="ck_job_report_reason",
        ),
        CheckConstraint(
            "state IN ('pending', 'resolved', 'declined')", name="ck_job_report_state"
        ),
        CheckConstraint(
            "(state = 'pending' AND reviewed_by_user_id IS NULL AND reviewed_at IS NULL) OR (state <> 'pending' AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_job_report_review",
        ),
        Index("ix_job_report_booking", "booking_id", "created_at"),
        Index("ix_job_report_queue", "state", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False
    )
    technician_user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("app_users.id"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    requested_window: Mapped[dict | None] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("app_users.id")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)
