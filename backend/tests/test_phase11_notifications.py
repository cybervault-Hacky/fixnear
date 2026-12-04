"""Phase 11 durable invalidations and authorization (disposable SQLite fixture)."""

import json
from dataclasses import replace
from uuid import UUID

from sqlalchemy import func, select

from app.models import Booking, BookingEvent, InAppNotification
from app.services.notification_stream import frames, revision
from app.services.notifications import create_booking_event_notifications
from tests.test_booking_management import (
    _create_booking,
    _create_user,
    _seed_catalog,
    _set_actor,
)


def setup_booking(booking_api):
    client, identities, session = booking_api
    _seed_catalog(session)
    customer = _create_user(session, ("customer",), display_name="Customer")
    other = _create_user(session, ("customer",), display_name="Other")
    admin = _create_user(session, ("admin",), display_name="Admin")
    _set_actor(identities, customer)
    result = _create_booking(client)
    assert result.status_code == 201, result.text
    return client, identities, session, customer, other, admin, result.json()


def test_stream_initial_sync_heartbeat_reconnect_and_privacy(booking_api):
    client, identities, session, customer, other, admin, booking = setup_booking(
        booking_api
    )
    identity = identities["value"]
    first = list(frames(session, identity, ticks=2, pause=0))
    assert first[0] == "retry: 2000\n\n"
    assert first[1].startswith("event: sync\ndata: ")
    value = json.loads(first[1].split("data: ")[1])
    assert list(value) == ["revision"] and len(value["revision"]) == 64
    assert first[2] == ": heartbeat\n\n"
    assert booking["id"] not in "".join(first)
    assert "Sample Road" not in "".join(first)
    assert list(frames(session, identity, ticks=1, pause=0))[1] == first[1]
    before = revision(session, customer)
    item = client.get("/api/v1/notifications").json()["items"][0]
    assert (
        client.patch(
            "/api/v1/notifications/" + item["id"], json={"state": "read"}
        ).status_code
        == 200
    )
    assert revision(session, customer) != before
    assert list(frames(session, identity, ticks=1, pause=0))[1] != first[1]


def test_stream_rechecks_disabled_account_and_expiration(booking_api):
    client, identities, session, customer, *_ = setup_booking(booking_api)
    stream = frames(session, identities["value"], ticks=2, pause=0)
    next(stream)
    assert next(stream).startswith("event: sync")
    customer.status = "suspended"
    session.commit()
    assert list(stream) == []
    assert list(
        frames(session, replace(identities["value"], expires_at=1), ticks=1, pause=0)
    ) == ["retry: 2000\n\n"]
    assert client.get("/api/v1/notifications/stream").status_code == 403


def test_stream_fingerprint_is_owner_scoped_and_admin_sees_booking_changes(booking_api):
    client, identities, session, customer, other, admin, _ = setup_booking(booking_api)
    other_before = revision(session, other)
    customer_before = revision(session, customer)
    admin_before = revision(session, admin)
    assert _create_booking(client).status_code == 201
    assert revision(session, other) == other_before
    assert revision(session, customer) != customer_before
    assert revision(session, admin) != admin_before


def test_persisted_event_replay_is_recipient_deduplicated_and_admin_safe(booking_api):
    client, identities, session, customer, other, admin, result = setup_booking(
        booking_api
    )
    booking = session.get(Booking, UUID(result["id"]))
    event = session.scalar(
        select(BookingEvent).where(
            BookingEvent.booking_id == booking.id,
            BookingEvent.event_type == "booking.created",
        )
    )
    before = session.scalar(select(func.count()).select_from(InAppNotification))
    create_booking_event_notifications(session, booking, event)
    session.commit()
    assert session.scalar(select(func.count()).select_from(InAppNotification)) == before
    _set_actor(identities, admin)
    page = client.get("/api/v1/notifications").json()
    assert page["total"] == 1
    assert page["items"][0]["action_path"] == "/admin/bookings/" + result["id"]
    _set_actor(identities, other)
    assert client.get("/api/v1/notifications").json()["total"] == 0


