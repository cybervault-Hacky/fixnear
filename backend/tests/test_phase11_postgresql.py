"""Phase 11 fanout replay and real inbox outbox concurrency on migrated PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    Booking,
    BookingEvent,
    InAppNotification,
    NotificationDelivery,
    NotificationDeliveryAttempt,
)
from app.schemas.booking_management import BookingCreateRequest
from app.services.booking_management import create_booking
from app.services.notification_delivery import process_in_app
from app.services.notifications import create_booking_event_notifications
from tests.test_booking_management import _booking_request, _create_user
from tests.test_postgresql_migrations import migrated_database as migrated_database


def test_concurrent_replay_under_booking_lock_and_real_outbox_claim(migrated_database):
    engine, migrate, _ = migrated_database
    migrate()
    with Session(engine, expire_on_commit=False) as session:
        user = _create_user(session, ("customer",), display_name="Concurrent recipient")
        booking_id = create_booking(
            session, user, BookingCreateRequest.model_validate(_booking_request())
        )
        session.commit()
        user_id = user.id
        event_id = session.scalar(
            select(BookingEvent.id).where(
                BookingEvent.booking_id == booking_id,
                BookingEvent.event_type == "booking.created",
            )
        )
        delivery_id = session.scalar(
            select(NotificationDelivery.id)
            .join(InAppNotification)
            .where(InAppNotification.booking_event_id == event_id)
        )
    barrier = Barrier(2)

    def replay():
        with Session(engine) as session:
            barrier.wait(timeout=10)
            booking = session.scalar(
                select(Booking).where(Booking.id == booking_id).with_for_update()
            )
            event = session.get(BookingEvent, event_id)
            create_booking_event_notifications(session, booking, event)
            session.commit()
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: replay(), range(2))) == [True, True]
    with Session(engine) as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(InAppNotification)
                .where(
                    InAppNotification.booking_event_id == event_id,
                    InAppNotification.recipient_user_id == user_id,
                )
            )
            == 1
        )
    barrier = Barrier(2)

    def deliver():
        with Session(engine) as session:
            barrier.wait(timeout=10)
            return process_in_app(session, delivery_id)

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: deliver(), range(2))) == [False, True]
    with Session(engine) as session:
        job = session.get(NotificationDelivery, delivery_id)
        assert job.state == "delivered" and job.attempt_count == 1
        assert (
            session.scalar(
                select(func.count())
                .select_from(NotificationDeliveryAttempt)
                .where(NotificationDeliveryAttempt.delivery_id == delivery_id)
            )
            == 1
        )
        assert session.get(AppUser, user_id) is not None


def test_concurrent_first_preference_write_is_serialized(migrated_database):
    from app.api.v1.notifications import PreferenceChange, set_preference
    from app.models import NotificationPreference

    engine, migrate, _ = migrated_database
    migrate()
    with Session(engine, expire_on_commit=False) as session:
        user = _create_user(session, ("customer",), display_name="Preference recipient")
        user_id = user.id
    barrier = Barrier(2)

    def disable():
        with Session(engine) as session:
            actor = session.get(AppUser, user_id)
            barrier.wait(timeout=10)
            return set_preference(
                "booking", PreferenceChange(enabled=False), actor, session
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: disable(), range(2))) == [
            {"enabled": False},
            {"enabled": False},
        ]
    with Session(engine) as session:
        rows = list(
            session.scalars(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == user_id,
                    NotificationPreference.category == "booking",
                )
            )
        )
        assert len(rows) == 1 and rows[0].enabled is False
