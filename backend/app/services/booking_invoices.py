"""Phase15 invoice generation, retrieval, and credit-note corrections.

Invoices are immutable internal FixNear billing records generated from an
accepted PriceLock quote. Finalized invoices are never edited: corrections go
through audited credit notes, and additional work gets its own invoice from
its own separately accepted quote. No payment is captured or settled here;
payment execution belongs to later phases. No GST-compliance claim is made.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    BookingInvoice,
    BookingInvoiceCreditNote,
    BookingInvoiceLine,
    BookingQuote,
    CustomerProfile,
    InvoiceNumberSequence,
    TechnicianProfile,
)
from app.schemas.booking_pricing import (
    INVOICE_TAX_DISCLAIMER,
    PARTS_SELLER_DISCLAIMER,
    BookingInvoiceResponse,
    InvoiceCreditNoteRequest,
)
from app.services import booking_management as bookings

INVOICE_PREFIX = "FN-INV"
CREDIT_NOTE_PREFIX = "FN-CN"
# An invoice may only exist for work the customer already approved, work in
# progress, or completed work. Cancelled bookings are never invoiced.
INVOICABLE_STATUSES = frozenset({"approved", "in_progress", "completed"})


def _next_sequence_number(session: Session, prefix: str) -> str:
    year = datetime.now(UTC).year
    values = {"year": year, "last_number": 1}
    dialect = session.bind.dialect.name if session.bind is not None else "sqlite"
    if dialect == "sqlite":
        statement = (
            sqlite.insert(InvoiceNumberSequence)
            .values(**values)
            .on_conflict_do_update(
                index_elements=[InvoiceNumberSequence.year],
                set_={"last_number": InvoiceNumberSequence.last_number + 1},
            )
            .returning(InvoiceNumberSequence.last_number)
        )
    elif dialect == "postgresql":
        statement = (
            postgresql.insert(InvoiceNumberSequence)
            .values(**values)
            .on_conflict_do_update(
                index_elements=[InvoiceNumberSequence.year],
                set_={"last_number": InvoiceNumberSequence.last_number + 1},
            )
            .returning(InvoiceNumberSequence.last_number)
        )
    else:  # pragma: no cover - the app only runs on SQLite or PostgreSQL
        raise RuntimeError("Unsupported database dialect for invoice numbering.")
    number = session.execute(statement).scalar_one()
    return f"{prefix}-{year}-{int(number):06d}"


def _invoice_line_payload(session: Session, line: BookingInvoiceLine) -> dict[str, Any]:
    return {
        "id": line.id,
        "position": line.position,
        "line_type": line.line_type,
        "line_source": line.line_source,
        "description": line.description,
        "quantity": line.quantity,
        "unit_amount_paise": line.unit_amount_paise,
        "line_total_paise": line.line_total_paise,
        "seller_user_id": line.seller_user_id,
        "seller_name_snapshot": line.seller_name_snapshot,
        "warranty_note": line.warranty_note,
        "return_note": line.return_note,
        "availability_note": line.availability_note,
    }


def _credit_note_payload(note: BookingInvoiceCreditNote) -> dict[str, Any]:
    return {
        "id": note.id,
        "credit_number": note.credit_number,
        "amount_paise": note.amount_paise,
        "reason": note.reason,
        "created_by_user_id": note.created_by_user_id,
        "created_at": note.created_at,
    }


def invoice_payload(
    session: Session, invoice: BookingInvoice, *, limit_notes: int | None = None
) -> dict[str, Any]:
    notes = list(
        session.scalars(
            select(BookingInvoiceCreditNote)
            .where(BookingInvoiceCreditNote.invoice_id == invoice.id)
            .order_by(
                BookingInvoiceCreditNote.created_at, BookingInvoiceCreditNote.id
            )
        ).all()
    )
    credited = sum(note.amount_paise for note in notes)
    return {
        "id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "booking_id": invoice.booking_id,
        "quote_id": invoice.quote_id,
        "quote_version": invoice.quote_version,
        "currency": invoice.currency,
        "subtotal_paise": invoice.subtotal_paise,
        "platform_fee_paise": invoice.platform_fee_paise,
        "tax_paise": invoice.tax_paise,
        "discount_paise": invoice.discount_paise,
        "total_paise": invoice.total_paise,
        "credited_paise": credited,
        "net_payable_paise": max(invoice.total_paise - credited, 0),
        "customer_name_snapshot": invoice.customer_name_snapshot,
        "technician_user_id": invoice.technician_user_id,
        "technician_name_snapshot": invoice.technician_name_snapshot,
        "service_slug_snapshot": invoice.service_slug_snapshot,
        "service_title_snapshot": invoice.service_title_snapshot,
        "status": invoice.status,
        "issued_at": invoice.issued_at,
        "created_by_user_id": invoice.created_by_user_id,
        "created_at": invoice.created_at,
        "updated_at": invoice.updated_at,
        "lines": [
            _invoice_line_payload(session, line) for line in invoice.lines
        ],
        "credit_notes": [
            _credit_note_payload(note)
            for note in (notes[:limit_notes] if limit_notes is not None else notes)
        ],
        "tax_disclaimer": INVOICE_TAX_DISCLAIMER,
        "parts_seller_disclaimer": PARTS_SELLER_DISCLAIMER,
    }


def invoice_summary_payload(invoice: BookingInvoice, *, credited_paise: int) -> dict[str, Any]:
    return {
        "id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "booking_id": invoice.booking_id,
        "quote_id": invoice.quote_id,
        "quote_version": invoice.quote_version,
        "currency": invoice.currency,
        "total_paise": invoice.total_paise,
        "credited_paise": credited_paise,
        "net_payable_paise": max(invoice.total_paise - credited_paise, 0),
        "customer_name_snapshot": invoice.customer_name_snapshot,
        "technician_name_snapshot": invoice.technician_name_snapshot,
        "service_title_snapshot": invoice.service_title_snapshot,
        "status": invoice.status,
        "issued_at": invoice.issued_at,
    }


def booking_invoice_payloads(session: Session, booking_id: UUID) -> list[dict[str, Any]]:
    invoices = session.scalars(
        select(BookingInvoice)
        .where(BookingInvoice.booking_id == booking_id)
        .order_by(BookingInvoice.invoice_number)
    ).all()
    return [invoice_payload(session, invoice) for invoice in invoices]


def generate_booking_invoice(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
) -> UUID:
    """Create the immutable invoice for the booking's accepted quote.

    Admin-only. Re-running for the same accepted quote returns the existing
    invoice instead of duplicating it; a separately accepted additional-work
    quote produces its own invoice.
    """
    if "admin" not in bookings._roles(actor):
        raise bookings._error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    booking = bookings._get_booking(session, booking_id, lock=True)
    if booking.status not in INVOICABLE_STATUSES:
        raise bookings._error(
            "invoice_not_allowed",
            "An invoice can be issued only for approved, in-progress, or "
            "completed work with an accepted quote.",
            status.HTTP_409_CONFLICT,
        )
    quote = session.scalar(
        select(BookingQuote).where(
            BookingQuote.booking_id == booking.id,
            BookingQuote.is_current.is_(True),
        )
    )
    if quote is None or quote.status != "approved":
        raise bookings._error(
            "invoice_requires_accepted_quote",
            "An invoice requires the customer-accepted PriceLock quote as the "
            "booking's current version.",
            status.HTTP_409_CONFLICT,
        )
    existing = session.scalar(
        select(BookingInvoice).where(
            BookingInvoice.booking_id == booking.id,
            BookingInvoice.quote_id == quote.id,
        )
    )
    if existing is not None:
        return existing.id

    customer = session.get(CustomerProfile, booking.customer_user_id)
    technician_profile = (
        session.get(TechnicianProfile, booking.assigned_technician_user_id)
        if booking.assigned_technician_user_id is not None
        else None
    )

    subtotal = platform_fee = tax = discount = 0
    lines: list[BookingInvoiceLine] = []
    seller_names: dict[UUID, str | None] = {}
    for item in quote.line_items:
        if item.line_type == "platform_fee":
            platform_fee += item.line_total_paise
        elif item.line_type == "tax" and item.line_source == "platform":
            tax += item.line_total_paise
        elif item.line_type in {"discount", "wallet_credit"}:
            discount += item.line_total_paise
        else:
            subtotal += item.line_total_paise
        if item.seller_user_id is not None and item.seller_user_id not in seller_names:
            profile = session.get(TechnicianProfile, item.seller_user_id)
            seller_names[item.seller_user_id] = (
                profile.display_name if profile else None
            )
        lines.append(
            BookingInvoiceLine(
                position=item.position,
                line_type=item.line_type,
                line_source=item.line_source,
                description=item.description,
                quantity=item.quantity,
                unit_amount_paise=item.unit_amount_paise,
                line_total_paise=item.line_total_paise,
                seller_user_id=item.seller_user_id,
                seller_name_snapshot=(
                    seller_names.get(item.seller_user_id)
                    if item.seller_user_id is not None
                    else None
                ),
                warranty_note=item.warranty_note,
                return_note=item.return_note,
                availability_note=item.availability_note,
            )
        )
    total = subtotal + platform_fee + tax - discount
    if total != quote.total_paise or total < 0:
        # Defense in depth: the invoice must reconcile with the accepted quote.
        raise bookings._error(
            "invoice_quote_mismatch",
            "The invoice totals no longer reconcile with the accepted quote. "
            "An administrator must review this booking.",
            status.HTTP_409_CONFLICT,
        )

    invoice = BookingInvoice(
        invoice_number=_next_sequence_number(session, INVOICE_PREFIX),
        booking_id=booking.id,
        quote_id=quote.id,
        quote_version=quote.version,
        currency=quote.currency,
        subtotal_paise=subtotal,
        platform_fee_paise=platform_fee,
        tax_paise=tax,
        discount_paise=discount,
        total_paise=total,
        customer_name_snapshot=customer.display_name if customer else None,
        technician_user_id=booking.assigned_technician_user_id,
        technician_name_snapshot=(
            technician_profile.display_name if technician_profile else None
        ),
        service_slug_snapshot=booking.service_slug_snapshot,
        service_title_snapshot=booking.service_title_snapshot,
        status="issued",
        created_by_user_id=actor.id,
    )
    invoice.lines = lines
    session.add(invoice)
    session.flush()
    bookings._event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type="invoice.issued",
        reference_id=invoice.id,
        note=f"Invoice {invoice.invoice_number} issued from accepted quote v{quote.version}.",
    )
    return invoice.id


def create_invoice_credit_note(
    session: Session,
    *,
    actor: AppUser,
    invoice_id: UUID,
    request: InvoiceCreditNoteRequest,
) -> UUID:
    """Record an audited correction against a finalized invoice.

    Admin-only. The invoice itself is never edited; the credit note and the
    derived invoice status record the correction with actor, reason, and time.
    """
    if "admin" not in bookings._roles(actor):
        raise bookings._error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    invoice = session.scalar(
        select(BookingInvoice)
        .where(BookingInvoice.id == invoice_id)
        .with_for_update()
    )
    if invoice is None:
        raise bookings._error(
            "invoice_not_found",
            "The invoice is not available.",
            status.HTTP_404_NOT_FOUND,
        )
    booking = bookings._get_booking(session, invoice.booking_id, lock=True)
    if invoice.status == "fully_credited":
        raise bookings._error(
            "invoice_fully_credited",
            "This invoice is already fully credited.",
            status.HTTP_409_CONFLICT,
        )
    credited = session.scalar(
        select(func.coalesce(func.sum(BookingInvoiceCreditNote.amount_paise), 0)).where(
            BookingInvoiceCreditNote.invoice_id == invoice.id
        )
    )
    remaining = invoice.total_paise - int(credited or 0)
    if request.amount_paise > remaining:
        raise bookings._error(
            "credit_amount_exceeds_remaining",
            "A credit note cannot exceed the invoice's remaining uncredited "
            "amount.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    note = BookingInvoiceCreditNote(
        credit_number=_next_sequence_number(session, CREDIT_NOTE_PREFIX),
        invoice_id=invoice.id,
        amount_paise=request.amount_paise,
        reason=request.reason,
        created_by_user_id=actor.id,
    )
    session.add(note)
    session.flush()
    new_credited = int(credited or 0) + request.amount_paise
    invoice.status = (
        "fully_credited" if new_credited >= invoice.total_paise else "partially_credited"
    )
    bookings._event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type="invoice.credit_noted",
        reference_id=note.id,
        note=(
            f"Credit note {note.credit_number} of {request.amount_paise} paise "
            f"recorded against invoice {invoice.invoice_number}."
        ),
    )
    return note.id


def list_admin_invoices(
    session: Session,
    *,
    actor: AppUser,
    invoice_status: str | None = None,
    booking_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    if "admin" not in bookings._roles(actor):
        raise bookings._error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    statement = select(BookingInvoice)
    count_statement = select(func.count(BookingInvoice.id))
    if invoice_status is not None:
        statement = statement.where(BookingInvoice.status == invoice_status)
        count_statement = count_statement.where(
            BookingInvoice.status == invoice_status
        )
    if booking_id is not None:
        statement = statement.where(BookingInvoice.booking_id == booking_id)
        count_statement = count_statement.where(
            BookingInvoice.booking_id == booking_id
        )
    total = session.scalar(count_statement) or 0
    rows = session.scalars(
        statement.order_by(
            BookingInvoice.issued_at.desc(), BookingInvoice.id
        ).limit(limit).offset(offset)
    ).all()
    credited_by_invoice = dict(
        session.execute(
            select(
                BookingInvoiceCreditNote.invoice_id,
                func.coalesce(func.sum(BookingInvoiceCreditNote.amount_paise), 0),
            )
            .where(
                BookingInvoiceCreditNote.invoice_id.in_(
                    [invoice.id for invoice in rows] or [UUID(int=0)]
                )
            )
            .group_by(BookingInvoiceCreditNote.invoice_id)
        ).all()
    )
    return {
        "items": [
            invoice_summary_payload(invoice, credited_paise=int(credited_by_invoice.get(invoice.id, 0)))
            for invoice in rows
        ],
        "total": total,
    }


def get_admin_invoice(
    session: Session, *, actor: AppUser, invoice_id: UUID
) -> dict[str, Any]:
    if "admin" not in bookings._roles(actor):
        raise bookings._error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    invoice = session.get(BookingInvoice, invoice_id)
    if invoice is None:
        raise bookings._error(
            "invoice_not_found",
            "The invoice is not available.",
            status.HTTP_404_NOT_FOUND,
        )
    return invoice_payload(session, invoice)


def invoice_response(payload: dict[str, Any]) -> BookingInvoiceResponse:
    return BookingInvoiceResponse.model_validate(payload)