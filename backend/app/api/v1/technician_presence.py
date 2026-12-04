"""Owner-only explicit availability. No public presence/coordinate feed."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.auth.authorization import require_approved_technician
from app.db.session import get_db_session
from app.models import AppUser, TechnicianProfile, TechnicianPresence
from app.services.operations_audit import record_operations_audit

router = APIRouter(tags=["technician presence"])
DB = Annotated[Session, Depends(get_db_session)]
Tech = Annotated[AppUser, Depends(require_approved_technician)]


class PresenceChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: Literal["online", "offline"]


class PresenceView(BaseModel):
    state: Literal["online", "offline"]
    expires_at: datetime | None = None
    expired: bool = False


def view(row: TechnicianPresence | None) -> PresenceView:
    if row is None or row.state == "offline":
        return PresenceView(state="offline")
    deadline = row.expires_at
    if deadline and (
        deadline.replace(tzinfo=UTC) if deadline.tzinfo is None else deadline
    ) > datetime.now(UTC):
        return PresenceView(state="online", expires_at=deadline)
    return PresenceView(state="offline", expired=True)


@router.get("/technician/presence", response_model=PresenceView)
def read_presence(actor: Tech, session: DB):
    return view(session.get(TechnicianPresence, actor.id))


@router.put("/technician/presence", response_model=PresenceView)
def set_presence(request: PresenceChoice, actor: Tech, session: DB):
    # Profile lock serializes first insert and competing account choices. Does not
    # take booking locks: availability and booking consent are independent.
    session.scalar(
        select(TechnicianProfile)
        .where(TechnicianProfile.user_id == actor.id)
        .with_for_update()
    )
    row = session.get(TechnicianPresence, actor.id, populate_existing=True)
    if row is None:
        row = TechnicianPresence(technician_user_id=actor.id)
        session.add(row)
    row.state = request.state
    row.expires_at = (
        datetime.now(UTC) + timedelta(minutes=10) if request.state == "online" else None
    )
    record_operations_audit(
        session,
        actor=actor,
        entity_type="technician_presence",
        entity_id=actor.id,
        action=f"presence.{request.state}",
        changed_fields=["state", "expires_at"],
        is_internal=True,
    )
    session.commit()
    return view(row)
