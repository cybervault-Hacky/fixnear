"""Private storage lifecycle, hostile input, ownership and cleanup regression tests."""

import hashlib
import io
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import func, select

from app.core.config import get_settings
from app.main import app
from app.models import ApplianceDocument
from app.models.operations import OperationsAuditEvent
from app.services import private_media as service
from app.services.document_storage import get_document_storage
from app.services.media_providers import LocalObjectStore, MemoryObjectStore
from app.services.media_validation import (
    DeterministicScanner,
    InvalidMedia,
    sanitize_filename,
    validate_media,
)
from tests.test_homepassport import (
    _create_appliance,
    _create_user,
    _create_warranty,
    _set_actor,
)
from tests.test_homepassport import passport_api as passport_api  # noqa: PLC0414 - pytest fixture re-export

PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF"
BASE = "/api/v1/media/documents"


@pytest.fixture
def media_api(passport_api, monkeypatch):
    client, identity, session = passport_api
    settings = get_settings()
    monkeypatch.setattr(
        settings,
        "storage_download_secret",
        __import__("pydantic").SecretStr("test-only-not-a-credential-" * 3),
    )
    monkeypatch.setattr(settings, "storage_cleanup_enabled", True)
    monkeypatch.setattr(settings, "storage_delete_grace_seconds", 0)
    storage = service.SecureMediaStorage(MemoryObjectStore())
    app.dependency_overrides[get_document_storage] = lambda: storage
    app.dependency_overrides[service.get_media_storage] = lambda: storage
    owner = _create_user(session, ("customer",), display_name="Owner")
    _set_actor(identity, owner)
    yield client, identity, session, owner, storage


def intent(client, data=PDF, mime="application/pdf", **extra):
    result = client.post(
        "/api/v1/customer/homepassport/documents/upload-intents",
        json={
            "document_type": "other",
            "original_filename": "invoice.pdf",
            "content_type": mime,
            "size_bytes": len(data),
            **extra,
        },
    )
    assert result.status_code == 201, result.text
    return result.json()


def upload(client, payload, data=PDF):
    return client.put(
        payload["upload_url"].replace("/api/backend", "/api"),
        content=data,
        headers=payload["headers"],
    )


def confirm(client, payload, data=PDF):
    return client.post(
        f"{BASE}/{payload['document_id']}/confirm",
        json={"checksum_sha256": hashlib.sha256(data).hexdigest()},
    )


def available(client, **kwargs):
    payload = intent(client, **kwargs)
    assert upload(client, payload).status_code == 200
    result = confirm(client, payload)
    assert result.status_code == 200, result.text
    return payload


def test_complete_private_lifecycle_and_audit(media_api):
    client, _, session, _, store = media_api
    payload = available(client)
    object_id = payload["document_id"]
    auth = client.post(f"{BASE}/{object_id}/download-authorization")
    assert auth.status_code == 200, auth.text
    grant = auth.json()
    assert "storage_key" not in auth.text and "test-only" not in auth.text
    download = client.get(
        f"{BASE}/{object_id}/content", headers={"X-Download-Token": grant["token"]}
    )
    assert download.status_code == 200 and download.content == PDF
    assert (
        download.headers["content-disposition"] == 'attachment; filename="invoice.pdf"'
    )
    assert download.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in download.headers["cache-control"]
    assert "sandbox" in download.headers["content-security-policy"]
    assert client.get(f"{BASE}/{object_id}/content").status_code == 404
    assert client.delete(f"{BASE}/{object_id}").status_code == 204
    assert (
        client.get(
            f"{BASE}/{object_id}/content", headers={"X-Download-Token": grant["token"]}
        ).status_code
        == 404
    )
    assert store.store.objects  # Soft deletion cannot discard the object early.
    assert service.cleanup(session, store) == {"purged": 1, "failed": 0}
    assert service.cleanup(session, store) == {"purged": 0, "failed": 0}
    assert not store.store.objects
    actions = set(session.scalars(select(OperationsAuditEvent.action)))
    assert {
        "media.intent_created",
        "media.upload_started",
        "media.uploaded",
        "media.validated",
        "media.available",
        "media.downloaded",
        "media.deleted",
        "media.purged",
    } <= actions


