"""Structured technician operational requests and explicit administrator review."""

from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.schemas.booking_management import BookingRescheduleRequest


class JobReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["cannot_attend", "cannot_complete", "reschedule"]
    reason_code: Literal["schedule_conflict", "illness", "equipment", "safety", "other"]
    note: str | None = Field(default=None, max_length=1000)
    requested_window: BookingRescheduleRequest | None = None

    @model_validator(mode="after")
    def window_for_reschedule(self):
        if (self.kind == "reschedule") != (self.requested_window is not None):
            raise ValueError(
                "A proposed window is required only for rescheduling requests."
            )
        return self


class JobReportReview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["resolved", "declined"]
    note: str = Field(min_length=10, max_length=1000)


class JobReportView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    booking_id: UUID
    technician_user_id: UUID
    kind: str
    reason_code: str
    note: str | None
    requested_window: dict | None
    state: str
    created_at: datetime
    reviewed_by_user_id: UUID | None
    reviewed_at: datetime | None
    review_note: str | None
