"""Migrated PostgreSQL concurrency and legacy-data preservation for Phase14."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4
from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.orm import Session
from app.models import AppUser, Booking, BookingMessage, Service
from app.api.v1.booking_communication import Send, send_message
from app.schemas.booking_management import (
    BookingAssignmentRequest,
    BookingAssignmentDecisionRequest,
    BookingCreateRequest,
)
from app.services import booking_management as bookings
from tests.test_booking_management import (
    _create_user,
    _booking_request,
    _add_technician_eligibility,
)
from tests.test_phase10_lifecycle import _availability
from tests.test_postgresql_migrations import migrated_database as migrated_database


def test_phase14_migration_preserves_legacy_booking_without_guessing_communication(
    migrated_database,
):
    engine, migrate, _ = migrated_database
    migrate("0024_technician_presence")
    with Session(engine) as session:
        owner = _create_user(
            session, ("customer",), display_name="Legacy message owner"
        )
        service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
        legacy = Table("bookings", MetaData(), autoload_with=engine)
        request = BookingCreateRequest.model_validate(_booking_request())
        address = request.new_address.model_dump()
        label = address.pop("label")
        address = {k: v for k, v in address.items() if k in legacy.c}
        bid = uuid4()
        session.execute(
            legacy.insert().values(
                id=bid,
                customer_user_id=owner.id,
                service_id=service.id,
                service_slug_snapshot=service.slug,
                service_title_snapshot=service.title,
                address_label=label,
                **address,
                problem_description=request.problem_description,
                preferred_date=request.preferred_date,
                preferred_start=request.preferred_start,
                preferred_end=request.preferred_end,
                timezone_name=request.timezone_name,
                status="requested",
                version=1,
                event_sequence=0,
            )
        )
        session.commit()
    migrate()
    with Session(engine) as session:
        row = session.get(Booking, bid)
        assert row.communication_epoch == 1 and row.status == "requested"
        assert row.problem_description == request.problem_description
        assert session.scalar(select(func.count()).select_from(BookingMessage)) == 0


def test_concurrent_message_replay_is_atomic_and_new_messages_have_unique_order(
    migrated_database,
):
    engine, migrate, _ = migrated_database
    migrate()
    with Session(engine, expire_on_commit=False) as session:
        owner = _create_user(
            session, ("customer",), display_name="Concurrent message owner"
        )
        tech = _create_user(
            session,
            ("technician",),
            display_name="Concurrent message technician",
            verification_status="approved",
        )
        admin = _create_user(
            session, ("admin",), display_name="Concurrent message admin"
        )
        service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
        _add_technician_eligibility(session, tech, service)
        _availability(session, tech)
        bid = bookings.create_booking(
            session, owner, BookingCreateRequest.model_validate(_booking_request())
        )
        bookings.assign_booking(
            session,
            actor=admin,
            booking_id=bid,
            request=BookingAssignmentRequest(
                technician_user_id=tech.id,
                note="Reviewed communication concurrency booking",
            ),
        )
        bookings.decide_assignment(
            session,
            actor=tech,
            booking_id=bid,
            request=BookingAssignmentDecisionRequest(decision="accept"),
        )
        session.commit()
        owner_id = owner.id

    def compete(keys):
        barrier = Barrier(2)

        def send(key):
            with Session(engine) as session:
                actor = session.get(AppUser, owner_id)
                barrier.wait(timeout=10)
                return send_message(
                    bid,
                    Send(
                        body="Atomic private message",
                        epoch=session.get(Booking, bid).communication_epoch,
                    ),
                    actor,
                    session,
                    key,
                )["id"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(send, keys))

    key = uuid4()
    ids = compete([key, key])
    assert ids[0] == ids[1]
    ids = compete([uuid4(), uuid4()])
    assert ids[0] != ids[1]
    from alembic import command
    import pytest

    _, _, config = migrated_database
    with pytest.raises(RuntimeError, match="Preserve booking communication"):
        command.downgrade(config, "0024_technician_presence")
    from app.workers.communication_retention import cleanup

    with Session(engine) as session:
        rows = session.scalars(
            select(BookingMessage).order_by(BookingMessage.position)
        ).all()
        assert len(rows) == 3 and [r.position for r in rows] == [1, 2, 3]
        assert all(r.read_at is None for r in rows)
        rows[0].expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
        assert cleanup(session) == 1
        session.commit()
        session.expire_all()
        assert session.get(BookingMessage, rows[0].id).body is None