@pytest.mark.parametrize("role", ["customer", "technician", "admin"])
def test_cross_user_access_is_non_disclosing(media_api, role):
    client, identity, session, _, _ = media_api
    payload = available(client)
    other = _create_user(session, (role,), display_name="Other")
    _set_actor(identity, other)
    for object_id in (payload["document_id"], str(uuid4())):
        assert (
            client.post(f"{BASE}/{object_id}/download-authorization").status_code == 404
        )
        assert client.get(f"{BASE}/{object_id}/content").status_code == 404
        assert client.delete(f"{BASE}/{object_id}").status_code == 404
        assert (
            client.post(
                f"{BASE}/{object_id}/confirm", json={"checksum_sha256": "a" * 64}
            ).status_code
            == 404
        )


def test_resource_ownership_and_forbidden_categories(media_api):
    client, identity, session, owner, _ = media_api
    other = _create_user(session, ("customer",), display_name="Other")
    _set_actor(identity, other)
    appliance = _create_appliance(client)
    _set_actor(identity, owner)
    body = {
        "document_type": "other",
        "original_filename": "a.pdf",
        "content_type": "application/pdf",
        "size_bytes": len(PDF),
    }
    assert (
        client.post(
            "/api/v1/customer/homepassport/documents/upload-intents",
            json={**body, "appliance_id": appliance["id"]},
        ).status_code
        == 422
    )
    for extra in (
        {"owner_user_id": str(other.id)},
        {"document_type": "government_id"},
        {"document_type": "verification_document"},
    ):
        assert (
            client.post(
                "/api/v1/customer/homepassport/documents/upload-intents",
                json={**body, **extra},
            ).status_code
            == 422
        )


def test_expired_and_single_use_intents(media_api):
    client, _, session, _, _ = media_api
    payload = intent(client)
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    item.intent_expires_at = service.now() - timedelta(seconds=1)
    session.commit()
    assert upload(client, payload).status_code == 409
    payload = intent(client)
    assert upload(client, payload).status_code == 200
    assert upload(client, payload).status_code == 409
    assert confirm(client, payload).status_code == 200
    assert confirm(client, payload).status_code == 409
    assert upload(client, payload).status_code == 409


def test_wrong_token_and_grant_manipulation(media_api):
    client, _, _, _, _ = media_api
    payload = intent(client)
    forged = {**payload, "headers": {**payload["headers"], "X-Upload-Token": "x" * 43}}
    assert upload(client, forged).status_code == 409
    assert upload(client, payload).status_code == 200
    assert confirm(client, payload).status_code == 200
    grant = client.post(
        f"{BASE}/{payload['document_id']}/download-authorization"
    ).json()
    other = available(client)
    assert (
        client.get(
            f"{BASE}/{other['document_id']}/content",
            headers={"X-Download-Token": grant["token"]},
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"{BASE}/{payload['document_id']}/content",
            headers={"X-Download-Token": grant["token"] + "x"},
        ).status_code
        == 404
    )


def test_download_expiry_and_user_bound_grants(media_api, monkeypatch):
    client, _identity, session, _, _ = media_api
    payload = available(client)
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    grant = client.post(f"{BASE}/{item.id}/download-authorization").json()
    other = _create_user(session, ("customer",), display_name="Other")
    with pytest.raises(HTTPException):
        service.verify_download(grant["token"], other, item, "documents")
    monkeypatch.setattr(
        service,
        "now",
        lambda: (
            __import__("datetime").datetime.now(__import__("datetime").UTC)
            - timedelta(hours=1)
        ),
    )
    expired = client.post(f"{BASE}/{item.id}/download-authorization").json()
    assert (
        client.get(
            f"{BASE}/{item.id}/content", headers={"X-Download-Token": expired["token"]}
        ).status_code
        == 404
    )


@pytest.mark.parametrize(
    ("data", "mime", "expected"),
    [
        (b"MZ" + b"x" * 100, "application/pdf", "rejected"),
        (b"<script>alert(1)</script>", "image/png", "rejected"),
        (PDF, "image/jpeg", "rejected"),
        (b"%PDF-1.4\n/EICAR\n%%EOF", "application/pdf", "quarantined"),
        (b"%PDF-1.4\n/JavaScript (alert(1))\n%%EOF", "application/pdf", "quarantined"),
        (b"%PDF-1.4 no end marker", "application/pdf", "quarantined"),
    ],
)
def test_signature_spoof_executable_and_quarantine(media_api, data, mime, expected):
    client, _, session, _, _ = media_api
    payload = intent(client, data, mime)
    assert upload(client, payload, data).status_code == 422
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    assert item.status == expected
    assert client.post(f"{BASE}/{item.id}/download-authorization").status_code == 404
    assert client.get(f"{BASE}/{item.id}/content").status_code != 200


