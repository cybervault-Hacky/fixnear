"""Isolated booking/matching privacy, eligibility, retries and lifecycle tests."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, func, select

from app.models import (
    Booking,
    BookingMatching,
    BookingMatchOffer,
    TechnicianAvailabilityPreference,
    TechnicianCoverageArea,
    TechnicianProfile,
    TechnicianSkill,
)
from tests.test_booking_management import (
    booking_api as booking_api,
    _add_technician_eligibility,
    _booking_request,
    _create_booking,
    _create_user,
    _seed_catalog,
    _set_actor,
)


def setup_case(fixture, technicians=2):
    client, identity, session = fixture
    service, _ = _seed_catalog(session)
    customer = _create_user(session, ("customer",), display_name="Private Customer")
    _set_actor(identity, customer)
    response = _create_booking(client)
    assert response.status_code == 201, response.text
    booking = response.json()
    techs = []
    for index in range(technicians):
        tech = _create_user(
            session,
            ("technician",),
            display_name=f"Eligible {index}",
            verification_status="approved",
        )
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
        techs.append(tech)
    return client, identity, session, customer, techs, booking, service


def start(client, booking, key=None):
    return client.post(
        f"/api/v1/customer/bookings/{booking['id']}/matching",
        json={},
        headers={"Idempotency-Key": str(key or uuid4())},
    )


def decide(client, offer_id, decision="accept", key=None):
    return client.post(
        f"/api/v1/technician/job-requests/{offer_id}/decision",
        json={"decision": decision},
        headers={"Idempotency-Key": str(key or uuid4())},
    )


def test_matching_does_not_assign_and_inbox_never_discloses_private_data(booking_api):
    client, identity, session, customer, techs, booking, _ = setup_case(booking_api)
    key = uuid4()
    assert start(client, booking, key).json()["pending_offers"] == 2
    assert start(client, booking, key).status_code == 200
    assert start(client, booking).json()["pending_offers"] == 2
    assert session.scalar(select(func.count()).select_from(BookingMatchOffer)) == 2
    record = session.get(Booking, UUID(booking["id"]))
    assert record.assigned_technician_user_id is None and record.status == "requested"
    for tech in techs:
        _set_actor(identity, tech)
        response = client.get("/api/v1/technician/job-requests")
        assert response.status_code == 200
        body = response.json()
        assert len(body) == 1
        for forbidden in [
            "booking_id",
            "customer_user_id",
            "customer_display_name",
            "problem_description",
            "address",
            "contact_phone",
            "latitude",
            "longitude",
            "postal_code",
            "recipient_name",
        ]:
            assert forbidden not in body[0]
        assert "12 Sample Road" not in response.text
        assert (
            client.get(f"/api/v1/technician/bookings/{booking['id']}").status_code
            == 404
        )
    _set_actor(identity, customer)
    state = client.get(f"/api/v1/customer/bookings/{booking['id']}/matching").json()
    assert state["estimated_matching_seconds"] is None
    assert "Searching for available technicians" in state["message"]
    assert "arrival" in state["message"] and "guarantee" in " ".join(state["criteria"])


@pytest.mark.parametrize(
    "exclusion",
    [
        "suspended",
        "unapproved",
        "missing_skill",
        "inactive_service",
        "inactive_category",
        "inactive_coverage",
        "outside_area",
        "outside_pin",
        "unavailable",
        "unknown_schedule",
        "overlap",
    ],
)
def test_matching_excludes_ineligible_and_unavailable_technicians(
    booking_api, exclusion
):
    client, identity, session, customer, techs, booking, service = setup_case(
        booking_api, technicians=1
    )
    tech = techs[0]
    if exclusion == "suspended":
        tech.status = "suspended"
    elif exclusion == "unapproved":
        session.get(TechnicianProfile, tech.id).verification_status = "pending_review"
    elif exclusion == "missing_skill":
        session.execute(delete(TechnicianSkill))
    elif exclusion == "inactive_service":
        service.is_active = False
    elif exclusion == "inactive_category":
        service.category.is_active = False
    elif exclusion in {"inactive_coverage", "outside_area", "outside_pin"}:
        area = session.scalar(select(TechnicianCoverageArea))
        if exclusion == "inactive_coverage":
            area.is_active = False
        elif exclusion == "outside_area":
            area.area_name = "Different locality"
        else:
            area.postal_code = "411001"
    elif exclusion == "unknown_schedule":
        session.execute(delete(TechnicianAvailabilityPreference))
    elif exclusion == "unavailable":
        pref = session.scalar(select(TechnicianAvailabilityPreference))
        pref.weekly_schedule = {
            day: {"available": False, "start": None, "end": None}
            for day in pref.weekly_schedule
        }
    elif exclusion == "overlap":
        other = _create_booking(client).json()
        other_record = session.get(Booking, UUID(other["id"]))
        other_record.status = "accepted"
        other_record.assigned_technician_user_id = tech.id
    session.commit()
    result = start(client, booking)
    assert result.status_code == 200, result.text
    assert result.json()["state"] == "no_candidates"
    assert result.json()["pending_offers"] == 0
    assert session.scalar(select(func.count()).select_from(BookingMatchOffer)) == 0


def test_decline_continues_to_other_offer_acceptance_is_persistent_and_private(
    booking_api,
):
    client, identity, session, customer, techs, booking, _ = setup_case(booking_api)
    start(client, booking)
    _set_actor(identity, techs[0])
    first = client.get("/api/v1/technician/job-requests").json()[0]
    assert decide(client, first["id"], "decline").json()["booking_id"] is None
    _set_actor(identity, customer)
    assert (
        client.get(f"/api/v1/customer/bookings/{booking['id']}/matching").json()[
            "pending_offers"
        ]
        == 1
    )
    _set_actor(identity, techs[1])
    second = client.get("/api/v1/technician/job-requests").json()[0]
    key = uuid4()
    accepted = decide(client, second["id"], key=key)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["booking_id"] == booking["id"]
    assert decide(client, second["id"], key=key).json() == accepted.json()
    assert decide(client, second["id"], "decline").status_code == 409
    detail = client.get(f"/api/v1/technician/bookings/{booking['id']}")
    assert detail.json()["status"] == "accepted"
    assert detail.json()["address"]["address_line1"] == "12 Sample Road"
    _set_actor(identity, techs[0])
    assert client.get(f"/api/v1/technician/bookings/{booking['id']}").status_code == 404
    assert decide(client, first["id"]).status_code == 409
    _set_actor(identity, customer)
    assert (
        client.get(f"/api/v1/customer/bookings/{booking['id']}/matching").json()[
            "state"
        ]
        == "accepted"
    )


def test_expiry_is_enforced_and_search_can_continue(booking_api):
    client, identity, session, customer, techs, booking, _ = setup_case(
        booking_api, technicians=1
    )
    start(client, booking)
    offer = session.scalar(select(BookingMatchOffer))
    matching = session.get(BookingMatching, UUID(booking["id"]))
    offer.expires_at = matching.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()
    _set_actor(identity, techs[0])
    assert decide(client, offer.id).status_code == 409
    assert client.get("/api/v1/technician/job-requests").json() == []
    _set_actor(identity, customer)
    assert (
        client.get(f"/api/v1/customer/bookings/{booking['id']}/matching").json()[
            "state"
        ]
        == "expired"
    )
    assert session.get(BookingMatchOffer, offer.id).state == "expired"
    assert start(client, booking).json()["state"] == "offers_pending"
    assert session.get(BookingMatching, UUID(booking["id"])).attempt == 2


def test_matching_ownership_and_foreign_offer_access_denied(booking_api):
    client, identity, session, customer, techs, booking, _ = setup_case(booking_api)
    start(client, booking)
    offer = session.scalar(
        select(BookingMatchOffer).where(
            BookingMatchOffer.technician_user_id == techs[0].id
        )
    )
    stranger = _create_user(session, ("customer",), display_name="Other Customer")
    _set_actor(identity, stranger)
    assert start(client, booking).status_code == 404
    assert (
        client.get(f"/api/v1/customer/bookings/{booking['id']}/matching").status_code
        == 404
    )
    assert client.get("/api/v1/technician/job-requests").status_code == 403
    _set_actor(identity, techs[1])
    assert decide(client, offer.id).status_code == 404
    assert start(client, booking).status_code == 403


@pytest.mark.parametrize(
    "change",
    ["suspension", "skill", "schedule", "coverage", "approval", "cancellation"],
)
def test_acceptance_revalidates_current_eligibility(booking_api, change):
    client, identity, session, customer, techs, booking, _ = setup_case(
        booking_api, technicians=1
    )
    start(client, booking)
    offer = session.scalar(select(BookingMatchOffer))
    tech = techs[0]
    if change == "suspension":
        tech.status = "suspended"
    elif change == "skill":
        session.execute(delete(TechnicianSkill))
    elif change == "schedule":
        session.execute(delete(TechnicianAvailabilityPreference))
    elif change == "coverage":
        session.scalar(select(TechnicianCoverageArea)).is_active = False
    elif change == "approval":
        session.get(TechnicianProfile, tech.id).verification_status = "not_submitted"
    else:
        session.get(Booking, UUID(booking["id"])).status = "cancelled"
    session.commit()
    _set_actor(identity, tech)
    assert decide(client, offer.id).status_code in {403, 409}
    assert session.get(Booking, UUID(booking["id"])).assigned_technician_user_id is None


def test_booking_reference_and_category_validation_and_retry(booking_api):
    client, identity, session = booking_api
    _seed_catalog(session)
    customer = _create_user(session, ("customer",), display_name="Owner")
    _set_actor(identity, customer)
    payload = {**_booking_request(), "category_slug": "wrong-category"}
    assert (
        client.post(
            "/api/v1/customer/bookings",
            json=payload,
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 422
    )
    key = uuid4()
    first = _create_booking(client, key=key)
    again = _create_booking(client, key=key)
    assert first.status_code == again.status_code == 201
    assert first.json()["booking_reference"] == again.json()["booking_reference"]
    assert first.json()["booking_reference"] == "FN-" + first.json()["id"].upper()
    assert session.scalar(select(func.count()).select_from(Booking)) == 1
