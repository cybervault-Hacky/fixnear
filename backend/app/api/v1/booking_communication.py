"""Booking-linked private messaging, recipient acknowledgements and reported evidence.

There is deliberately no phone-number lookup, call simulation or general admin
conversation reader. All participant operations reauthorize under the booking lock,
including idempotent replays. Only current assignment epochs are accessible.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.auth.authorization import get_current_app_user, require_admin_role
from app.db.session import get_db_session
from app.models import (
    AppUser,
    Booking,
    BookingMessage,
    CommunicationReport,
    TechnicianProfile,
    UserRole,
)
from app.api.v1.booking_location_sharing import ACTIVE
from app.services.booking_management import execute_idempotent
from app.services.operations_audit import record_operations_audit
from app.services.marketplace_notifications import notify

router = APIRouter(tags=["booking communication"])
DB = Annotated[Session, Depends(get_db_session)]
Actor = Annotated[AppUser, Depends(get_current_app_user)]
Admin = Annotated[AppUser, Depends(require_admin_role)]
Key = Annotated[UUID, Header(alias="Idempotency-Key")]
Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0, le=100000)]


def utc(value):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Send(Strict):
    epoch: int = Field(ge=1)
    body: str = Field(min_length=1, max_length=2000)

    @field_validator("body")
    @classmethod
    def safe_text(cls, value):
        if any((ord(c) < 32 and c not in "\n\t") or ord(c) == 127 for c in value):
            raise ValueError("Unsupported control characters")
        return value


class Read(Strict):
    message_ids: list[UUID] = Field(min_length=1, max_length=50)


class Report(Strict):
    epoch: int = Field(ge=1)
    category: Literal["harassment", "privacy", "spam", "operational", "other"]
    message_id: UUID | None = None
    note: str = Field(min_length=5, max_length=500)


class ReviewAccess(Strict):
    reason: str = Field(min_length=10, max_length=200)


class Review(Strict):
    state: Literal["restricted", "resolved"]
    reason: str = Field(min_length=10, max_length=500)


def scope(session, actor, booking_id):
    booking = session.scalar(
        select(Booking)
        .where(Booking.id == booking_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    roles = {r.role_code for r in actor.roles}
    if not booking:
        raise HTTPException(404, "Conversation unavailable.")
    owner = "customer" in roles and booking.customer_user_id == actor.id
    tech = "technician" in roles and booking.assigned_technician_user_id == actor.id
    if tech:
        profile = session.get(TechnicianProfile, actor.id)
        tech = bool(profile and profile.verification_status == "approved")
    if not owner and not tech:
        raise HTTPException(404, "Conversation unavailable.")
    return booking


def writable(session, booking):
    if booking.customer_user_id == booking.assigned_technician_user_id:
        return False
    customer_active = session.scalar(
        select(AppUser.id)
        .join(UserRole, UserRole.user_id == AppUser.id)
        .where(
            AppUser.id == booking.customer_user_id,
            AppUser.status == "active",
            UserRole.role_code == "customer",
        )
    )
    if customer_active is None:
        return False
    restricted = session.scalar(
        select(CommunicationReport.id)
        .where(
            CommunicationReport.booking_id == booking.id,
            CommunicationReport.epoch == booking.communication_epoch,
            CommunicationReport.state.in_(["open", "restricted"]),
        )
        .limit(1)
    )
    if restricted:
        return False
    if booking.status not in ACTIVE or not booking.assigned_technician_user_id:
        return False
    eligible = session.scalar(
        select(TechnicianProfile.user_id)
        .join(AppUser, AppUser.id == TechnicianProfile.user_id)
        .join(UserRole, UserRole.user_id == AppUser.id)
        .where(
            TechnicianProfile.user_id == booking.assigned_technician_user_id,
            TechnicianProfile.verification_status == "approved",
            AppUser.status == "active",
            UserRole.role_code == "technician",
        )
    )
    return eligible is not None


def message_view(row, actor):
    expired = utc(row.expires_at) <= datetime.now(UTC) or row.body is None
    return {
        "id": row.id,
        "direction": "sent" if row.sender_user_id == actor.id else "received",
        "body": None if expired else row.body,
        "state": "expired" if expired else ("read" if row.read_at else "stored"),
        "created_at": row.created_at,
        "expires_at": row.expires_at,
        "read_at": row.read_at,
    }


def thread_query(booking):
    return select(BookingMessage).where(
        BookingMessage.booking_id == booking.id,
        BookingMessage.epoch == booking.communication_epoch,
    )


@router.get("/bookings/{booking_id}/communication")
def conversation(
    booking_id: UUID, actor: Actor, session: DB, limit: Limit = 25, offset: Offset = 0
):
    booking = scope(session, actor, booking_id)
    rows = session.scalars(
        thread_query(booking)
        .order_by(BookingMessage.position)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    own_reports = session.scalars(
        select(CommunicationReport)
        .where(
            CommunicationReport.booking_id == booking.id,
            CommunicationReport.epoch == booking.communication_epoch,
            CommunicationReport.reporter_user_id == actor.id,
        )
        .order_by(CommunicationReport.created_at.desc())
        .limit(10)
    ).all()
    return {
        "epoch": booking.communication_epoch,
        "can_send": writable(session, booking),
        "calling": {
            "state": "blocked",
            "reason": "No verified privacy-preserving calling provider is configured. Personal phone numbers are not disclosed.",
        },
        "items": [message_view(r, actor) for r in rows[:limit]],
        "next_offset": offset + limit if len(rows) > limit else None,
        "reports": [
            {"id": r.id, "category": r.category, "state": r.state} for r in own_reports
        ],
    }


@router.post("/bookings/{booking_id}/communication/messages")
def send_message(booking_id: UUID, request: Send, actor: Actor, session: DB, key: Key):
    booking = scope(session, actor, booking_id)
    if request.epoch != booking.communication_epoch:
        raise HTTPException(
            409,
            "Assignment changed. Refresh the conversation before contacting its participant.",
        )
    if not writable(session, booking):
        raise HTTPException(
            409, "Contact is unavailable, read-only or paused for review."
        )

    def mutation():
        recent = session.scalar(
            select(func.count())
            .select_from(BookingMessage)
            .where(
                BookingMessage.sender_user_id == actor.id,
                BookingMessage.booking_id == booking.id,
                BookingMessage.created_at > datetime.now(UTC) - timedelta(minutes=1),
            )
        )
        if recent >= 20:
            raise HTTPException(
                429,
                "Message limit reached. Wait before retrying.",
                headers={"Retry-After": "60"},
            )
        row = BookingMessage(
            booking_id=booking.id,
            epoch=booking.communication_epoch,
            position=(
                session.scalar(
                    select(func.max(BookingMessage.position)).where(
                        BookingMessage.booking_id == booking.id,
                        BookingMessage.epoch == booking.communication_epoch,
                    )
                )
                or 0
            )
            + 1,
            sender_user_id=actor.id,
            recipient_user_id=booking.assigned_technician_user_id
            if actor.id == booking.customer_user_id
            else booking.customer_user_id,
            body=request.body,
            expires_at=datetime.now(UTC) + timedelta(days=30),
        )
        session.add(row)
        session.flush()
        event = record_operations_audit(
            session,
            actor=actor,
            entity_type="booking_communication",
            entity_id=booking.id,
            action="communication.message_stored",
            changed_fields=["message"],
            is_internal=True,
        )
        path = (
            f"/bookings/{booking.id}/communication"
            if row.recipient_user_id == booking.customer_user_id
            else f"/technician/bookings/{booking.id}/communication"
        )
        notify(
            session,
            event,
            row.recipient_user_id,
            title="Booking message available",
            path=path,
        )
        return row.id

    identifier = execute_idempotent(
        session,
        actor=actor,
        operation="communication.send",
        key=key,
        payload={
            "booking_id": str(booking.id),
            "epoch": booking.communication_epoch,
            **request.model_dump(),
        },
        resource_type="booking_message",
        mutation=mutation,
    )
    row = session.get(BookingMessage, identifier)
    if (
        not row
        or row.booking_id != booking.id
        or row.epoch != booking.communication_epoch
    ):
        raise HTTPException(404, "Message unavailable.")
    return message_view(row, actor)


@router.post("/bookings/{booking_id}/communication/read")
def acknowledge(booking_id: UUID, request: Read, actor: Actor, session: DB):
    booking = scope(session, actor, booking_id)
    rows = session.scalars(
        thread_query(booking).where(
            BookingMessage.id.in_(request.message_ids),
            BookingMessage.recipient_user_id == actor.id,
            BookingMessage.sender_user_id != actor.id,
            BookingMessage.expires_at > datetime.now(UTC),
            BookingMessage.body.is_not(None),
        )
    ).all()
    if len(rows) != len(set(request.message_ids)):
        raise HTTPException(404, "Message unavailable.")
    for row in rows:
        if row.read_at is None:
            row.read_at = datetime.now(UTC)
    session.commit()
    return {"acknowledged": len(rows)}


@router.post("/bookings/{booking_id}/communication/reports")
def report_contact(
    booking_id: UUID, request: Report, actor: Actor, session: DB, key: Key
):
    booking = scope(session, actor, booking_id)
    if request.epoch != booking.communication_epoch:
        raise HTTPException(
            409, "Assignment changed. Refresh before reporting this thread."
        )

    def mutation():
        if request.message_id:
            message = session.scalar(
                thread_query(booking).where(BookingMessage.id == request.message_id)
            )
            if (
                not message
                or message.recipient_user_id != actor.id
                or message.sender_user_id == actor.id
            ):
                raise HTTPException(404, "Message unavailable.")
        count = session.scalar(
            select(func.count())
            .select_from(CommunicationReport)
            .where(
                CommunicationReport.reporter_user_id == actor.id,
                CommunicationReport.booking_id == booking.id,
                CommunicationReport.created_at > datetime.now(UTC) - timedelta(days=1),
            )
        )
        if count >= 5:
            raise HTTPException(
                429,
                "Report limit reached. Use the support desk for urgent help.",
                headers={"Retry-After": "86400"},
            )
        row = CommunicationReport(
            booking_id=booking.id,
            epoch=booking.communication_epoch,
            reporter_user_id=actor.id,
            message_id=request.message_id,
            category=request.category,
            note=request.note,
            expires_at=datetime.now(UTC) + timedelta(days=90),
        )
        session.add(row)
        session.flush()
        record_operations_audit(
            session,
            actor=actor,
            entity_type="communication_report",
            entity_id=row.id,
            action="communication.report_created",
            changed_fields=["state", "category"],
            is_internal=True,
        )
        return row.id

    identifier = execute_idempotent(
        session,
        actor=actor,
        operation="communication.report",
        key=key,
        payload={
            "booking_id": str(booking.id),
            "epoch": booking.communication_epoch,
            **request.model_dump(mode="json"),
        },
        resource_type="communication_report",
        mutation=mutation,
    )
    row = session.get(CommunicationReport, identifier)
    return {
        "id": identifier,
        "status": row.state,
        "contact": "available" if writable(session, booking) else "paused_or_read_only",
    }


@router.get("/admin/communication-reports")
def report_queue(actor: Admin, session: DB, limit: Limit = 25, offset: Offset = 0):
    rows = session.scalars(
        select(CommunicationReport)
        .order_by(CommunicationReport.created_at.desc(), CommunicationReport.id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    return {
        "items": [
            {
                "id": r.id,
                "booking_id": r.booking_id,
                "category": r.category,
                "state": r.state,
                "created_at": r.created_at,
            }
            for r in rows[:limit]
        ],
        "next_offset": offset + limit if len(rows) > limit else None,
    }


def case(session, identifier):
    row = session.scalar(
        select(CommunicationReport)
        .where(CommunicationReport.id == identifier)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not row:
        raise HTTPException(404, "Report unavailable.")
    return row


@router.post("/admin/communication-reports/{report_id}/evidence")
def report_evidence(report_id: UUID, request: ReviewAccess, actor: Admin, session: DB):
    row = case(session, report_id)
    record_operations_audit(
        session,
        actor=actor,
        entity_type="communication_report",
        entity_id=row.id,
        action="communication.evidence_accessed",
        changed_fields=["reported_evidence"],
        note=request.reason,
        is_internal=True,
    )
    # Explicit admin operational reasons are internal audit records; private
    # message/report text is never copied to the audit or URL.
    message = session.get(BookingMessage, row.message_id) if row.message_id else None
    expired = utc(row.expires_at) <= datetime.now(UTC)
    result = {
        "id": row.id,
        "booking_id": row.booking_id,
        "category": row.category,
        "state": row.state,
        "note": None if expired else row.note,
        "review_reason": None if expired else row.review_reason,
        "reported_message": message_view(message, actor) if message else None,
    }
    session.commit()
    return result


@router.post("/admin/communication-reports/{report_id}/review")
def review_contact(
    report_id: UUID, request: Review, actor: Admin, session: DB, key: Key
):
    # Booking-first lock order matches participant writes and retention.
    initial = session.get(CommunicationReport, report_id)
    if not initial:
        raise HTTPException(404, "Report unavailable.")
    session.scalar(
        select(Booking).where(Booking.id == initial.booking_id).with_for_update()
    )

    def mutation():
        row = case(session, report_id)
        row.state = request.state
        row.review_reason = request.reason
        row.reviewed_by_user_id = actor.id
        row.reviewed_at = datetime.now(UTC)
        record_operations_audit(
            session,
            actor=actor,
            entity_type="communication_report",
            entity_id=row.id,
            action="communication.report_reviewed",
            changed_fields=["state", "review_reason"],
            note=request.reason,
            is_internal=True,
        )
        return row.id

    identifier = execute_idempotent(
        session,
        actor=actor,
        operation="communication.review",
        key=key,
        payload={"report_id": str(report_id), **request.model_dump()},
        resource_type="communication_report",
        mutation=mutation,
    )
    row = session.get(CommunicationReport, identifier)
    return {"id": row.id, "state": row.state, "reviewed_at": row.reviewed_at}
