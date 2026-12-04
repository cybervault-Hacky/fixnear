"""One-shot bounded cleanup: schedule externally, no location history retained.

Run repeatedly until count < limit to drain. Booking lock precedes sharing lock,
matching update/assignment lock order. No coordinate values enter logs.
"""

from datetime import UTC, datetime, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.session import get_engine
from app.models import Booking, BookingLocationSharing
from app.api.v1.booking_location_sharing import ACTIVE, _clear, _utc


def cleanup(session: Session, limit: int = 100) -> int:
    if not 1 <= limit <= 1000:
        raise ValueError("Bounded cleanup limit required")
    now = datetime.now(UTC)
    ids = session.scalars(
        select(BookingLocationSharing.booking_id)
        .join(Booking, Booking.id == BookingLocationSharing.booking_id)
        .where(
            (
                (BookingLocationSharing.state != "stopped")
                | BookingLocationSharing.latitude.is_not(None)
            ),
            (Booking.status.not_in(ACTIVE))
            | (BookingLocationSharing.booking_version != Booking.version)
            | (
                BookingLocationSharing.technician_user_id
                != Booking.assigned_technician_user_id
            )
            | (Booking.assigned_technician_user_id.is_(None))
            | (BookingLocationSharing.updated_at < now - timedelta(minutes=15))
            | (BookingLocationSharing.updated_at > now + timedelta(seconds=10))
            | (
                (BookingLocationSharing.latitude.is_not(None))
                & (
                    BookingLocationSharing.location_updated_at.is_(None)
                    | (
                        BookingLocationSharing.location_updated_at
                        > now + timedelta(seconds=10)
                    )
                )
            ),
        )
        .order_by(BookingLocationSharing.updated_at, BookingLocationSharing.id)
        .limit(limit)
    ).all()
    count = 0
    for booking_id in ids:
        booking = session.scalar(
            select(Booking)
            .where(Booking.id == booking_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        row = session.scalar(
            select(BookingLocationSharing)
            .where(BookingLocationSharing.booking_id == booking_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row and (
            not booking
            or booking.status not in ACTIVE
            or row.booking_version != booking.version
            or row.technician_user_id != booking.assigned_technician_user_id
            or now - _utc(row.updated_at) > timedelta(minutes=15)
            or _utc(row.updated_at) > now + timedelta(seconds=10)
            or (
                row.latitude is not None
                and (
                    row.location_updated_at is None
                    or _utc(row.location_updated_at) > now + timedelta(seconds=10)
                )
            )
        ):
            _clear(row)
            count += 1
    session.flush()
    return count


def main():
    with Session(get_engine()) as session:
        count = cleanup(session)
        session.commit()
    print(f"Expired booking location records cleared: {count}")


if __name__ == "__main__":
    main()
