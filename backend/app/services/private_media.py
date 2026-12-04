"""Business authorization, intent lifecycle, download grants and recoverable cleanup."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import jwt
from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    ApplianceDocument,
    AppUser,
    Booking,
    BookingAttachment,
    WarrantyClaim,
)
from app.models.operations import OperationsAuditEvent
from app.services.media_providers import (
    LocalObjectStore,
    MemoryObjectStore,
    PrivateObjectStore,
    new_object_key,
)
from app.services.media_validation import DeterministicScanner, sanitize_filename

Kind = Literal["documents", "attachments"]
Media = ApplianceDocument | BookingAttachment


def now() -> datetime:
    return datetime.now(UTC)


def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def error(code: int, message: str) -> HTTPException:
    return HTTPException(
        code, detail={"code": "private_media_error", "message": message}
    )


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def audit(
    session: Session,
    actor: AppUser | None,
    item: Media,
    action: str,
    reason: str | None = None,
):
    session.add(
        OperationsAuditEvent(
            actor_user_id=actor.id if actor else None,
            entity_type=item.__tablename__,
            entity_id=item.id,
            action=f"media.{action}",
            changed_fields=[],
            note=reason,
            is_internal=True,
        )
    )


BOOKING_MEDIA_STATUSES = {
    "accepted",
    "preparing",
    "inspection_pending",
    "quote_pending",
    "quote_rejected",
    "approved",
    "in_progress",
    "completed",
}


def authorize(
    session: Session,
    actor: AppUser,
    kind: Kind,
    object_id: UUID,
    *,
    write: bool = False,
) -> Media:
    model = ApplianceDocument if kind == "documents" else BookingAttachment
    item = session.scalar(
        select(model)
        .where(model.id == object_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if item is None or item.status == "deleted":
        raise error(404, "File not found.")
    roles = {role.role_code for role in actor.roles}
    booking = session.get(Booking, item.booking_id) if kind == "attachments" else None
    owner = (
        item.owner_user_id
        if kind == "documents"
        else (booking.customer_user_id if booking else None)
    )
    # Upload authorship is not ownership of the customer's booking. A mixed-role
    # technician must not retain access to old evidence after reassignment.
    allowed = "customer" in roles and owner == actor.id
    if not write and "admin" in roles:
        # Admin document inspection is limited to claim evidence. Booking staff may
        # inspect booking evidence; no generic admin access to personal vaults.
        allowed |= kind == "attachments" or bool(item.claim_id)
    if not write and kind == "attachments" and "technician" in roles:
        booking = session.get(Booking, item.booking_id)
        from app.models import TechnicianProfile

        profile = session.get(TechnicianProfile, actor.id)
        allowed |= bool(
            booking
            and booking.assigned_technician_user_id == actor.id
            and booking.status in BOOKING_MEDIA_STATUSES
            and profile
            and profile.verification_status == "approved"
        )
    if not allowed:
        raise error(404, "File not found.")
    return item


class SecureMediaStorage:
    """Adapter bridge retaining the existing upload-intent dependency contract."""

    def __init__(self, store: PrivateObjectStore):
        self.store = store

    def create_upload_intent(self, *, document_id=None, attachment_id=None, **_kwargs):
        from app.services.document_storage import DocumentUploadIntent

        kind = "documents" if document_id else "attachments"
        object_id = document_id or attachment_id
        token = secrets.token_urlsafe(32)
        return DocumentUploadIntent(
            provider=self.store.provider,
            object_key=new_object_key(),
            upload_url=f"/api/backend/v1/media/{kind}/{object_id}/content",
            headers={
                "Content-Type": "application/octet-stream",
                "X-Upload-Token": token,
            },
            expires_at=now()
            + timedelta(seconds=get_settings().storage_upload_expiry_seconds),
        )

    def delete_object(self, *, storage_key: str):
        self.store.delete_object(storage_key=storage_key)


def configured_storage() -> SecureMediaStorage | None:
    settings = get_settings()
    if (
        settings.app_env not in {"development", "test"}
        or settings.storage_scanner_mode != "deterministic"
    ):
        return None
    if settings.storage_provider == "local":
        if (
            settings.storage_download_secret is None
            or len(settings.storage_download_secret.get_secret_value()) < 32
        ):
            return None
        try:
            return SecureMediaStorage(
                LocalObjectStore(settings.storage_local_directory)
            )
        except (OSError, ValueError):
            return None
    return None


def get_media_storage() -> SecureMediaStorage | None:
    return configured_storage()


def require_store(
    storage: SecureMediaStorage | None, item: Media
) -> PrivateObjectStore:
    if (
        not isinstance(storage, SecureMediaStorage)
        or item.storage_provider != storage.store.provider
    ):
        raise error(503, "Private storage is unavailable.")
    return storage.store


def register_intent(session: Session, actor: AppUser, item: Media, intent) -> None:
    settings = get_settings()
    if (
        item.size_bytes > settings.storage_max_bytes
        or item.content_type not in settings.storage_allowed_mime_types
    ):
        raise error(422, "File type or size is not allowed by storage policy.")
    if getattr(
        item, "document_type", ""
    ) == "photo" and not item.content_type.startswith("image/"):
        raise error(422, "Photos must use a supported image format.")
    model = type(item)
    owner_column = (
        model.owner_user_id
        if isinstance(item, ApplianceDocument)
        else model.uploaded_by_user_id
    )
    outstanding = (
        session.scalar(
            select(func.count())
            .select_from(model)
            .where(
                owner_column == actor.id,
                model.status.in_(["pending_upload", "receiving"]),
                model.intent_expires_at > now(),
            )
        )
        or 0
    )
    if outstanding >= settings.storage_max_pending_intents:
        raise error(
            429, "Too many outstanding upload intents. Wait for expiry before retrying."
        )
    item.intent_expires_at = intent.expires_at
    item.upload_token_hash = digest(intent.headers.get("X-Upload-Token", ""))
    item.sanitized_filename = sanitize_filename(item.original_filename, "pending")
    audit(session, actor, item, "intent_created")


def reserve_upload(session: Session, actor: AppUser, item: Media, token: str):
    if not item.upload_token_hash or not secrets.compare_digest(
        digest(token), item.upload_token_hash
    ):
        raise error(409, "Upload intent is invalid or no longer usable.")
    model = type(item)
    result = session.execute(
        update(model)
        .where(
            model.id == item.id,
            model.status == "pending_upload",
            model.intent_expires_at > now(),
            model.upload_token_hash == digest(token),
        )
        .values(status="receiving", upload_token_hash=None)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        raise error(409, "Upload intent is invalid or no longer usable.")
    audit(session, actor, item, "upload_started")
    # Durable single-use reservation, including interrupted or disconnected uploads.
    # Expired receiving rows are recovered by cleanup; no second PUT is accepted.
    session.commit()
    session.refresh(item)


def issue_download(session: Session, actor: AppUser, item: Media, kind: Kind) -> dict:
    if item.status != "available":
        raise error(404, "File not found.")
    settings = get_settings()
    secret = settings.storage_download_secret
    if secret is None or len(secret.get_secret_value()) < 32:
        raise error(503, "Private download authorization is unavailable.")
    expires = now() + timedelta(seconds=settings.storage_download_expiry_seconds)
    token = jwt.encode(
        {
            "sub": str(actor.id),
            "object": str(item.id),
            "kind": kind,
            "exp": expires,
            "iat": now(),
            "purpose": "private-download",
        },
        secret.get_secret_value(),
        algorithm="HS256",
    )
    audit(session, actor, item, "download_authorized")
    session.commit()
    return {
        "download_path": f"media/{kind}/{item.id}/content",
        "token": token,
        "expires_at": expires,
    }


def verify_download(token: str, actor: AppUser, item: Media, kind: Kind):
    secret = get_settings().storage_download_secret
    try:
        claims = jwt.decode(
            token,
            secret.get_secret_value() if secret else "",
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "object", "kind", "purpose"]},
        )
        if (
            claims["sub"] != str(actor.id)
            or claims["object"] != str(item.id)
            or claims["kind"] != kind
            or claims["purpose"] != "private-download"
        ):
            raise ValueError("Invalid grant")
    except (jwt.PyJWTError, ValueError):
        raise error(404, "File not found.") from None


def protected_reference(session: Session, item: Media) -> bool:
    if isinstance(item, ApplianceDocument) and item.claim_id:
        claim = session.get(WarrantyClaim, item.claim_id)
        if claim and claim.status not in {"closed", "rejected"}:
            return True
    if item.booking_id:
        booking = session.get(Booking, item.booking_id)
        if booking and booking.status not in {"completed", "cancelled"}:
            return True
    return False


def soft_delete(
    session: Session, actor: AppUser, item: Media, reason: str | None = None
):
    if item.status == "receiving":
        raise error(
            409,
            "Upload is in progress. Wait for intent expiry and cleanup before deleting.",
        )
    if protected_reference(session, item):
        raise error(409, "File is retained for an active business record.")
    item.status = "deleted"
    item.deleted_at = now()
    item.retention_status = "pending_purge"
    item.purge_after = now() + timedelta(
        seconds=get_settings().storage_delete_grace_seconds
    )
    item.upload_token_hash = None
    if (
        isinstance(item, ApplianceDocument)
        and item.appliance_id
        and item.document_type == "photo"
    ):
        from app.models import Appliance

        appliance = session.get(Appliance, item.appliance_id)
        if appliance and appliance.photo_storage_key == item.storage_key:
            appliance.photo_storage_key = None
    audit(session, actor, item, "deleted", reason)
    session.flush()


def cleanup(
    session: Session, storage: SecureMediaStorage, *, limit: int = 100
) -> dict[str, int]:
    """Operator-invoked bounded job; idempotent deletes, retry on provider failure.

    No broad provider listing/deletion. Only DB registered keys are touched. Quarantine
    remains retained for operator review; no invented legal retention duration.
    """
    if not get_settings().storage_cleanup_enabled:
        return {"purged": 0, "failed": 0}
    counts = {"purged": 0, "failed": 0}
    for model in (ApplianceDocument, BookingAttachment):
        interrupted = session.scalars(
            select(model)
            .where(
                model.status.in_(["pending_upload", "receiving", "uploaded"]),
                model.intent_expires_at <= now(),
            )
            .limit(limit)
        ).all()
        for item in interrupted:
            item.status = "rejected"
            item.retention_status = "pending_purge"
            item.purge_after = now()
            item.upload_token_hash = None
            audit(session, None, item, "expired")
        session.commit()
        candidates = session.scalars(
            select(model)
            .where(
                model.retention_status == "pending_purge",
                model.purge_after <= now(),
                model.status.in_(["deleted", "rejected"]),
                model.storage_provider == storage.store.provider,
            )
            .limit(limit)
        ).all()
        for item in candidates:
            if protected_reference(session, item):
                continue
            try:
                storage.store.delete_object(storage_key=item.storage_key)
            except (OSError, ValueError):
                counts["failed"] += 1
                continue
            item.retention_status = "purged"
            audit(session, None, item, "purged")
            session.commit()
            counts["purged"] += 1
    return counts


# Explicitly exported test fixtures, not runtime provider modes.
__all__ = ["DeterministicScanner", "MemoryObjectStore", "SecureMediaStorage"]
