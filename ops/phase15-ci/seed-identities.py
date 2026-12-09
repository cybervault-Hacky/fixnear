"""CI-only synthetic identities on the disposable migrated test database.

Never reads external accounts or writes credentials inside the checkout.
"""

import json
import os
import time
from pathlib import Path

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Role, Service
from tests.test_booking_management import _add_technician_eligibility, _create_user


def main() -> None:
    root = Path(os.environ["PHASE15_CI_TEMP"])
    if not root.is_dir() or root.is_symlink() or not str(root).startswith("/tmp/"):
        raise RuntimeError("CI credentials require a private /tmp directory")
    url = os.environ["DATABASE_URL"]
    if "fixnear_test_phase15" not in url or "host=/tmp/" not in url:
        raise RuntimeError("Refusing non-disposable database")
    issuer = "https://localhost:3444/auth/v1"
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = key.public_key()
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(public))
    jwk.update({"kid": "phase15-local-ci", "alg": "RS256", "use": "sig"})
    engine = create_engine(url)
    with Session(engine, expire_on_commit=False) as session:
        for name in ("customer", "technician", "admin"):
            if session.get(Role, name) is None:
                session.add(Role(code=name, description=f"Synthetic {name}"))
        session.commit()
        # Alembic's real catalog seed already contains ac-repair. Do not
        # recreate fixture categories on a migrated PostgreSQL database.
        service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
        if service is None:
            raise RuntimeError("Migrated service catalog is missing ac-repair")
        roles = {
            "phase8_customer": ("customer",),
            "phase8_other": ("customer",),
            "phase8_tech_a": ("technician",),
            "admin": ("admin",),
        }
        users = {}
        for label, codes in roles.items():
            user = _create_user(
                session, codes, display_name=f"Synthetic {label}",
                verification_status="approved" if codes == ("technician",) else "not_submitted",
            )
            user.auth_issuer = issuer
            users[label] = str(user.auth_subject)
            if codes == ("technician",):
                _add_technician_eligibility(session, user, service)
        session.commit()
    engine.dispose()
    now = int(time.time())
    tokens = {
        label: jwt.encode(
            {"sub": subject, "iss": issuer, "aud": "authenticated", "iat": now,
             "exp": now + 3600, "session_id": subject},
            key, algorithm="RS256", headers={"kid": "phase15-local-ci"},
        )
        for label, subject in users.items()
    }
    for name, content in (
        ("tokens.json", tokens),
        ("identity.json", {"jwk": jwk, "users": users, "issuer": issuer}),
    ):
        path = root / name
        path.write_text(json.dumps(content), encoding="utf-8")
        path.chmod(0o600)
    print("Created four signed synthetic identities in private runner directory.")


if __name__ == "__main__":
    main()
