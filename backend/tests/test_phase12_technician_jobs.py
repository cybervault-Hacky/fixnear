"""Structured technician invitations and authorized operational request workflow."""

from datetime import date, timedelta
from uuid import UUID, uuid4
from sqlalchemy import func, select
from app.models import Booking, OperationsAuditEvent, TechnicianJobReport
from tests.test_booking_management import _create_user, _set_actor
from tests.test_phase8_matching import setup_case, start
from tests.test_phase10_lifecycle import _assigned_booking, _tech_post


def post(client, path, body, key=None):
    return client.post(
        "/api/v1/" + path, json=body, headers={"Idempotency-Key": str(key or uuid4())}
    )


def test_structured_rejection_is_private_persisted_and_idempotent(booking_api):
    client, identities, session, customer, techs, booking, _ = setup_case(booking_api)
    assert start(client, booking).status_code == 200
    _set_actor(identities, techs[0])
    offers = client.get("/api/v1/technician/job-requests").json()
    assert offers[0]["category"] and offers[0]["service_description"]
    assert "Sample Road" not in str(offers)
    path = f"technician/job-requests/{offers[0]['id']}/decision"
    key = uuid4()
    body = {
        "decision": "decline",
        "rejection_reason": "equipment",
        "rejection_note": "Private equipment explanation.",
    }
    result = post(client, path, body, key)
    assert result.status_code == 200, result.text
    assert post(client, path, body, key).status_code == 200
    assert (
        post(client, path, {**body, "rejection_reason": "other"}, key).status_code
        == 409
    )
    history = client.get("/api/v1/technician/job-requests/history").json()
    assert (
        history[0]["state"] == "declined"
        and history[0]["rejection_reason"] == "equipment"
    )
    assert history[0]["rejection_note"] == body["rejection_note"]
    assert "booking_id" not in history[0]
    _set_actor(identities, customer)
    assert body["rejection_note"] not in str(client.get("/api/v1/notifications").json())
    assert client.get("/api/v1/technician/job-requests/history").status_code == 403
    _set_actor(identities, techs[1])
    assert body["rejection_note"] not in str(
        client.get("/api/v1/technician/job-requests/history").json()
    )


def test_operational_report_does_not_cancel_and_private_note_stays_staff_only(
    booking_api,
):
    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    assert (
        _tech_post(
            client, bid, "assignment-decision", {"decision": "accept"}
        ).status_code
        == 200
    )
    path = f"technician/bookings/{bid}/job-reports"
    body = {
        "kind": "cannot_attend",
        "reason_code": "illness",
        "note": "Private medical detail never shown to customer.",
    }
    key = uuid4()
    response = post(client, path, body, key)
    assert response.status_code == 200, response.text
    report = response.json()
    assert post(client, path, body, key).json()["id"] == report["id"]
    assert post(client, path, body).json()["id"] == report["id"]
    assert session.scalar(select(func.count()).select_from(TechnicianJobReport)) == 1
    assert session.get(Booking, UUID(bid)).status == "accepted"
    _set_actor(identities, customer)
    assert client.get("/api/v1/" + path).status_code == 403
    detail = client.get(f"/api/v1/customer/bookings/{bid}").json()
    assert body["note"] not in str(detail)
    assert body["note"] not in str(client.get("/api/v1/notifications").json())
    assert any(
        e["event_type"] == "booking.technician.cannot_attend" for e in detail["events"]
    )
    foreign = _create_user(
        session,
        ("technician",),
        display_name="Unassigned",
        verification_status="approved",
    )
    _set_actor(identities, foreign)
    assert post(client, path, body).status_code == 404
    _set_actor(identities, admin)
    overview = client.get("/api/v1/admin/technician-job-management")
    assert (
        overview.status_code == 200
        and overview.json()["metrics"]["pending_reports"] == 1
    )
    review_path = f"admin/bookings/{bid}/job-reports/{report['id']}/review"
    review = {
        "decision": "resolved",
        "note": "Called technician and reviewed the staffing options.",
    }
    key = uuid4()
    reviewed = post(client, review_path, review, key)
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["reviewed_by_user_id"] == str(admin.id)
    assert reviewed.json()["reviewed_at"]
    assert post(client, review_path, review, key).status_code == 200
    assert post(client, review_path, review).status_code == 409
    assert session.scalar(
        select(OperationsAuditEvent.id).where(
            OperationsAuditEvent.action == "booking.technician_request.reviewed"
        )
    )


