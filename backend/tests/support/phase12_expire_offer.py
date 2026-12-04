"""Advance only deadlines of an explicitly identified disposable browser booking.

All identities, bookings and offers originate in the real application harness;
this clock fixture avoids waiting the production invitation lifetime.
"""

import os
import sys
from datetime import UTC, datetime, timedelta
from uuid import UUID
from sqlalchemy import create_engine, update
from sqlalchemy.engine import make_url
from app.models import BookingMatching, BookingMatchOffer


def main():
    url = make_url(os.environ["FIXNEAR_PHASE12_DATABASE_URL"])
    if (
        os.environ.get("FIXNEAR_E2E_PHASE12") != "1"
        or url.drivername != "postgresql+psycopg"
        or url.host
        or not (url.database or "").startswith("fixnear_test_")
        or not str(url.query.get("host", "")).startswith("/tmp/fixnear-")
    ):
        raise RuntimeError(
            "Only explicitly enabled disposable Unix-socket databases are allowed"
        )
    booking_id = UUID(sys.argv[1])
    engine = create_engine(url)
    with engine.begin() as connection:
        deadline = datetime.now(UTC) - timedelta(seconds=1)
        offers = connection.execute(
            update(BookingMatchOffer)
            .where(
                BookingMatchOffer.booking_id == booking_id,
                BookingMatchOffer.state == "pending",
            )
            .values(expires_at=deadline)
        )
        matching = connection.execute(
            update(BookingMatching)
            .where(
                BookingMatching.booking_id == booking_id,
                BookingMatching.state == "offers_pending",
            )
            .values(expires_at=deadline)
        )
        if not offers.rowcount or matching.rowcount != 1:
            raise RuntimeError("Expected active real invitation round")
    engine.dispose()


if __name__ == "__main__":
    main()
