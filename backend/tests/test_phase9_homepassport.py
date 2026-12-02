"""Phase9 extensions reuse the existing private passport and booking systems."""

from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import event, func, select

from app.models import (
    HomePassportAuditEvent,
    HouseholdProfile,
    WarrantyRecord,
    WarrantyRevision,
)
from app.services.homepassport import service_today
from tests.test_homepassport import (
    passport_api as passport_api,
    _create_user,
    _set_actor,
    _create_appliance,
    _create_warranty,
    _seed_catalog,
    _complete_booking_flow,
)

ROOT = "/api/v1/customer/homepassport"


def owner(fixture):
    client, identity, session = fixture
    customer = _create_user(session, ("customer",), display_name="Phase9 Owner")
    _set_actor(identity, customer)
    return client, identity, session, customer


def test_household_create_update_isolation_audit_and_single_row(passport_api):
    client, identity, session, customer = owner(passport_api)
    assert client.get(ROOT + "/household").json() is None
    for name in ["First household", "Updated household"]:
        response = client.put(
            ROOT + "/household", json={"name": name, "notes": "Private notes"}
        )
        assert response.status_code == 200, response.text
        assert response.json()["name"] == name
    assert session.scalar(select(func.count()).select_from(HouseholdProfile)) == 1
    assert (
        session.scalar(
            select(func.count())
            .select_from(HomePassportAuditEvent)
            .where(HomePassportAuditEvent.action == "household.saved")
        )
        == 2
    )
    other = _create_user(session, ("customer",), display_name="Other owner")
    _set_actor(identity, other)
    assert client.get(ROOT + "/household").json() is None
    assert (
        client.put(ROOT + "/household", json={"name": "Other home"}).status_code == 200
    )
    _set_actor(identity, customer)
    assert client.get(ROOT + "/household").json()["name"] == "Updated household"
    tech = _create_user(session, ("technician",), display_name="Technician")
    _set_actor(identity, tech)
    assert client.get(ROOT + "/household").status_code == 403
    assert client.put(ROOT + "/household", json={"name": "Denied"}).status_code == 403


@pytest.mark.parametrize(
    "body",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "x", "customer_user_id": "foreign"},
        {"name": "x", "notes": "x" * 4001},
    ],
)
def test_household_strict_validation(passport_api, body):
    client, *_ = owner(passport_api)
    assert client.put(ROOT + "/household", json=body).status_code == 422


def test_appliance_category_authority_pagination_and_missing_warranty(passport_api):
    client, identity, session, customer = owner(passport_api)
    categories = client.get(ROOT + "/categories").json()
    assert {
        "air_conditioner",
        "refrigerator",
        "washing_machine",
        "ro_water_purifier",
        "electrical",
        "other",
    } <= set(categories)
    first = _create_appliance(client)
    _create_appliance(client, name="Second appliance")
    result = client.get(ROOT + "/appliances?limit=1").json()
    assert result["total"] == 2 and len(result["items"]) == 1
    second_page = client.get(ROOT + "/appliances?limit=1&offset=1").json()
    assert second_page["items"][0]["id"] != result["items"][0]["id"]
    assert client.get(ROOT + "/appliances?limit=101").status_code == 422
    assert client.get(ROOT + f"/appliances/{first['id']}").json()["warranties"] == []
    assert (
        session.scalar(
            select(func.count())
            .select_from(HomePassportAuditEvent)
            .where(HomePassportAuditEvent.action == "appliance.created")
        )
        == 2
    )
    assert (
        client.patch(
            ROOT + f"/appliances/{first['id']}", json={"name": "Renamed"}
        ).status_code
        == 200
    )
    assert (
        session.scalar(
            select(func.count())
            .select_from(HomePassportAuditEvent)
            .where(HomePassportAuditEvent.action == "appliance.updated")
        )
        == 1
    )