def test_reschedule_is_only_applied_after_admin_approval(booking_api):
    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    assert (
        _tech_post(
            client, bid, "assignment-decision", {"decision": "accept"}
        ).status_code
        == 200
    )
    old = session.get(Booking, UUID(bid)).preferred_date
    target = (date.today() + timedelta(days=20)).isoformat()
    body = {
        "kind": "reschedule",
        "reason_code": "schedule_conflict",
        "requested_window": {
            "preferred_date": target,
            "preferred_start": "10:00",
            "preferred_end": "12:00",
            "timezone_name": "Asia/Kolkata",
            "reason": "Technician requested a different future service window.",
        },
    }
    result = post(client, f"technician/bookings/{bid}/job-reports", body)
    assert result.status_code == 200, result.text
    assert session.get(Booking, UUID(bid)).preferred_date == old
    _set_actor(identities, admin)
    response = post(
        client,
        f"admin/bookings/{bid}/job-reports/{result.json()['id']}/review",
        {
            "decision": "resolved",
            "note": "Reviewed the proposed window with the service team.",
        },
    )
    assert response.status_code == 200, response.text
    assert session.get(Booking, UUID(bid)).preferred_date.isoformat() == target


def test_structured_request_validation_and_role_boundaries(booking_api):
    client, identities, session, customer, techs, booking, _ = setup_case(booking_api)
    assert start(client, booking).status_code == 200
    _set_actor(identities, techs[0])
    offer = client.get("/api/v1/technician/job-requests").json()[0]
    assert (
        post(
            client,
            f"technician/job-requests/{offer['id']}/decision",
            {"decision": "accept", "rejection_reason": "other"},
        ).status_code
        == 422
    )
    assert (
        post(
            client,
            f"technician/job-requests/{offer['id']}/decision",
            {"decision": "decline", "rejection_reason": "fake"},
        ).status_code
        == 422
    )
    assert client.get("/api/v1/admin/technician-job-management").status_code == 403
    assert (
        post(
            client,
            f"technician/bookings/{booking['id']}/job-reports",
            {"kind": "reschedule", "reason_code": "other"},
        ).status_code
        == 422
    )


def test_reasoned_reassignment_revokes_old_address_visit_and_location_consent(
    booking_api,
):
    from datetime import UTC, datetime
    from app.models import BookingLocationSharing, BookingVisit, Service
    from tests.test_booking_management import _add_technician_eligibility, _admin_assign
    from tests.test_phase10_lifecycle import _availability

    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    assert (
        _tech_post(
            client, bid, "assignment-decision", {"decision": "accept"}
        ).status_code
        == 200
    )
    assert (
        _tech_post(
            client, bid, "transitions", {"action": "start_preparation"}
        ).status_code
        == 200
    )
    booking = session.get(Booking, UUID(bid))
    session.add(
        BookingVisit(
            booking_id=booking.id,
            status="en_route",
            eta_at=datetime.now(UTC),
            eta_source="technician_manual",
            updated_by_user_id=tech.id,
        )
    )
    session.add(
        BookingLocationSharing(
            booking_id=booking.id,
            technician_user_id=tech.id,
            booking_version=booking.version,
            state="enabled",
            latitude=18.5,
            longitude=73.8,
        )
    )
    session.commit()
    replacement = _create_user(
        session,
        ("technician",),
        display_name="Replacement",
        verification_status="approved",
    )
    service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
    _add_technician_eligibility(session, replacement, service)
    _availability(session, replacement)
    _set_actor(identities, admin)
    response = _admin_assign(client, bid, replacement)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "assigned"
    assert response.json()["visit"]["eta_at"] is None
    row = session.scalar(
        select(BookingLocationSharing).where(
            BookingLocationSharing.booking_id == booking.id
        )
    )
    assert row.state == "stopped" and row.latitude is None and row.longitude is None
    _set_actor(identities, tech)
    assert client.get(f"/api/v1/technician/bookings/{bid}").status_code == 404
    _set_actor(identities, replacement)
    assert client.get(f"/api/v1/technician/bookings/{bid}").json()["address"] is None
    assert (
        _tech_post(
            client, bid, "assignment-decision", {"decision": "accept"}
        ).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/technician/bookings/{bid}").json()["address"] is not None
    )


