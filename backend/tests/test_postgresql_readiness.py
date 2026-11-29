"""Opt-in REAL PostgreSQL service tests using isolated model-created schemas.

These do NOT certify migrations: the historical 0007 fresh-chain blocker remains.
Only a Unix-socket disposable database named fixnear_test_* is accepted.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import (
    AppUser,
    InAppNotification,
    NotificationDelivery,
    NotificationDeliveryAttempt,
    OperationsAuditEvent,
    Role,
)
from app.services.booking_management import execute_idempotent
from app.services.notification_delivery import (
    DeliveryResult,
    claim,
    enqueue,
    finish,
    recover_expired,
)
from tests.test_booking_management import _create_user


@pytest.fixture
def postgres_engine():
    raw = os.environ.get("FIXNEAR_TEST_POSTGRES_URL")
    if not raw:
        pytest.skip(
            "Set FIXNEAR_TEST_POSTGRES_URL for disposable Unix-socket PostgreSQL"
        )
    url = make_url(raw)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host
        or not (url.database or "").startswith("fixnear_test_")
        or not str(url.query.get("host", "")).startswith("/tmp/")
    ):
        pytest.fail("Refusing anything except disposable fixnear_test_* Unix-socket DB")
    schema = "phase19_test_" + uuid4().hex
    admin = create_engine(url)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        url,
        connect_args={
            "options": f"-c search_path={schema} -c timezone=UTC -c lock_timeout=5000"
        },
    )
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(Role(code="customer", description="Test-only customer"))
            session.commit()
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def seed_delivery(engine):
    with Session(engine) as session:
        user = _create_user(session, ("customer",), display_name="Test-only recipient")
        event = OperationsAuditEvent(
            actor_user_id=user.id,
            entity_type="test",
            entity_id=uuid4(),
            action="test.created",
        )
        session.add(event)
        session.flush()
        notification = InAppNotification(
            operations_event_id=event.id,
            recipient_user_id=user.id,
            category="support",
            title="Test",
            message="Test",
            action_path="/",
        )
        session.add(notification)
        session.flush()
        job = enqueue(session, notification.id, "in_app", uuid4().hex)
        session.commit()
        return job.id


def test_postgres_queue_competing_claim_and_stale_lease_fencing(postgres_engine):
    engine = postgres_engine
    job_id = seed_delivery(engine)
    barrier = Barrier(2)
    now = datetime.now(UTC)

    def compete(_):
        with Session(engine) as session:
            barrier.wait(timeout=10)
            return claim(session, job_id, now)

    with ThreadPoolExecutor(max_workers=2) as pool:
        tokens = list(pool.map(compete, range(2)))
    assert sum(token is not None for token in tokens) == 1
    old_token = next(token for token in tokens if token)
    with Session(engine) as session:
        assert recover_expired(session, now + timedelta(seconds=121)) == 1
    with Session(engine) as session:
        assert not finish(session, job_id, old_token, DeliveryResult(True))
        token = claim(session, job_id, now + timedelta(seconds=152))
        assert token and token != old_token
        assert finish(session, job_id, token, DeliveryResult(True))
    with Session(engine) as session:
        assert session.get(NotificationDelivery, job_id).state == "delivered"
        attempts = session.scalars(
            select(NotificationDeliveryAttempt).order_by(
                NotificationDeliveryAttempt.attempt_number
            )
        ).all()
        assert [item.attempt_number for item in attempts] == [1, 2]
        assert [item.outcome for item in attempts] == ["interrupted", "delivered"]


def test_postgres_atomic_idempotency_competing_sessions_and_payload_conflict(
    postgres_engine,
):
    engine = postgres_engine
    with Session(engine) as session:
        actor_id = _create_user(
            session, ("customer",), display_name="Test-only actor"
        ).id
    key = uuid4()
    barrier = Barrier(2)

    def compete(_):
        with Session(engine) as session:
            actor = session.get(AppUser, actor_id)

            def mutation():
                event = OperationsAuditEvent(
                    actor_user_id=actor.id,
                    entity_type="test",
                    entity_id=uuid4(),
                    action="test.idempotent",
                )
                session.add(event)
                session.flush()
                barrier.wait(timeout=10)
                return event.id

            return execute_idempotent(
                session,
                actor=actor,
                operation="test.phase19",
                key=key,
                payload={"choice": "same"},
                resource_type="test",
                mutation=mutation,
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(compete, range(2)))
    assert ids[0] == ids[1]
    with Session(engine) as session:
        assert (
            session.scalar(select(func.count()).select_from(OperationsAuditEvent)) == 1
        )
        with pytest.raises(HTTPException) as error:
            execute_idempotent(
                session,
                actor=session.get(AppUser, actor_id),
                operation="test.phase19",
                key=key,
                payload={"choice": "different"},
                resource_type="test",
                mutation=lambda: pytest.fail("Must not mutate replay"),
            )
        assert error.value.status_code == 409


def test_postgres_transaction_rollback_and_timezone(postgres_engine):
    with Session(postgres_engine) as session:
        assert session.scalar(text("SHOW timezone")) == "UTC"
        session.add(
            OperationsAuditEvent(
                entity_type="test", entity_id=uuid4(), action="test.rollback"
            )
        )
        session.flush()
        session.rollback()
    with Session(postgres_engine) as session:
        assert (
            session.scalar(select(func.count()).select_from(OperationsAuditEvent)) == 0
        )
        point = datetime(2026, 11, 28, 20, 0, tzinfo=UTC)
        local_date = session.scalar(
            text(
                "SELECT CAST(CAST(:point AS timestamptz) AT TIME ZONE 'Asia/Kolkata' AS date)"
            ),
            {"point": point},
        )
        assert str(local_date) == "2026-11-29"


def test_postgres_overlapping_assignments_serialize_for_one_technician(postgres_engine):
    from app.models import Booking, BookingEvent
    from app.schemas.booking_management import (
        BookingAssignmentRequest,
        BookingCreateRequest,
    )
    from app.services.booking_management import assign_booking, create_booking
    from tests.test_booking_management import (
        _add_technician_eligibility,
        _booking_request,
        _seed_catalog,
    )

    engine = postgres_engine
    with Session(engine) as session:
        session.add_all(
            [
                Role(code="admin", description="Test admin"),
                Role(code="technician", description="Test technician"),
            ]
        )
        session.commit()
        customer = _create_user(session, ("customer",), display_name="Test owner")
        admin_id = _create_user(session, ("admin",), display_name="Test admin").id
        tech = _create_user(
            session,
            ("technician",),
            display_name="Test technician",
            verification_status="approved",
        )
        service, _ = _seed_catalog(session)
        _add_technician_eligibility(session, tech, service)
        tech_id = tech.id
        booking_ids = []
        for _ in range(2):
            booking_ids.append(
                create_booking(
                    session,
                    customer,
                    BookingCreateRequest.model_validate(_booking_request()),
                )
            )
            session.commit()
    barrier = Barrier(2)

    def compete(booking_id):
        with Session(engine) as session:
            actor = session.get(AppUser, admin_id)
            barrier.wait(timeout=10)
            try:
                assign_booking(
                    session,
                    actor=actor,
                    booking_id=booking_id,
                    request=BookingAssignmentRequest(
                        technician_user_id=tech_id,
                        note="Test-only supervised assignment",
                    ),
                )
                session.commit()
                return "assigned"
            except HTTPException as error:
                session.rollback()
                assert error.status_code == 409
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, booking_ids)) == ["assigned", "conflict"]
    with Session(engine) as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.assigned_technician_user_id == tech_id)
            )
            == 1
        )
        assert (
            session.scalar(
                select(func.count())
                .select_from(BookingEvent)
                .where(BookingEvent.event_type == "booking.assignment.assigned")
            )
            == 1
        )
