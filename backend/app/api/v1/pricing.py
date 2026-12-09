"""Phase15 PriceLock breakdowns, admin pricing rules, and invoice APIs."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.auth.authorization import (
    require_admin_role,
    require_approved_technician,
    require_customer_role,
)
from app.db.session import get_db_session
from app.models import AppUser, BookingInvoiceCreditNote
from app.schemas.booking_pricing import (
    AdminInvoiceListResponse,
    BookingInvoiceResponse,
    InvoiceCreditNoteRequest,
    PriceBreakdownResponse,
    PricingOverviewResponse,
    PricingRuleKey,
    PricingRuleResponse,
    PricingRuleUpdateRequest,
    ServiceBasePriceResponse,
    ServiceBasePriceUpdateRequest,
)
from app.services import booking_invoices, pricing
from app.services.booking_management import execute_idempotent

customer_pricing_router = APIRouter(
    prefix="/customer/bookings", tags=["customer pricing"]
)
technician_pricing_router = APIRouter(
    prefix="/technician/bookings", tags=["technician pricing"]
)
admin_booking_pricing_router = APIRouter(
    prefix="/admin/bookings", tags=["admin pricing oversight"]
)
admin_pricing_router = APIRouter(prefix="/admin/pricing", tags=["admin pricing"])
admin_invoice_router = APIRouter(prefix="/admin/invoices", tags=["admin invoices"])

DatabaseSession = Annotated[Session, Depends(get_db_session)]
CustomerActor = Annotated[AppUser, Depends(require_customer_role)]
TechnicianActor = Annotated[AppUser, Depends(require_approved_technician)]
AdminActor = Annotated[AppUser, Depends(require_admin_role)]
IdempotencyKey = Annotated[UUID, Header(alias="Idempotency-Key")]


@customer_pricing_router.get(
    "/{booking_id}/price-breakdown", response_model=PriceBreakdownResponse
)
def get_customer_price_breakdown(
    booking_id: UUID,
    actor: CustomerActor,
    session: DatabaseSession,
) -> PriceBreakdownResponse:
    result = pricing.build_price_breakdown(
        session, actor=actor, booking_id=booking_id, viewer="customer"
    )
    return PriceBreakdownResponse.model_validate(result)


@technician_pricing_router.get(
    "/{booking_id}/price-breakdown", response_model=PriceBreakdownResponse
)
def get_technician_price_breakdown(
    booking_id: UUID,
    actor: TechnicianActor,
    session: DatabaseSession,
) -> PriceBreakdownResponse:
    result = pricing.build_price_breakdown(
        session, actor=actor, booking_id=booking_id, viewer="technician"
    )
    return PriceBreakdownResponse.model_validate(result)


@admin_booking_pricing_router.get(
    "/{booking_id}/price-breakdown", response_model=PriceBreakdownResponse
)
def get_admin_price_breakdown(
    booking_id: UUID,
    actor: AdminActor,
    session: DatabaseSession,
) -> PriceBreakdownResponse:
    result = pricing.build_price_breakdown(
        session, actor=actor, booking_id=booking_id, viewer="admin"
    )
    return PriceBreakdownResponse.model_validate(result)


@admin_booking_pricing_router.post(
    "/{booking_id}/invoice", response_model=BookingInvoiceResponse
)
def generate_booking_invoice(
    booking_id: UUID,
    actor: AdminActor,
    session: DatabaseSession,
    idempotency_key: IdempotencyKey,
) -> BookingInvoiceResponse:
    invoice_id = execute_idempotent(
        session,
        actor=actor,
        operation="admin.booking.invoice.create",
        key=idempotency_key,
        payload={"booking_id": str(booking_id)},
        resource_type="invoice",
        mutation=lambda: booking_invoices.generate_booking_invoice(
            session, actor=actor, booking_id=booking_id
        ),
    )
    payload = booking_invoices.get_admin_invoice(
        session, actor=actor, invoice_id=invoice_id
    )
    return BookingInvoiceResponse.model_validate(payload)


@admin_pricing_router.get("/overview", response_model=PricingOverviewResponse)
def get_pricing_overview(
    actor: AdminActor,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PricingOverviewResponse:
    result = pricing.list_pricing_overview(
        session, actor=actor, limit=limit, offset=offset
    )
    return PricingOverviewResponse.model_validate(result)


@admin_pricing_router.post(
    "/rules/{rule_key}", response_model=PricingRuleResponse
)
def update_pricing_rule(
    rule_key: PricingRuleKey,
    request: PricingRuleUpdateRequest,
    actor: AdminActor,
    session: DatabaseSession,
    idempotency_key: IdempotencyKey,
) -> PricingRuleResponse:
    rule_id = execute_idempotent(
        session,
        actor=actor,
        operation="admin.pricing.rule.update",
        key=idempotency_key,
        payload={
            "rule_key": rule_key,
            **request.model_dump(mode="json"),
        },
        resource_type="pricing_rule",
        mutation=lambda: pricing.update_pricing_rule(
            session, actor=actor, rule_key=rule_key, request=request
        ),
    )
    return pricing.rule_response_payload(session, rule_id=rule_id)


@admin_pricing_router.post(
    "/service-base-prices/{service_id}", response_model=ServiceBasePriceResponse
)
def update_service_base_price(
    service_id: UUID,
    request: ServiceBasePriceUpdateRequest,
    actor: AdminActor,
    session: DatabaseSession,
    idempotency_key: IdempotencyKey,
) -> ServiceBasePriceResponse:
    execute_idempotent(
        session,
        actor=actor,
        operation="admin.pricing.service_base_price.update",
        key=idempotency_key,
        payload={
            "service_id": str(service_id),
            **request.model_dump(mode="json"),
        },
        resource_type="service_base_price",
        mutation=lambda: pricing.update_service_base_price(
            session, actor=actor, service_id=service_id, request=request
        ),
    )
    payload = pricing.base_price_response_payload(session, service_id=service_id)
    if payload is None:  # pragma: no cover - creation guarantees a row
        raise ValueError("The base price was not persisted.")
    return payload


@admin_invoice_router.get("", response_model=AdminInvoiceListResponse)
def list_admin_invoices(
    actor: AdminActor,
    session: DatabaseSession,
    invoice_status: Annotated[
        Literal["issued", "partially_credited", "fully_credited"] | None,
        Query(alias="status"),
    ] = None,
    booking_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminInvoiceListResponse:
    result = booking_invoices.list_admin_invoices(
        session,
        actor=actor,
        invoice_status=invoice_status,
        booking_id=booking_id,
        limit=limit,
        offset=offset,
    )
    return AdminInvoiceListResponse.model_validate(result)


@admin_invoice_router.get("/{invoice_id}", response_model=BookingInvoiceResponse)
def get_admin_invoice(
    invoice_id: UUID,
    actor: AdminActor,
    session: DatabaseSession,
) -> BookingInvoiceResponse:
    payload = booking_invoices.get_admin_invoice(
        session, actor=actor, invoice_id=invoice_id
    )
    return BookingInvoiceResponse.model_validate(payload)


@admin_invoice_router.post(
    "/{invoice_id}/credit-notes", response_model=BookingInvoiceResponse
)
def create_invoice_credit_note(
    invoice_id: UUID,
    request: InvoiceCreditNoteRequest,
    actor: AdminActor,
    session: DatabaseSession,
    idempotency_key: IdempotencyKey,
) -> BookingInvoiceResponse:
    note_id = execute_idempotent(
        session,
        actor=actor,
        operation="admin.invoice.credit_note.create",
        key=idempotency_key,
        payload={
            "invoice_id": str(invoice_id),
            **request.model_dump(mode="json"),
        },
        resource_type="invoice_credit_note",
        mutation=lambda: booking_invoices.create_invoice_credit_note(
            session, actor=actor, invoice_id=invoice_id, request=request
        ),
    )
    note = session.get(BookingInvoiceCreditNote, note_id)
    if note is None:  # pragma: no cover - idempotent replay guarantees the row
        raise ValueError("The credit note was not persisted.")
    payload = booking_invoices.get_admin_invoice(
        session, actor=actor, invoice_id=note.invoice_id
    )
    return BookingInvoiceResponse.model_validate(payload)