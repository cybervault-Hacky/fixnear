"""Local location lifecycle tests; no real GPS or routing provider claims."""

from datetime import UTC, datetime, timedelta
from uuid import UUID
import pytest
from sqlalchemy import select
from app.models import Booking, BookingLocationSharing, OperationsAuditEvent
from app.services.booking_management import _set_status
from app.workers.location_retention import cleanup
from tests.test_booking_management import _set_actor
from tests.test_phase12_technician_jobs import _assigned_booking, _tech_post


def setup(booking_api):
    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    assert (
        _tech_post(
            client, bid, "assignment-decision", {"decision": "accept"}
        ).status_code
        == 200
    )
    path = f"/api/v1/technician/bookings/{bid}/location-sharing"
    assert client.put(path, json={"state": "enabled"}).status_code == 200
    return client, identities, session, customer, admin, tech, bid, path


def test_fix_time_precision_replay_and_consent_expiry(booking_api):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    now = datetime.now(UTC)
    body = {
        "latitude": 18.5123456,
        "longitude": 73.8512345,
        "accuracy_meters": 2,
        "captured_at": now.isoformat(),
    }
    for timestamp in [now - timedelta(minutes=2), now + timedelta(minutes=1)]:
        assert (
            client.post(
                path + "/location", json={**body, "captured_at": timestamp.isoformat()}
            ).status_code
            == 422
        )
    response = client.post(path + "/location", json=body)
    assert response.status_code == 200
    assert response.json()["latitude"] == 18.5123
    assert response.json()["accuracy_meters"] == 11
    assert client.post(path + "/location", json=body).status_code == 409
    row = session.scalar(
        select(BookingLocationSharing).where(
            BookingLocationSharing.booking_id == UUID(bid)
        )
    )
    row.updated_at = now - timedelta(minutes=16)
    session.commit()
    _set_actor(identities, customer)
    result = client.get(f"/api/v1/customer/bookings/{bid}/technician-location")
    assert result.json()["state"] == "stopped" and result.json()["latitude"] is None
    session.refresh(row)
    assert row.latitude is None and row.state == "stopped"
    _set_actor(identities, tech)
    assert client.post(path + "/location", json=body).status_code == 409


