"""Explicit account availability signal, never location or guaranteed capacity."""

from datetime import datetime
from uuid import UUID
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class TechnicianPresence(Base):
    __tablename__ = "technician_presence"
    __table_args__ = (
        CheckConstraint("state IN ('online', 'offline')", name="ck_presence_state"),
        CheckConstraint(
            "(state = 'online' AND expires_at IS NOT NULL) OR (state = 'offline' AND expires_at IS NULL)",
            name="ck_presence_expiry",
        ),
        Index("ix_presence_expiry", "expires_at"),
    )
    technician_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("technician_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    state: Mapped[str] = mapped_column(String(8), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
