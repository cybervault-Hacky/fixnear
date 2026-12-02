"""Minimal matching projections: invitations never serialize private booking data."""

from datetime import date, datetime, time
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict


class MatchingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MatchingResponse(BaseModel):
    booking_id: UUID
    state: Literal[
        "not_started",
        "offers_pending",
        "no_candidates",
        "expired",
        "accepted",
        "closed",
    ]
    pending_offers: int
    started_at: datetime | None
    expires_at: datetime | None
    estimated_matching_seconds: None = None
    message: str
    criteria: list[str]


class OfferResponse(BaseModel):
    id: UUID
    service_title: str
    city: str
    preferred_date: date
    preferred_start: time
    preferred_end: time
    timezone_name: str
    expires_at: datetime
    explanation: str


class OfferDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["accept", "decline"]


class OfferDecisionResponse(BaseModel):
    offer_id: UUID
    state: Literal["accepted", "declined"]
    booking_id: UUID | None = None
