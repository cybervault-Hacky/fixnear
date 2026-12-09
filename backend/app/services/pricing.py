"""Phase15 PriceLock pricing rules, base-price references, and breakdowns.

Every platform charge shown to a customer comes from an audited, admin-only
pricing rule or from the technician's own itemized quote lines. Phase 15 ships
with all platform policies disabled, never emits discount or wallet-credit
lines, and makes no tax or GST compliance claim. Accepted quotes are never
rewritten by anything in this module.
"""

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    BookingQuote,
    CustomerProfile,
    PricingRule,
    PricingRuleAuditEvent,
    Service,
    ServiceBasePrice,
    TechnicianProfile,
)
from app.schemas.booking_pricing import (
    INVOICE_TAX_DISCLAIMER,
    PARTS_SELLER_DISCLAIMER,
    PriceBreakdownResponse,
    PricingRuleResponse,
    PricingRuleUpdateRequest,
    ServiceBasePriceResponse,
    ServiceBasePriceUpdateRequest,
)
from app.services import booking_management as bookings

PLATFORM_FEE_RULE = "platform_fee"
TAX_RULE = "tax"
DISCOUNT_RULE = "discount"  # Reserved for the Phase 49 decision; never enabled.
RESERVED_DISCLOSURE = (
    "No discounts or wallet credits are applied. Referral rewards and coupon "
    "pricing remain a proposed, non-approved future model (Phase 49) and are "
    "not active in this build."
)

# Ordered breakdown sections: (section key, human label).
BREAKDOWN_SECTIONS: tuple[tuple[str, str], ...] = (
    ("inspection", "Inspection"),
    ("labour", "Labour charges"),
    ("parts", "Spare parts (technician-supplied)"),
    ("additional_fees", "Additional fees"),
    ("declared_taxes", "Taxes declared by the technician"),
    ("platform_fee", "FixNear platform fee"),
    ("configured_tax", "FixNear configured tax"),
    ("discounts", "Discounts and wallet credits"),
)

_BASE_PRICE_UNSET_NOTE = (
    "No base price is published for this service yet. The technician's "
    "itemized PriceLock quote is the only source of charges for this booking."
)


def _rule_state(rule: PricingRule) -> dict[str, Any]:
    return {
        "rule_key": rule.rule_key,
        "is_enabled": rule.is_enabled,
        "config": dict(rule.config or {}),
        "legal_basis_note": rule.legal_basis_note,
    }


def _base_price_state(row: ServiceBasePrice | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "service_id": str(row.service_id),
        "base_price_paise": row.base_price_paise,
        "is_active": row.is_active,
    }


def _audit(
    session: Session,
    *,
    actor: AppUser,
    entity_type: Literal["service_base_price", "pricing_rule"],
    entity_key: str,
    action: Literal["created", "updated", "deactivated"],
    old_state: dict[str, Any] | None,
    new_state: dict[str, Any] | None,
    reason: str,
) -> None:
    session.add(
        PricingRuleAuditEvent(
            entity_type=entity_type,
            entity_key=entity_key,
            action=action,
            old_state=old_state,
            new_state=new_state,
            reason=reason,
            actor_user_id=actor.id,
        )
    )


def _rule_payload(rule: PricingRule) -> dict[str, Any]:
    return {
        "id": rule.id,
        "rule_key": rule.rule_key,
        "is_enabled": rule.is_enabled,
        "config": dict(rule.config or {}),
        "legal_basis_note": rule.legal_basis_note,
        "created_by_user_id": rule.created_by_user_id,
        "updated_by_user_id": rule.updated_by_user_id,
        "created_at": rule.created_at,
        "updated_at": rule.updated_at,
    }


