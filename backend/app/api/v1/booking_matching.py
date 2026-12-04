"""Authenticated matching endpoints; technician invitations expose coarse data only."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.auth.authorization import require_customer_role, require_approved_technician
from app.core.rate_limit import rate_limit
from app.db.session import get_db_session
from app.models import AppUser, BookingMatchOffer
from app.schemas.booking_matching import (
    MatchingRequest,
    MatchingResponse,
    OfferResponse,
    OfferDecisionRequest,
    OfferDecisionResponse,
)
from app.services import booking_matching as service
from app.services.booking_management import execute_idempotent

router = APIRouter(tags=["booking matching"])
DB = Annotated[Session, Depends(get_db_session)]
Customer = Annotated[AppUser, Depends(require_customer_role)]
Technician = Annotated[AppUser, Depends(require_approved_technician)]
Key = Annotated[UUID, Header(alias="Idempotency-Key")]
MatchingRate = Annotated[None, Depends(rate_limit("auth"))]


@router.get("/customer/bookings/{booking_id}/matching", response_model=MatchingResponse)
def read_matching(booking_id: UUID, actor: Customer, session: DB) -> MatchingResponse:
    result = service.read_matching(session, actor, booking_id)
    session.commit()
    return MatchingResponse.model_validate(result)


@router.post(
    "/customer/bookings/{booking_id}/matching", response_model=MatchingResponse
)
def start_matching(
    booking_id: UUID,
    _request: MatchingRequest,
    actor: Customer,
    session: DB,
    key: Key,
    _rate: MatchingRate,
) -> MatchingResponse:
    execute_idempotent(
        session,
        actor=actor,
        operation="customer.booking.matching",
        key=key,
        payload={"booking_id": str(booking_id)},
        resource_type="booking",
        mutation=lambda: service.start_matching(session, actor, booking_id),
    )
    return read_matching(booking_id, actor, session)


@router.get("/technician/job-requests", response_model=list[OfferResponse])
def job_requests(
    actor: Technician,
    session: DB,
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
) -> list[OfferResponse]:
    return [
        OfferResponse.model_validate(item)
        for item in service.list_offers(session, actor, limit=limit, offset=offset)
    ]


@router.post(
    "/technician/job-requests/{offer_id}/decision", response_model=OfferDecisionResponse
)
def respond(
    offer_id: UUID,
    request: OfferDecisionRequest,
    actor: Technician,
    session: DB,
    key: Key,
) -> OfferDecisionResponse:
    result = execute_idempotent(
        session,
        actor=actor,
        operation="technician.match-offer.decision",
        key=key,
        payload={"offer_id": str(offer_id), **request.model_dump(exclude_none=True)},
        resource_type="match_offer",
        mutation=lambda: service.decide_offer(
            session,
            actor,
            offer_id,
            request.decision,
            request.rejection_reason,
            request.rejection_note,
        ),
    )
    offer = session.get(BookingMatchOffer, result)
    assert offer is not None
    return OfferDecisionResponse(
        offer_id=offer.id,
        state=offer.state,
        booking_id=offer.booking_id if offer.state == "accepted" else None,
    )


@router.get("/technician/job-requests/history", response_model=list[OfferResponse])
def offer_history(
    actor: Technician,
    session: DB,
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
) -> list[OfferResponse]:
    return [
        OfferResponse.model_validate(item)
        for item in service.offer_history(session, actor, limit=limit, offset=offset)
    ]
