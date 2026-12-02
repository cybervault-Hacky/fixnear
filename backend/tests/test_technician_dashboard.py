"""Professional home: authoritative grants, privacy, read-only behavior and failures."""

from uuid import uuid4

import pytest
from sqlalchemy import event

from app.models import TechnicianProfile
from tests.test_technician_management import (
    _create_user,
    _identity,
    _seed_services,
    technician_api,
)

__all__ = ["technician_api"]


def test_empty_summary_is_read_only_and_private(technician_api):
    client, identity, session = technician_api
    user = _create_user(session, ("technician",), display_name="Isolated Professional")
    identity["value"] = _identity(user.auth_subject)
    before = session.get(TechnicianProfile, user.id).updated_at
    response = client.get("/api/v1/technician/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert data["display_name"] == "Isolated Professional"
    assert data["coverage"] == data["skills"] == []
    assert data["schedule_saved"] is False
    assert data["verification_status"] == "not_submitted"
    assert "skills" in data["missing_requirements"]
    assert "no-store" in response.headers["cache-control"]
    assert session.get(TechnicianProfile, user.id).updated_at == before
    assert not session.new and not session.dirty
    assert (
        not {"user_id", "email", "auth_subject", "latest_review_note", "customer"}
        & data.keys()
    )


@pytest.mark.parametrize(
    "roles,expected",
    [
        (("customer",), 403),
        (("admin",), 403),
        (("technician",), 200),
        (("customer", "technician"), 200),
        (("admin", "technician"), 200),
        (("customer", "admin"), 403),
    ],
)
def test_authoritative_membership_policy(technician_api, roles, expected):
    client, identity, session = technician_api
    user = _create_user(session, roles)
    identity["value"] = _identity(user.auth_subject)
    assert client.get("/api/v1/technician/dashboard").status_code == expected


@pytest.mark.parametrize("status", ["pending", "suspended", "disabled"])
def test_inactive_account_denied(technician_api, status):
    client, identity, session = technician_api
    user = _create_user(session, ("technician",))
    user.status = status
    session.commit()
    identity["value"] = _identity(user.auth_subject)
    assert client.get("/api/v1/technician/dashboard").status_code == 403


def test_own_records_and_real_mutations(technician_api):
    client, identity, session = technician_api
    _seed_services(session)
    a = _create_user(session, ("technician",), display_name="Professional A")
    b = _create_user(session, ("technician",), display_name="Professional B")
    identity["value"] = _identity(a.auth_subject)
    assert (
        client.put(
            "/api/v1/technician/services",
            json={"skills": [{"service_slug": "ac-repair", "years_experience": 2}]},
        ).status_code
        == 200
    )
    assert (
        client.put(
            "/api/v1/technician/coverage",
            json={
                "areas": [
                    {
                        "area_name": "Isolated Area",
                        "city": "Pune",
                        "state": "Maharashtra",
                        "is_active": False,
                    }
                ]
            },
        ).status_code
        == 200
    )
    response = client.get(f"/api/v1/technician/dashboard?technician_user_id={b.id}")
    assert response.json()["display_name"] == "Professional A"
    assert response.json()["skills"][0]["title"] == "AC Repair"
    assert response.json()["skills"][0]["category_title"] == "Appliance repair"
    assert response.json()["coverage"][0]["is_active"] is False
    identity["value"] = _identity(b.auth_subject)
    data = client.get("/api/v1/technician/dashboard").json()
    assert data["display_name"] == "Professional B"
    assert data["skills"] == data["coverage"] == []


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("patch", "profile", {"display_name": "No access"}),
        ("put", "services", {"skills": []}),
        ("put", "coverage", {"areas": []}),
        (
            "put",
            "availability",
            {"timezone_name": "Asia/Kolkata", "weekly_schedule": {}},
        ),
    ],
)
def test_customer_cannot_mutate_technician(technician_api, method, path, body):
    client, identity, session = technician_api
    user = _create_user(session, ("customer",))
    identity["value"] = _identity(user.auth_subject)
    assert (
        getattr(client, method)(f"/api/v1/technician/{path}", json=body).status_code
        == 403
    )


def test_query_bound_and_database_failure(technician_api):
    client, identity, session = technician_api
    user = _create_user(session, ("technician",))
    identity["value"] = _identity(user.auth_subject)
    queries = []

    def count(*args):
        queries.append(args[2])

    event.listen(session.bind, "before_cursor_execute", count)
    try:
        assert client.get("/api/v1/technician/dashboard").status_code == 200
        assert len(queries) <= 12
    finally:
        event.remove(session.bind, "before_cursor_execute", count)

    def fail(*_args):
        raise RuntimeError("isolated database failure")

    event.listen(session.bind, "before_cursor_execute", fail)
    try:
        assert client.get("/api/v1/technician/dashboard").status_code == 500
    finally:
        event.remove(session.bind, "before_cursor_execute", fail)


def test_missing_account_denied(technician_api):
    client, identity, _session = technician_api
    identity["value"] = _identity(uuid4())
    assert client.get("/api/v1/technician/dashboard").status_code == 403
