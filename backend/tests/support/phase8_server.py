"""Guarded local acceptance harness, never a production entry point.

Only identities and declared eligibility are seeded; bookings, offers and decisions
must be made through real application endpoints. Inherits disposable DB guards.
"""

import json
from fastapi import Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.tokens import InvalidAccessToken
from app.models import Service, TechnicianAvailabilityPreference
from tests.support.phase7_server import app as app
from tests.support.phase6_server import engine, path, token, tokens, verifier
from tests.test_booking_management import _create_user, _add_technician_eligibility

with Session(engine, expire_on_commit=False) as session:
    service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
    for name, roles in [
        ("phase8_customer", ("customer",)),
        ("phase8_other", ("customer",)),
        ("phase8_tech_a", ("technician",)),
        ("phase8_tech_b", ("technician",)),
    ]:
        user = _create_user(
            session, roles, display_name=name, verification_status="approved"
        )
        if roles == ("technician",):
            _add_technician_eligibility(session, user, service)
            session.add(
                TechnicianAvailabilityPreference(
                    technician_user_id=user.id,
                    timezone_name="Asia/Kolkata",
                    weekly_schedule={
                        day: {"available": True, "start": "08:00", "end": "20:00"}
                        for day in [
                            "monday",
                            "tuesday",
                            "wednesday",
                            "thursday",
                            "friday",
                            "saturday",
                            "sunday",
                        ]
                    },
                )
            )
            session.commit()
        tokens[name] = token(user.auth_subject)
path.write_text(json.dumps(tokens))
path.chmod(0o600)


@app.get("/auth/v1/user", include_in_schema=False)
def local_verified_user(authorization: str = Header(default="")):
    """Offline signed-identity bridge for real session/CSRF bootstrap only.

    Does not implement live Supabase, token issuance, booking or matching responses.
    The app's actual JWT signature/issuer/audience verifier is used, not role claims.
    """
    try:
        identity = verifier.verify(authorization.removeprefix("Bearer "))
    except InvalidAccessToken:
        raise HTTPException(401, "Invalid isolated test identity") from None
    return {"id": str(identity.subject), "email": None}
