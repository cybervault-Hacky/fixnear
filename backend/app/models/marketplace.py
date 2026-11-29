"""Operational refund review only. Never a financial transaction or ledger entry."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RefundReviewRequest(Base):
    __tablename__ = "refund_review_requests"
    __table_args__ = (
        Index(
            "uq_refund_review_open_booking",
            "booking_id",
            unique=True,
            sqlite_where=text("status IN ('requested', 'under_review')"),
            postgresql_where=text("status IN ('requested', 'under_review')"),
        ),
        CheckConstraint(
            "status IN ('requested', 'under_review', 'rejected')",
            name="ck_refund_review_status",
        ),
        CheckConstraint(
            "amount_paise IS NULL OR amount_paise > 0", name="ck_refund_review_amount"
        ),
        CheckConstraint(
            "amount_paise IS NULL OR payment_attempt_id IS NOT NULL",
            name="ck_refund_review_payment",
        ),
        Index("ix_refund_review_booking", "booking_id", "created_at"),
        Index("ix_refund_review_status", "status", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("bookings.id", ondelete="RESTRICT")
    )
    payment_attempt_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("simulated_payment_attempts.id", ondelete="RESTRICT")
    )
    amount_paise: Mapped[int | None] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(24), server_default=text("'requested'"))
    requested_by_user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("app_users.id", ondelete="RESTRICT")
    )
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("app_users.id", ondelete="RESTRICT")
    )
    decision_reason: Mapped[str | None] = mapped_column(String(1000))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
