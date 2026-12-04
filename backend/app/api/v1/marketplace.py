"""Admin marketplace operations, extending existing booking/support APIs."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy.orm import Session

from app.auth.authorization import require_admin_role
from app.core.rate_limit import rate_limit
from app.db.session import get_db_session
from app.models import AppUser, RefundReviewRequest
from app.services import marketplace as service
from app.services.booking_management import execute_idempotent

router = APIRouter(prefix="/admin/marketplace", tags=["marketplace operations"])
DB = Annotated[Session, Depends(get_db_session)]
Admin = Annotated[AppUser, Depends(require_admin_role)]
Key = Annotated[UUID, Header(alias="Idempotency-Key")]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100000)]
SearchRate = Annotated[None, Depends(rate_limit("admin_search"))]
Reason = Annotated[str, Field(min_length=10, max_length=1000)]


class Note(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: Reason


class RefundRequest(Note):
    payment_attempt_id: UUID | None = None
    amount_paise: Annotated[int, Field(strict=True, ge=1, le=1_000_000_000)] | None = (
        None
    )


class RefundDecision(Note):
    status: Literal["under_review", "rejected"]


class CoverageStatus(Note):
    is_active: StrictBool


def mutation(session, actor, key, operation, body, target, action):
    identifier = execute_idempotent(
        session,
        actor=actor,
        operation=f"marketplace.{operation}",
        key=key,
        payload={"target": str(target), **body.model_dump(mode="json")},
        resource_type=operation,
        mutation=action,
    )
    return identifier


@router.get("/overview")
def overview(
    _actor: Admin,
    session: DB,
    _rate: SearchRate,
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: UUID | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
):
    return service.overview(
        session,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        limit=limit,
        offset=offset,
    )


@router.get("/bookings")
def bookings(
    _actor: Admin,
    session: DB,
    _rate: SearchRate,
    search: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    status: Literal[
        "requested",
        "assigned",
        "accepted",
        "preparing",
        "inspection_pending",
        "quote_pending",
        "quote_rejected",
        "approved",
        "in_progress",
        "completed",
        "cancelled",
    ]
    | None = None,
    category_id: UUID | None = None,
    technician_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    unassigned: bool = False,
    limit: Limit = 25,
    offset: Offset = 0,
):
    return service.search_bookings(
        session,
        search=search,
        status=status,
        category_id=category_id,
        technician_id=technician_id,
        date_from=date_from,
        date_to=date_to,
        unassigned=unassigned,
        limit=limit,
        offset=offset,
    )


@router.get("/bookings/{booking_id}")
def detail(booking_id: UUID, actor: Admin, session: DB):
    return service.booking_operations(session, actor, booking_id)


@router.post("/bookings/{booking_id}/notes", status_code=201)
def note(booking_id: UUID, body: Note, actor: Admin, session: DB, key: Key):
    identifier = mutation(
        session,
        actor,
        key,
        "booking_note",
        body,
        booking_id,
        lambda: service.add_note(session, actor, booking_id, body.reason),
    )
    return {"id": identifier}


@router.post("/bookings/{booking_id}/support-escalation", status_code=201)
def escalation(booking_id: UUID, body: Note, actor: Admin, session: DB, key: Key):
    identifier = mutation(
        session,
        actor,
        key,
        "support_escalation",
        body,
        booking_id,
        lambda: service.escalate(session, actor, booking_id, body.reason),
    )
    return {"ticket_id": identifier}


@router.post("/bookings/{booking_id}/refund-requests", status_code=201)
def refund(booking_id: UUID, body: RefundRequest, actor: Admin, session: DB, key: Key):
    identifier = mutation(
        session,
        actor,
        key,
        "refund_request",
        body,
        booking_id,
        lambda: service.request_refund(session, actor, booking_id, body),
    )
    return service.refund_payload(session.get(RefundReviewRequest, identifier))


@router.post("/refund-requests/{request_id}/review")
def review(request_id: UUID, body: RefundDecision, actor: Admin, session: DB, key: Key):
    identifier = mutation(
        session,
        actor,
        key,
        "refund_review",
        body,
        request_id,
        lambda: service.review_refund(session, actor, request_id, body),
    )
    return service.refund_payload(session.get(RefundReviewRequest, identifier))


@router.get("/quality")
def quality(
    _actor: Admin, session: DB, _rate: SearchRate, limit: Limit = 25, offset: Offset = 0
):
    return service.quality(session, limit=limit, offset=offset)


@router.get("/coverage")
def coverage(
    _actor: Admin,
    session: DB,
    _rate: SearchRate,
    technician_id: UUID | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
):
    return service.coverage_list(
        session, technician_id=technician_id, limit=limit, offset=offset
    )


@router.post("/coverage/{area_id}/status")
def coverage_status(
    area_id: UUID, body: CoverageStatus, actor: Admin, session: DB, key: Key
):
    identifier = mutation(
        session,
        actor,
        key,
        "coverage_status",
        body,
        area_id,
        lambda: service.toggle_coverage(session, actor, area_id, body),
    )
    return {"id": identifier}
