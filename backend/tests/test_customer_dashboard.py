"""Dashboard ownership, bounded reads, sensitive-field minimization and failure behavior."""

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError

from app.models import Appliance
from app.services.customer_dashboard import read_customer_dashboard
from tests.support.customer_dashboard_fixtures import seed_dashboard
from tests.test_account_authorization import create_user, identity_for

URL = "/api/v1/customer/dashboard"


def test_empty_account_is_real_zeroes_and_no_identity_metadata(authenticated_client):
    client, holder, session = authenticated_client
    user = create_user(
        session,
        subject=holder["value"].subject,
        role_codes=("customer",),
        customer_name="Account",
    )
    user.email = "not-verified@example.invalid"
    session.commit()
    response = client.get(URL)
    assert response.status_code == 200
    data = response.json()
    assert data["counts"] == dict(
        upcoming=0, active=0, completed=0, appliances=0, warranties=0
    )
    assert data["profile"] == {"display_name": "Account", "verified_email": None}
    assert all(
        data[key] == []
        for key in (
            "upcoming",
            "active",
            "completed",
            "appliances",
            "warranties",
            "history",
        )
    )
    assert "auth_subject" not in response.text and "user_id" not in response.text
    assert "no-store" in response.headers["cache-control"]


def test_owned_summaries_history_and_warranty_status(authenticated_client):
    client, holder, session = authenticated_client
    a, b = seed_dashboard(session)
    holder["value"] = identity_for(a.auth_subject)
    data = client.get(URL + f"?customer_id={b.id}").json()
    assert data["counts"] == dict(
        upcoming=1, active=1, completed=1, appliances=1, warranties=1
    )
    assert data["profile"]["verified_email"] == "customer-a@example.invalid"
    assert data["upcoming"][0]["status"] == "requested"
    assert data["active"][0]["status"] == "quote_pending"
    assert data["completed"][0]["completed_at"] is not None
    assert data["warranties"][0]["status"] == "active"
    assert data["history"][0]["source"] == "customer_reported"
    assert "Customer B" not in str(data)
    holder["value"] = identity_for(b.auth_subject)
    other = client.get(URL).json()
    for key in (
        "upcoming",
        "active",
        "completed",
        "appliances",
        "warranties",
        "history",
    ):
        assert {row["id"] for row in data[key]}.isdisjoint(
            {row["id"] for row in other[key]}
        )


@pytest.mark.parametrize(
    "roles",
    [
        ("technician",),
        ("admin",),
        ("customer", "admin"),
        ("customer", "technician"),
        (),
    ],
)
def test_wrong_roles_including_mixed_grants_cannot_read_dashboard(
    authenticated_client, roles
):
    client, holder, session = authenticated_client
    create_user(
        session,
        subject=holder["value"].subject,
        role_codes=roles,
        customer_name="Not a permitted workspace" if "customer" in roles else None,
    )
    assert client.get(URL).status_code == 403


@pytest.mark.parametrize("status", ["pending", "suspended", "disabled"])
def test_inactive_accounts_denied(authenticated_client, status):
    client, holder, session = authenticated_client
    create_user(
        session,
        subject=holder["value"].subject,
        role_codes=("customer",),
        customer_name="Inactive",
        account_status=status,
    )
    assert client.get(URL).status_code == 403


def test_missing_profile_denied(authenticated_client):
    client, holder, session = authenticated_client
    create_user(session, subject=holder["value"].subject, role_codes=("customer",))
    assert client.get(URL).status_code == 403


def test_archive_hides_appliance_history_and_linked_warranties(authenticated_client):
    client, holder, session = authenticated_client
    a, _ = seed_dashboard(session)
    holder["value"] = identity_for(a.auth_subject)
    appliance = session.scalar(
        select(Appliance).where(Appliance.customer_user_id == a.id)
    )
    appliance.is_archived = True
    session.commit()
    data = client.get(URL).json()
    assert data["counts"]["appliances"] == data["counts"]["warranties"] == 0
    assert data["history"] == data["appliances"] == data["warranties"] == []


def test_bounded_preview_and_constant_query_count(authenticated_client):
    client, holder, session = authenticated_client
    a, _ = seed_dashboard(session)
    holder["value"] = identity_for(a.auth_subject)
    for index in range(20):
        session.add(
            Appliance(
                customer_user_id=a.id,
                name=f"Test appliance {index}",
                category="other",
                brand="Fixture",
                model_number="TEST",
            )
        )
    session.commit()
    calls = []

    def count(*args):
        calls.append(1)

    event.listen(session.bind, "before_cursor_execute", count)
    try:
        data = client.get(URL).json()
    finally:
        event.remove(session.bind, "before_cursor_execute", count)
    assert data["counts"]["appliances"] == 21
    assert len(data["appliances"]) == 3
    assert (
        len(calls) <= 17
    )  # fixed queries including identity + role resolution, not per-record reads


def test_database_failure_never_returns_a_successful_empty_dashboard(
    authenticated_client, monkeypatch
):
    client, holder, session = authenticated_client
    user = create_user(
        session,
        subject=holder["value"].subject,
        role_codes=("customer",),
        customer_name="Failure test",
    )

    def fail(*args, **kwargs):
        raise OperationalError("test-only", {}, RuntimeError("Unavailable"))

    monkeypatch.setattr(session, "execute", fail)
    assert client.get(URL).status_code == 500
    # Service also propagates failure; no synthetic zero-valued success.
    with pytest.raises(OperationalError):
        read_customer_dashboard(session, user)


def test_unauthenticated_and_invalid_token_are_rejected():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get(URL).status_code == 401
        assert client.get(
            URL, headers={"Authorization": "Bearer malformed"}
        ).status_code in (401, 503)