def test_stream_http_headers_and_initial_authorization(booking_api, monkeypatch):
    from app.api.v1 import notifications

    actual = frames
    monkeypatch.setattr(
        notifications,
        "frames",
        lambda session, identity: actual(session, identity, ticks=1, pause=0),
    )
    client, identities, session, customer, *_ = setup_booking(booking_api)
    with client.stream("GET", "/api/v1/notifications/stream") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert response.headers["cache-control"] == "private, no-store"
        assert response.headers["x-accel-buffering"] == "no"
        assert "event: sync" in "".join(response.iter_text())
    _set_actor(
        identities,
        _create_user(
            session, ("customer",), display_name="Disabled", status="suspended"
        ),
    )
    assert client.get("/api/v1/notifications/stream").status_code == 403


def test_real_in_app_outbox_is_available_not_read_and_excludes_external_channels(
    booking_api,
):
    from app.models import NotificationDelivery, NotificationDeliveryAttempt
    from app.services.notification_delivery import enqueue, process_in_app

    client, identities, session, customer, *_ = setup_booking(booking_api)
    item = session.scalar(
        select(InAppNotification).where(
            InAppNotification.recipient_user_id == customer.id
        )
    )
    job = session.scalar(
        select(NotificationDelivery).where(
            NotificationDelivery.notification_id == item.id
        )
    )
    assert process_in_app(session, job.id)
    assert job.state == "delivered" and job.attempt_count == 1
    assert item.state == "unread"
    assert not process_in_app(session, job.id)
    external = enqueue(session, item.id, "email", "test-phase11-unconfigured-email")
    session.commit()
    assert not process_in_app(session, external.id)
    assert external.state == "pending" and external.attempt_count == 0
    attempt = session.scalar(
        select(NotificationDeliveryAttempt).where(
            NotificationDeliveryAttempt.delivery_id == job.id
        )
    )
    assert attempt.outcome == "delivered"


def test_matching_notifications_durable_deduplicated_and_safe_on_accept(booking_api):
    from app.models import BookingMatchOffer
    from tests.test_phase8_matching import setup_case, start, decide

    client, identities, session, customer, techs, booking, _ = setup_case(booking_api)
    from uuid import uuid4

    key = uuid4()
    assert start(client, booking, key).status_code == 200
    count = session.scalar(select(func.count()).select_from(InAppNotification))
    assert start(client, booking, key).status_code == 200
    assert session.scalar(select(func.count()).select_from(InAppNotification)) == count
    for tech in techs:
        _set_actor(identities, tech)
        inbox = client.get("/api/v1/notifications").json()
        assert inbox["total"] == 1
        assert inbox["items"][0]["title"] == "New booking invitation"
        assert inbox["items"][0]["action_path"] == "/technician/bookings"
        assert "Sample Road" not in str(inbox)
    winner = techs[0]
    _set_actor(identities, winner)
    offer = session.scalar(
        select(BookingMatchOffer).where(
            BookingMatchOffer.technician_user_id == winner.id
        )
    )
    assert decide(client, offer.id).status_code == 200
    _set_actor(identities, techs[1])
    notifications = client.get("/api/v1/notifications").json()
    assert notifications["total"] == 2
    assert any(
        item["title"] == "Invitation status changed" for item in notifications["items"]
    )
    assert client.get("/api/v1/technician/bookings/" + booking["id"]).status_code == 404


def test_live_session_revocation_stops_next_frame_and_stream_releases_transaction(
    booking_api,
):
    from app.models import AuthSessionRevocation

    client, identities, session, customer, *_ = setup_booking(booking_api)
    identity = replace(identities["value"], session_key="a" * 64)
    stream = frames(session, identity, ticks=2, pause=0)
    next(stream)
    assert next(stream).startswith("event: sync")
    assert not session.in_transaction()
    session.add(AuthSessionRevocation(session_key=identity.session_key))
    session.commit()
    assert list(stream) == []
    assert not session.in_transaction()
    other = frames(session, identities["value"], ticks=3, pause=0)
    next(other)
    next(other)
    other.close()
    assert not session.in_transaction()
