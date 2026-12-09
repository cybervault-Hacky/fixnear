"""Phase15 PriceLock acceptance: breakdowns, quotes, invoices, and pricing rules.

Every check runs the real FastAPI stack against a disposable SQLite database
through the same dependency-override harness the Phase 4-14 suites use. The
PostgreSQL-only concurrency and migration harnesses remain guarded elsewhere;
nothing here fabricates their results.
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.models import (
    BookingEvent,
    BookingInvoice,
    BookingInvoiceCreditNote,
    BookingQuote,
    InAppNotification,
    PricingRule,
    PricingRuleAuditEvent,
    ServiceBasePrice,
)
from tests.test_booking_management import (
    _add_technician_eligibility,
    _admin_assign,
    _advance_to_inspection,
    _create_booking,
    _create_user,
    _quote_request,
    _seed_catalog,
    _set_actor as _set_actor_on,
)

CURRENT_YEAR = datetime.now(UTC).year
# Default _quote_request totals: 25_000 + 2*90_000 + 2*12_500 + 5_000 + 10_000.
DEFAULT_QUOTE_TOTAL = 245_000


def _seed_pricing_rules(session) -> None:
    """Seed the three policy rows migration 0026 ships on PostgreSQL.

    The SQLite test harness builds tables straight from the models, so the
    rule rows have to be created explicitly. Phase 15 ships every policy
    disabled; the tax policy keeps an empty legal-basis note until an admin
    records one.
    """
    for key in ("platform_fee", "tax", "discount"):
        session.add(
            PricingRule(rule_key=key, is_enabled=False, config={}, legal_basis_note=None)
        )
    session.commit()


def _flow(booking_api) -> SimpleNamespace:
    client, identity_holder, session = booking_api
    service, _inactive = _seed_catalog(session)
    customer = _create_user(session, ("customer",), display_name="Phase15 Customer")
    stranger = _create_user(session, ("customer",), display_name="Stranger Customer")
    admin = _create_user(session, ("admin",), display_name="Phase15 Admin")
    technician = _create_user(
        session,
        ("technician",),
        display_name="Phase15 Technician",
        verification_status="approved",
    )
    other_technician = _create_user(
        session,
        ("technician",),
        display_name="Other Technician",
        verification_status="approved",
    )
    _add_technician_eligibility(session, technician, service)
    _seed_pricing_rules(session)
    _set_actor_on(identity_holder, customer)
    booking_id = _create_booking(client).json()["id"]
    _set_actor_on(identity_holder, admin)
    assert _admin_assign(client, booking_id, technician).status_code == 200
    _set_actor_on(identity_holder, technician)
    _advance_to_inspection(client, booking_id, technician)
    return SimpleNamespace(
        client=client,
        identities=identity_holder,
        session=session,
        service=service,
        customer=customer,
        stranger=stranger,
        admin=admin,
        technician=technician,
        other_technician=other_technician,
        booking_id=booking_id,
    )


def _set_actor(flow: SimpleNamespace, user) -> None:
    _set_actor_on(flow.identities, user)


def _issue_quote(flow: SimpleNamespace, **kwargs) -> object:
    return flow.client.post(
        f"/api/v1/technician/bookings/{flow.booking_id}/quotes",
        json=_quote_request(**kwargs),
        headers={"Idempotency-Key": str(uuid4())},
    )


def _issue_raw_quote(flow: SimpleNamespace, payload: dict) -> object:
    return flow.client.post(
        f"/api/v1/technician/bookings/{flow.booking_id}/quotes",
        json=payload,
        headers={"Idempotency-Key": str(uuid4())},
    )


def _approve_quote(flow: SimpleNamespace, quote_id: str, key: UUID | None = None) -> object:
    _set_actor(flow, flow.customer)
    return flow.client.post(
        f"/api/v1/customer/bookings/{flow.booking_id}/quotes/{quote_id}/decision",
        json={"decision": "approved"},
        headers={"Idempotency-Key": str(key or uuid4())},
    )


def _breakdown(flow: SimpleNamespace, viewer: str = "customer") -> object:
    prefix = {"customer": "customer", "technician": "technician", "admin": "admin"}[viewer]
    return flow.client.get(f"/api/v1/{prefix}/bookings/{flow.booking_id}/price-breakdown")


def _generate_invoice(flow: SimpleNamespace, key: UUID | None = None) -> object:
    _set_actor(flow, flow.admin)
    return flow.client.post(
        f"/api/v1/admin/bookings/{flow.booking_id}/invoice",
        json={},
        headers={"Idempotency-Key": str(key or uuid4())},
    )


def _credit_note(flow: SimpleNamespace, invoice_id: str, amount: int, reason: str, key: UUID | None = None) -> object:
    _set_actor(flow, flow.admin)
    return flow.client.post(
        f"/api/v1/admin/invoices/{invoice_id}/credit-notes",
        json={"amount_paise": amount, "reason": reason},
        headers={"Idempotency-Key": str(key or uuid4())},
    )


def _update_rule(flow: SimpleNamespace, rule_key: str, payload: dict, key: UUID | None = None) -> object:
    _set_actor(flow, flow.admin)
    return flow.client.post(
        f"/api/v1/admin/pricing/rules/{rule_key}",
        json=payload,
        headers={"Idempotency-Key": str(key or uuid4())},
    )


def test_breakdown_itemizes_estimates_and_confirmed_quotes(booking_api) -> None:
    flow = _flow(booking_api)

    _set_actor(flow, flow.admin)
    base = flow.client.post(
        f"/api/v1/admin/pricing/service-base-prices/{flow.service.id}",
        json={"base_price_paise": 149_900, "reason": "Publish the Kothrud pilot reference price."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert base.status_code == 200, base.text

    # Before any quote exists the breakdown is an explicit estimate-only state.
    _set_actor(flow, flow.customer)
    before = _breakdown(flow)
    assert before.status_code == 200, before.text
    before_body = before.json()
    assert before_body["price_state"] == "no_quote"
    assert before_body["final_payable_paise"] is None
    assert before_body["final_payable_state"] == "quote_required"
    assert before_body["base_price"]["is_configured"] is True
    assert before_body["base_price"]["amount_paise"] == 149_900
    assert before_body["current_quote"] is None
    assert before_body["accepted_quote"] is None
    assert any("no hidden fees" in item for item in before_body["disclosures"])

    _set_actor(flow, flow.technician)
    issued = _issue_quote(flow)
    assert issued.status_code == 200, issued.text
    quote = issued.json()["quotes"][-1]
    assert quote["total_paise"] == DEFAULT_QUOTE_TOTAL
    assert quote["revision_reason"] is None

    _set_actor(flow, flow.customer)
    estimated = _breakdown(flow).json()
    assert estimated["price_state"] == "estimated_quote"
    assert estimated["final_payable_paise"] == DEFAULT_QUOTE_TOTAL
    assert estimated["final_payable_state"] == "estimated"
    assert estimated["accepted_quote"] is None
    sections = {section["key"]: section for section in estimated["current_quote"]["sections"]}
    assert sections["inspection"]["total_paise"] == 25_000
    assert sections["labour"]["total_paise"] == 180_000
    assert sections["parts"]["total_paise"] == 25_000
    assert sections["additional_fees"]["total_paise"] == 5_000
    assert sections["declared_taxes"]["total_paise"] == 10_000
    assert "platform_fee" not in sections
    assert "configured_tax" not in sections
    assert estimated["current_quote"]["discounts_and_credits_paise"] == 0
    assert sum(section["total_paise"] for section in sections.values()) == DEFAULT_QUOTE_TOTAL

    approved = _approve_quote(flow, quote["id"])
    assert approved.status_code == 200, approved.text
    confirmed = _breakdown(flow).json()
    assert confirmed["price_state"] == "confirmed_quote"
    assert confirmed["final_payable_state"] == "confirmed"
    assert confirmed["final_payable_paise"] == DEFAULT_QUOTE_TOTAL
    assert confirmed["accepted_quote"]["version"] == 1
    assert confirmed["accepted_quote"]["total_paise"] == DEFAULT_QUOTE_TOTAL
    assert confirmed["accepted_quote"]["decision_by_user_id"] == str(flow.customer.id)
    assert confirmed["quote_history"][-1]["status"] == "approved"


def test_base_price_changes_are_admin_only_audited_estimates(booking_api) -> None:
    flow = _flow(booking_api)

    _set_actor(flow, flow.technician)
    denied = flow.client.post(
        f"/api/v1/admin/pricing/service-base-prices/{flow.service.id}",
        json={"base_price_paise": 1, "reason": "Technician should not set prices."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert denied.status_code == 403

    _set_actor(flow, flow.admin)
    short_reason = flow.client.post(
        f"/api/v1/admin/pricing/service-base-prices/{flow.service.id}",
        json={"base_price_paise": 149_900, "reason": "short"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert short_reason.status_code == 422

    missing = flow.client.post(
        f"/api/v1/admin/pricing/service-base-prices/{uuid4()}",
        json={"base_price_paise": 100, "reason": "Unknown service reference price."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert missing.status_code == 404

    created = flow.client.post(
        f"/api/v1/admin/pricing/service-base-prices/{flow.service.id}",
        json={"base_price_paise": 149_900, "reason": "Publish the pilot reference price."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert created.status_code == 200, created.text
    updated = flow.client.post(
        f"/api/v1/admin/pricing/service-base-prices/{flow.service.id}",
        json={"base_price_paise": 159_900, "reason": "Revised after the pilot review meeting."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["base_price_paise"] == 159_900

    deactivated = flow.client.post(
        f"/api/v1/admin/pricing/service-base-prices/{flow.service.id}",
        json={"is_active": False, "reason": "Withdraw the reference price temporarily."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_active"] is False

    overview = flow.client.get("/api/v1/admin/pricing/overview")
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert body["service_base_prices"][0]["is_active"] is False
    actions = [event["action"] for event in body["audit_events"]]
    assert "created" in actions and "updated" in actions and "deactivated" in actions
    for event in body["audit_events"]:
        assert event["actor_user_id"] == str(flow.admin.id)
        assert len(event["reason"]) >= 10
        assert event["created_at"]
    assert body["audit_total"] == len(body["audit_events"])

    # A withdrawn base price never appears as a configured reference again.
    _set_actor(flow, flow.customer)
    hidden = _breakdown(flow).json()
    assert hidden["base_price"]["is_configured"] is False
    assert hidden["base_price"]["amount_paise"] is None

    stored = flow.session.scalar(
        select(ServiceBasePrice).where(ServiceBasePrice.service_id == flow.service.id)
    )
    assert stored is not None and stored.base_price_paise == 159_900
    audits = flow.session.scalars(
        select(PricingRuleAuditEvent).where(
            PricingRuleAuditEvent.entity_type == "service_base_price"
        )
    ).all()
    assert len(audits) == 3


def test_quote_revision_requires_reason_and_preserves_history(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.technician)
    first = _issue_quote(flow)
    assert first.status_code == 200, first.text

    missing_reason = flow.client.post(
        f"/api/v1/technician/bookings/{flow.booking_id}/quotes",
        json={"items": _quote_request()["items"], "expires_at": _quote_request()["expires_at"]},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert missing_reason.status_code == 422
    assert missing_reason.json()["detail"]["code"] == "quote_revision_reason_required"

    short_reason = flow.client.post(
        f"/api/v1/technician/bookings/{flow.booking_id}/quotes",
        json={
            "items": _quote_request()["items"],
            "expires_at": _quote_request()["expires_at"],
            "revision_reason": "too short",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert short_reason.status_code == 422

    revised = flow.client.post(
        f"/api/v1/technician/bookings/{flow.booking_id}/quotes",
        json={
            "items": _quote_request(labor_paise=95_000)["items"],
            "expires_at": _quote_request()["expires_at"],
            "technician_notes": "Updated labour after deeper inspection.",
            "revision_reason": "Deeper inspection found a sealed-system leak repair.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert revised.status_code == 200, revised.text
    assert revised.json()["status"] == "quote_pending"
    versions = revised.json()["quotes"]
    assert [quote["version"] for quote in versions] == [1, 2]
    # The accepted-or-superseded original keeps its full history untouched.
    assert versions[0]["status"] == "superseded"
    assert versions[0]["total_paise"] == DEFAULT_QUOTE_TOTAL
    assert versions[0]["revision_reason"] is None
    assert versions[1]["revision_reason"] == "Deeper inspection found a sealed-system leak repair."

    revision = flow.session.scalar(
        select(BookingQuote).where(BookingQuote.id == UUID(versions[1]["id"]))
    )
    assert revision is not None
    assert revision.revision_reason == "Deeper inspection found a sealed-system leak repair."
    assert revision.created_by_user_id == flow.technician.id

    revised_event = flow.session.scalar(
        select(BookingEvent)
        .where(BookingEvent.booking_id == UUID(flow.booking_id))
        .where(BookingEvent.event_type == "quote.revised")
        .order_by(BookingEvent.sequence.desc())
    )
    assert revised_event is not None
    assert revised_event.note is not None
    assert "sealed-system leak" in revised_event.note

    # The customer must explicitly accept the revised version before work.
    _set_actor(flow, flow.technician)
    blocked = flow.client.post(
        f"/api/v1/technician/bookings/{flow.booking_id}/transitions",
        json={"action": "start_work"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert blocked.status_code == 409
    _set_actor(flow, flow.customer)
    accepted = flow.client.post(
        f"/api/v1/customer/bookings/{flow.booking_id}/quotes/{versions[1]['id']}/decision",
        json={"decision": "approved"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert accepted.status_code == 200, accepted.text

    breakdown = _breakdown(flow).json()
    assert breakdown["accepted_quote"]["version"] == 2
    assert len(breakdown["quote_history"]) == 2
    assert breakdown["quote_history"][0]["revision_reason"] is None
    assert "sealed-system leak" in breakdown["quote_history"][1]["revision_reason"]


def test_accepted_quote_is_immutable_and_reacceptance_conflicts(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.technician)
    issued = _issue_quote(flow)
    quote_id = issued.json()["quotes"][-1]["id"]

    put_attempt = flow.client.put(
        f"/api/v1/technician/bookings/{flow.booking_id}/quotes/{quote_id}",
        json={"items": []},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert put_attempt.status_code == 404

    key = uuid4()
    first_decision = _approve_quote(flow, quote_id, key=key)
    assert first_decision.status_code == 200, first_decision.text
    replay = _approve_quote(flow, quote_id, key=key)
    assert replay.status_code == 200
    second_decision = _approve_quote(flow, quote_id)
    assert second_decision.status_code == 409
    assert second_decision.json()["detail"]["code"] == "quote_not_pending"

    stored = flow.session.scalar(select(BookingQuote).where(BookingQuote.id == UUID(quote_id)))
    assert stored is not None
    assert stored.status == "approved"
    assert stored.decision_by_user_id == flow.customer.id
    assert stored.decided_at is not None
    assert stored.total_paise == DEFAULT_QUOTE_TOTAL


def test_parts_lines_record_seller_identity_and_disclosures(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.technician)
    payload = {
        "items": [
            {
                "line_type": "labour",
                "description": "Diagnostic labour",
                "quantity": 1,
                "unit_amount_paise": 30_000,
            },
            {
                "line_type": "part",
                "description": "Capacitor replacement",
                "quantity": 2,
                "unit_amount_paise": 45_000,
                "warranty_note": "90-day seller warranty on the part itself.",
                "return_note": "Return to the selling technician within 7 days if unopened.",
                "availability_note": "Both units available for same-day fitting.",
            },
            {
                "line_type": "part",
                "description": "Drain hose",
                "quantity": 1,
                "unit_amount_paise": 8_000,
            },
        ],
        "expires_at": _quote_request()["expires_at"],
        "technician_notes": "Parts are supplied by me as the servicing technician.",
    }
    issued = _issue_raw_quote(flow, payload)
    assert issued.status_code == 200, issued.text
    quote = issued.json()["quotes"][-1]
    parts = [item for item in quote["line_items"] if item["line_type"] == "part"]
    assert len(parts) == 2
    for part in parts:
        assert part["line_source"] == "technician"
        assert part["seller_user_id"] == str(flow.technician.id)
        assert part["seller_name"] == "Phase15 Technician"
    assert parts[0]["warranty_note"] == "90-day seller warranty on the part itself."
    assert parts[0]["return_note"].startswith("Return to the selling technician")
    assert parts[0]["availability_note"] == "Both units available for same-day fitting."
    assert parts[1]["warranty_note"] is None

    _set_actor(flow, flow.customer)
    breakdown = _breakdown(flow).json()
    parts_section = next(
        section for section in breakdown["current_quote"]["sections"] if section["key"] == "parts"
    )
    assert parts_section["label"] == "Spare parts (technician-supplied)"
    assert parts_section["total_paise"] == 98_000
    assert parts_section["lines"][0]["seller_name"] == "Phase15 Technician"
    assert any(
        "does not manufacture" in disclosure for disclosure in breakdown["disclosures"]
    )


def test_non_part_lines_reject_seller_data_and_platform_types(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.technician)
    seller_on_labour = _issue_raw_quote(
        flow,
        {
            "items": [
                {
                    "line_type": "labour",
                    "description": "Labour with smuggled seller data",
                    "quantity": 1,
                    "unit_amount_paise": 10_000,
                    "warranty_note": "Should be rejected",
                }
            ],
            "expires_at": _quote_request()["expires_at"],
        },
    )
    assert seller_on_labour.status_code == 422

    for forbidden_type in ("platform_fee", "discount", "wallet_credit"):
        rejected = _issue_raw_quote(
            flow,
            {
                "items": [
                    {
                        "line_type": forbidden_type,
                        "description": "Technician-invented platform charge",
                        "quantity": 1,
                        "unit_amount_paise": 10_000,
                    }
                ],
                "expires_at": _quote_request()["expires_at"],
            },
        )
        assert rejected.status_code == 422, forbidden_type

    client_seller = _issue_raw_quote(
        flow,
        {
            "items": [
                {
                    "line_type": "part",
                    "description": "Part with client-chosen seller id",
                    "quantity": 1,
                    "unit_amount_paise": 10_000,
                    "seller_user_id": str(uuid4()),
                }
            ],
            "expires_at": _quote_request()["expires_at"],
        },
    )
    assert client_seller.status_code == 422
    stored = flow.session.scalar(
        select(BookingQuote).where(BookingQuote.booking_id == UUID(flow.booking_id))
    )
    assert stored is None


def test_platform_fee_policy_is_audited_and_applies_to_new_quotes_only(
    booking_api,
) -> None:
    flow = _flow(booking_api)

    _set_actor(flow, flow.customer)
    customer_attempt = flow.client.post(
        "/api/v1/admin/pricing/rules/platform_fee",
        json={"is_enabled": True, "reason": "Customer trying to add a fee."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert customer_attempt.status_code == 403
    _set_actor(flow, flow.technician)
    technician_attempt = flow.client.post(
        "/api/v1/admin/pricing/rules/platform_fee",
        json={"is_enabled": True, "amount_paise": 7_900, "reason": "Technician adding a fee."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert technician_attempt.status_code == 403

    _set_actor(flow, flow.admin)
    no_amount = flow.client.post(
        "/api/v1/admin/pricing/rules/platform_fee",
        json={"is_enabled": True, "reason": "Enable without an amount."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert no_amount.status_code == 422
    wrong_field = flow.client.post(
        "/api/v1/admin/pricing/rules/platform_fee",
        json={
            "is_enabled": True,
            "amount_paise": 7_900,
            "rate_bps": 500,
            "reason": "Fee rule with a tax rate mixed in.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert wrong_field.status_code == 422

    enabled = _update_rule(
        flow,
        "platform_fee",
        {
            "is_enabled": True,
            "amount_paise": 7_900,
            "reason": "Pilot platform fee decided in the operations review.",
        },
    )
    assert enabled.status_code == 200, enabled.text
    assert enabled.json()["is_enabled"] is True

    _set_actor(flow, flow.technician)
    issued = _issue_quote(flow)
    assert issued.status_code == 200, issued.text
    quote = issued.json()["quotes"][-1]
    assert quote["total_paise"] == DEFAULT_QUOTE_TOTAL + 7_900
    fee_lines = [item for item in quote["line_items"] if item["line_type"] == "platform_fee"]
    assert len(fee_lines) == 1
    assert fee_lines[0]["line_source"] == "platform"
    assert fee_lines[0]["seller_user_id"] is None

    _set_actor(flow, flow.customer)
    breakdown = _breakdown(flow).json()
    sections = {section["key"]: section for section in breakdown["current_quote"]["sections"]}
    assert sections["platform_fee"]["total_paise"] == 7_900
    assert "FixNear platform fee policy is enabled" in breakdown["platform_policies_note"]

    approved = _approve_quote(flow, quote["id"])
    assert approved.status_code == 200, approved.text

    # Disabling the policy affects only future quotes; accepted history stands.
    _set_actor(flow, flow.admin)
    disabled = _update_rule(
        flow,
        "platform_fee",
        {"is_enabled": False, "reason": "Fee withdrawn after the pilot review."},
    )
    assert disabled.status_code == 200, disabled.text
    _set_actor(flow, flow.technician)
    revised = flow.client.post(
        f"/api/v1/technician/bookings/{flow.booking_id}/quotes",
        json={
            "items": _quote_request()["items"],
            "expires_at": _quote_request()["expires_at"],
            "revision_reason": "Re-quoted after the platform fee was withdrawn.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert revised.status_code == 200, revised.text
    new_quote = revised.json()["quotes"][-1]
    assert new_quote["total_paise"] == DEFAULT_QUOTE_TOTAL
    assert not [item for item in new_quote["line_items"] if item["line_type"] == "platform_fee"]
    old_quote = revised.json()["quotes"][0]
    assert old_quote["total_paise"] == DEFAULT_QUOTE_TOTAL + 7_900
    assert any(
        item["line_type"] == "platform_fee" for item in old_quote["line_items"]
    )

    audit = flow.session.scalars(
        select(PricingRuleAuditEvent).where(
            PricingRuleAuditEvent.entity_type == "pricing_rule",
            PricingRuleAuditEvent.entity_key == "platform_fee",
        )
    ).all()
    assert len(audit) == 2
    assert any(
        event.new_state and event.new_state["is_enabled"] is True for event in audit
    )
    disable_event = next(event for event in audit if event.action == "deactivated")
    assert disable_event.old_state["is_enabled"] is True
    assert disable_event.new_state["is_enabled"] is False
    for event in audit:
        assert event.actor_user_id == flow.admin.id
        assert len(event.reason) >= 10
        assert event.created_at is not None


def test_discount_rule_is_reserved_and_cannot_be_activated(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.admin)
    rejected = _update_rule(
        flow,
        "discount",
        {"is_enabled": True, "reason": "Try to activate referral coupon pricing."},
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["code"] == "discount_rule_reserved"

    disabling = _update_rule(
        flow,
        "discount",
        {"is_enabled": False, "reason": "Even a disable request is refused here."},
    )
    assert disabling.status_code == 422

    # The database itself refuses to store an enabled discount rule.
    with pytest.raises(IntegrityError):
        flow.session.execute(
            text("UPDATE pricing_rules SET is_enabled = 1 WHERE rule_key = 'discount'")
        )
        flow.session.commit()
    flow.session.rollback()

    rule = flow.session.scalar(
        select(PricingRule).where(PricingRule.rule_key == "discount")
    )
    assert rule is not None and rule.is_enabled is False
    # No discount or wallet-credit line can exist anywhere in this phase.
    reserved_lines = flow.session.execute(
        text(
            "SELECT COUNT(*) FROM booking_quote_line_items "
            "WHERE line_type IN ('discount', 'wallet_credit')"
        )
    ).scalar()
    assert reserved_lines == 0


def test_tax_policy_requires_recorded_legal_basis_and_applies_configured_rate(
    booking_api,
) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.admin)
    no_basis = _update_rule(
        flow,
        "tax",
        {"is_enabled": True, "rate_bps": 500, "reason": "Enable tax without a basis note."},
    )
    assert no_basis.status_code == 422
    assert no_basis.json()["detail"]["code"] == "tax_legal_basis_required"

    enabled = _update_rule(
        flow,
        "tax",
        {
            "is_enabled": True,
            "rate_bps": 500,
            "legal_basis_note": (
                "Configurable placeholder rate recorded for the pilot; verified "
                "registrations and tax rules are still pending. No GST claim."
            ),
            "reason": "Recorded the interim configurable tax basis for the pilot.",
        },
    )
    assert enabled.status_code == 200, enabled.text

    # The database also refuses an enabled tax rule without a legal-basis note.
    with pytest.raises(IntegrityError):
        flow.session.execute(
            text("UPDATE pricing_rules SET legal_basis_note = 'short' WHERE rule_key = 'tax'")
        )
        flow.session.commit()
    flow.session.rollback()

    _set_actor(flow, flow.technician)
    issued = _issue_quote(flow)
    assert issued.status_code == 200, issued.text
    quote = issued.json()["quotes"][-1]
    tax_lines = [
        item
        for item in quote["line_items"]
        if item["line_type"] == "tax" and item["line_source"] == "platform"
    ]
    assert len(tax_lines) == 1
    # 5% of the 245_000 technician total, half-up in paise.
    assert tax_lines[0]["line_total_paise"] == 12_250
    assert "not a GST compliance claim" in tax_lines[0]["description"]
    assert quote["total_paise"] == DEFAULT_QUOTE_TOTAL + 12_250

    _set_actor(flow, flow.customer)
    breakdown = _breakdown(flow).json()
    sections = {section["key"]: section for section in breakdown["current_quote"]["sections"]}
    assert sections["configured_tax"]["total_paise"] == 12_250
    assert sections["declared_taxes"]["total_paise"] == 10_000

    approved = _approve_quote(flow, quote["id"])
    assert approved.status_code == 200, approved.text
    _set_actor(flow, flow.admin)
    invoice = _generate_invoice(flow)
    assert invoice.status_code == 200, invoice.text
    assert invoice.json()["tax_paise"] == 12_250
    assert invoice.json()["total_paise"] == DEFAULT_QUOTE_TOTAL + 12_250
    assert "not a GST tax invoice" in invoice.json()["tax_disclaimer"]


def test_invoice_requires_accepted_quote_and_reconciles_with_it(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.technician)
    issued = _issue_quote(flow)
    quote = issued.json()["quotes"][-1]

    # Not yet accepted: no invoice. The booking is still in inspection, so the
    # lifecycle guard rejects it before the accepted-quote guard.
    early = _generate_invoice(flow)
    assert early.status_code == 409
    assert early.json()["detail"]["code"] == "invoice_not_allowed"

    # Non-admin roles cannot invoice at all.
    _set_actor(flow, flow.customer)
    customer_attempt = flow.client.post(
        f"/api/v1/admin/bookings/{flow.booking_id}/invoice",
        json={},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert customer_attempt.status_code == 403
    _set_actor(flow, flow.technician)
    technician_attempt = flow.client.post(
        f"/api/v1/admin/bookings/{flow.booking_id}/invoice",
        json={},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert technician_attempt.status_code == 403

    _set_actor(flow, flow.customer)
    approved = _approve_quote(flow, quote["id"])
    assert approved.status_code == 200, approved.text

    key = uuid4()
    first = _generate_invoice(flow, key=key)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["invoice_number"] == f"FN-INV-{CURRENT_YEAR}-000001"
    assert body["quote_id"] == quote["id"]
    assert body["quote_version"] == 1
    assert body["total_paise"] == quote["total_paise"] == DEFAULT_QUOTE_TOTAL
    assert body["subtotal_paise"] == DEFAULT_QUOTE_TOTAL
    assert body["platform_fee_paise"] == 0
    assert body["tax_paise"] == 0
    assert body["discount_paise"] == 0
    assert body["status"] == "issued"
    assert body["customer_name_snapshot"] == "Phase15 Customer"
    assert body["technician_name_snapshot"] == "Phase15 Technician"
    assert body["service_title_snapshot"] == flow.service.title
    assert len(body["lines"]) == len(quote["line_items"])
    part_lines = [line for line in body["lines"] if line["line_type"] == "part"]
    assert part_lines
    for line in part_lines:
        assert line["seller_user_id"] == str(flow.technician.id)
        assert line["seller_name_snapshot"] == "Phase15 Technician"
    assert "never the seller" in body["parts_seller_disclaimer"]

    # Replaying the key returns the same invoice; a fresh key never duplicates.
    replay = _generate_invoice(flow, key=key)
    assert replay.status_code == 200
    assert replay.json()["id"] == body["id"]
    again = _generate_invoice(flow)
    assert again.status_code == 200
    assert again.json()["id"] == body["id"]
    invoices = flow.session.scalars(
        select(BookingInvoice).where(BookingInvoice.booking_id == UUID(flow.booking_id))
    ).all()
    assert len(invoices) == 1

    # The invoice is visible to the participants and in the event timeline.
    _set_actor(flow, flow.customer)
    detail = flow.client.get(f"/api/v1/customer/bookings/{flow.booking_id}")
    assert detail.status_code == 200
    assert detail.json()["invoices"][0]["invoice_number"] == body["invoice_number"]
    event_types = [event["event_type"] for event in detail.json()["events"]]
    assert "invoice.issued" in event_types
    notification = flow.session.scalar(
        select(InAppNotification).where(
            InAppNotification.recipient_user_id == flow.customer.id,
            InAppNotification.title == "Invoice issued",
        )
    )
    assert notification is not None

    _set_actor(flow, flow.technician)
    technician_detail = flow.client.get(f"/api/v1/technician/bookings/{flow.booking_id}")
    assert technician_detail.status_code == 200
    assert technician_detail.json()["invoices"][0]["id"] == body["id"]

    # A stranger never sees another customer's booking or invoices.
    _set_actor(flow, flow.stranger)
    stranger_detail = flow.client.get(f"/api/v1/customer/bookings/{flow.booking_id}")
    assert stranger_detail.status_code == 404
    stranger_breakdown = _breakdown(flow)
    assert stranger_breakdown.status_code == 404


def test_credit_note_workflow_corrects_without_editing_the_invoice(
    booking_api,
) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.technician)
    issued = _issue_quote(flow)
    quote_id = issued.json()["quotes"][-1]["id"]
    _set_actor(flow, flow.customer)
    assert _approve_quote(flow, quote_id).status_code == 200
    _set_actor(flow, flow.admin)
    invoice_id = _generate_invoice(flow).json()["id"]

    original_number = _generate_invoice(flow).json()["invoice_number"]

    # Validation first: short reasons and zero amounts are rejected.
    short = _credit_note(flow, invoice_id, 10_000, "too short")
    assert short.status_code == 422
    zero = _credit_note(flow, invoice_id, 0, "Zero-amount correction attempt.")
    assert zero.status_code == 422
    oversized = _credit_note(
        flow, invoice_id, DEFAULT_QUOTE_TOTAL + 1, "Larger than the invoice total."
    )
    assert oversized.status_code == 422
    assert oversized.json()["detail"]["code"] == "credit_amount_exceeds_remaining"

    key = uuid4()
    partial = _credit_note(
        flow,
        invoice_id,
        45_000,
        "Filter line was replaced under the seller warranty at no charge.",
        key=key,
    )
    assert partial.status_code == 200, partial.text
    body = partial.json()
    assert body["status"] == "partially_credited"
    assert body["credited_paise"] == 45_000
    assert body["net_payable_paise"] == DEFAULT_QUOTE_TOTAL - 45_000
    assert body["invoice_number"] == original_number
    assert body["total_paise"] == DEFAULT_QUOTE_TOTAL
    assert len(body["credit_notes"]) == 1
    assert body["credit_notes"][0]["credit_number"].startswith(f"FN-CN-{CURRENT_YEAR}-")

    replay = _credit_note(
        flow,
        invoice_id,
        45_000,
        "Filter line was replaced under the seller warranty at no charge.",
        key=key,
    )
    assert replay.status_code == 200
    assert replay.json()["credit_notes"][0]["id"] == body["credit_notes"][0]["id"]

    # The finalized invoice itself was never edited: totals, lines, and number
    # are unchanged and the original audit trail still points at quote v1.
    stored = flow.session.get(BookingInvoice, UUID(invoice_id))
    assert stored is not None
    assert stored.invoice_number == original_number
    assert stored.total_paise == DEFAULT_QUOTE_TOTAL
    assert stored.quote_version == 1
    assert stored.status == "partially_credited"
    lines = flow.session.scalars(
        select(BookingInvoiceCreditNote).where(
            BookingInvoiceCreditNote.invoice_id == stored.id
        )
    ).all()
    assert len(lines) == 1
    assert lines[0].created_by_user_id == flow.admin.id

    full = _credit_note(
        flow, invoice_id, DEFAULT_QUOTE_TOTAL - 45_000, "Final goodwill adjustment for the visit."
    )
    assert full.status_code == 200, full.text
    assert full.json()["status"] == "fully_credited"
    assert full.json()["credited_paise"] == DEFAULT_QUOTE_TOTAL
    assert full.json()["net_payable_paise"] == 0
    blocked = _credit_note(flow, invoice_id, 1_000, "Attempt after full credit.")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "invoice_fully_credited"

    # Non-admins cannot create credit notes.
    _set_actor(flow, flow.customer)
    customer_attempt = flow.client.post(
        f"/api/v1/admin/invoices/{invoice_id}/credit-notes",
        json={"amount_paise": 100, "reason": "Customer invented a correction."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert customer_attempt.status_code == 403


def test_additional_work_gets_its_own_invoice_and_history_survives(
    booking_api,
) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.technician)
    issued = _issue_quote(flow)
    first_quote_id = issued.json()["quotes"][-1]["id"]
    _set_actor(flow, flow.customer)
    assert _approve_quote(flow, first_quote_id).status_code == 200
    _set_actor(flow, flow.admin)
    first_invoice = _generate_invoice(flow).json()

    # A revision while an invoice exists cannot be invoiced until re-accepted.
    _set_actor(flow, flow.technician)
    revised = flow.client.post(
        f"/api/v1/technician/bookings/{flow.booking_id}/quotes",
        json={
            "items": _quote_request(labor_paise=110_000)["items"],
            "expires_at": _quote_request()["expires_at"],
            "revision_reason": "Additional approved scope: compressor gasket replacement.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert revised.status_code == 200, revised.text
    second_quote_id = revised.json()["quotes"][-1]["id"]
    _set_actor(flow, flow.admin)
    pending_invoice = _generate_invoice(flow)
    assert pending_invoice.status_code == 409
    assert pending_invoice.json()["detail"]["code"] in {
        "invoice_not_allowed",
        "invoice_requires_accepted_quote",
    }

    _set_actor(flow, flow.customer)
    accepted = flow.client.post(
        f"/api/v1/customer/bookings/{flow.booking_id}/quotes/{second_quote_id}/decision",
        json={"decision": "approved"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert accepted.status_code == 200, accepted.text
    _set_actor(flow, flow.admin)
    second_invoice = _generate_invoice(flow).json()
    assert second_invoice["invoice_number"] == f"FN-INV-{CURRENT_YEAR}-000002"
    assert second_invoice["quote_version"] == 2
    assert second_invoice["quote_id"] == second_quote_id

    stored_first = flow.session.get(BookingInvoice, UUID(first_invoice["id"]))
    assert stored_first is not None
    assert stored_first.quote_version == 1
    assert stored_first.total_paise == DEFAULT_QUOTE_TOTAL
    assert stored_first.status == "issued"

    listing = flow.client.get("/api/v1/admin/invoices")
    assert listing.status_code == 200, listing.text
    assert listing.json()["total"] == 2
    filtered = flow.client.get(
        f"/api/v1/admin/invoices?booking_id={flow.booking_id}&status=issued"
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2

    _set_actor(flow, flow.customer)
    detail = flow.client.get(f"/api/v1/customer/bookings/{flow.booking_id}")
    numbers = [invoice["invoice_number"] for invoice in detail.json()["invoices"]]
    assert numbers == [first_invoice["invoice_number"], second_invoice["invoice_number"]]


def test_admin_pricing_and_invoice_oversight_are_scoped(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.technician)
    issued = _issue_quote(flow)
    quote_id = issued.json()["quotes"][-1]["id"]
    _set_actor(flow, flow.customer)
    assert _approve_quote(flow, quote_id).status_code == 200
    _set_actor(flow, flow.admin)
    invoice_id = _generate_invoice(flow).json()["id"]

    for actor_name in ("customer", "technician"):
        _set_actor(flow, getattr(flow, actor_name))
        assert flow.client.get("/api/v1/admin/pricing/overview").status_code == 403
        assert flow.client.get("/api/v1/admin/invoices").status_code == 403
        assert (
            flow.client.get(f"/api/v1/admin/invoices/{invoice_id}").status_code == 403
        )

    _set_actor(flow, flow.admin)
    detail = flow.client.get(f"/api/v1/admin/invoices/{invoice_id}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == invoice_id
    missing = flow.client.get(f"/api/v1/admin/invoices/{uuid4()}")
    assert missing.status_code == 404

    overview = flow.client.get("/api/v1/admin/pricing/overview?limit=1")
    assert overview.status_code == 200, overview.text
    assert {rule["rule_key"] for rule in overview.json()["rules"]} == {
        "platform_fee",
        "tax",
        "discount",
    }
    for rule in overview.json()["rules"]:
        assert rule["is_enabled"] is False
    assert overview.json()["audit_total"] == 0

    # An unassigned approved technician is a stranger to this booking.
    _set_actor(flow, flow.other_technician)
    stranger = flow.client.get(f"/api/v1/technician/bookings/{flow.booking_id}")
    assert stranger.status_code == 404
    _set_actor(flow, flow.technician)
    own = _breakdown(flow, viewer="technician")
    assert own.status_code == 200, own.text
    _set_actor(flow, flow.admin)
    admin_view = _breakdown(flow, viewer="admin")
    assert admin_view.status_code == 200, admin_view.text


def test_cancelled_bookings_are_never_invoiced(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.customer)
    cancelled = flow.client.post(
        f"/api/v1/customer/bookings/{flow.booking_id}/cancel",
        json={"reason": "The pilot visit was postponed by the customer."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert cancelled.status_code == 200, cancelled.text
    _set_actor(flow, flow.admin)
    refused = _generate_invoice(flow)
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "invoice_not_allowed"


def test_breakdown_before_any_quote_is_estimate_only(booking_api) -> None:
    flow = _flow(booking_api)
    _set_actor(flow, flow.customer)
    body = _breakdown(flow).json()
    assert body["price_state"] == "no_quote"
    assert body["current_quote"] is None
    assert body["final_payable_paise"] is None
    assert body["quote_history"] == []
    assert body["base_price"]["is_configured"] is False
    assert "only source of charges" in body["base_price"]["note"]
    assert body["platform_policies_note"].startswith("No FixNear platform fee")