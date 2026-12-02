"""Minimal read-only professional home over existing technician domain services."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.authorization import require_technician_role
from app.db.session import get_db_session
from app.models import (
    AppUser,
    TechnicianAvailabilityPreference,
    TechnicianCoverageArea,
    TechnicianProfile,
)
from app.schemas.technician_management import (
    TechnicianAvailabilityResponse,
    TechnicianSkillResponse,
    VerificationStatus,
)
from app.services.technician_management import (
    _missing_onboarding_requirements,
    _profile_for_user,
    read_technician_availability,
    read_technician_skills,
)

router = APIRouter(prefix="/technician", tags=["technician management"])


class CoveragePreview(BaseModel):
    area_name: str
    city: str
    state: str
    is_active: bool


class DashboardSkill(TechnicianSkillResponse):
    category_title: str


class TechnicianDashboardResponse(BaseModel):
    display_name: str
    professional_description: str
    years_experience: int | None
    verification_status: VerificationStatus
    missing_requirements: list[str]
    skills: list[DashboardSkill] = Field(max_length=100)
    coverage: list[CoveragePreview] = Field(max_length=30)
    schedule_saved: bool
    availability: TechnicianAvailabilityResponse


@router.get("/dashboard", response_model=TechnicianDashboardResponse)
def dashboard(
    actor: Annotated[AppUser, Depends(require_technician_role)],
    session: Annotated[Session, Depends(get_db_session)],
    response: Response,
) -> TechnicianDashboardResponse:
    """Use the authoritative role-membership policy; never accept an owner ID.

    Mixed accounts with an explicit technician grant are permitted by the existing
    require_technician_role policy. Admin/customer membership alone never suffices.
    No operational access is conferred by this read-only onboarding endpoint.
    """
    profile: TechnicianProfile = _profile_for_user(session, actor.id)
    areas = session.scalars(
        select(TechnicianCoverageArea)
        .where(TechnicianCoverageArea.technician_user_id == actor.id)
        .order_by(TechnicianCoverageArea.city, TechnicianCoverageArea.area_name)
        .limit(30)
    ).all()
    response.headers["Cache-Control"] = "private, no-store"
    return TechnicianDashboardResponse(
        display_name=profile.display_name,
        professional_description=profile.professional_description,
        years_experience=profile.years_experience,
        verification_status=profile.verification_status,
        missing_requirements=_missing_onboarding_requirements(session, profile),
        skills=[
            DashboardSkill.model_validate(row)
            for row in read_technician_skills(session, actor, limit=100)
        ],
        coverage=[
            CoveragePreview.model_validate(
                {
                    "area_name": row.area_name,
                    "city": row.city,
                    "state": row.state,
                    "is_active": row.is_active,
                }
            )
            for row in areas
        ],
        schedule_saved=session.scalar(
            select(TechnicianAvailabilityPreference.id)
            .where(TechnicianAvailabilityPreference.technician_user_id == actor.id)
            .limit(1)
        )
        is not None,
        availability=TechnicianAvailabilityResponse.model_validate(
            read_technician_availability(session, actor)
        ),
    )
