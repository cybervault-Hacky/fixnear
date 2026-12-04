"""Authenticated private development uploads; no external upload destinations."""

import hashlib
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth.authorization import get_current_app_user, require_admin_role
from app.core.config import get_settings
from app.db.session import get_db_session
from app.models import (
    Appliance,
    ApplianceDocument,
    AppUser,
    Booking,
    BookingAttachment,
    TechnicianProfile,
)
from app.services import private_media as service
from app.services.media_validation import (
    DeterministicScanner,
    InvalidMedia,
    SuspiciousMedia,
    sanitize_filename,
    validate_media,
)

router = APIRouter(prefix="/media", tags=["private media"])
Database = Annotated[Session, Depends(get_db_session)]
Actor = Annotated[AppUser, Depends(get_current_app_user)]
Storage = Annotated[
    service.SecureMediaStorage | None, Depends(service.get_media_storage)
]


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    checksum_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class Deletion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=10, max_length=500)


@router.put("/{kind}/{object_id}/content")
async def upload(
    kind: service.Kind,
    object_id: UUID,
    request: Request,
    actor: Actor,
    session: Database,
    storage: Storage,
    x_upload_token: Annotated[str, Header(min_length=40, max_length=128)],
):
    item = service.authorize(session, actor, kind, object_id, write=True)
    store = service.require_store(storage, item)
    service.reserve_upload(session, actor, item, x_upload_token)
    settings = get_settings()
    data = bytearray()
    try:
        async for chunk in request.stream():
            if len(data) + len(chunk) > min(
                settings.storage_max_bytes, item.size_bytes
            ):
                raise InvalidMedia("File exceeds the intended size.")
            data.extend(chunk)
        if len(data) != item.size_bytes:
            raise InvalidMedia("File size does not match the upload intent.")
        source_checksum = hashlib.sha256(data).hexdigest()
        validated = await run_in_threadpool(
            validate_media,
            bytes(data),
            item.content_type,
            settings,
            DeterministicScanner(),
        )
        await run_in_threadpool(store.store, item.storage_key, validated.data)
        model = type(item)
        finalized = session.execute(
            update(model)
            .where(
                model.id == item.id,
                model.status == "receiving",
                model.intent_expires_at > service.now(),
            )
            .values(status="uploaded")
            .execution_options(synchronize_session=False)
        )
        if finalized.rowcount != 1:
            session.refresh(item)
            raise InvalidMedia(
                "Upload expired or was interrupted. Create a new intent."
            )
        item.detected_mime = validated.mime
        item.file_extension = validated.extension
        item.sanitized_filename = sanitize_filename(
            item.original_filename, validated.extension
        )
        item.source_checksum_sha256 = source_checksum
        item.checksum_sha256 = validated.checksum
        item.size_bytes = len(validated.data)
        item.scan_status = "test_clean"
        item.status = "uploaded"
        service.audit(session, actor, item, "uploaded")
        session.commit()
    except SuspiciousMedia:
        # No suspicious byte is made available. Quarantine is durable metadata plus
        # a provider deny marker. Contents are discarded, not retained unnecessarily.
        item.status, item.scan_status = "quarantined", "suspicious"
        item.retention_status = "review"
        service.audit(session, actor, item, "quarantined")
        session.commit()
        try:
            store.quarantine(item.storage_key)
        except (OSError, ValueError):
            pass  # DB state still denies every download, independently of marker.
        raise service.error(
            422, "File quarantined; choose a safe replacement."
        ) from None
    except InvalidMedia as exc:
        item.status = "rejected"
        item.retention_status = "pending_purge"
        item.purge_after = service.now()
        service.audit(session, actor, item, "rejected")
        session.commit()
        raise service.error(422, str(exc)) from None
    except Exception:  # noqa: BLE001 - provider/client errors must not leak private paths
        # Single-use reservation remains durable if storage/DB/client fails. Cleanup
        # recovers receiving rows. Do not leak filesystem paths/provider exceptions.
        session.rollback()
        raise service.error(
            503, "Upload interrupted. Create a new intent and retry."
        ) from None
    return {"id": item.id, "status": item.status}


