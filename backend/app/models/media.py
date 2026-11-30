"""Shared private-media metadata; existing business tables remain authoritative."""

from datetime import datetime

from sqlalchemy import DateTime, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

LIFECYCLE = "'pending_upload', 'receiving', 'uploaded', 'validated', 'available', 'failed', 'rejected', 'quarantined', 'deleted'"


class PrivateMediaMetadata:
    sanitized_filename: Mapped[str | None] = mapped_column(String(160))
    detected_mime: Mapped[str | None] = mapped_column(String(120))
    file_extension: Mapped[str | None] = mapped_column(String(12))
    checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    source_checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    upload_token_hash: Mapped[str | None] = mapped_column(String(64))
    intent_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scan_status: Mapped[str] = mapped_column(
        String(24), server_default=text("'not_scanned'")
    )
    retention_status: Mapped[str] = mapped_column(
        String(24), server_default=text("'retain'")
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purge_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
