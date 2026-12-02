"""Authenticated customer home, independent of browser role assertions."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.auth.authorization import require_customer_role
from app.db.session import get_db_session
from app.models import AppUser
from app.schemas.customer_dashboard import CustomerDashboardResponse
from app.services.customer_dashboard import read_customer_dashboard

router = APIRouter(prefix="/customer/dashboard", tags=["customer dashboard"])


@router.get("", response_model=CustomerDashboardResponse)
def get_customer_dashboard(
    actor: Annotated[AppUser, Depends(require_customer_role)],
    session: Annotated[Session, Depends(get_db_session)],
    response: Response,
) -> CustomerDashboardResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return read_customer_dashboard(session, actor)
