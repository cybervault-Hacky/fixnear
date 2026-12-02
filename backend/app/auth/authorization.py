"""Database-backed account lookup and role authorization dependencies."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth.dependencies import get_current_identity
from app.auth.tokens import VerifiedIdentity
from app.db.session import get_db_session
from app.models import AppUser, AuthSessionRevocation, TechnicianProfile
from app.schemas.accounts import RoleCode


def _access_denied() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={'code': 'forbidden', 'message': 'Access denied.'},
    )


def get_current_app_user(
    identity: Annotated[VerifiedIdentity, Depends(get_current_identity)],
    session: Annotated[Session, Depends(get_db_session)],
) -> AppUser:
    """Resolve a validated external subject to an active application account."""

    require_live_session(session, identity)
    user = session.scalar(
        select(AppUser)
        .where(
            AppUser.auth_issuer == identity.issuer,
            AppUser.auth_subject == identity.subject,
        )
        .options(selectinload(AppUser.roles))
    )
    if user is None or user.status != 'active':
        raise _access_denied()
    return user


def require_role(role: RoleCode) -> Callable[..., AppUser]:
    """Build a dependency that checks the server-managed role grant table."""

    def require_database_role(
        user: Annotated[AppUser, Depends(get_current_app_user)],
    ) -> AppUser:
        if not any(assignment.role_code == role.value for assignment in user.roles):
            raise _access_denied()
        return user

    require_database_role.__name__ = f'require_{role.value}_role'
    return require_database_role


require_customer_role = require_role(RoleCode.CUSTOMER)
require_technician_role = require_role(RoleCode.TECHNICIAN)
require_admin_role = require_role(RoleCode.ADMIN)


def require_approved_technician(
    user: Annotated[AppUser, Depends(require_technician_role)],
    session: Annotated[Session, Depends(get_db_session)],
) -> AppUser:
    """Permit operational access only while the server-owned review is approved.

    Onboarding and verification endpoints deliberately use require_technician_role
    instead, so pending applicants can complete and submit their own profile.
    """
    profile = session.get(TechnicianProfile, user.id)
    if profile is None or profile.verification_status != 'approved':
        raise _access_denied()
    return user


def require_live_session(session: Session, identity: VerifiedIdentity) -> None:
    """Every account operation checks durable local revocation, even after refresh."""
    if identity.session_key and session.get(AuthSessionRevocation, identity.session_key) is not None:
        raise HTTPException(status_code=401, detail={'code': 'unauthorized', 'message': 'Authentication required.'}, headers={'WWW-Authenticate': 'Bearer'})