@router.post("/{kind}/{object_id}/confirm")
def confirm(
    kind: service.Kind,
    object_id: UUID,
    body: Confirmation,
    actor: Actor,
    session: Database,
    storage: Storage,
):
    item = service.authorize(session, actor, kind, object_id, write=True)
    store = service.require_store(storage, item)
    model = type(item)
    # Row lock serializes confirmation/deletion on PostgreSQL. All object writes
    # are exclusive even if a caller races on SQLite.
    session.scalar(select(model).where(model.id == item.id).with_for_update())
    if (
        item.status != "uploaded"
        or item.intent_expires_at is None
        or service.aware(item.intent_expires_at) <= service.now()
    ):
        raise service.error(409, "File is not awaiting confirmation.")
    try:
        raw = store.retrieve(item.storage_key)
        if (
            body.checksum_sha256 != item.source_checksum_sha256
            or hashlib.sha256(raw).hexdigest() != item.checksum_sha256
            or len(raw) != item.size_bytes
        ):
            raise SuspiciousMedia("Checksum mismatch")
        validated = validate_media(
            raw, item.detected_mime, get_settings(), DeterministicScanner()
        )
        if validated.checksum != item.checksum_sha256:
            raise SuspiciousMedia("Object changed after validation")
    except (InvalidMedia, OSError, ValueError):
        item.status = "quarantined"
        item.scan_status = "suspicious"
        item.retention_status = "review"
        service.audit(session, actor, item, "quarantined")
        session.commit()
        raise service.error(
            422, "File could not be confirmed and is quarantined."
        ) from None
    item.status = "validated"
    service.audit(session, actor, item, "validated")
    session.flush()
    item.status = "available"
    if (
        isinstance(item, ApplianceDocument)
        and item.document_type == "photo"
        and item.appliance_id
    ):
        appliance = session.get(Appliance, item.appliance_id)
        appliance.photo_storage_key = item.storage_key
    service.audit(session, actor, item, "available")
    session.commit()
    return {"id": item.id, "status": item.status}


@router.post("/{kind}/{object_id}/download-authorization")
def authorize_download(
    kind: service.Kind,
    object_id: UUID,
    actor: Actor,
    session: Database,
    storage: Storage,
):
    item = service.authorize(session, actor, kind, object_id)
    service.require_store(storage, item)
    return service.issue_download(session, actor, item, kind)


@router.get("/{kind}/{object_id}/content")
def download(
    kind: service.Kind,
    object_id: UUID,
    actor: Actor,
    session: Database,
    storage: Storage,
    x_download_token: Annotated[str, Header(max_length=2048)] = "",
):
    item = service.authorize(session, actor, kind, object_id)
    if item.status != "available":
        raise service.error(404, "File not found.")
    service.verify_download(x_download_token, actor, item, kind)
    store = service.require_store(storage, item)
    try:
        data = store.retrieve(item.storage_key)
    except (OSError, ValueError):
        raise service.error(404, "File not found.") from None
    if hashlib.sha256(data).hexdigest() != item.checksum_sha256:
        item.status = "quarantined"
        item.retention_status = "review"
        service.audit(session, actor, item, "integrity_failed")
        session.commit()
        raise service.error(404, "File not found.")
    service.audit(session, actor, item, "downloaded")
    session.commit()
    return Response(
        data,
        media_type=item.detected_mime,
        headers={
            "Content-Disposition": f'attachment; filename="{sanitize_filename(item.sanitized_filename or "document", item.file_extension or "bin")}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'",
            "Referrer-Policy": "no-referrer",
        },
    )


@router.delete("/{kind}/{object_id}", status_code=204)
def delete(kind: service.Kind, object_id: UUID, actor: Actor, session: Database):
    item = service.authorize(session, actor, kind, object_id, write=True)
    service.soft_delete(session, actor, item)
    session.commit()
    return Response(status_code=204)


@router.post("/{kind}/{object_id}/admin-delete", status_code=204)
def admin_delete(
    kind: service.Kind,
    object_id: UUID,
    body: Deletion,
    actor: Annotated[AppUser, Depends(require_admin_role)],
    session: Database,
):
    # Admin can delete only evidence already accessible under admin inspection rules.
    item = service.authorize(session, actor, kind, object_id)
    service.soft_delete(session, actor, item, body.reason)
    session.commit()
    return Response(status_code=204)


@router.get("/bookings/{booking_id}/attachments")
def attachments(booking_id: UUID, actor: Actor, session: Database):
    booking = session.get(Booking, booking_id)
    roles = {role.role_code for role in actor.roles}
    profile = (
        session.get(TechnicianProfile, actor.id) if "technician" in roles else None
    )
    if not booking or not (
        ("customer" in roles and booking.customer_user_id == actor.id)
        or (
            "technician" in roles
            and booking.assigned_technician_user_id == actor.id
            and booking.status in service.BOOKING_MEDIA_STATUSES
            and profile
            and profile.verification_status == "approved"
        )
        or "admin" in roles
    ):
        raise service.error(404, "Booking not found.")
    items = session.scalars(
        select(BookingAttachment)
        .where(
            BookingAttachment.booking_id == booking_id,
            BookingAttachment.status != "deleted",
        )
        .order_by(BookingAttachment.created_at.desc())
        .limit(100)
    ).all()
    return {
        "items": [
            {
                "id": item.id,
                "original_filename": item.original_filename,
                "size_bytes": item.size_bytes,
                "status": item.status,
            }
            for item in items
        ],
        "upload_available": service.configured_storage() is not None,
    }