def test_checksum_mismatch_quarantines(media_api):
    client, _, session, _, _ = media_api
    payload = intent(client)
    assert upload(client, payload).status_code == 200
    assert confirm(client, payload, b"wrong bytes").status_code == 422
    assert (
        session.get(ApplianceDocument, UUID(payload["document_id"])).status
        == "quarantined"
    )


def test_object_tampering_fails_closed(media_api):
    client, _, session, _, storage = media_api
    payload = available(client)
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    grant = client.post(f"{BASE}/{item.id}/download-authorization").json()
    storage.store.objects[item.storage_key] = b"changed"
    assert (
        client.get(
            f"{BASE}/{item.id}/content", headers={"X-Download-Token": grant["token"]}
        ).status_code
        == 404
    )
    assert item.status == "quarantined"


@pytest.mark.parametrize("name", ["../x.pdf", "a\\x.pdf", "..", "x\u0000.pdf"])
def test_path_traversal_rejected(media_api, name):
    client, _, _, _, _ = media_api
    result = client.post(
        "/api/v1/customer/homepassport/documents/upload-intents",
        json={
            "document_type": "other",
            "original_filename": name,
            "content_type": "application/pdf",
            "size_bytes": 10,
        },
    )
    assert result.status_code == 422


def image_bytes(format="JPEG", *, exif=False):
    output = io.BytesIO()
    image = Image.new("RGB", (20, 20), "red")
    metadata = Image.Exif()
    metadata[270] = "private GPS-like metadata"
    image.save(output, format=format, **({"exif": metadata} if exif else {}))
    return output.getvalue()


def test_exif_removed_and_safe_filename(media_api):
    client, _, session, _, storage = media_api
    data = image_bytes(exif=True)
    payload = intent(
        client,
        data,
        "image/jpeg",
        original_filename="bad\r\nContent-Type--name.jpg",
        document_type="photo",
    )
    assert upload(client, payload, data).status_code == 200
    assert confirm(client, payload, data).status_code == 200
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    assert "\r" not in item.sanitized_filename and "\n" not in item.sanitized_filename
    clean = storage.store.retrieve(item.storage_key)
    with Image.open(io.BytesIO(clean)) as image:
        assert not image.getexif() and image.format == "PNG"
    assert b"private GPS" not in clean
    assert item.detected_mime == "image/png" and item.file_extension == "png"
    assert item.checksum_sha256 != item.source_checksum_sha256


@pytest.mark.parametrize(
    "format,mime",
    [("PNG", "image/png"), ("WEBP", "image/webp"), ("JPEG", "image/jpeg")],
)
def test_supported_images_normalize_and_confirm(media_api, format, mime):
    client, _, _, _, _ = media_api
    data = image_bytes(format)
    payload = intent(client, data, mime)
    assert upload(client, payload, data).status_code == 200
    result = confirm(client, payload, data)
    assert result.status_code == 200, result.text


def test_size_limits_and_interrupted_upload(media_api, monkeypatch):
    client, _, session, _, storage = media_api
    payload = intent(client)
    assert upload(client, payload, PDF + b"large").status_code == 422
    payload = intent(client)
    assert upload(client, payload, PDF[:-5]).status_code == 422
    monkeypatch.setattr(get_settings(), "storage_max_bytes", 5)
    result = client.post(
        "/api/v1/customer/homepassport/documents/upload-intents",
        json={
            "document_type": "other",
            "original_filename": "x.pdf",
            "content_type": "application/pdf",
            "size_bytes": 6,
        },
    )
    assert result.status_code == 422
    assert service.cleanup(session, storage)["purged"] == 2


def test_image_dimension_limit(media_api, monkeypatch):
    monkeypatch.setattr(get_settings(), "storage_max_image_dimension", 10)
    with pytest.raises(InvalidMedia):
        validate_media(
            image_bytes(), "image/jpeg", get_settings(), DeterministicScanner()
        )


