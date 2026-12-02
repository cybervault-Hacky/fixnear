"""Minimal, read-only customer home contract. No identity or authentication metadata."""

from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.booking_management import BookingStatus
from app.schemas.homepassport import (
    ApplianceCategory,
    ServiceHistorySource,
    WarrantyDisplayStatus,
)


class DashboardProfile(BaseModel):
    display_name: str | None
    verified_email: str | None


class DashboardBooking(BaseModel):
    id: UUID
    service_title: str
    status: BookingStatus
    preferred_date: date
    preferred_start: time
    preferred_end: time
    timezone_name: str
    technician_assigned: bool
    completed_at: datetime | None


class DashboardAppliance(BaseModel):
    id: UUID
    name: str
    category: ApplianceCategory


class DashboardWarranty(BaseModel):
    id: UUID
    appliance_name: str | None
    provider: str
    status: WarrantyDisplayStatus
    end_date: date


class DashboardHistory(BaseModel):
    id: UUID
    appliance_id: UUID
    service_category: str
    service_date: date
    source: ServiceHistorySource


class DashboardCounts(BaseModel):
    upcoming: int = Field(ge=0)
    active: int = Field(ge=0)
    completed: int = Field(ge=0)
    appliances: int = Field(ge=0)
    warranties: int = Field(ge=0)


class CustomerDashboardResponse(BaseModel):
    as_of: date
    profile: DashboardProfile
    counts: DashboardCounts
    upcoming: list[DashboardBooking] = Field(max_length=3)
    active: list[DashboardBooking] = Field(max_length=3)
    completed: list[DashboardBooking] = Field(max_length=3)
    appliances: list[DashboardAppliance] = Field(max_length=3)
    warranties: list[DashboardWarranty] = Field(max_length=3)
    history: list[DashboardHistory] = Field(max_length=5)
