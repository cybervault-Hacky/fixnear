"""Independent read-only persistence assertions for real Phase 10 browser tests."""

import json
import os
import sys
from uuid import UUID

from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.models import (
    ApplianceServiceHistory,
    Booking,
    BookingCompletion,
    BookingEvent,
    BookingReschedule,
)


def snapshot(raw_id):
    url = make_url(os.environ["FIXNEAR_PHASE10_DATABASE_URL"])
    if (
        url.drivername != "postgresql+psycopg"
        or url.host
        or not (url.database or "").startswith("fixnear_test_")
        or not str(url.query.get("host", "")).startswith("/tmp/fixnear-")
    ):
        raise RuntimeError("Only disposable Unix-socket databases are allowed")
    engine = create_engine(url)
    try:
        with Session(engine) as session:
            bid = UUID(raw_id)
            booking = session.get(Booking, bid)
            if booking is None:
                raise RuntimeError("Expected persisted booking is missing")

            def count(model, *extra):
                return session.scalar(
                    select(func.count()).select_from(model).where(model.booking_id == bid, *extra)
                )

            return {
                "status": booking.status,
                "preferred_date": booking.preferred_date.isoformat(),
                "completion_state": booking.completion_state,
                "cancelled_by_role": booking.cancelled_by_role,
                "assigned_technician_user_id": str(booking.assigned_technician_user_id),
                "completions": count(BookingCompletion),
                "histories": count(ApplianceServiceHistory),
                "disputed_histories": count(
                    ApplianceServiceHistory,
                    ApplianceServiceHistory.completion_status == "disputed",
                ),
                "reschedules": count(BookingReschedule),
                "events": list(session.scalars(select(BookingEvent.event_type).where(BookingEvent.booking_id == bid))),
            }
    finally:
        engine.dispose()


if __name__ == "__main__":
    print(json.dumps(snapshot(sys.argv[1])))
