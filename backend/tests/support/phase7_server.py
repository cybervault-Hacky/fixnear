"""Isolated Phase 7 browser harness; never a production application entry point.

Reuses Phase 6's explicit test/database guards, real signed JWT verifier and seed.
Only adds a dedicated applicant so earlier regression fixtures stay untouched.
"""

import json

from sqlalchemy.orm import Session

from tests.support.phase6_server import app as app, engine, path, token, tokens
from tests.test_account_authorization import create_user

with Session(engine, expire_on_commit=False) as session:
    applicant = create_user(
        session, role_codes=('technician',), technician_name='Phase7 Isolated Applicant'
    )
    tokens['phase7_applicant'] = token(applicant.auth_subject)
path.write_text(json.dumps(tokens))
path.chmod(0o600)
