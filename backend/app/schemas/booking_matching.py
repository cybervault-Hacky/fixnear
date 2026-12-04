"""Minimal matching projections: invitations never serialize private booking data."""

from datetime import date, datetime, time
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    category: str = ""
    service_description: str = ""
    area: str = ""
    state: Literal["pending", "accepted", "declined", "expired", "withdrawn"] = (
        "pending"
    )
    rejection_reason: str | None = None
    rejection_note: str | None = None


class OfferDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["accept", "decline"]
    rejection_reason: (
        Literal[
            "schedule_conflict",
            "outside_expertise",
            "travel_constraints",
            "equipment",
            "other",
            "not_specified",
        ]
        | None
    ) = None
    rejection_note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def rejection_only(self):
        if self.decision == "accept" and (
            self.rejection_reason is not None or self.rejection_note is not None
        ):
            raise ValueError("Rejection details cannot accompany acceptance.")
        if self.rejection_note is not None:
            self.rejection_note = self.rejection_note.strip() or None
        return self


class OfferDecisionResponse(BaseModel):
    offer_id: UUID
    state: Literal["accepted", "declined"]
    booking_id: UUID | None = None