def _base_price_payload(
    row: ServiceBasePrice, service: Service | None
) -> dict[str, Any]:
    return {
        "service_id": row.service_id,
        "service_slug": service.slug if service else "",
        "service_title": service.title if service else "",
        "base_price_paise": row.base_price_paise,
        "is_active": row.is_active,
        "updated_by_user_id": row.updated_by_user_id,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def list_pricing_overview(
    session: Session,
    *,
    actor: AppUser,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Admin-only overview: rules, base prices, and recent pricing audits."""
    if "admin" not in bookings._roles(actor):
        raise bookings._error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    rules = session.scalars(
        select(PricingRule).order_by(PricingRule.rule_key)
    ).all()
    rows = session.execute(
        select(ServiceBasePrice, Service)
        .join(Service, Service.id == ServiceBasePrice.service_id)
        .order_by(ServiceBasePrice.updated_at.desc())
    ).all()
    audit_total = session.scalar(
        select(func.count(PricingRuleAuditEvent.id))
    )
    audit_events = session.scalars(
        select(PricingRuleAuditEvent)
        .order_by(
            PricingRuleAuditEvent.created_at.desc(), PricingRuleAuditEvent.id
        )
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "rules": [_rule_payload(rule) for rule in rules],
        "service_base_prices": [
            _base_price_payload(row, service) for row, service in rows
        ],
        "audit_events": [
            {
                "id": event.id,
                "entity_type": event.entity_type,
                "entity_key": event.entity_key,
                "action": event.action,
                "old_state": event.old_state,
                "new_state": event.new_state,
                "reason": event.reason,
                "actor_user_id": event.actor_user_id,
                "created_at": event.created_at,
            }
            for event in audit_events
        ],
        "audit_total": audit_total or 0,
    }


def update_pricing_rule(
    session: Session,
    *,
    actor: AppUser,
    rule_key: str,
    request: PricingRuleUpdateRequest,
) -> UUID:
    """Apply one audited pricing-rule change. Admin-only, reason required."""
    if "admin" not in bookings._roles(actor):
        raise bookings._error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    if rule_key not in {PLATFORM_FEE_RULE, TAX_RULE, DISCOUNT_RULE}:
        raise bookings._error(
            "pricing_rule_not_found",
            "Unknown pricing rule.",
            status.HTTP_404_NOT_FOUND,
        )
    rule = session.scalar(
        select(PricingRule).where(PricingRule.rule_key == rule_key).with_for_update()
    )
    if rule is None:
        raise bookings._error(
            "pricing_rule_not_found",
            "Unknown pricing rule.",
            status.HTTP_404_NOT_FOUND,
        )
    old_state = _rule_state(rule)

    if rule_key == DISCOUNT_RULE:
        # Hard stop: the referral/coupon pricing model is a proposed Phase 49
        # business decision. It is neither approved nor activatable here.
        raise bookings._error(
            "discount_rule_reserved",
            "Discount and referral-credit pricing is a reserved future "
            "business decision and cannot be enabled or changed in this phase.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    config = dict(rule.config or {})
    legal_basis_note = rule.legal_basis_note
    if rule_key == PLATFORM_FEE_RULE:
        if request.rate_bps is not None or request.legal_basis_note is not None:
            raise bookings._error(
                "pricing_rule_mismatch",
                "The platform fee rule accepts only a fixed amount in paise.",
                status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if request.amount_paise is not None:
            config["amount_paise"] = request.amount_paise
        if request.is_enabled and int(config.get("amount_paise", 0)) < 1:
            raise bookings._error(
                "platform_fee_amount_required",
                "An enabled platform fee needs an explicit amount of at least "
                "1 paise.",
                status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    elif rule_key == TAX_RULE:
        if request.amount_paise is not None:
            raise bookings._error(
                "pricing_rule_mismatch",
                "The tax rule accepts only a rate in basis points.",
                status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if request.rate_bps is not None:
            config["rate_bps"] = request.rate_bps
        if request.legal_basis_note is not None:
            legal_basis_note = request.legal_basis_note
        if request.is_enabled:
            rate = int(config.get("rate_bps", 0))
            if rate < 1:
                raise bookings._error(
                    "tax_rate_required",
                    "An enabled tax rule needs an explicit rate of at least "
                    "1 basis point.",
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            if legal_basis_note is None or len(legal_basis_note.strip()) < 20:
                raise bookings._error(
                    "tax_legal_basis_required",
                    "Enabling tax requires a recorded legal-basis note of at "
                    "least 20 characters. FixNear does not claim GST compliance "
                    "without verified registrations and rules.",
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                )

    was_enabled = rule.is_enabled
    rule.is_enabled = request.is_enabled
    rule.config = config
    rule.legal_basis_note = legal_basis_note
    rule.updated_by_user_id = actor.id
    action: Literal["created", "updated", "deactivated"] = (
        "deactivated" if was_enabled and not request.is_enabled else "updated"
    )
    _audit(
        session,
        actor=actor,
        entity_type="pricing_rule",
        entity_key=rule_key,
        action=action,
        old_state=old_state,
        new_state=_rule_state(rule),
        reason=request.reason,
    )
    session.flush()
    return rule.id


def update_service_base_price(
    session: Session,
    *,
    actor: AppUser,
    service_id: UUID,
    request: ServiceBasePriceUpdateRequest,
) -> UUID:
    """Publish, adjust, or deactivate one service base-price reference.

    A base price is an informational catalog estimate only; it never becomes a
    charge on its own. Every change is audited with actor, reason, and time.
    """
    if "admin" not in bookings._roles(actor):
        raise bookings._error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    service = session.get(Service, service_id)
    if service is None:
        raise bookings._error(
            "service_not_found",
            "The service does not exist.",
            status.HTTP_404_NOT_FOUND,
        )
    row = session.scalar(
        select(ServiceBasePrice)
        .where(ServiceBasePrice.service_id == service_id)
        .with_for_update()
    )
    old_state = _base_price_state(row)
    if row is None:
        if request.base_price_paise is None:
            raise bookings._error(
                "base_price_not_configured",
                "No base price exists for this service yet.",
                status.HTTP_404_NOT_FOUND,
            )
        row = ServiceBasePrice(
            service_id=service_id,
            base_price_paise=request.base_price_paise,
            is_active=True if request.is_active is None else request.is_active,
            created_by_user_id=actor.id,
            updated_by_user_id=actor.id,
        )
        session.add(row)
        action: Literal["created", "updated", "deactivated"] = "created"
    else:
        if request.base_price_paise is not None:
            row.base_price_paise = request.base_price_paise
        if request.is_active is not None:
            row.is_active = request.is_active
        row.updated_by_user_id = actor.id
        action = (
            "deactivated"
            if old_state and old_state["is_active"] and not row.is_active
            else "updated"
        )
    session.flush()
    _audit(
        session,
        actor=actor,
        entity_type="service_base_price",
        entity_key=str(service_id),
        action=action,
        old_state=old_state,
        new_state=_base_price_state(row),
        reason=request.reason,
    )
    session.flush()
    return row.id


def configured_platform_lines(
    session: Session, *, technician_total_paise: int
) -> list[dict[str, Any]]:
    """Server-authored platform lines from enabled, audited pricing rules.

    Returns an empty list unless an administrator has explicitly enabled a
    policy. Discount and wallet-credit lines are never produced in Phase 15,
    even if a future rule row exists, because their activation is a reserved
    Phase 49 decision. Tax, when ever enabled, is a plain configured-percentage
    line; nothing here claims GST compliance.
    """
    lines: list[dict[str, Any]] = []
    rules = {
        rule.rule_key: rule
        for rule in session.scalars(select(PricingRule)).all()
    }

    fee_rule = rules.get(PLATFORM_FEE_RULE)
    platform_total = 0
    if fee_rule is not None and fee_rule.is_enabled:
        amount = int((fee_rule.config or {}).get("amount_paise", 0))
        if amount > 0:
            platform_total = amount
            lines.append(
                {
                    "line_type": "platform_fee",
                    "line_source": "platform",
                    "description": "FixNear platform fee (configured by FixNear)",
                    "quantity": 1,
                    "unit_amount_paise": amount,
                    "line_total_paise": amount,
                }
            )

    tax_rule = rules.get(TAX_RULE)
    if tax_rule is not None and tax_rule.is_enabled:
        rate_bps = int((tax_rule.config or {}).get("rate_bps", 0))
        if rate_bps > 0:
            taxable = technician_total_paise + platform_total
            tax_paise = (taxable * rate_bps + 5_000) // 10_000
            if tax_paise > 0:
                percent = rate_bps / 100
                lines.append(
                    {
                        "line_type": "tax",
                        "line_source": "platform",
                        "description": (
                            f"FixNear configured tax at {percent:g}% "
                            "(legal basis recorded; not a GST compliance claim)"
                        ),
                        "quantity": 1,
                        "unit_amount_paise": tax_paise,
                        "line_total_paise": tax_paise,
                    }
                )
    return lines


def _seller_name(session: Session, seller_user_id: UUID | None) -> str | None:
    if seller_user_id is None:
        return None
    profile = session.get(TechnicianProfile, seller_user_id)
    if profile is not None:
        return profile.display_name
    customer = session.get(CustomerProfile, seller_user_id)
    return customer.display_name if customer else None


def _line_payload(session: Session, item: Any) -> dict[str, Any]:
    return {
        "id": item.id,
        "position": item.position,
        "line_type": item.line_type,
        "line_source": item.line_source,
        "description": item.description,
        "quantity": item.quantity,
        "unit_amount_paise": item.unit_amount_paise,
        "line_total_paise": item.line_total_paise,
        "seller_user_id": item.seller_user_id,
        "seller_name": _seller_name(session, item.seller_user_id),
        "warranty_note": item.warranty_note,
        "return_note": item.return_note,
        "availability_note": item.availability_note,
    }


_SECTION_KEYS = {key for key, _label in BREAKDOWN_SECTIONS}


def _section_for(item: Any) -> str:
    if item.line_type == "part":
        return "parts"
    if item.line_type in {"discount", "wallet_credit"}:
        return "discounts"
    if item.line_source == "platform":
        if item.line_type == "platform_fee":
            return "platform_fee"
        if item.line_type == "tax":
            return "configured_tax"
        return "discounts"
    if item.line_type == "tax":
        return "declared_taxes"
    if item.line_type == "additional_fee":
        return "additional_fees"
    # Any other known technician line type maps to its own section; an
    # unexpected type is grouped with additional fees so the breakdown can
    # never silently drop a charge.
    return item.line_type if item.line_type in _SECTION_KEYS else "additional_fees"


def build_price_breakdown(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    viewer: Literal["customer", "technician", "admin"],
) -> dict[str, Any]:
    """Itemized PriceLock breakdown for an authorized booking participant."""
    booking = bookings._get_booking(session, booking_id)
    bookings._check_access(booking, actor, viewer)

    quotes = session.scalars(
        select(BookingQuote)
        .where(BookingQuote.booking_id == booking.id)
        .order_by(BookingQuote.version)
    ).all()
    quote_payloads = {
        quote.id: bookings._quote_payload(quote, session) for quote in quotes
    }
    current = next((quote for quote in quotes if quote.is_current), None)
    effective_status = (
        quote_payloads[current.id]["status"] if current is not None else None
    )

    base_row = session.scalar(
        select(ServiceBasePrice).where(
            ServiceBasePrice.service_id == booking.service_id,
            ServiceBasePrice.is_active.is_(True),
        )
    )
    service = session.get(Service, booking.service_id)
    if base_row is not None:
        base_price = {
            "is_configured": True,
            "amount_paise": base_row.base_price_paise,
            "note": (
                "Published catalog reference for "
                f"{service.title if service else 'this service'}. This is an "
                "estimate only; the technician's itemized quote you approve is "
                "the amount that becomes payable."
            ),
        }
    else:
        base_price = {
            "is_configured": False,
            "amount_paise": None,
            "note": _BASE_PRICE_UNSET_NOTE,
        }

    sections: list[dict[str, Any]] = []
    discounts_paise = 0
    if current is not None:
        grouped: dict[str, list[dict[str, Any]]] = {
            key: [] for key, _label in BREAKDOWN_SECTIONS
        }
        for item in current.line_items:
            grouped[_section_for(item)].append(_line_payload(session, item))
            if item.line_type in {"discount", "wallet_credit"}:
                discounts_paise += item.line_total_paise
        for key, label in BREAKDOWN_SECTIONS:
            lines = grouped[key]
            if not lines and key != "discounts":
                continue
            sections.append(
                {
                    "key": key,
                    "label": label,
                    "total_paise": sum(line["line_total_paise"] for line in lines),
                    "lines": lines,
                }
            )

    history = [
        {
            "id": quote.id,
            "version": quote.version,
            "status": quote_payloads[quote.id]["status"],
            "is_current": quote.is_current,
            "is_expired": quote_payloads[quote.id]["is_expired"],
            "currency": quote.currency,
            "total_paise": quote.total_paise,
            "revision_reason": quote.revision_reason,
            "issued_at": quote.issued_at,
            "expires_at": quote.expires_at,
            "created_by_user_id": quote.created_by_user_id,
            "decision_by_user_id": quote.decision_by_user_id,
            "decided_at": quote.decided_at,
        }
        for quote in quotes
    ]

    if current is None or effective_status in {"rejected", "superseded", "expired"}:
        price_state: Literal["no_quote", "estimated_quote", "confirmed_quote"] = (
            "no_quote"
        )
        final_payable_paise: int | None = None
        final_payable_state: Literal[
            "quote_required", "estimated", "confirmed"
        ] = "quote_required"
        final_payable_note = (
            "No confirmed price yet. The technician's itemized quote sets the "
            "final payable amount, and it becomes final only when you approve "
            "one specific version."
        )
        accepted_quote = None
    elif effective_status == "pending":
        price_state = "estimated_quote"
        final_payable_paise = current.total_paise
        final_payable_state = "estimated"
        final_payable_note = (
            "Estimated total for the pending quote version. Paid work cannot "
            "start and no price becomes final until you approve this exact "
            "version."
        )
        accepted_quote = None
    else:  # approved
        price_state = "confirmed_quote"
        final_payable_paise = current.total_paise
        final_payable_state = "confirmed"
        final_payable_note = (
            "Confirmed. This equals the accepted quote total exactly; there "
            "are no hidden fees and no charges can be added after your "
            "acceptance without a new quote version you approve."
        )
        accepted_quote = {
            "id": current.id,
            "version": current.version,
            "total_paise": current.total_paise,
            "currency": current.currency,
            "decision_by_user_id": current.decision_by_user_id,
            "decided_at": current.decided_at,
        }

    fee_rule = session.scalar(
        select(PricingRule).where(PricingRule.rule_key == PLATFORM_FEE_RULE)
    )
    tax_rule = session.scalar(
        select(PricingRule).where(PricingRule.rule_key == TAX_RULE)
    )
    policy_notes: list[str] = []
    if fee_rule is not None and fee_rule.is_enabled:
        policy_notes.append(
            "A FixNear platform fee policy is enabled and appears as an "
            "explicit line inside every new quote."
        )
    if tax_rule is not None and tax_rule.is_enabled:
        policy_notes.append(
            "A FixNear configured tax rule is enabled with a recorded "
            "legal-basis note; configured tax appears as an explicit quote "
            "line. This is not a GST compliance claim."
        )
    if not policy_notes:
        policy_notes.append(
            "No FixNear platform fee or tax rule is currently enabled; quotes "
            "contain only the technician's itemized, disclosed charges."
        )

    disclosures = [
        (
            "Every charge is itemized above. There are no hidden fees, and "
            "the final payable amount equals the accepted quote total."
        ),
        (
            "Pending quotes are estimates. Only a quote version you "
            "explicitly approve becomes the confirmed price, and no paid work "
            "starts before that acceptance."
        ),
        PARTS_SELLER_DISCLAIMER,
        RESERVED_DISCLOSURE,
        INVOICE_TAX_DISCLAIMER,
    ]

    current_quote_payload = None
    if current is not None:
        current_quote_payload = {
            "id": current.id,
            "version": current.version,
            "status": effective_status,
            "is_current": current.is_current,
            "is_expired": quote_payloads[current.id]["is_expired"],
            "currency": current.currency,
            "total_paise": current.total_paise,
            "revision_reason": current.revision_reason,
            "technician_notes": current.technician_notes,
            "issued_at": current.issued_at,
            "expires_at": current.expires_at,
            "sections": sections,
            "discounts_and_credits_paise": discounts_paise,
        }

    result: dict[str, Any] = {
        "booking_id": booking.id,
        "booking_reference": f"FN-{str(booking.id).upper()}",
        "currency": "INR",
        "generated_at": datetime.now(UTC),
        "price_state": price_state,
        "base_price": base_price,
        "current_quote": current_quote_payload,
        "final_payable_paise": final_payable_paise,
        "final_payable_state": final_payable_state,
        "final_payable_note": final_payable_note,
        "accepted_quote": accepted_quote,
        "quote_history": history,
        "platform_policies_note": " ".join(policy_notes),
        "disclosures": disclosures,
    }
    PriceBreakdownResponse.model_validate(result)
    return result


def base_price_response_payload(
    session: Session, *, service_id: UUID
) -> ServiceBasePriceResponse | None:
    row = session.scalar(
        select(ServiceBasePrice).where(ServiceBasePrice.service_id == service_id)
    )
    if row is None:
        return None
    service = session.get(Service, service_id)
    return ServiceBasePriceResponse.model_validate(_base_price_payload(row, service))


def rule_response_payload(
    session: Session, *, rule_id: UUID
) -> PricingRuleResponse:
    rule = session.get(PricingRule, rule_id)
    if rule is None:
        raise bookings._error(
            "pricing_rule_not_found",
            "Unknown pricing rule.",
            status.HTTP_404_NOT_FOUND,
        )
    return PricingRuleResponse.model_validate(_rule_payload(rule))