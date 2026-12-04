"""Real persisted communication, scope revocation and no provider simulations."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
import pytest
from sqlalchemy import func, select
from app.models import (
    Booking,
    BookingMessage,
    CommunicationReport,
    InAppNotification,
    OperationsAuditEvent,
)
from tests.test_phase10_lifecycle import _assigned_booking, _tech_post
from tests.test_booking_management import _create_user, _set_actor


def setup(booking_api):
    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    assert (
        _tech_post(
            client, bid, "assignment-decision", {"decision": "accept"}
        ).status_code
        == 200
    )
    return (
        client,
        identities,
        session,
        customer,
        admin,
        tech,
        bid,
        f"/api/v1/bookings/{bid}/communication",
    )


def post(client, path, body, key=None):
    if path.endswith("/communication/messages") or path.endswith(
        "/communication/reports"
    ):
        thread_path = path.rsplit("/", 1)[0]
        epoch = client.get(thread_path).json().get("epoch", 1)
        body = {"epoch": epoch, **body}
    return client.post(
        path, json=body, headers={"Idempotency-Key": str(key or uuid4())}
    )


def test_message_scope_persistence_pagination_idempotency_and_receipts(booking_api):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    key = uuid4()
    body = {"body": "Private job instructions only."}
    first = post(client, path + "/messages", body, key)
    assert first.status_code == 200, first.text
    assert first.json()["state"] == "stored" and first.json()["direction"] == "sent"
    assert (
        post(client, path + "/messages", body, key).json()["id"] == first.json()["id"]
    )
    assert (
        post(client, path + "/messages", {"body": "different"}, key).status_code == 409
    )
    for i in range(3):
        assert (
            post(client, path + "/messages", {"body": f"Job note {i}"}).status_code
            == 200
        )
    session.expire_all()
    assert session.scalar(select(func.count()).select_from(BookingMessage)) == 4
    page = client.get(path + "?limit=2").json()
    assert len(page["items"]) == 2 and page["next_offset"] == 2
    second = client.get(path + "?limit=2&offset=2").json()
    assert second["next_offset"] is None
    assert not ({m["id"] for m in page["items"]} & {m["id"] for m in second["items"]})
    assert client.get(path + "?limit=51").status_code == 422
    assert client.get(path + "?offset=-1").status_code == 422
    assert (
        client.post(
            path + "/read", json={"message_ids": [first.json()["id"]]}
        ).status_code
        == 404
    )
    _set_actor(identities, customer)
    received = client.get(path).json()
    assert received["items"][0]["direction"] == "received"
    assert all(m["state"] == "stored" for m in received["items"])
    assert client.post(
        path + "/read", json={"message_ids": [first.json()["id"]]}
    ).json() == {"acknowledged": 1}
    assert (
        client.post(
            path + "/read", json={"message_ids": [first.json()["id"]]}
        ).status_code
        == 200
    )
    _set_actor(identities, tech)
    assert client.get(path).json()["items"][0]["state"] == "read"
    metadata = str(session.scalars(select(OperationsAuditEvent)).all())
    notifications = session.scalars(select(InAppNotification)).all()
    assert not any(body["body"] in n.message + n.title for n in notifications)
    assert body["body"] not in metadata
    assert client.get(path).json()["calling"]["state"] == "blocked"
    for actor in [
        admin,
        _create_user(session, ("customer",), display_name="Stranger"),
        _create_user(
            session,
            ("technician",),
            display_name="Other tech",
            verification_status="approved",
        ),
    ]:
        _set_actor(identities, actor)
        assert client.get(path).status_code == 404
        assert post(client, path + "/messages", body, key).status_code == 404
        assert (
            client.post(
                path + "/read", json={"message_ids": [first.json()["id"]]}
            ).status_code
            == 404
        )


def test_reassignment_revokes_old_epoch_even_when_technician_returns(booking_api):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    key = uuid4()
    body = {"body": "Old assignment private note"}
    assert post(client, path + "/messages", body, key).status_code == 200
    booking = session.get(Booking, UUID(bid))
    epoch = booking.communication_epoch
    replacement = _create_user(
        session,
        ("technician",),
        display_name="Replacement",
        verification_status="approved",
    )
    booking.assigned_technician_user_id = replacement.id
    session.commit()
    assert booking.communication_epoch > epoch
    assert client.get(path).status_code == 404
    assert post(client, path + "/messages", body, key).status_code == 404
    _set_actor(identities, replacement)
    assert client.get(path).json()["items"] == []
    _set_actor(identities, customer)
    assert client.get(path).json()["items"] == []
    booking.assigned_technician_user_id = tech.id
    session.commit()
    _set_actor(identities, tech)
    assert client.get(path).json()["items"] == []
    assert post(client, path + "/messages", body, key).status_code == 409


@pytest.mark.parametrize("terminal", ["cancelled", "completed"])
def test_termination_blocks_contact_but_keeps_scoped_history(booking_api, terminal):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    key = uuid4()
    body = {"body": "Before terminal status"}
    assert post(client, path + "/messages", body, key).status_code == 200
    booking = session.get(Booking, UUID(bid))
    booking.status = terminal
    session.commit()
    assert client.get(path).json()["can_send"] is False
    assert len(client.get(path).json()["items"]) == 1
    assert post(client, path + "/messages", body, key).status_code == 409
    _set_actor(identities, customer)
    assert post(client, path + "/messages", body).status_code == 409
    assert (
        post(
            client,
            path + "/reports",
            {"category": "operational", "note": "Job contact issue after closure"},
        ).status_code
        == 200
    )


def test_reports_pause_contact_and_admin_has_only_reported_evidence_with_reason(
    booking_api,
):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    message = post(client, path + "/messages", {"body": "Unwanted private text"}).json()
    _set_actor(identities, customer)
    key = uuid4()
    body = {
        "category": "harassment",
        "note": "Please investigate unwanted contact",
        "message_id": message["id"],
    }
    report = post(client, path + "/reports", body, key)
    assert report.status_code == 200, report.text
    rid = report.json()["id"]
    assert post(client, path + "/reports", body, key).json()["id"] == rid
    assert session.scalar(select(func.count()).select_from(CommunicationReport)) == 1
    assert client.get(path).json()["can_send"] is False
    assert post(client, path + "/messages", {"body": "blocked"}).status_code == 409
    endpoint = f"/api/v1/admin/communication-reports/{rid}"
    assert (
        post(
            client, endpoint + "/evidence", {"reason": "Customer not an admin"}
        ).status_code
        == 403
    )
    _set_actor(identities, admin)
    queue = client.get("/api/v1/admin/communication-reports").json()
    assert "Unwanted private text" not in str(queue)
    assert "Please investigate" not in str(queue)
    assert post(client, endpoint + "/evidence", {"reason": "tiny"}).status_code == 422
    evidence = post(
        client,
        endpoint + "/evidence",
        {"reason": "Investigate the reported harassment"},
    ).json()
    assert evidence["reported_message"]["body"] == "Unwanted private text"
    assert "sender_user_id" not in str(evidence)
    assert (
        post(
            client,
            endpoint + "/review",
            {"state": "restricted", "reason": "Ongoing safety investigation"},
        ).status_code
        == 200
    )
    assert (
        post(
            client,
            endpoint + "/review",
            {
                "state": "resolved",
                "reason": "Investigation concluded and restriction released",
            },
        ).status_code
        == 200
    )
    assert (
        session.scalar(
            select(func.count())
            .select_from(OperationsAuditEvent)
            .where(OperationsAuditEvent.action == "communication.evidence_accessed")
        )
        == 1
    )
    _set_actor(identities, customer)
    assert client.get(path).json()["can_send"] is True


def test_expiry_clears_content_without_trusting_read_or_notification_delivery(
    booking_api,
):
    from app.workers.communication_retention import cleanup

    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    mid = post(client, path + "/messages", {"body": "Erase this content"}).json()["id"]
    message = session.get(BookingMessage, UUID(mid))
    message.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()
    result = client.get(path).json()["items"][0]
    assert result["state"] == "expired" and result["body"] is None
    _set_actor(identities, customer)
    assert client.post(path + "/read", json={"message_ids": [mid]}).status_code == 404
    rid = post(
        client,
        path + "/reports",
        {
            "category": "privacy",
            "note": "Private report expires too",
            "message_id": mid,
        },
    ).json()["id"]
    report = session.get(CommunicationReport, UUID(rid))
    report.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()
    assert cleanup(session) == 2
    session.commit()
    session.expire_all()
    assert session.get(BookingMessage, UUID(mid)).body is None
    assert session.get(CommunicationReport, UUID(rid)).note is None
    with pytest.raises(ValueError):
        cleanup(session, 0)


@pytest.mark.parametrize(
    "body",
    [
        {"body": ""},
        {"body": "  "},
        {"body": "x" * 2001},
        {"body": "bad\x00text"},
        {"body": "Hello", "phone_number": "1234567890"},
    ],
)
def test_invalid_message_inputs_are_rejected(booking_api, body):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    assert post(client, path + "/messages", body).status_code == 422
    assert client.get(path).json()["items"] == []


def test_no_preacceptance_or_pending_technician_contact_and_cross_booking_report(
    booking_api,
):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    booking = session.get(Booking, UUID(bid))
    booking.status = "assigned"
    session.commit()
    assert post(client, path + "/messages", {"body": "too early"}).status_code == 409
    booking.status = "accepted"
    session.commit()
    from app.models import TechnicianProfile

    session.get(TechnicianProfile, tech.id).verification_status = "pending_review"
    session.commit()
    assert client.get(path).status_code == 404
    _set_actor(identities, customer)
    assert client.get(path).json()["can_send"] is False
    assert (
        post(
            client,
            path + "/reports",
            {
                "category": "privacy",
                "note": "Wrong booking identifier",
                "message_id": str(uuid4()),
            },
        ).status_code
        == 404
    )


def test_rate_bound_no_body_in_audit_or_idempotency_and_notification_privacy(
    booking_api,
):
    from app.models import MutationIdempotency

    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    secret = "Private message must never enter audit or notification payloads"
    for i in range(20):
        assert (
            post(client, path + "/messages", {"body": secret + str(i)}).status_code
            == 200
        )
    assert (
        post(client, path + "/messages", {"body": secret + "overflow"}).status_code
        == 429
    )
    assert session.scalar(select(func.count()).select_from(BookingMessage)) == 20
    for event in session.scalars(select(OperationsAuditEvent)).all():
        assert secret not in str((event.note, event.changed_fields, event.action))
    for record in session.scalars(select(MutationIdempotency)).all():
        assert secret not in record.request_hash
    for notification in session.scalars(select(InAppNotification)).all():
        assert secret not in str(
            (notification.title, notification.message, notification.action_path)
        )
        assert "phone" not in notification.message.lower()


def test_cross_booking_ack_report_and_ownership_transfer_are_isolated(booking_api):
    from tests.test_booking_management import _create_booking

    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    mid = post(client, path + "/messages", {"body": "First booking only"}).json()["id"]
    _set_actor(identities, customer)
    second = _create_booking(client)
    assert second.status_code == 201
    other_bid = second.json()["id"]
    booking = session.get(Booking, UUID(other_bid))
    booking.assigned_technician_user_id = tech.id
    booking.status = "accepted"
    session.commit()
    other_path = f"/api/v1/bookings/{other_bid}/communication"
    assert client.get(other_path).json()["items"] == []
    assert (
        client.post(other_path + "/read", json={"message_ids": [mid]}).status_code
        == 404
    )
    assert (
        post(
            client,
            other_path + "/reports",
            {
                "category": "privacy",
                "message_id": mid,
                "note": "Not this booking evidence",
            },
        ).status_code
        == 404
    )
    replacement = _create_user(
        session, ("customer",), display_name="Replacement customer"
    )
    first = session.get(Booking, UUID(bid))
    first.customer_user_id = replacement.id
    session.commit()
    assert client.get(path).status_code == 404
    _set_actor(identities, replacement)
    assert client.get(path).json()["items"] == []


def test_scheduler_erases_private_communication_without_read_request(
    booking_api, monkeypatch
):
    import threading
    from app.workers import location_scheduler

    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    mid = post(client, path + "/messages", {"body": "Unattended erasure check"}).json()[
        "id"
    ]
    row = session.get(BookingMessage, UUID(mid))
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()

    class TickSession:
        def __enter__(self):
            return session

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(location_scheduler, "get_session_factory", lambda: TickSession)
    stop = threading.Event()
    original = location_scheduler.run_once

    def tick():
        count = original()
        stop.set()
        return count

    monkeypatch.setattr(location_scheduler, "run_once", tick)
    location_scheduler.run(stop, 0.01)
    session.expire_all()
    assert session.get(BookingMessage, UUID(mid)).body is None


def test_stale_assignment_cannot_misdirect_customer_send_or_report(booking_api):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    _set_actor(identities, customer)
    old_epoch = client.get(path).json()["epoch"]
    replacement = _create_user(
        session,
        ("technician",),
        display_name="New recipient",
        verification_status="approved",
    )
    booking = session.get(Booking, UUID(bid))
    booking.assigned_technician_user_id = replacement.id
    session.commit()
    assert (
        post(
            client,
            path + "/messages",
            {"body": "Draft meant for previous technician", "epoch": old_epoch},
        ).status_code
        == 409
    )
    assert (
        post(
            client,
            path + "/reports",
            {
                "category": "operational",
                "note": "Old thread report",
                "epoch": old_epoch,
            },
        ).status_code
        == 409
    )
    assert session.scalar(select(func.count()).select_from(BookingMessage)) == 0
    assert session.scalar(select(func.count()).select_from(CommunicationReport)) == 0


def test_legacy_booking_detail_does_not_bypass_phone_privacy(booking_api):
    client, identities, session, customer, admin, tech, bid, path = setup(booking_api)
    booking = session.get(Booking, UUID(bid))
    booking.contact_phone = "+919876543210"
    session.commit()
    detail = client.get(f"/api/v1/technician/bookings/{bid}")
    assert detail.status_code == 200
    assert detail.json()["address"]["contact_phone"] is None
    assert "+919876543210" not in str(detail.json())
    assert "+919876543210" not in str(client.get(path).json())
    _set_actor(identities, customer)
    assert (
        client.get(f"/api/v1/customer/bookings/{bid}").json()["address"][
            "contact_phone"
        ]
        == "+919876543210"
    )


def test_runtime_database_exceptions_hide_bound_private_text(monkeypatch):
    from app.core.config import get_settings
    from app.db.session import get_engine, reset_database_caches
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    get_settings.cache_clear()
    reset_database_caches()
    try:
        engine = get_engine()
        assert engine.hide_parameters is True
        with engine.connect() as connection:
            with pytest.raises(DBAPIError) as failure:
                connection.execute(
                    text("SELECT * FROM missing_private_test_table WHERE body=:body"),
                    {
                        "body": "Private communication must not appear in exception parameter rendering"
                    },
                )
        assert "Private communication must not appear" not in str(failure.value)
        assert "parameters hidden" in str(failure.value)
    finally:
        reset_database_caches()
        get_settings.cache_clear()
