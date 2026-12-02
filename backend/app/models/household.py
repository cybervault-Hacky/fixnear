"""One optional owner-managed household profile; never public or technician-facing."""

from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    Uuid,
    JSON,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class HouseholdProfile(Base):
    __tablename__ = "household_profiles"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_household_name_nonempty"),
    )
    customer_user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("customer_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class WarrantyRevision(Base):
    """Immutable previous customer-entered terms, kept private to owner/admin."""

    __tablename__ = "warranty_revisions"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    warranty_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("warranty_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("app_users.id", ondelete="SET NULL")
    )
    previous_values: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