@pytest.mark.parametrize("adapter", ["memory", "local"])
def test_private_adapter_duplicate_not_found_delete_and_traversal(tmp_path, adapter):
    store = (
        LocalObjectStore(tmp_path / "private")
        if adapter == "local"
        else MemoryObjectStore()
    )
    key = uuid4().hex
    store.store(key, PDF)
    assert store.inspect(key).checksum == hashlib.sha256(PDF).hexdigest()
    with pytest.raises(FileExistsError):
        store.store(key, PDF)
    with pytest.raises(ValueError):
        store.retrieve("../private")
    store.quarantine(key)
    with pytest.raises(FileNotFoundError):
        store.retrieve(key)
    store.delete_object(storage_key=key)
    store.delete_object(storage_key=key)
    with pytest.raises(FileNotFoundError):
        store.retrieve(key)


def test_local_symlink_protection(tmp_path):
    root = tmp_path / "private"
    store = LocalObjectStore(root)
    target = tmp_path / "unrelated"
    target.write_bytes(b"private")
    key = uuid4().hex
    (root / key).symlink_to(target)
    with pytest.raises(OSError):
        store.retrieve(key)
    with pytest.raises(FileExistsError):
        store.store(key, PDF)
    store.delete_object(storage_key=key)
    assert target.read_bytes() == b"private"
    assert root.stat().st_mode & 0o777 == 0o700


def test_provider_failure_recovery_and_no_leakage(media_api, monkeypatch):
    client, _, session, _, storage = media_api
    payload = intent(client)

    def fail(*args, **kwargs):
        raise OSError("secret-provider-path")

    monkeypatch.setattr(storage.store, "store", fail)
    result = upload(client, payload)
    assert result.status_code == 503 and "secret-provider" not in result.text
    assert upload(client, payload).status_code == 409
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    assert item.status == "receiving"
    item.intent_expires_at = service.now() - timedelta(seconds=1)
    session.commit()
    assert service.cleanup(session, storage)["purged"] == 1


def test_cleanup_failure_is_recoverable(media_api, monkeypatch):
    client, _, session, _, storage = media_api
    payload = available(client)
    client.delete(f"{BASE}/{payload['document_id']}")
    delete = storage.store.delete_object

    def fail(**kwargs):
        raise OSError("provider unavailable")

    monkeypatch.setattr(storage.store, "delete_object", fail)
    assert service.cleanup(session, storage) == {"purged": 0, "failed": 1}
    assert (
        session.get(ApplianceDocument, UUID(payload["document_id"])).retention_status
        == "pending_purge"
    )
    monkeypatch.setattr(storage.store, "delete_object", delete)
    assert service.cleanup(session, storage)["purged"] == 1


def test_confirmation_transaction_rollback(media_api, monkeypatch):
    client, _, session, _, _ = media_api
    payload = intent(client)
    upload(client, payload)
    before = session.scalar(select(func.count()).select_from(OperationsAuditEvent))
    commit = session.commit

    def fail():
        raise RuntimeError("forced transaction failure")

    monkeypatch.setattr(session, "commit", fail)
    assert confirm(client, payload).status_code == 500
    monkeypatch.setattr(session, "commit", commit)
    session.expire_all()
    assert (
        session.get(ApplianceDocument, UUID(payload["document_id"])).status
        == "uploaded"
    )
    assert (
        session.scalar(select(func.count()).select_from(OperationsAuditEvent)) == before
    )
    assert confirm(client, payload).status_code == 200


