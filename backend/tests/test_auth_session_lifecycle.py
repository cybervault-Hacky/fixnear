"""Durable logout replay prevention with genuinely signed isolated JWTs."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth import dependencies
from app.auth.dependencies import get_current_identity
from app.auth.tokens import InvalidAccessToken
from app.db.session import get_db_session
from app.main import app
from app.models import AuthSessionRevocation
from tests.test_access_token_verification import (
    issue_token,
    make_verifier,
    signing_keys,
)
from tests.test_account_authorization import authorization_database, create_user

__all__ = ["authorization_database", "signing_keys"]


@pytest.mark.parametrize(
    "roles", [("customer",), ("technician",), ("customer", "technician"), ("admin",)]
)
def test_real_signed_logout_blocks_replay_and_refresh(
    authorization_database, signing_keys, monkeypatch, roles
):
    session = authorization_database
    user = create_user(session, role_codes=roles)
    private, public = signing_keys
    monkeypatch.setattr(
        dependencies, "get_access_token_verifier", lambda: make_verifier(public)
    )
    app.dependency_overrides[get_db_session] = lambda: session
    sid = str(uuid4())
    token = issue_token(private, sub=str(user.auth_subject), session_id=sid)
    headers = {"Authorization": f"Bearer {token}"}
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
            assert (
                client.post("/api/v1/auth/logout", headers=headers).status_code == 204
            )
            assert (
                client.post("/api/v1/auth/logout", headers=headers).status_code == 204
            )
            assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
            # A rotated JWT in the same provider session cannot regain access.
            rotated = issue_token(
                private,
                sub=str(user.auth_subject),
                session_id=sid,
                exp=int(datetime.now(UTC).timestamp()) + 700,
            )
            assert (
                client.get(
                    "/api/v1/auth/me", headers={"Authorization": f"Bearer {rotated}"}
                ).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/v1/auth/provision/customer",
                    headers=headers,
                    json={"display_name": "Replay"},
                ).status_code
                == 401
            )
            fresh = issue_token(
                private, sub=str(user.auth_subject), session_id=str(uuid4())
            )
            assert (
                client.get(
                    "/api/v1/auth/me", headers={"Authorization": f"Bearer {fresh}"}
                ).status_code
                == 200
            )
            rows = session.scalars(select(AuthSessionRevocation)).all()
            assert len(rows) == 1
            assert len(rows[0].session_key) == 64
            assert token not in rows[0].session_key and sid not in rows[0].session_key
    finally:
        app.dependency_overrides.clear()


def test_legacy_exact_token_logout_and_cross_account_isolation(
    authorization_database, signing_keys, monkeypatch
):
    session = authorization_database
    a = create_user(session, role_codes=("customer",), customer_name="Local A")
    b = create_user(session, role_codes=("customer",), customer_name="Local B")
    private, public = signing_keys
    monkeypatch.setattr(
        dependencies, "get_access_token_verifier", lambda: make_verifier(public)
    )
    app.dependency_overrides[get_db_session] = lambda: session
    a_token = issue_token(private, sub=str(a.auth_subject))
    b_token = issue_token(private, sub=str(b.auth_subject))
    try:
        with TestClient(app) as client:
            assert (
                client.post(
                    "/api/v1/auth/logout",
                    headers={"Authorization": f"Bearer {a_token}"},
                ).status_code
                == 204
            )
            assert (
                client.get(
                    "/api/v1/auth/me", headers={"Authorization": f"Bearer {a_token}"}
                ).status_code
                == 401
            )
            assert (
                client.get(
                    "/api/v1/auth/me", headers={"Authorization": f"Bearer {b_token}"}
                ).status_code
                == 200
            )
            assert client.post("/api/v1/auth/logout").status_code == 401
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("claim", ["not-a-uuid", 123, True, ""])
def test_bad_signed_session_reference_rejected(signing_keys, claim):
    private, public = signing_keys
    with pytest.raises(InvalidAccessToken):
        make_verifier(public).verify(issue_token(private, session_id=claim))


def test_anonymous_provider_identity_cannot_provision(signing_keys):
    private, public = signing_keys
    with pytest.raises(InvalidAccessToken):
        make_verifier(public).verify(issue_token(private, is_anonymous=True))


def test_test_identity_without_session_reference_cannot_fake_logout(
    authorization_database,
):
    from tests.test_account_authorization import identity_for

    app.dependency_overrides[get_current_identity] = lambda: identity_for(uuid4())
    app.dependency_overrides[get_db_session] = lambda: authorization_database
    try:
        with TestClient(app) as client:
            assert client.post("/api/v1/auth/logout").status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_revocation_store_failure_never_confirms_logout(
    authorization_database, signing_keys, monkeypatch
):
    from sqlalchemy import event

    private, public = signing_keys
    monkeypatch.setattr(
        dependencies, "get_access_token_verifier", lambda: make_verifier(public)
    )
    session = authorization_database
    app.dependency_overrides[get_db_session] = lambda: session
    token = issue_token(private, session_id=str(uuid4()))

    def fail(*_args):
        raise RuntimeError("isolated revocation store unavailable")

    event.listen(session.bind, "before_cursor_execute", fail)
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            result = client.post(
                "/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"}
            )
            assert result.status_code == 500
            assert token not in result.text
    finally:
        event.remove(session.bind, "before_cursor_execute", fail)
        app.dependency_overrides.clear()
