"""Persisted marketplace metrics, authorization, audit, idempotency and safe review workflows."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from app.models import (
    Booking,
    BookingEvent,
    InAppNotification,
    OperationsAuditEvent,
    RefundReviewRequest,
    SupportInternalNote,
    SupportTicket,
    TechnicianAvailabilityPreference,
    TechnicianCoverageArea,
    TechnicianProfile,
)
from app.services import marketplace
from tests.test_booking_management import (
    _add_technician_eligibility,
    _admin_assign,
    _create_booking,
    _create_user,
    _seed_catalog,
    _set_actor,
)
from tests.test_booking_management import booking_api as booking_api  # noqa: PLC0414

BASE = "/api/v1/admin/marketplace"


@pytest.fixture
def ops(booking_api):
    client, identity, session = booking_api
    ac, _ = _seed_catalog(session)
    customer = _create_user(session, ("customer",), display_name="Customer")
    admin = _create_user(session, ("admin",), display_name="Operations")
    tech = _create_user(
        session,
        ("technician",),
        display_name="Technician",
        verification_status="approved",
    )
    _add_technician_eligibility(session, tech, ac)
    session.commit()
    _set_actor(identity, customer)
    result = _create_booking(client)
    assert result.status_code == 201, result.text
    booking_id = result.json()["id"]
    _set_actor(identity, admin)
    return client, identity, session, customer, admin, tech, booking_id, ac


def post(client, path, body, key=None):
    return client.post(
        f"{BASE}/{path}", json=body, headers={"Idempotency-Key": str(key or uuid4())}
    )


def test_overview_counts_scope_dates_and_quality_samples(ops):
    client, _, session, _, _, tech, booking_id, ac = ops
    result = client.get(f"{BASE}/overview")
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["metrics"]["total_bookings"] == 1
    assert body["metrics"]["pending_bookings"] == 1
    assert body["metrics"]["unassigned_bookings"] == 1
    assert body["metrics"]["approved_active_technicians"] == 1
    assert body["quality"]["average_rating"] is None
    assert body["timezone"] == "Asia/Kolkata"
    assert (
        client.get(f"{BASE}/overview", params={"category_id": str(uuid4())}).json()[
            "metrics"
        ]["total_bookings"]
        == 0
    )
    assert (
        client.get(
            f"{BASE}/overview", params={"category_id": str(ac.category_id)}
        ).json()["metrics"]["total_bookings"]
        == 1
    )
    booking = session.get(Booking, UUID(booking_id))
    booking.created_at = datetime(2026, 1, 1, 20, 0, tzinfo=UTC)  # Jan 2 in IST
    session.commit()
    assert (
        client.get(f"{BASE}/overview?date_from=2026-01-02&date_to=2026-01-02").json()[
            "metrics"
        ]["total_bookings"]
        == 1
    )
    assert (
        client.get(f"{BASE}/overview?date_from=2026-01-01&date_to=2026-01-01").json()[
            "metrics"
        ]["total_bookings"]
        == 0
    )
    assert str(tech.id) not in result.text  # aggregate, no personal dossier


@pytest.mark.parametrize(
    "query",
    [
        "date_from=2026-02-03&date_to=2026-01-01",
        "date_from=2020-01-01&date_to=2026-01-01",
        "limit=101",
        "offset=-1",
        "category_id=not-a-uuid",
    ],
)
def test_dashboard_rejects_bad_filters(ops, query):
    client, *_ = ops
    assert client.get(f"{BASE}/overview?{query}").status_code == 422


def test_booking_search_status_category_pagination_and_escape(ops):
    client, identity, session, customer, admin, tech, booking_id, ac = ops
    for query in [
        f"search={booking_id}",
        "search=air",
        "status=requested",
        f"category_id={ac.category_id}",
        "unassigned=true",
    ]:
        result = client.get(f"{BASE}/bookings?{query}")
        assert result.status_code == 200, result.text
        assert result.json()["total"] == 1
    for query in [
        "search=%25",
        "search=%5F",
        "status=completed",
        f"technician_id={tech.id}",
    ]:
        assert client.get(f"{BASE}/bookings?{query}").json()["total"] == 0
    _set_actor(identity, customer)
    second = _create_booking(client)
    assert second.status_code == 201
    _set_actor(identity, admin)
    first_page = client.get(f"{BASE}/bookings?limit=1").json()
    second_page = client.get(f"{BASE}/bookings?limit=1&offset=1").json()
    assert first_page["total"] == second_page["total"] == 2
    assert first_page["items"][0]["id"] != second_page["items"][0]["id"]
    assert "address_line1" not in str(first_page)
    assert session.scalar(select(func.count()).select_from(Booking)) == 2


@pytest.mark.parametrize("role", ["customer", "technician"])
@pytest.mark.parametrize("path", ["overview", "bookings", "coverage", "quality"])
def test_cross_role_operations_denied(ops, role, path):
    client, identity, session, *_ = ops
    actor = _create_user(session, (role,), display_name="Other")
    _set_actor(identity, actor)
    assert client.get(f"{BASE}/{path}").status_code == 403


@pytest.mark.parametrize("action", ["notes", "support-escalation", "refund-requests"])
def test_operations_require_admin_and_meaningful_reason(ops, action):
    client, identity, _, customer, admin, _, booking_id, _ = ops
    assert (
        post(client, f"bookings/{booking_id}/{action}", {"reason": "short"}).status_code
        == 422
    )
    _set_actor(identity, customer)
    assert (
        post(
            client,
            f"bookings/{booking_id}/{action}",
            {"reason": "A meaningful operational reason."},
        ).status_code
        == 403
    )
    _set_actor(identity, admin)
    assert (
        client.post(
            f"{BASE}/bookings/{booking_id}/{action}",
            json={"reason": "A meaningful operational reason."},
        ).status_code
        == 422
    )


def test_internal_note_idempotency_and_customer_privacy(ops):
    client, identity, session, customer, _, _, booking_id, _ = ops
    key = uuid4()
    body = {"reason": "PRIVATE operational review, never customer-visible."}
    path = f"bookings/{booking_id}/notes"
    result = post(client, path, body, key)
    assert result.status_code == 201, result.text
    assert post(client, path, body, key).json() == result.json()
    assert (
        post(
            client, path, {"reason": "Changed request on the same mutation key."}, key
        ).status_code
        == 409
    )
    assert (
        session.scalar(
            select(func.count())
            .select_from(OperationsAuditEvent)
            .where(OperationsAuditEvent.action == "booking.internal_note")
        )
        == 1
    )
    detail = client.get(f"{BASE}/bookings/{booking_id}")
    assert body["reason"] in detail.text
    assert "latitude" not in detail.text and "longitude" not in detail.text
    _set_actor(identity, customer)
    public = client.get(f"/api/v1/customer/bookings/{booking_id}")
    assert body["reason"] not in public.text
    assert client.get(f"{BASE}/bookings/{booking_id}").status_code == 403


def test_support_escalation_preserves_private_note_and_history(ops):
    client, identity, session, customer, admin, _, booking_id, _ = ops
    path = f"bookings/{booking_id}/support-escalation"
    body = {"reason": "INTERNAL suspected repeated quality concern, review needed."}
    key = uuid4()
    result = post(client, path, body, key)
    assert result.status_code == 201, result.text
    assert post(client, path, body, key).json() == result.json()
    assert post(client, path, body).status_code == 409
    ticket_id = result.json()["ticket_id"]
    assert session.scalar(select(func.count()).select_from(SupportInternalNote)) == 1
    _set_actor(identity, customer)
    detail = client.get(f"/api/v1/customer/support/tickets/{ticket_id}")
    assert detail.status_code == 200
    assert body["reason"] not in detail.text and "INTERNAL" not in detail.text
    assert detail.json()["booking_id"] == booking_id
    _set_actor(identity, admin)
    for status in ["in_progress", "resolved"]:
        response = client.post(
            f"/api/v1/admin/support/tickets/{ticket_id}/status",
            json={
                "status": status,
                "reason": "Reviewed issue and agreed customer resolution.",
            },
        )
        assert response.status_code == 200, response.text
    _set_actor(identity, customer)
    detail = client.get(f"/api/v1/customer/support/tickets/{ticket_id}").json()
    assert detail["status"] == "resolved" and detail["resolved_at"]
    assert any("agreed customer resolution" in m["body"] for m in detail["messages"])
    assert (
        session.scalar(
            select(func.count())
            .select_from(InAppNotification)
            .where(InAppNotification.operations_event_id.is_not(None))
        )
        >= 2
    )


def test_resolution_reason_mandatory(ops):
    client, _, session, customer, _, _, booking_id, _ = ops
    ticket = SupportTicket(
        customer_user_id=customer.id,
        booking_id=UUID(booking_id),
        category="booking_issue",
        subject="Customer concern",
        description="A persisted issue for operational review.",
        status="open",
    )
    session.add(ticket)
    session.commit()
    assert (
        client.post(
            f"/api/v1/admin/support/tickets/{ticket.id}/status",
            json={"status": "resolved"},
        ).status_code
        == 422
    )
    assert session.get(SupportTicket, ticket.id).status == "open"


def test_refund_manual_request_review_reject_no_execution(ops):
    client, _, session, _, _, _, booking_id, _ = ops
    path = f"bookings/{booking_id}/refund-requests"
    body = {"reason": "Customer asks operations to review possible refund."}
    key = uuid4()
    result = post(client, path, body, key)
    assert result.status_code == 201, result.text
    assert result.json()["amount_paise"] is None
    assert result.json()["financial_execution"] is False
    assert post(client, path, body, key).json()["id"] == result.json()["id"]
    assert post(client, path, body).status_code == 409
    request_id = result.json()["id"]
    decision = {
        "status": "under_review",
        "reason": "No payment can be verified; manual investigation needed.",
    }
    review_key = uuid4()
    response = post(
        client, f"refund-requests/{request_id}/review", decision, review_key
    )
    assert response.status_code == 200, response.text
    assert (
        post(
            client, f"refund-requests/{request_id}/review", decision, review_key
        ).status_code
        == 200
    )
    assert (
        post(
            client,
            f"refund-requests/{request_id}/review",
            {"status": "processed", "reason": body["reason"]},
        ).status_code
        == 422
    )
    assert (
        post(
            client,
            f"refund-requests/{request_id}/review",
            {
                "status": "rejected",
                "reason": "No actual paid transaction exists in this parked engine.",
            },
        ).status_code
        == 200
    )
    item = session.get(RefundReviewRequest, UUID(request_id))
    assert item.status == "rejected" and item.reviewed_by_user_id
    assert (
        session.scalar(
            select(func.count())
            .select_from(OperationsAuditEvent)
            .where(OperationsAuditEvent.entity_id == item.id)
        )
        == 3
    )


@pytest.mark.parametrize(
    "extra",
    [
        {"amount_paise": 100},
        {"amount_paise": -1},
        {"amount_paise": True},
        {"payment_attempt_id": str(uuid4()), "amount_paise": 100},
        {"status": "processed"},
    ],
)
def test_refund_rejects_unverified_amount_fiction_and_execution(ops, extra):
    client, _, session, _, _, _, booking_id, _ = ops
    response = post(
        client,
        f"bookings/{booking_id}/refund-requests",
        {"reason": "Review customer refund enquiry only.", **extra},
    )
    assert response.status_code == 422, response.text
    assert session.scalar(select(func.count()).select_from(RefundReviewRequest)) == 0


def test_transaction_rollback_of_escalation_and_notification(ops, monkeypatch):
    client, _, session, _, _, _, booking_id, _ = ops
    from app.services import marketplace_notifications

    def fail(*_args, **_kwargs):
        raise RuntimeError("forced notification failure")

    monkeypatch.setattr(marketplace, "notify", fail)
    before = session.scalar(select(func.count()).select_from(InAppNotification))
    response = post(
        client,
        f"bookings/{booking_id}/support-escalation",
        {"reason": "Operational concern needs an atomic support review."},
    )
    assert response.status_code == 500
    session.expire_all()
    assert session.get(Booking, UUID(booking_id)).escalation_status == "normal"
    assert session.scalar(select(func.count()).select_from(SupportTicket)) == 0
    assert session.scalar(select(func.count()).select_from(InAppNotification)) == before
    assert marketplace_notifications.notify


def test_coverage_activation_controls_assignment_and_discovery(ops):
    client, _, session, _, _, tech, booking_id, _ = ops
    area = session.scalar(
        select(TechnicianCoverageArea).where(
            TechnicianCoverageArea.technician_user_id == tech.id
        )
    )
    listing = client.get(f"{BASE}/coverage?technician_id={tech.id}")
    assert listing.status_code == 200 and listing.json()["total"] == 1
    assert "Approximate" in listing.json()["note"]
    response = post(
        client,
        f"coverage/{area.id}/status",
        {
            "is_active": False,
            "reason": "Pause coverage during operational capacity review.",
        },
    )
    assert response.status_code == 200, response.text
    assert not session.get(TechnicianCoverageArea, area.id).is_active
    assert _admin_assign(client, booking_id, tech).status_code == 409
    post(
        client,
        f"coverage/{area.id}/status",
        {
            "is_active": True,
            "reason": "Coverage operational review completed, enable area.",
        },
    )
    assert _admin_assign(client, booking_id, tech).status_code == 200


def test_assignment_overlap_duplicate_and_reassignment_notification(ops):
    client, identity, session, customer, admin, tech, booking_id, ac = ops
    assert _admin_assign(client, booking_id, tech).status_code == 200
    assert _admin_assign(client, booking_id, tech).status_code == 409
    _set_actor(identity, customer)
    second_id = _create_booking(client).json()["id"]
    _set_actor(identity, admin)
    assert _admin_assign(client, second_id, tech).status_code == 409
    replacement = _create_user(
        session,
        ("technician",),
        display_name="Replacement",
        verification_status="approved",
    )
    _add_technician_eligibility(session, replacement, ac)
    session.commit()
    assert (
        client.post(
            f"/api/v1/admin/bookings/{booking_id}/assign",
            json={"technician_user_id": str(replacement.id)},
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 422
    )
    assert _admin_assign(client, booking_id, replacement).status_code == 200
    removed = session.scalar(
        select(InAppNotification).where(
            InAppNotification.recipient_user_id == tech.id,
            InAppNotification.title == "Assignment removed",
        )
    )
    assert removed is not None and removed.action_path == "/technician/bookings"
    assert (
        session.scalar(
            select(func.count())
            .select_from(BookingEvent)
            .where(
                BookingEvent.booking_id == UUID(booking_id),
                BookingEvent.event_type == "booking.assignment.removed",
            )
        )
        == 1
    )


def test_declared_unavailability_rejected_but_unknown_not_promised(ops):
    client, _, session, _, _, tech, booking_id, _ = ops
    booking = session.get(Booking, UUID(booking_id))
    preference = TechnicianAvailabilityPreference(
        technician_user_id=tech.id,
        timezone_name="Asia/Kolkata",
        weekly_schedule={
            day: {"available": False, "start": None, "end": None}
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
    session.add(preference)
    session.commit()
    assert _admin_assign(client, booking_id, tech).status_code == 409
    assert (
        client.get(f"/api/v1/admin/bookings/{booking_id}/eligible-technicians").json()
        == []
    )
    session.delete(preference)
    session.commit()
    assert _admin_assign(client, booking_id, tech).status_code == 200
    assert booking.status == "assigned"  # not accepted or confirmed appointment


def test_cancellation_persists_actor_previous_state_and_notifies(ops):
    client, identity, session, customer, _, tech, booking_id, _ = ops
    assert _admin_assign(client, booking_id, tech).status_code == 200
    _set_actor(identity, customer)
    result = client.post(
        f"/api/v1/customer/bookings/{booking_id}/cancel",
        json={"reason": "Customer no longer requires this service."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert result.status_code == 200, result.text
    booking = session.get(Booking, UUID(booking_id))
    assert booking.cancelled_by_user_id == customer.id and booking.cancelled_at
    event = session.scalar(
        select(BookingEvent).where(
            BookingEvent.booking_id == booking.id,
            BookingEvent.event_type == "booking.cancelled",
        )
    )
    assert event.from_status == "assigned" and event.to_status == "cancelled"
    assert session.scalar(
        select(InAppNotification.id).where(
            InAppNotification.recipient_user_id == tech.id,
            InAppNotification.title == "Booking cancelled",
        )
    )


def test_quality_counts_and_minimum_sample_without_punishment(ops):
    client, _, session, _, _, tech, booking_id, _ = ops
    booking = session.get(Booking, UUID(booking_id))
    booking.assigned_technician_user_id = tech.id
    booking.status = "completed"
    session.commit()
    response = client.get(f"{BASE}/quality")
    assert response.status_code == 200, response.text
    row = response.json()["items"][0]
    assert (
        row["completed"] == 1
        and row["review_count"] == 0
        and row["average_rating"] is None
    )
    assert session.get(TechnicianProfile, tech.id).verification_status == "approved"
    assert "automatic" in response.json()["note"]


def test_notification_source_exclusivity_and_preferences(ops):
    client, _, session, customer, _, _, booking_id, _ = ops
    from app.models import NotificationPreference

    session.add(
        NotificationPreference(user_id=customer.id, category="support", enabled=False)
    )
    session.commit()
    before = session.scalar(select(func.count()).select_from(InAppNotification))
    response = post(
        client,
        f"bookings/{booking_id}/support-escalation",
        {"reason": "Operational concern needs reviewed support response."},
    )
    assert response.status_code == 201
    assert session.scalar(select(func.count()).select_from(InAppNotification)) == before
    assert all(
        bool(n.booking_event_id) != bool(n.operations_event_id)
        for n in session.scalars(select(InAppNotification))
    )


@pytest.mark.parametrize("decision", ["approved", "rejected"])
def test_application_decision_audit_notification_and_owner_feedback(ops, decision):
    client, identity, session, _, admin, tech, _, _ = ops
    profile = session.get(TechnicianProfile, tech.id)
    profile.verification_status = "pending_review"
    session.commit()
    note = "Submitted experience reviewed; clarify declared service skills."
    result = client.patch(
        f"/api/v1/admin/technicians/{tech.id}/verification",
        json={"decision": decision, "note": note},
    )
    assert result.status_code == 200, result.text
    assert session.scalar(
        select(OperationsAuditEvent.id).where(
            OperationsAuditEvent.action == f"technician.{decision}"
        )
    )
    assert session.scalar(
        select(InAppNotification.id).where(
            InAppNotification.recipient_user_id == tech.id,
            InAppNotification.operations_event_id.is_not(None),
        )
    )
    _set_actor(identity, tech)
    assert (
        client.get("/api/v1/technician/onboarding").json()["latest_review_note"] == note
    )
    assert (
        client.patch(
            f"/api/v1/admin/technicians/{tech.id}/verification",
            json={"decision": "approved"},
        ).status_code
        == 403
    )
    _set_actor(identity, admin)
    assert (
        client.patch(
            f"/api/v1/admin/technicians/{tech.id}/verification",
            json={"decision": decision, "note": note},
        ).status_code
        == 409
    )


def test_suspension_reactivation_and_final_admin_guard(ops):
    client, _, session, _, admin, tech, booking_id, _ = ops
    url = f"/api/v1/admin/technicians/{tech.id}"
    assert client.post(url + "/suspend", json={"reason": "short"}).status_code == 422
    assert (
        client.post(
            url + "/suspend",
            json={"reason": "Pause pending factual operational investigation."},
        ).status_code
        == 200
    )
    assert _admin_assign(client, booking_id, tech).status_code == 409
    assert (
        client.post(
            url + "/reactivate",
            json={"reason": "Investigation reviewed, restore account access."},
        ).status_code
        == 200
    )
    assert _admin_assign(client, booking_id, tech).status_code == 200
    from app.models import UserRole

    session.add(UserRole(user_id=tech.id, role_code="admin", granted_by=admin.id))
    session.commit()
    # With two active admins, suspending this other admin is supported. Last admin
    # protection remains in the existing serialized status/role service.
    assert (
        client.post(
            url + "/suspend",
            json={"reason": "Pause pending operational investigation."},
        ).status_code
        == 200
    )
    from fastapi import HTTPException

    from app.schemas.accounts import AccountStatus
    from app.services.admin_user_management import change_user_status

    with pytest.raises(HTTPException) as denied:
        change_user_status(
            session,
            actor=admin,
            subject_id=admin.id,
            new_status=AccountStatus.SUSPENDED,
            reason="Cannot remove the last administrator.",
        )
    assert denied.value.status_code == 409
    assert denied.value.detail["code"] == "last_active_admin"


def test_coverage_owner_update_and_duplicate_coordinate_validation(ops):
    client, identity, session, _, _, tech, _, _ = ops
    _set_actor(identity, tech)
    entry = {
        "area_name": "Kothrud",
        "city": "Pune",
        "state": "Maharashtra",
        "postal_code": "411038",
        "is_active": False,
    }
    response = client.put("/api/v1/technician/coverage", json={"areas": [entry]})
    assert response.status_code == 200, response.text
    assert response.json()["areas"][0]["is_active"] is False
    assert (
        client.put(
            "/api/v1/technician/coverage", json={"areas": [entry, entry]}
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/technician/coverage",
            json={"areas": [{**entry, "center_latitude": 91, "center_longitude": 0}]},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/technician/coverage",
            json={"areas": [{**entry, "center_latitude": 18.5}]},
        ).status_code
        == 422
    )
    assert (
        session.get(TechnicianProfile, tech.id).verification_status == "not_submitted"
    )


def test_refund_simulated_reference_is_bounded_and_never_real_money(ops):
    from app.models import BookingQuote, SimulatedPaymentAttempt, SimulatedPaymentIntent

    client, _, session, customer, admin, _, booking_id, _ = ops
    quote = BookingQuote(
        booking_id=UUID(booking_id),
        version=1,
        total_paise=1000,
        status="approved",
        created_by_user_id=admin.id,
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    session.add(quote)
    session.flush()
    intent = SimulatedPaymentIntent(
        customer_user_id=customer.id,
        booking_id=UUID(booking_id),
        quote_id=quote.id,
        quote_version=1,
        idempotency_key=uuid4(),
        amount_paise=1000,
        currency="INR",
        status="draft_simulation",
    )
    session.add(intent)
    session.flush()
    attempt = SimulatedPaymentAttempt(
        intent_id=intent.id,
        idempotency_key=uuid4(),
        provider="mock",
        provider_reference="phase17-test-only",
        amount_paise=1000,
        currency="INR",
        state="pending_verification",
    )
    session.add(attempt)
    session.commit()
    body = {
        "payment_attempt_id": str(attempt.id),
        "amount_paise": 500,
        "reason": "Illustrative simulated refund request only.",
    }
    path = f"bookings/{booking_id}/refund-requests"
    assert post(client, path, body).status_code == 422
    attempt.state = "verified_success_simulation"
    session.commit()
    assert post(client, path, {**body, "amount_paise": 1001}).status_code == 422
    result = post(client, path, body)
    assert result.status_code == 201, result.text
    assert (
        result.json()["amount_basis"] == "simulation_only_not_money_paid"
        and result.json()["financial_execution"] is False
    )
    assert (
        session.get(SimulatedPaymentAttempt, attempt.id).state
        == "verified_success_simulation"
    )


def test_overlap_checked_across_different_timezone_names(ops):
    from datetime import time

    client, identity, session, customer, admin, tech, booking_id, _ = ops
    assert _admin_assign(client, booking_id, tech).status_code == 200
    _set_actor(identity, customer)
    second = _create_booking(client).json()["id"]
    row = session.get(Booking, UUID(second))
    row.timezone_name = "UTC"
    row.preferred_start = time(4, 0)
    row.preferred_end = time(5, 0)
    session.commit()
    _set_actor(identity, admin)
    assert _admin_assign(client, second, tech).status_code == 409  # overlaps IST 09–12


def test_quality_published_sample_threshold_and_no_join_multiplication(ops):
    from app.models import Review

    client, identity, session, customer, admin, tech, first_id, _ = ops
    booking_ids = [first_id]
    for _ in range(3):
        _set_actor(identity, customer)
        response = _create_booking(client)
        assert response.status_code == 201, response.text
        booking_ids.append(response.json()["id"])
    for index, booking_id in enumerate(booking_ids):
        booking = session.get(Booking, UUID(booking_id))
        booking.assigned_technician_user_id = tech.id
        booking.status = "cancelled" if index == 3 else "completed"
        session.add(
            Review(
                booking_id=booking.id,
                customer_user_id=customer.id,
                technician_user_id=tech.id,
                rating=[5, 4, 3, 1][index],
                feedback="Persisted review fixture for aggregation test.",
                status="hidden" if index >= 2 else "published",
            )
        )
    session.commit()
    _set_actor(identity, admin)
    row = client.get(f"{BASE}/quality").json()["items"][0]
    assert row["review_count"] == 2
    assert row["average_rating"] is None
    assert row["completed"] == 3 and row["cancelled"] == 1
    assert client.get(f"{BASE}/overview").json()["quality"]["average_rating"] is None
    third = session.scalar(
        select(Review).where(Review.booking_id == UUID(booking_ids[2]))
    )
    third.status = "published"
    session.commit()
    row = client.get(f"{BASE}/quality").json()["items"][0]
    assert row["review_count"] == 3 and row["average_rating"] == 4.0
    assert row["completed"] == 3 and row["cancelled"] == 1
    overview = client.get(f"{BASE}/overview").json()
    assert overview["quality"]["published_review_count"] == 3
    assert overview["quality"]["average_rating"] == 4.0
    assert client.get(f"{BASE}/quality?offset=1").json()["items"] == []
