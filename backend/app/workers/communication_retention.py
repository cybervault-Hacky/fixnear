"""Bounded scheduled content erasure. Reads hide expired content independently.

Messages: erase body at 30 days. Reports: erase note/review reason at 90 days.
Minimal message/report metadata remains for case/audit linkage, with no message
text in notifications or idempotency records. Backup expiry is operational.
"""

from datetime import UTC, datetime
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Booking, BookingMessage, CommunicationReport


def cleanup(session: Session, limit: int = 100) -> int:
    if not 1 <= limit <= 1000:
        raise ValueError("Bounded limit required")
    now = datetime.now(UTC)
    messages = session.scalars(
        select(BookingMessage.id)
        .where(BookingMessage.expires_at <= now, BookingMessage.body.is_not(None))
        .order_by(BookingMessage.expires_at)
        .limit(limit)
    ).all()
    reports = session.scalars(
        select(CommunicationReport.id)
        .where(
            CommunicationReport.expires_at <= now,
            CommunicationReport.note.is_not(None)
            | CommunicationReport.review_reason.is_not(None),
        )
        .order_by(CommunicationReport.expires_at)
        .limit(limit)
    ).all()
    count = 0
    for model, ids in [(BookingMessage, messages), (CommunicationReport, reports)]:
        for identifier in ids:
            initial = session.get(model, identifier)
            session.scalar(
                select(Booking)
                .where(Booking.id == initial.booking_id)
                .with_for_update()
            )
            row = session.scalar(
                select(model)
                .where(model.id == identifier)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if (
                row
                and (
                    row.expires_at.replace(tzinfo=UTC)
                    if row.expires_at.tzinfo is None
                    else row.expires_at
                )
                <= now
            ):
                if model is BookingMessage:
                    row.body = None
                else:
                    row.note = None
                    row.review_reason = None
                count += 1
    session.flush()
    return count