@pytest.mark.parametrize(
    "days, expiring, status",
    [
        (0, True, "active"),
        (30, True, "active"),
        (31, False, "active"),
        (-1, False, "expired"),
    ],
)
def test_seller_warranty_expiry_and_preserved_history(
    passport_api, days, expiring, status
):
    client, identity, session, customer = owner(passport_api)
    appliance = _create_appliance(client)
    warranty = _create_warranty(
        client,
        appliance["id"],
        warranty_type="seller",
        start_date=(service_today() - timedelta(days=100)).isoformat(),
        end_date=(service_today() + timedelta(days=days)).isoformat(),
    )
    assert warranty["warranty_type"] == "seller"
    assert warranty["status"] == status and warranty["expiring_soon"] is expiring
    record = session.get(WarrantyRecord, UUID(warranty["id"]))
    record.verification_status = "verified"
    session.commit()
    response = client.patch(
        ROOT + f"/warranties/{warranty['id']}",
        json={"provider": "New customer terms", "reference_number": None},
    )
    assert response.status_code == 200, response.text
    assert response.json()["verification_status"] == "unverified"
    history = client.get(ROOT + f"/warranties/{warranty['id']}/history").json()
    assert (
        len(history) == 1
        and history[0]["previous_values"]["provider"] == warranty["provider"]
    )
    assert history[0]["previous_values"]["verification_status"] == "verified"
    assert session.scalar(select(func.count()).select_from(WarrantyRevision)) == 1
    other = _create_user(session, ("customer",), display_name="Other")
    _set_actor(identity, other)
    assert client.get(ROOT + f"/warranties/{warranty['id']}/history").status_code == 404


def test_invalid_patch_cannot_bypass_required_fields_or_create_history(passport_api):
    client, identity, session, customer = owner(passport_api)
    appliance = _create_appliance(client)
    warranty = _create_warranty(client, appliance["id"])
    assert (
        client.patch(
            ROOT + f"/warranties/{warranty['id']}",
            json={"reference_number": None, "provider": None},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            ROOT + f"/warranties/{warranty['id']}", json={"end_date": "2000-01-01"}
        ).status_code
        == 422
    )
    assert session.scalar(select(func.count()).select_from(WarrantyRevision)) == 0


def test_warranty_list_query_count_is_constant_and_paged(passport_api):
    client, identity, session, customer = owner(passport_api)
    appliance = _create_appliance(client)
    for index in range(8):
        _create_warranty(client, appliance["id"], provider=f"Isolated warranty {index}")
    statements = []

    def capture(_connection, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(session.bind, "before_cursor_execute", capture)
    try:
        response = client.get(ROOT + "/warranties?limit=5&offset=1")
        assert response.status_code == 200, response.text
        assert response.json()["total"] == 8 and len(response.json()["items"]) == 5
        assert len(statements) <= 12, len(statements)
    finally:
        event.remove(session.bind, "before_cursor_execute", capture)


def test_completed_service_retains_link_and_minimal_booking_projection(passport_api):
    client, identity, session, customer = owner(passport_api)
    service = _seed_catalog(session)
    appliance = _create_appliance(
        client, serial_number="PRIVATE-SERIAL-PHASE9", notes="PRIVATE-APPLIANCE-NOTES"
    )
    booking_id = _complete_booking_flow(
        client,
        session,
        identity,
        customer=customer,
        service=service,
        appliance_id=appliance["id"],
    )
    _set_actor(identity, customer)
    detail = client.get(f"/api/v1/customer/bookings/{booking_id}").json()
    assert detail["appliance"]["name"] == appliance["name"]
    assert set(detail["appliance"]) == {"name", "category", "brand", "model_number"}
    assert "PRIVATE-SERIAL" not in str(detail)
    assert "PRIVATE-APPLIANCE-NOTES" not in str(detail)
    passport = client.get(ROOT + f"/appliances/{appliance['id']}").json()
    assert passport["service_history"][0]["booking_id"] == booking_id
    assert passport["service_history"][0]["source"] == "fixnear_verified"