def test_manual_assignment_decline_structured_private_reason_and_replay(booking_api):
    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    key = str(uuid4())
    headers = {"Idempotency-Key": key}
    body = {
        "decision": "decline",
        "rejection_reason": "equipment",
        "note": "PRIVATE_DECLINE_EQUIPMENT",
    }
    response = client.post(
        f"/api/v1/technician/bookings/{bid}/assignment-decision",
        json=body,
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert (
        client.post(
            f"/api/v1/technician/bookings/{bid}/assignment-decision",
            json=body,
            headers=headers,
        ).status_code
        == 200
    )
    changed = {**body, "rejection_reason": "other"}
    assert (
        client.post(
            f"/api/v1/technician/bookings/{bid}/assignment-decision",
            json=changed,
            headers=headers,
        ).status_code
        == 409
    )
    _set_actor(identities, customer)
    detail = client.get(f"/api/v1/customer/bookings/{bid}")
    assert detail.json()["status"] == "requested"
    assert "PRIVATE_DECLINE" not in detail.text
    assert "PRIVATE_DECLINE" not in client.get("/api/v1/notifications").text
    _set_actor(identities, admin)
    detail = client.get(f"/api/v1/admin/bookings/{bid}")
    assert "Reason: equipment." in detail.text


def test_stale_report_must_be_declined_after_booking_cancellation(booking_api):
    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    assert (
        _tech_post(
            client, bid, "assignment-decision", {"decision": "accept"}
        ).status_code
        == 200
    )
    response = _tech_post(
        client,
        bid,
        "job-reports",
        {"kind": "cannot_attend", "reason_code": "equipment"},
    )
    assert response.status_code == 200
    rid = response.json()["id"]
    _set_actor(identities, customer)
    cancelled = client.post(
        f"/api/v1/customer/bookings/{bid}/cancel",
        json={"reason": "Customer can no longer attend the service."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert cancelled.status_code == 200, cancelled.text
    _set_actor(identities, admin)
    endpoint = f"/api/v1/admin/bookings/{bid}/job-reports/{rid}/review"
    assert (
        client.post(
            endpoint,
            json={
                "decision": "resolved",
                "note": "No longer an active assignment request.",
            },
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 409
    )
    assert (
        client.post(
            endpoint,
            json={
                "decision": "declined",
                "note": "Booking cancelled; no operational action taken.",
            },
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 200
    )


def test_preacceptance_free_text_events_and_media_cannot_reveal_address(booking_api):
    from app.models import BookingAttachment
    from app.services import booking_management as bookings
    from app.services import private_media
    from fastapi import HTTPException
    import pytest

    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    booking = session.get(Booking, UUID(bid))
    booking.problem_description = "PRIVATE_ADDRESS_123 and telephone +919876543210"
    bookings._event(
        session,
        booking=booking,
        actor_id=customer.id,
        event_type="booking.rescheduled",
        note="PRIVATE_ADDRESS_123 door instructions",
    )
    attachment = BookingAttachment(
        booking_id=booking.id,
        uploaded_by_user_id=customer.id,
        storage_key=f"test/{uuid4()}",
        original_filename="PRIVATE_ADDRESS_123.jpg",
        content_type="image/jpeg",
        size_bytes=100,
        status="available",
    )
    session.add(attachment)
    session.commit()
    result = client.get(f"/api/v1/technician/bookings/{bid}")
    assert result.status_code == 200
    assert "PRIVATE_ADDRESS_123" not in result.text
    with pytest.raises(HTTPException) as denied:
        private_media.authorize(session, tech, "attachments", attachment.id)
    assert denied.value.status_code == 404


def test_mixed_role_previous_technician_cannot_read_own_old_booking_evidence(
    booking_api,
):
    from app.models import BookingAttachment
    from app.services import private_media
    from fastapi import HTTPException
    import pytest

    client, identities, session = booking_api
    customer, admin, tech, bid = _assigned_booking(client, identities, session)
    mixed = _create_user(
        session,
        ("customer", "technician"),
        display_name="Mixed former technician",
        verification_status="approved",
    )
    attachment = BookingAttachment(
        booking_id=UUID(bid),
        uploaded_by_user_id=mixed.id,
        original_filename="evidence.jpg",
        content_type="image/jpeg",
        size_bytes=100,
        status="available",
    )
    session.add(attachment)
    session.commit()
    with pytest.raises(HTTPException) as denied:
        private_media.authorize(session, mixed, "attachments", attachment.id)
    assert denied.value.status_code == 404
    assert (
        private_media.authorize(session, customer, "attachments", attachment.id).id
        == attachment.id
    )
