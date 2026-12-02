"""No safety-limit truncation: stable bounded related pages and selector search."""

from datetime import date
from uuid import UUID

from sqlalchemy import event

from app.models import ApplianceServiceHistory, Appliance
from tests.test_homepassport import (
    passport_api as passport_api,
    _create_user,
    _set_actor,
    _create_appliance,
)

ROOT = "/api/v1/customer/homepassport"


def test_related_history_pages_beyond_old_cap_are_complete_stable_owned_and_bounded(
    passport_api,
):
    client, identity, session = passport_api
    owner = _create_user(session, ("customer",), display_name="Paging owner")
    _set_actor(identity, owner)
    appliance = _create_appliance(client)
    rows = [
        ApplianceServiceHistory(
            customer_user_id=owner.id,
            appliance_id=UUID(appliance["id"]),
            source="customer_reported",
            service_date=date(2025, 1, 1),
            service_category="other",
            work_performed=f"Isolated record {i}",
            completion_status="completed",
        )
        for i in range(213)
    ]
    session.add_all(rows)
    session.commit()
    expected = sorted(str(row.id) for row in rows)
    seen = []
    for offset in range(0, 225, 25):
        queries = []

        def capture(_c, _cu, sql, _p, _cx, _m):
            if sql.lstrip().upper().startswith("SELECT"):
                queries.append(sql)

        event.listen(session.bind, "before_cursor_execute", capture)
        try:
            result = client.get(
                ROOT + f"/appliances/{appliance['id']}?history_offset={offset}"
            )
            assert result.status_code == 200, result.text
            body = result.json()
            assert len(body["service_history"]) <= 25
            assert body["pages"]["service_history"]["has_more"] is (offset + 25 < 213)
            seen.extend(row["id"] for row in body["service_history"])
            assert len(queries) <= 12, len(queries)
        finally:
            event.remove(session.bind, "before_cursor_execute", capture)
    assert seen == expected and len(set(seen)) == 213
    assert (
        client.get(ROOT + f"/appliances/{appliance['id']}?limit=101").status_code == 422
    )
    assert (
        client.get(
            ROOT + f"/appliances/{appliance['id']}?history_offset=-1"
        ).status_code
        == 422
    )
    other = _create_user(session, ("customer",), display_name="Other")
    _set_actor(identity, other)
    assert (
        client.get(
            ROOT + f"/appliances/{appliance['id']}?history_offset=200"
        ).status_code
        == 404
    )


def test_selector_search_is_paged_literal_and_customer_scoped(passport_api):
    client, identity, session = passport_api
    owner = _create_user(session, ("customer",), display_name="Selector owner")
    other = _create_user(session, ("customer",), display_name="Other")
    _set_actor(identity, owner)
    for i in range(67):
        session.add(
            Appliance(
                customer_user_id=owner.id,
                name=f"Equipment {i:03}",
                category="other",
                brand="Owner entered",
                model_number="Model",
            )
        )
    session.add(
        Appliance(
            customer_user_id=other.id,
            name="Equipment hidden",
            category="other",
            brand="Private",
            model_number="Private",
        )
    )
    session.commit()
    a = client.get(ROOT + "/appliances?limit=25").json()
    b = client.get(ROOT + "/appliances?limit=25&offset=25").json()
    assert a["total"] == b["total"] == 67
    assert len(a["items"]) == len(b["items"]) == 25
    assert not {r["id"] for r in a["items"]} & {r["id"] for r in b["items"]}
    found = client.get(ROOT + "/appliances?q=equipment%20066&limit=25").json()
    assert found["total"] == 1 and found["items"][0]["name"] == "Equipment 066"
    assert client.get(ROOT + "/appliances?q=hidden").json()["total"] == 0
    assert client.get(ROOT + "/appliances?q=%25").json()["total"] == 0
