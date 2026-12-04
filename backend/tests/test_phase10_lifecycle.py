"""Phase 10 customer/technician lifecycle, confirmation, disputes and rescheduling."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select

from app.models import (
    Appliance,
    ApplianceServiceHistory,
    Booking,
    BookingAttachment,
    BookingCompletion,
    BookingEvent,
    BookingIssueReport,
    BookingMatching,
    BookingMatchOffer,
    InAppNotification,
    Service,
    TechnicianAvailabilityPreference,
)
from tests.test_booking_management import (
    _add_technician_eligibility,
    _admin_assign,
    _booking_request,
    _create_booking,
    _create_user,
    _identity,
    _quote_request,
    _seed_catalog,
    _set_actor,
    booking_api as booking_api,
)


def _availability(session, technician):
    session.add(
        TechnicianAvailabilityPreference(
            technician_user_id=technician.id,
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


def _assigned_booking(client, identity, session, *, with_appliance=False):
    service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
    if service is None:
        service, _ = _seed_catalog(session)
    customer = _create_user(session, ("customer",), display_name="Lifecycle Customer")
    admin = _create_user(session, ("admin",), display_name="Lifecycle Admin")
    technician = _create_user(
        session,
        ("technician",),
        display_name="Lifecycle Technician",
        verification_status="approved",
    )
    _add_technician_eligibility(session, technician, service)
    _availability(session, technician)
    _set_actor_identity(identity, customer)
    payload = _booking_request()
    if with_appliance:
        appliance = Appliance(
            customer_user_id=customer.id,
            name="Isolated AC",
            category="air_conditioner",
            brand="Customer entered",
            model_number="Local test",
        )
        session.add(appliance)
        session.commit()
        payload["appliance_id"] = str(appliance.id)
    response = client.post(
        "/api/v1/customer/bookings",
        json=payload,
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 201, response.text
    booking_id = response.json()["id"]
    _set_actor_identity(identity, admin)
    assert _admin_assign(client, booking_id, technician).status_code == 200
    _set_actor_identity(identity, technician)
    return customer, admin, technician, booking_id


def _set_actor_identity(identity_holder, user):
    _set_actor(identity_holder, user)
    assert identity_holder["value"].subject == user.auth_subject
    assert _identity(user.auth_subject).subject == user.auth_subject


def _tech_post(client, booking_id, path, body):
    return client.post(
        f"/api/v1/technician/bookings/{booking_id}/{path}",
        json=body,
        headers={"Idempotency-Key": str(uuid4())},
    )


def _transition(client, booking_id, action, *, note=None, key=None, attachment_ids=None):
    body = {"action": action}
    if note is not None:
        body["note"] = note
    if attachment_ids is not None:
        body["attachment_ids"] = [str(value) for value in attachment_ids]
    return client.post(
        f"/api/v1/technician/bookings/{booking_id}/transitions",
        json=body,
        headers={"Idempotency-Key": str(key or uuid4())},
    )


def _advance_to_work(client, identity, session, booking_id, customer, technician):
    _set_actor_identity(identity, technician)
    assert (
        _tech_post(
            client,
            booking_id,
            "assignment-decision",
            {"decision": "accept"},
        ).status_code
        == 200
    )
    assert _transition(client, booking_id, "start_preparation").status_code == 200
    assert _transition(client, booking_id, "start_inspection").status_code == 200
    quote = _tech_post(client, booking_id, "quotes", _quote_request())
    assert quote.status_code == 200, quote.text
    quote_id = quote.json()["quotes"][-1]["id"]
    _set_actor_identity(identity, customer)
    decided = client.post(
        f"/api/v1/customer/bookings/{booking_id}/quotes/{quote_id}/decision",
        json={"decision": "approved"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert decided.status_code == 200, decided.text
    _set_actor_identity(identity, technician)
    started = _transition(client, booking_id, "start_work")
    assert started.status_code == 200, started.text
    return started.json()


def _available_attachment(session, booking_id, technician, filename="evidence.png"):
    attachment = BookingAttachment(
        id=uuid4(),
        booking_id=UUID(booking_id),
        uploaded_by_user_id=technician.id,
        original_filename=filename,
        content_type="image/png",
        size_bytes=100,
        status="available",
        storage_provider="local",
        storage_key=f"isolated/{uuid4()}.png",
    )
    session.add(attachment)
    session.commit()
    return attachment


def test_complete_customer_and_technician_lifecycle_with_confirmation(booking_api):
    client, identity, session = booking_api
    customer, _admin, technician, booking_id = _assigned_booking(
        client, identity, session, with_appliance=True
    )
    _set_actor_identity(identity, technician)
    accepted = _tech_post(
        client,
        booking_id,
        "assignment-decision",
        {"decision": "accept"},
    )
    assert accepted.status_code == 200, accepted.text
    preparing = _transition(client, booking_id, "start_preparation")
    assert preparing.status_code == 200, preparing.text
    assert preparing.json()["status"] == "preparing"

    # Genuine manual visit progression: scheduled -> en_route -> arrived.
    for status, eta in [
        ("scheduled", datetime.now(UTC) + timedelta(hours=2)),
        ("en_route", datetime.now(UTC) + timedelta(minutes=45)),
        ("arrived", None),
    ]:
        response = client.put(
            f"/api/v1/technician/bookings/{booking_id}/visit",
            json={"status": status, "eta_at": eta.isoformat() if eta else None},
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status

    assert _transition(client, booking_id, "start_inspection").status_code == 200
    progress = _tech_post(
        client,
        booking_id,
        "progress",
        {"note": "Inspected the indoor unit and recorded findings."},
    )
    assert progress.status_code == 200, progress.text
    assert any(
        item["note"].startswith("Inspected")
        for item in progress.json()["progress_updates"]
    )
    evidence = _available_attachment(session, booking_id, technician)
    progress_with_evidence = _tech_post(
        client,
        booking_id,
        "progress",
        {"note": "Added a photo of the worn filter.", "attachment_ids": [str(evidence.id)]},
    )
    assert progress_with_evidence.status_code == 200, progress_with_evidence.text
    evidence_note = next(
        item
        for item in progress_with_evidence.json()["progress_updates"]
        if item["note"] == "Added a photo of the worn filter."
    )
    assert evidence_note["evidence"][0]["attachment_id"] == str(evidence.id)

    quote = _tech_post(client, booking_id, "quotes", _quote_request())
    quote_id = quote.json()["quotes"][-1]["id"]
    _set_actor_identity(identity, customer)
    assert (
        client.post(
            f"/api/v1/customer/bookings/{booking_id}/quotes/{quote_id}/decision",
            json={"decision": "approved"},
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 200
    )
    _set_actor_identity(identity, technician)
    assert _transition(client, booking_id, "start_work").status_code == 200
    completion_key = uuid4()
    completed = _transition(
        client,
        booking_id,
        "complete",
        note="Replaced the filter and verified cooling.",
        key=completion_key,
        attachment_ids=[evidence.id],
    )
    assert completed.status_code == 200, completed.text
    body = completed.json()
    assert body["status"] == "completed"
    assert body["completion_state"] == "pending_confirmation"
    assert body["completion"]["state"] == "pending_customer"
    assert body["completion"]["note"] == "Replaced the filter and verified cooling."
    assert body["completion"]["evidence"][0]["attachment_id"] == str(evidence.id)
    assert body["service_record"] is not None
    assert body["service_record"]["appliance_id"] == body["appliance_id"]
    history = session.scalar(
        select(ApplianceServiceHistory).where(
            ApplianceServiceHistory.booking_id == UUID(booking_id)
        )
    )
    assert history is not None
    assert history.source == "fixnear_verified"
    assert history.completion_status == "completed"

    # Retry with the same idempotency key must not duplicate completion or events.
    replay = _transition(
        client,
        booking_id,
        "complete",
        note="Replaced the filter and verified cooling.",
        key=completion_key,
        attachment_ids=[evidence.id],
    )
    assert replay.status_code == 200, replay.text
    assert session.scalar(select(func.count()).select_from(BookingCompletion)) == 1
    assert (
        session.scalar(
            select(func.count())
            .select_from(BookingEvent)
            .where(
                BookingEvent.booking_id == UUID(booking_id),
                BookingEvent.event_type == "booking.completion.submitted",
            )
        )
        == 1
    )
    # A different key is a duplicate submission, not a second completion.
    assert _transition(client, booking_id, "complete").status_code == 409

    _set_actor_identity(identity, customer)
    detail = client.get(f"/api/v1/customer/bookings/{booking_id}").json()
    assert detail["completion_state"] == "pending_confirmation"
    assert detail["service_record"]["service_history_id"] == str(history.id)
    review_key = uuid4()
    reviewed = client.post(
        f"/api/v1/customer/bookings/{booking_id}/completion-review",
        json={"decision": "confirm", "note": "Work looks good."},
        headers={"Idempotency-Key": str(review_key)},
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["completion_state"] == "confirmed"
    assert reviewed.json()["completion"]["state"] == "confirmed"
    assert reviewed.json()["completion"]["review_note"] == "Work looks good."
    replay_review = client.post(
        f"/api/v1/customer/bookings/{booking_id}/completion-review",
        json={"decision": "confirm", "note": "Work looks good."},
        headers={"Idempotency-Key": str(review_key)},
    )
    assert replay_review.status_code == 200
    assert (
        session.scalar(
            select(func.count())
            .select_from(BookingEvent)
            .where(
                BookingEvent.booking_id == UUID(booking_id),
                BookingEvent.event_type == "booking.completion.confirmed",
            )
        )
        == 1
    )
    event_types = [
        event["event_type"]
        for event in client.get(f"/api/v1/customer/bookings/{booking_id}").json()[
            "events"
        ]
    ]
    assert "booking.preparation.started" in event_types
    assert "booking.visit.updated" in event_types
    assert "booking.progress.recorded" in event_types
    assert "booking.completed" in event_types
    assert "booking.completion.confirmed" in event_types
    assert (
        session.scalar(
            select(func.count())
            .select_from(InAppNotification)
            .join(BookingEvent, BookingEvent.id == InAppNotification.booking_event_id)
            .where(
                BookingEvent.booking_id == UUID(booking_id),
                BookingEvent.event_type == "booking.completed",
            )
        )
        == 1
    )
    # Generic status notifications are not duplicated for a specific lifecycle event.
    assert (
        session.scalar(
            select(func.count())
            .select_from(InAppNotification)
            .join(BookingEvent, BookingEvent.id == InAppNotification.booking_event_id)
            .where(
                BookingEvent.booking_id == UUID(booking_id),
                BookingEvent.event_type == "booking.status_changed",
            )
        )
        == 0
    )


def test_issue_report_marks_service_history_disputed_and_blocks_silent_closure(booking_api):
    client, identity, session = booking_api
    customer, _admin, technician, booking_id = _assigned_booking(
        client, identity, session, with_appliance=True
    )
    _advance_to_work(client, identity, session, booking_id, customer, technician)
    completed = _transition(
        client, booking_id, "complete", note="Completed the requested work."
    )
    assert completed.status_code == 200, completed.text

    _set_actor_identity(identity, customer)
    other = _create_user(session, ("customer",), display_name="Other Customer")
    _set_actor_identity(identity, other)
    assert (
        client.post(
            f"/api/v1/customer/bookings/{booking_id}/completion-review",
            json={
                "decision": "report_issue",
                "category": "quality_concern",
                "note": "The same fault returned after one day.",
            },
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 404
    )

    _set_actor_identity(identity, customer)
    reported = client.post(
        f"/api/v1/customer/bookings/{booking_id}/completion-review",
        json={
            "decision": "report_issue",
            "category": "quality_concern",
            "note": "The same fault returned after one day.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert reported.status_code == 200, reported.text
    body = reported.json()
    assert body["completion_state"] == "issue_reported"
    assert body["completion"]["state"] == "issue_reported"
    assert body["completion"]["issue"]["category"] == "quality_concern"
    assert body["completion"]["issue"]["state"] == "open"
    history = session.scalar(
        select(ApplianceServiceHistory).where(
            ApplianceServiceHistory.booking_id == UUID(booking_id)
        )
    )
    assert history.completion_status == "disputed"

    # A disputed job cannot be silently closed by a later confirmation.
    confirm = client.post(
        f"/api/v1/customer/bookings/{booking_id}/completion-review",
        json={"decision": "confirm"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert confirm.status_code == 409
    assert confirm.json()["detail"]["code"] == "completion_review_closed"
    # Same issue retry does not create a second issue or event.
    again = client.post(
        f"/api/v1/customer/bookings/{booking_id}/completion-review",
        json={
            "decision": "report_issue",
            "category": "quality_concern",
            "note": "The same fault returned after one day.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert again.status_code == 200
    assert session.scalar(select(func.count()).select_from(BookingIssueReport)) == 1
    assert (
        session.scalar(
            select(func.count())
            .select_from(BookingEvent)
            .where(
                BookingEvent.booking_id == UUID(booking_id),
                BookingEvent.event_type == "booking.completion.issue_reported",
            )
        )
        == 1
    )


def test_invalid_transitions_and_cross_technician_access_are_rejected(booking_api):
    client, identity, session = booking_api
    customer, admin, technician, booking_id = _assigned_booking(client, identity, session)
    other_tech = _create_user(
        session,
        ("technician",),
        display_name="Other Technician",
        verification_status="approved",
    )
    service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
    _add_technician_eligibility(session, other_tech, service)
    _availability(session, other_tech)

    _set_actor_identity(identity, technician)
    assert _transition(client, booking_id, "complete").status_code == 409
    assert _transition(client, booking_id, "start_preparation").status_code == 409
    accepted = _tech_post(
        client,
        booking_id,
        "assignment-decision",
        {"decision": "accept"},
    )
    assert accepted.status_code == 200, accepted.text
    assert _transition(client, booking_id, "start_preparation").status_code == 200
    assert _transition(client, booking_id, "start_preparation").status_code == 409

    _set_actor_identity(identity, other_tech)
    assert client.get(f"/api/v1/technician/bookings/{booking_id}").status_code == 404
    assert _transition(client, booking_id, "start_inspection").status_code == 404
    assert (
        _tech_post(client, booking_id, "progress", {"note": "Unauthorized progress"}).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/technician/bookings/{booking_id}/attachments/upload-intents",
            json={
                "original_filename": "x.png",
                "content_type": "image/png",
                "size_bytes": 10,
            },
        ).status_code
        == 404
    )

    # A customer cannot use technician-only lifecycle endpoints.
    _set_actor_identity(identity, customer)
    assert _transition(client, booking_id, "start_inspection").status_code == 403
    assert (
        _tech_post(client, booking_id, "progress", {"note": "Customer progress"}).status_code
        == 403
    )
    # Another customer cannot review or reschedule this booking.
    stranger = _create_user(session, ("customer",), display_name="Stranger")
    _set_actor_identity(identity, stranger)
    assert client.get(f"/api/v1/customer/bookings/{booking_id}").status_code == 404
    assert (
        client.post(
            f"/api/v1/customer/bookings/{booking_id}/completion-review",
            json={"decision": "confirm"},
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/customer/bookings/{booking_id}/reschedule",
            json={
                "preferred_date": (datetime.now(UTC).date() + timedelta(days=10)).isoformat(),
                "preferred_start": "10:00:00",
                "preferred_end": "12:00:00",
                "timezone_name": "Asia/Kolkata",
                "reason": "Unauthorized reschedule attempt",
            },
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 404
    )


def test_completion_evidence_must_be_available_and_owned_by_technician(booking_api):
    client, identity, session = booking_api
    customer, _admin, technician, booking_id = _assigned_booking(client, identity, session)
    _advance_to_work(client, identity, session, booking_id, customer, technician)
    other_tech = _create_user(
        session,
        ("technician",),
        display_name="Evidence Stranger",
        verification_status="approved",
    )
    foreign = _available_attachment(session, booking_id, other_tech, "foreign.png")
    not_ready = _available_attachment(session, booking_id, technician, "pending.png")
    not_ready.status = "uploaded"
    session.commit()
    assert (
        _transition(
            client, booking_id, "complete", attachment_ids=[foreign.id]
        ).status_code
        == 422
    )
    assert (
        _transition(
            client, booking_id, "complete", attachment_ids=[not_ready.id]
        ).status_code
        == 422
    )
    # Failed completion attempts did not move the booking or create a completion.
    assert session.get(Booking, UUID(booking_id)).status == "in_progress"
    assert session.scalar(select(func.count()).select_from(BookingCompletion)) == 0


def test_rescheduling_preserves_history_and_withdraws_stale_invitations(booking_api):
    client, identity, session = booking_api
    service, _ = _seed_catalog(session)
    customer = _create_user(session, ("customer",), display_name="Rescheduler")
    technician = _create_user(
        session,
        ("technician",),
        display_name="Available Tech",
        verification_status="approved",
    )
    _add_technician_eligibility(session, technician, service)
    _availability(session, technician)
    _set_actor_identity(identity, customer)
    booking = _create_booking(client)
    booking_id = booking.json()["id"]
    assert (
        client.post(
            f"/api/v1/customer/bookings/{booking_id}/matching",
            json={},
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 200
    )
    assert session.scalar(select(func.count()).select_from(BookingMatchOffer)) == 1
    new_date = datetime.now(UTC).date() + timedelta(days=9)
    rescheduled = client.post(
        f"/api/v1/customer/bookings/{booking_id}/reschedule",
        json={
            "preferred_date": new_date.isoformat(),
            "preferred_start": "10:00:00",
            "preferred_end": "12:00:00",
            "timezone_name": "Asia/Kolkata",
            "reason": "Customer needs a later morning window.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert rescheduled.status_code == 200, rescheduled.text
    body = rescheduled.json()
    assert body["preferred_date"] == new_date.isoformat()
    assert len(body["reschedules"]) == 1
    change = body["reschedules"][0]
    assert change["actor_role"] == "customer"
    assert change["previous_start"] == "09:00:00"
    assert change["new_start"] == "10:00:00"
    assert change["reason"] == "Customer needs a later morning window."
    assert session.get(BookingMatching, UUID(booking_id)).state == "closed"
    assert (
        session.scalar(
            select(BookingMatchOffer.state).where(
                BookingMatchOffer.booking_id == UUID(booking_id)
            )
        )
        == "withdrawn"
    )
    # A fresh matching round can be started after the changed window.
    restarted = client.post(
        f"/api/v1/customer/bookings/{booking_id}/matching",
        json={},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert restarted.status_code == 200, restarted.text
    assert restarted.json()["state"] == "offers_pending"
    assert session.get(BookingMatching, UUID(booking_id)).attempt == 2
    assert (
        session.scalar(
            select(func.count())
            .select_from(BookingMatchOffer)
            .where(
                BookingMatchOffer.booking_id == UUID(booking_id),
                BookingMatchOffer.state == "pending",
            )
        )
        == 1
    )
    # Past windows are rejected.
    past = client.post(
        f"/api/v1/customer/bookings/{booking_id}/reschedule",
        json={
            "preferred_date": (datetime.now(UTC).date() - timedelta(days=1)).isoformat(),
            "preferred_start": "10:00:00",
            "preferred_end": "12:00:00",
            "timezone_name": "Asia/Kolkata",
            "reason": "This should not be accepted.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert past.status_code == 422


def test_cancellation_records_actor_and_blocks_prohibited_states(booking_api):
    client, identity, session = booking_api
    customer, admin, technician, booking_id = _assigned_booking(client, identity, session)
    _set_actor_identity(identity, customer)
    cancelled = client.post(
        f"/api/v1/customer/bookings/{booking_id}/cancel",
        json={"reason": "Plans changed before the visit."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert cancelled.status_code == 200, cancelled.text
    body = cancelled.json()
    assert body["status"] == "cancelled"
    assert body["cancelled_by_role"] == "customer"
    assert body["cancelled_by_user_id"] == str(customer.id)
    assert body["cancelled_at"] is not None
    assert body["cancellation_reason"] == "Plans changed before the visit."
    # The assigned technician retains an authorized, location-limited history view.
    _set_actor_identity(identity, technician)
    tech_view = client.get(f"/api/v1/technician/bookings/{booking_id}")
    assert tech_view.status_code == 200
    assert tech_view.json()["status"] == "cancelled"
    assert tech_view.json()["address"] is None

    # In-progress work cannot be cancelled by the customer; admin can.
    customer2, _admin2, tech2, active_id = _assigned_booking(client, identity, session)
    _advance_to_work(client, identity, session, active_id, customer2, tech2)
    _set_actor_identity(identity, customer2)
    blocked = client.post(
        f"/api/v1/customer/bookings/{active_id}/cancel",
        json={"reason": "Trying to cancel after work started."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "cancellation_not_allowed"
    _set_actor_identity(identity, _admin2)
    admin_cancel = client.post(
        f"/api/v1/admin/bookings/{active_id}/cancel",
        json={"reason": "Admin reviewed the in-progress request."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert admin_cancel.status_code == 200, admin_cancel.text
    assert admin_cancel.json()["cancelled_by_role"] == "admin"
    assert admin_cancel.json()["cancelled_by_user_id"] == str(_admin2.id)


def test_completed_booking_cannot_be_cancelled(booking_api):
    client, identity, session = booking_api
    customer, _admin, technician, booking_id = _assigned_booking(client, identity, session)
    _advance_to_work(client, identity, session, booking_id, customer, technician)
    assert _transition(client, booking_id, "complete").status_code == 200
    _set_actor_identity(identity, customer)
    response = client.post(
        f"/api/v1/customer/bookings/{booking_id}/cancel",
        json={"reason": "Cancel after completion attempt."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "cancellation_not_allowed"

def test_assigned_booking_reschedule_checks_schedule_and_preserves_history(booking_api):
    client, identity, session = booking_api
    customer, _admin, _technician, booking_id = _assigned_booking(client, identity, session)
    _set_actor_identity(identity, customer)
    response = client.post(
        f"/api/v1/customer/bookings/{booking_id}/reschedule",
        json={
            "preferred_date": (datetime.now(UTC).date() + timedelta(days=12)).isoformat(),
            "preferred_start": "10:00:00",
            "preferred_end": "12:00:00",
            "timezone_name": "Asia/Kolkata",
            "reason": "Assigned booking needs a later window.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 200, response.text
    assert len(response.json()["reschedules"]) == 1
    assert response.json()["assigned_technician_user_id"] is not None