def test_active_claim_retention_and_admin_evidence(media_api):
    client, identity, session, owner, _ = media_api
    appliance = _create_appliance(client)
    warranty = _create_warranty(client, appliance["id"])
    claim = client.post(
        f"/api/v1/customer/homepassport/warranties/{warranty['id']}/claims",
        json={
            "issue_description": "Repeated compressor failure under warranty.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    ).json()
    payload = available(client, claim_id=claim["id"])
    object_id = payload["document_id"]
    assert client.delete(f"{BASE}/{object_id}").status_code == 409
    admin = _create_user(session, ("admin",), display_name="Admin")
    _set_actor(identity, admin)
    assert client.post(f"{BASE}/{object_id}/download-authorization").status_code == 200
    assert (
        client.post(
            f"{BASE}/{object_id}/admin-delete", json={"reason": "An operational reason"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"{BASE}/{object_id}/admin-delete", json={"reason": "short"}
        ).status_code
        == 422
    )
    _set_actor(identity, owner)
    assert (
        client.post(
            f"{BASE}/{object_id}/admin-delete", json={"reason": "An operational reason"}
        ).status_code
        == 403
    )


def test_missing_object_and_missing_config(media_api, monkeypatch, tmp_path):
    client, _, _, _, storage = media_api
    payload = intent(client)
    upload(client, payload)
    storage.store.objects.clear()
    assert confirm(client, payload).status_code == 422
    settings = get_settings()
    monkeypatch.setattr(settings, "storage_provider", "s3")
    assert service.configured_storage() is None
    monkeypatch.setattr(settings, "storage_provider", "local")
    monkeypatch.setattr(settings, "storage_local_directory", Path(tmp_path / "local"))
    monkeypatch.setattr(settings, "storage_scanner_mode", "deterministic")
    monkeypatch.setattr(settings, "app_env", "development")
    assert isinstance(service.configured_storage().store, LocalObjectStore)
    monkeypatch.setattr(settings, "app_env", "production")
    assert service.configured_storage() is None
    assert sanitize_filename('..\\bad\r\n".exe', "pdf") == "bad.pdf"


def test_local_adapter_end_to_end_via_authenticated_api(media_api, tmp_path):
    client, _, session, _, storage = media_api
    storage.store = LocalObjectStore(tmp_path / "vault")
    payload = available(client)
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    assert item.storage_provider == "local"
    grant = client.post(f"{BASE}/{item.id}/download-authorization").json()
    assert (
        client.get(
            f"{BASE}/{item.id}/content", headers={"X-Download-Token": grant["token"]}
        ).content
        == PDF
    )
    assert client.delete(f"{BASE}/{item.id}").status_code == 204
    assert service.cleanup(session, storage)["purged"] == 1
    assert list((tmp_path / "vault").iterdir()) == []


def test_configured_pending_intent_limit_and_photo_policy(media_api, monkeypatch):
    client, _, _, _, _ = media_api
    monkeypatch.setattr(get_settings(), "storage_max_pending_intents", 1)
    intent(client)
    request = {
        "document_type": "other",
        "original_filename": "a.pdf",
        "content_type": "application/pdf",
        "size_bytes": len(PDF),
    }
    assert (
        client.post(
            "/api/v1/customer/homepassport/documents/upload-intents", json=request
        ).status_code
        == 429
    )
    assert (
        client.post(
            "/api/v1/customer/homepassport/documents/upload-intents",
            json={**request, "document_type": "photo"},
        ).status_code
        == 422
    )


def test_missing_download_key_disables_local_flow(media_api, monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "storage_provider", "local")
    monkeypatch.setattr(settings, "storage_local_directory", tmp_path)
    monkeypatch.setattr(settings, "storage_scanner_mode", "deterministic")
    monkeypatch.setattr(settings, "storage_download_secret", None)
    assert service.configured_storage() is None


def test_expired_uploaded_object_cannot_confirm_and_is_recovered(media_api):
    client, _, session, _, storage = media_api
    payload = intent(client)
    assert upload(client, payload).status_code == 200
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    item.intent_expires_at = service.now() - timedelta(seconds=1)
    session.commit()
    assert confirm(client, payload).status_code == 409
    assert service.cleanup(session, storage) == {"purged": 1, "failed": 0}
    assert not storage.store.objects


def test_inflight_upload_cannot_be_deleted_or_revived(media_api):
    client, _, session, owner, storage = media_api
    payload = intent(client)
    item = session.get(ApplianceDocument, UUID(payload["document_id"]))
    service.reserve_upload(session, owner, item, payload["headers"]["X-Upload-Token"])
    assert client.delete(f"{BASE}/{item.id}").status_code == 409
    assert (
        client.delete(f"/api/v1/customer/homepassport/documents/{item.id}").status_code
        == 409
    )
    item.intent_expires_at = service.now() - timedelta(seconds=1)
    session.commit()
    assert service.cleanup(session, storage)["purged"] == 1
    assert upload(client, payload).status_code == 409
