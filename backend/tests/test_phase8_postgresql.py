"""Real migrated PostgreSQL matching concurrency and 0019→0020 preservation."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    Booking,
    BookingEvent,
    BookingMatchOffer,
    Service,
    TechnicianAvailabilityPreference,
)
from app.schemas.booking_management import BookingCreateRequest
from app.services.booking_management import create_booking
from app.services.booking_matching import start_matching, decide_offer
from tests.test_booking_management import (
    _create_user,
    _add_technician_eligibility,
    _booking_request,
)
from tests.test_postgresql_migrations import migrated_database as migrated_database


@pytest.mark.parametrize("same_technician", [False, True])
def test_postgres_only_one_conflicting_acceptance_can_commit(
    migrated_database, same_technician
):
    engine, migrate, _ = migrated_database
    migrate()
    with Session(engine, expire_on_commit=False) as session:
        customer = _create_user(session, ("customer",), display_name="Race Customer")
        techs = [
            _create_user(
                session,
                ("technician",),
                display_name=f"Race Tech {index}",
                verification_status="approved",
            )
            for index in range(2)
        ]
        service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
        for tech in techs:
            _add_technician_eligibility(session, tech, service)
            session.add(
                TechnicianAvailabilityPreference(
                    technician_user_id=tech.id,
                    timezone_name="Asia/Kolkata",
                    weekly_schedule={
                        day: {"available": True, "start": "08:00", "end": "20:00"}
                        for day in [
                            "monday",
                            "tuesday",
                            "wednesday",
                            "thursday",
                            "friday",
                            "saturday",
                            "sunday",
                        ]
                    },
                )
            )
        session.commit()
        first = create_booking(
            session, customer, BookingCreateRequest.model_validate(_booking_request())
        )
        start_matching(session, customer, first)
        session.commit()
        second = first
        if same_technician:
            second = create_booking(
                session,
                customer,
                BookingCreateRequest.model_validate(_booking_request()),
            )
            start_matching(session, customer, second)
            session.commit()
        pairs = [(first, techs[0].id), (second, techs[0 if same_technician else 1].id)]
        jobs = [
            (
                session.scalar(
                    select(BookingMatchOffer.id).where(
                        BookingMatchOffer.booking_id == bid,
                        BookingMatchOffer.technician_user_id == tid,
                    )
                ),
                tid,
            )
            for bid, tid in pairs
        ]
    barrier = Barrier(2)

    def accept(job):
        offer_id, technician_id = job
        with Session(engine, expire_on_commit=False) as session:
            actor = session.get(AppUser, technician_id)
            barrier.wait(timeout=10)
            try:
                decide_offer(session, actor, offer_id, "accept")
                session.commit()
                return "accepted"
            except HTTPException as exc:
                session.rollback()
                assert exc.status_code == 409
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(accept, jobs))
    assert sorted(results) == ["accepted", "conflict"]
    with Session(engine) as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.status == "accepted")
            )
            == 1
        )
        assert (
            session.scalar(
                select(func.count())
                .select_from(BookingMatchOffer)
                .where(BookingMatchOffer.state == "accepted")
            )
            == 1
        )
        assert (
            session.scalar(
                select(func.count())
                .select_from(BookingEvent)
                .where(BookingEvent.event_type == "booking.assignment.accepted")
            )
            == 1
        )


def test_postgres_0020_upgrade_and_rollback_preserve_existing_bookings(
    migrated_database,
):
    engine, migrate, config = migrated_database
    migrate("0019_auth_sessions_language")
    with Session(engine, expire_on_commit=False) as session:
        customer = _create_user(
            session, ("customer",), display_name="Preserved Customer"
        )
        booking_id = create_booking(
            session, customer, BookingCreateRequest.model_validate(_booking_request())
        )
        session.commit()
    migrate()
    with Session(engine) as session:
        assert session.get(Booking, booking_id).status == "requested"
        assert session.scalar(select(func.count()).select_from(BookingMatchOffer)) == 0
    command.downgrade(config, "0019_auth_sessions_language")
    with Session(engine) as session:
        assert session.get(Booking, booking_id).status == "requested"
    migrate()
