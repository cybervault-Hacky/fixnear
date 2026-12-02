"""Read-only independent DB evidence for the real-local browser acceptance suite."""

import json
import os
import sys
from uuid import UUID

from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.models import Booking, BookingMatching, BookingMatchOffer, BookingEvent


def snapshot():
    url = make_url(os.environ["FIXNEAR_PHASE8_DATABASE_URL"])
    if (
        url.drivername != "postgresql+psycopg"
        or url.host
        or not (url.database or "").startswith("fixnear_test_")
        or not str(url.query.get("host", "")).startswith("/tmp/fixnear-")
    ):
        raise RuntimeError("Only disposable Unix-socket databases are allowed")
    result = []
    with Session(create_engine(url)) as session:
        for raw in sys.argv[1:]:
            booking = session.get(Booking, UUID(raw))
            if not booking:
                raise RuntimeError("Expected persisted booking is missing")
            matching = session.get(BookingMatching, booking.id)
            offers = session.scalars(
                select(BookingMatchOffer)
                .where(BookingMatchOffer.booking_id == booking.id)
                .order_by(BookingMatchOffer.id)
            ).all()
            result.append(
                dict(
                    booking_id=str(booking.id),
                    status=booking.status,
                    assigned_technician_user_id=str(booking.assigned_technician_user_id)
                    if booking.assigned_technician_user_id
                    else None,
                    matching_state=matching.state if matching else None,
                    address_persisted=bool(booking.address_line1 and booking.locality),
                    offers=[
                        dict(
                            id=str(o.id),
                            technician_user_id=str(o.technician_user_id),
                            state=o.state,
                            responded=o.responded_at is not None,
                        )
                        for o in offers
                    ],
                    events=list(
                        session.scalars(
                            select(BookingEvent.event_type).where(
                                BookingEvent.booking_id == booking.id
                            )
                        )
                    ),
                )
            )
    print(json.dumps(result))


if __name__ == "__main__":
    snapshot()
