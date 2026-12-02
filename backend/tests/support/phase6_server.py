"""Opt-in disposable browser integration server, NOT an application entry point.

Real JWT verification with an ephemeral offline signing key replaces only remote
JWKS retrieval. Production app dependencies/configuration are not modified.
"""

import json
import os
from uuid import NAMESPACE_OID, uuid5
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import create_engine, select
from app.models import (
    TechnicianProfile,
    TechnicianSkill,
    TechnicianCoverageArea,
    TechnicianAvailabilityPreference,
    Service,
)
from app.services.technician_management import _default_weekly_schedule
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.auth import dependencies
from app.auth.tokens import SupabaseAccessTokenVerifier
from app.main import app as app
from tests.support.customer_dashboard_fixtures import seed_dashboard
from tests.test_access_token_verification import StaticKeyResolver
from tests.test_account_authorization import ISSUER, create_user

raw = os.environ["DATABASE_URL"]
url = make_url(raw)
if (
    os.environ.get("FIXNEAR_PHASE6_ISOLATED") != "1"
    or os.environ.get("APP_ENV") != "test"
    or not (url.database or "").startswith("fixnear_test_")
    or url.host
    or not str(url.query.get("host", "")).startswith("/tmp/fixnear-")
):
    raise RuntimeError(
        "Only an explicitly enabled disposable Unix-socket test database is allowed"
    )
engine = create_engine(raw)
with Session(engine, expire_on_commit=False) as session:
    a, b = seed_dashboard(session)
    empty = create_user(
        session, role_codes=("customer",), customer_name="Isolated Empty Account"
    )
    technician = create_user(
        session, role_codes=("technician",), technician_name="Isolated Technician"
    )
    admin = create_user(session, role_codes=("admin",))
    mixed = create_user(
        session,
        role_codes=("customer", "admin"),
        customer_name="Isolated Mixed Account",
    )
    mutation_technician = create_user(
        session, role_codes=("technician",), technician_name="Isolated Editor"
    )
    other_technician = create_user(
        session, role_codes=("technician",), technician_name="Isolated Professional B"
    )
    mixed_technician = create_user(
        session,
        role_codes=("technician", "customer"),
        technician_name="Isolated Mixed Professional",
        customer_name="Isolated Mixed Customer",
    )
    inactive = create_user(
        session, role_codes=("technician",), technician_name="Isolated Inactive"
    )
    inactive.status = "suspended"
    profile = session.get(TechnicianProfile, technician.id)
    profile.display_name = "Isolated Professional A"
    profile.professional_description = (
        "An isolated professional description for local automated integration testing."
    )
    profile.years_experience = 4
    profile.verification_status = "approved"
    service = session.scalar(
        select(Service)
        .where(Service.is_active.is_(True))
        .order_by(Service.slug)
        .limit(1)
    )
    session.add(
        TechnicianSkill(
            technician_user_id=technician.id, service_id=service.id, years_experience=4
        )
    )
    session.add(
        TechnicianCoverageArea(
            technician_user_id=technician.id,
            area_name="Isolated Pune Zone",
            city="Pune",
            state="Maharashtra",
            area_key="isolated-pune",
            postal_code="",
        )
    )
    schedule = _default_weekly_schedule()
    schedule["monday"] = {"available": True, "start": "09:00", "end": "17:00"}
    session.add(
        TechnicianAvailabilityPreference(
            technician_user_id=technician.id,
            timezone_name="Asia/Kolkata",
            weekly_schedule=schedule,
        )
    )
    session.commit()
    logout_customer = create_user(session, role_codes=('customer',), customer_name='Isolated Logout Customer')
    logout_technician = create_user(session, role_codes=('technician',), technician_name='Isolated Logout Technician')
    users = dict(
        logout_customer=logout_customer.auth_subject,
        logout_technician=logout_technician.auth_subject,
        technician_editor=mutation_technician.auth_subject,
        technician_other=other_technician.auth_subject,
        technician_mixed=mixed_technician.auth_subject,
        technician_inactive=inactive.auth_subject,
        customer=a.auth_subject,
        other=b.auth_subject,
        empty=empty.auth_subject,
        technician=technician.auth_subject,
        admin=admin.auth_subject,
        mixed=mixed.auth_subject,
    )
private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
verifier = SupabaseAccessTokenVerifier(
    key_resolver=StaticKeyResolver(private_key.public_key()),
    issuer=ISSUER,
    audience="authenticated",
    leeway_seconds=0,
)
dependencies.get_access_token_verifier = lambda: verifier
now = datetime.now(UTC)


def token(subject, expired=False):
    return jwt.encode(
        dict(
            sub=str(subject),
            session_id=str(uuid5(NAMESPACE_OID, str(subject))),
            iss=ISSUER,
            aud="authenticated",
            iat=int((now - timedelta(hours=2) if expired else now).timestamp()),
            exp=int(
                (
                    now - timedelta(hours=1) if expired else now + timedelta(hours=8)
                ).timestamp()
            ),
        ),
        private_key,
        algorithm="RS256",
        headers={"kid": "offline-test-key"},
    )


tokens = {name: token(subject) for name, subject in users.items()}
tokens["expired"] = token(users["customer"], expired=True)
tokens["invalid"] = "not-a-valid-token"
path = Path(os.environ["FIXNEAR_PHASE6_TOKEN_FILE"])
path.write_text(json.dumps(tokens))
path.chmod(0o600)
