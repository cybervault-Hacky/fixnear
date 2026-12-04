"""Existing booking attachment records use the same private lifecycle."""

import hashlib
from uuid import UUID

import pytest

from app.core.config import get_settings
from app.main import app
from app.models import Booking
from app.services.booking_storage import get_booking_attachment_storage
from app.services.private_media import (
    MemoryObjectStore,
    SecureMediaStorage,
    get_media_storage,
)
from tests.test_booking_management import (
    _create_booking,
    _create_user,
    _seed_catalog,
    _set_actor,
)
from tests.test_booking_management import booking_api as booking_api  # noqa: PLC0414

PDF = b"%PDF-1.4\n<< /Type /Catalog >>\n%%EOF"


@pytest.mark.parametrize(
    "viewer",
    [
        "assigned",
        "pre_acceptance",
        "other_technician",
        "other_customer",
        "admin",
        "revoked",
    ],
)
def test_booking_attachment_lifecycle_relationships_and_retention(
    booking_api, monkeypatch, viewer
):
    from pydantic import SecretStr

    client, identity, session = booking_api
    monkeypatch.setattr(
        get_settings(),
        "storage_download_secret",
        SecretStr("test-only-signing-value-not-real-" * 2),
    )
    storage = SecureMediaStorage(MemoryObjectStore())
    app.dependency_overrides[get_booking_attachment_storage] = lambda: storage
    app.dependency_overrides[get_media_storage] = lambda: storage
    _seed_catalog(session)
    customer = _create_user(session, ("customer",), display_name="Owner")
    tech = _create_user(
        session,
        ("technician",),
        display_name="Assigned",
        verification_status="approved",
    )
    _set_actor(identity, customer)
    booking_response = _create_booking(client)
    assert booking_response.status_code == 201, booking_response.text
    booking_id = booking_response.json()["id"]
    booking = session.get(Booking, UUID(booking_id))
    booking.assigned_technician_user_id = tech.id
    booking.status = "assigned" if viewer == "pre_acceptance" else "accepted"
    session.commit()
    response = client.post(
        f"/api/v1/customer/bookings/{booking_id}/attachments/upload-intents",
        json={
            "original_filename": "evidence.pdf",
            "content_type": "application/pdf",
            "size_bytes": len(PDF),
        },
    )
    assert response.status_code == 201, response.text
    intent = response.json()
    object_id = intent["attachment_id"]
    url = intent["upload_url"].replace("/api/backend", "/api")
    assert client.put(url, content=PDF, headers=intent["headers"]).status_code == 200
    assert (
        client.post(
            f"/api/v1/media/attachments/{object_id}/confirm",
            json={
                "checksum_sha256": hashlib.sha256(PDF).hexdigest(),
            },
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/media/attachments/{object_id}").status_code == 409
    if viewer in {"assigned", "pre_acceptance", "revoked"}:
        user = tech
        if viewer == "revoked":
            tech.technician_profile.verification_status = "rejected"
            session.commit()
    else:
        user = _create_user(
            session,
            (
                "admin"
                if viewer == "admin"
                else "technician"
                if viewer == "other_technician"
                else "customer",
            ),
            display_name="Other",
            verification_status="approved",
        )
    _set_actor(identity, user)
    permitted = viewer in {"assigned", "admin"}
    listing = client.get(f"/api/v1/media/bookings/{booking_id}/attachments")
    assert listing.status_code == (200 if permitted else 404), listing.text
    grant = client.post(f"/api/v1/media/attachments/{object_id}/download-authorization")
    assert grant.status_code == (200 if permitted else 404), grant.text
    if permitted:
        assert (
            client.get(url, headers={"X-Download-Token": grant.json()["token"]}).content
            == PDF
        )
    assert client.delete(f"/api/v1/media/attachments/{object_id}").status_code == 404