def test_admin_health_has_no_coordinates_and_stop_requires_reason(booking_api):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    assert (
        client.post(
            path + "/location",
            json={
                "latitude": 18.51,
                "longitude": 73.85,
                "accuracy_meters": 25,
                "captured_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 200
    )
    assert client.get("/api/v1/admin/location-health").status_code == 403
    stop = f"/api/v1/admin/bookings/{bid}/location-sharing/stop"
    assert (
        client.post(stop, json={"reason": "Operational stop by support."}).status_code
        == 403
    )
    _set_actor(identities, admin)
    health = client.get("/api/v1/admin/location-health")
    assert health.status_code == 200
    assert "18.51" not in health.text and "latitude" not in health.text
    assert health.json()["arrival_eta"] == "unavailable"
    assert client.post(stop, json={"reason": "short"}).status_code == 422
    assert (
        client.post(
            stop, json={"reason": "Support revoked this booking location consent."}
        ).json()["state"]
        == "stopped"
    )
    assert (
        session.scalar(
            select(OperationsAuditEvent).where(
                OperationsAuditEvent.action == "location_sharing.admin_stopped"
            )
        ).note
        == "Support revoked this booking location consent."
    )
    _set_actor(identities, tech)
    assert (
        client.post(
            path + "/location",
            json={
                "latitude": 18.51,
                "longitude": 73.85,
                "accuracy_meters": 25,
                "captured_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 409
    )


@pytest.mark.parametrize("status", ["cancelled", "completed"])
def test_terminal_transition_clears_coordinates_without_waiting_for_read(
    booking_api, status
):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    assert (
        client.post(
            path + "/location",
            json={
                "latitude": 18.51,
                "longitude": 73.85,
                "accuracy_meters": 25,
                "captured_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 200
    )
    booking = session.get(Booking, UUID(bid))
    _set_status(session, booking=booking, actor=admin, new_status=status)
    session.commit()
    row = session.scalar(
        select(BookingLocationSharing).where(
            BookingLocationSharing.booking_id == booking.id
        )
    )
    assert row.state == "stopped" and row.latitude is None and row.longitude is None
    assert (
        client.post(
            path + "/location",
            json={
                "latitude": 18.51,
                "longitude": 73.85,
                "accuracy_meters": 25,
                "captured_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 404
    )


def test_retention_cleanup_is_bounded_and_removes_idle_fix(booking_api):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    assert (
        client.post(
            path + "/location",
            json={
                "latitude": 18.51,
                "longitude": 73.85,
                "accuracy_meters": 25,
                "captured_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 200
    )
    row = session.scalar(
        select(BookingLocationSharing).where(
            BookingLocationSharing.booking_id == UUID(bid)
        )
    )
    row.updated_at = datetime.now(UTC) - timedelta(minutes=16)
    session.commit()
    assert cleanup(session, 1) == 1
    session.commit()
    session.refresh(row)
    assert row.latitude is None and row.location_updated_at is None
    assert cleanup(session, 1) == 0
    with pytest.raises(ValueError):
        cleanup(session, 0)


def test_presence_is_owner_only_expiring_and_never_contains_coordinates(booking_api):
    from app.models import TechnicianPresence

    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    endpoint = "/api/v1/technician/presence"
    assert client.get(endpoint).json()["state"] == "offline"
    result = client.put(endpoint, json={"state": "online"})
    assert result.status_code == 200 and result.json()["state"] == "online"
    assert set(result.json()) == {"state", "expires_at", "expired"}
    assert (
        client.put(endpoint, json={"state": "online", "latitude": 18.5}).status_code
        == 422
    )
    assert client.get(path).json()["state"] == "enabled"
    assert client.put(endpoint, json={"state": "offline"}).json()["state"] == "offline"
    # Account availability does not silently start or stop booking consent.
    assert client.get(path).json()["state"] == "enabled"
    row = session.get(TechnicianPresence, tech.id)
    row.state = "online"
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()
    assert client.get(endpoint).json() == {
        "state": "offline",
        "expired": True,
        "expires_at": None,
    }
    for actor in [customer, admin]:
        _set_actor(identities, actor)
        assert client.get(endpoint).status_code == 403
        assert client.put(endpoint, json={"state": "online"}).status_code == 403


@pytest.mark.parametrize("timestamp", [None, "bad", "2026-12-02T09:30:00"])
def test_capture_time_is_mandatory_wellformed_and_timezone_aware(
    booking_api, timestamp
):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    body = {"latitude": 18.5, "longitude": 73.8, "accuracy_meters": 20}
    if timestamp is not None:
        body["captured_at"] = timestamp
    assert client.post(path + "/location", json=body).status_code == 422
    assert client.get(path).json()["freshness"] == "unavailable"


def test_scheduled_worker_expires_presence_and_locations_without_read(
    booking_api, monkeypatch
):
    import threading
    from app.models import TechnicianPresence
    from app.workers import location_scheduler

    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    assert (
        client.post(
            path + "/location",
            json={
                "latitude": 18.5,
                "longitude": 73.8,
                "accuracy_meters": 20,
                "captured_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 200
    )
    assert (
        client.put("/api/v1/technician/presence", json={"state": "online"}).status_code
        == 200
    )
    row = session.scalar(
        select(BookingLocationSharing).where(
            BookingLocationSharing.booking_id == UUID(bid)
        )
    )
    row.updated_at = datetime.now(UTC) - timedelta(minutes=16)
    session.get(TechnicianPresence, tech.id).expires_at = datetime.now(UTC) - timedelta(
        seconds=1
    )
    session.commit()

    # Exercise the actual scheduled-loop function against the fixture DB session;
    # the stop event ends the first scheduled tick without sleeping 30 seconds.
    class TickSession:
        def __enter__(self):
            return session

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(location_scheduler, "get_session_factory", lambda: TickSession)
    stop = threading.Event()
    original = location_scheduler.run_once

    def tick():
        result = original()
        stop.set()
        return result

    monkeypatch.setattr(location_scheduler, "run_once", tick)
    location_scheduler.run(stop, 0.01)
    session.expire_all()
    assert session.get(TechnicianPresence, tech.id).state == "offline"
    assert session.get(BookingLocationSharing, row.id).latitude is None
    assert session.get(BookingLocationSharing, row.id).state == "stopped"


@pytest.mark.parametrize("invalid", ["future", "missing"])
def test_invalid_stored_fix_is_hidden_and_retained_cleanup_fails_closed(
    booking_api, invalid
):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    assert (
        client.post(
            path + "/location",
            json={
                "latitude": 18.5,
                "longitude": 73.8,
                "accuracy_meters": 20,
                "captured_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 200
    )
    row = session.scalar(
        select(BookingLocationSharing).where(
            BookingLocationSharing.booking_id == UUID(bid)
        )
    )
    row.location_updated_at = (
        datetime.now(UTC) + timedelta(days=1) if invalid == "future" else None
    )
    session.commit()
    _set_actor(identities, customer)
    result = client.get(f"/api/v1/customer/bookings/{bid}/technician-location")
    assert result.status_code == 200
    assert result.json()["latitude"] is None
    assert result.json()["freshness"] == "unavailable"
    assert cleanup(session) == 1
    session.commit()
    assert row.state == "stopped" and row.latitude is None


def test_presence_cannot_be_read_for_another_technician_or_used_unapproved(booking_api):
    from tests.test_booking_management import _create_user

    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    assert (
        client.put("/api/v1/technician/presence", json={"state": "online"}).status_code
        == 200
    )
    for status in ["pending_review", "approved"]:
        other = _create_user(
            session,
            ("technician",),
            display_name="Other account",
            verification_status=status,
        )
        _set_actor(identities, other)
        result = client.get("/api/v1/technician/presence")
        if status == "pending_review":
            assert result.status_code == 403
            assert (
                client.put(
                    "/api/v1/technician/presence", json={"state": "online"}
                ).status_code
                == 403
            )
        else:
            assert result.json()["state"] == "offline"
        assert client.get(f"/api/v1/technician/presence/{tech.id}").status_code == 404


def test_migration_0024_revokes_every_legacy_fix_and_consent(booking_api, monkeypatch):
    import importlib.util
    from pathlib import Path
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from app.models import TechnicianPresence

    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    assert (
        client.post(
            path + "/location",
            json={
                "latitude": 18.5,
                "longitude": 73.8,
                "accuracy_meters": 20,
                "captured_at": datetime.now(UTC).isoformat(),
            },
        ).status_code
        == 200
    )
    connection = session.connection()
    TechnicianPresence.__table__.drop(connection)
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "migrations/versions/0024_technician_presence.py"
    )
    spec = importlib.util.spec_from_file_location(
        "presence_migration_under_test", migration_path
    )
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    monkeypatch.setattr(
        migration, "op", Operations(MigrationContext.configure(connection))
    )
    migration.upgrade()
    session.commit()
    session.expire_all()
    row = session.scalar(
        select(BookingLocationSharing).where(
            BookingLocationSharing.booking_id == UUID(bid)
        )
    )
    assert row.state == "stopped"
    assert (
        row.latitude
        is row.longitude
        is row.accuracy_meters
        is row.location_updated_at
        is None
    )
    assert client.get(path).json()["state"] == "stopped"
    assert client.get("/api/v1/technician/presence").json()["state"] == "offline"
