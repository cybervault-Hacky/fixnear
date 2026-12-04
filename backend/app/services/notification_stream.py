"""Snapshot invalidations, not an ephemeral event bus or a delivery receipt.

Authoritative history stays in the DB. Every connection starts with a fresh
snapshot fingerprint, so reconnecting never relies on monotonic commit IDs.
No addresses, notification text or booking identifiers leave this stream.
"""

import hashlib
import json
import time
from collections.abc import Iterator

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.authorization import get_current_app_user
from app.auth.tokens import VerifiedIdentity
from app.models import Booking, InAppNotification


def revision(session: Session, user) -> str:
    rows = session.execute(
        select(
            InAppNotification.state,
            func.count(),
            func.max(InAppNotification.updated_at),
        )
        .where(InAppNotification.recipient_user_id == user.id)
        .group_by(InAppNotification.state)
    ).all()
    # Booking sequence changes also invalidate timelines when preferences are off.
    scope = (Booking.customer_user_id == user.id) | (
        Booking.assigned_technician_user_id == user.id
    )
    if any(grant.role_code == "admin" for grant in user.roles):
        scope = True
    bookings = session.execute(
        select(func.count(), func.sum(Booking.event_sequence)).where(scope)
    ).one()
    return hashlib.sha256(
        json.dumps(
            [list(map(str, row)) for row in [*rows, bookings]], sort_keys=True
        ).encode()
    ).hexdigest()


def frames(
    session: Session, identity: VerifiedIdentity, *, ticks=4, pause=2.0
) -> Iterator[str]:
    """Bounded streams renew auth frequently and release DB connections per tick.

    Always emit sync on connect. Periodic authoritative client refresh is the
    fallback even for unusual timestamp/fingerprint collisions.
    """
    yield "retry: 2000\n\n"
    previous = None
    for index in range(ticks):
        if index:
            time.sleep(pause)
        try:
            if identity.expires_at <= time.time():
                return
            session.expire_all()
            user = get_current_app_user(identity, session)
            current = revision(session, user)
        except HTTPException:
            return
        finally:
            session.rollback()  # no idle transaction/leased connection while sleeping
        if current != previous:
            yield f"event: sync\ndata: {json.dumps({'revision': current})}\n\n"
            previous = current
        else:
            yield ": heartbeat\n\n"
