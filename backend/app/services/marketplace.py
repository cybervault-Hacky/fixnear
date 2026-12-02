"""Marketplace operations on existing persisted business records; no financial execution."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    Booking,
    RefundReviewRequest,
    Review,
    Service,
    SupportInternalNote,
    SupportTicket,
    SupportTicketEvent,
    TechnicianAvailabilityPreference,
    TechnicianCoverageArea,
    TechnicianProfile,
    TechnicianSkill,
    WarrantyClaim,
)
from app.models.booking_location_sharing import BookingLocationSharing
from app.models.operations import OperationsAuditEvent
from app.models.payment_attempt import SimulatedPaymentAttempt
from app.models.payment_intent import SimulatedPaymentIntent
from app.services import booking_management as bookings
from app.services.marketplace_notifications import notify
from app.services.operations_audit import record_operations_audit


def error(code: int, message: str):
    return HTTPException(code, detail={"code": "marketplace_error", "message": message})


def require_admin(actor: AppUser):
    if actor.status != "active" or not any(r.role_code == "admin" for r in actor.roles):
        raise error(403, "Admin role required.")


def bounds(date_from: date | None, date_to: date | None):
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    start, end = date_from or today - timedelta(days=29), date_to or today
    if end < start or (end - start).days > 366:
        raise error(422, "Select an ordered date range of at most 367 days.")
    zone = ZoneInfo("Asia/Kolkata")
    return datetime.combine(start, time.min, zone).astimezone(UTC), datetime.combine(
        end + timedelta(days=1), time.min, zone
    ).astimezone(UTC)


def booking_filters(*, date_from=None, date_to=None, category_id=None):
    start, end = bounds(date_from, date_to)
    filters = [Booking.created_at >= start, Booking.created_at < end]
    if category_id:
        filters.append(
            Booking.service_id.in_(
                select(Service.id).where(Service.category_id == category_id)
            )
        )
    return filters


def overview(
    session: Session,
    *,
    date_from=None,
    date_to=None,
    category_id=None,
    limit=20,
    offset=0,
):
    filters = booking_filters(
        date_from=date_from, date_to=date_to, category_id=category_id
    )
    ids = select(Booking.id).where(*filters)
    counts = dict(
        session.execute(
            select(Booking.status, func.count())
            .where(*filters)
            .group_by(Booking.status)
        ).all()
    )
    def count(model, *where):
        return session.scalar(select(func.count()).select_from(model).where(*where)) or 0

    rating = session.execute(
        select(func.count(), func.avg(Review.rating)).where(
            Review.booking_id.in_(ids), Review.status == "published"
        )
    ).one()
    activity_filter = OperationsAuditEvent.entity_id.in_(ids) if category_id else True
    start, end = bounds(date_from, date_to)
    activity_filters = [
        OperationsAuditEvent.created_at >= start,
        OperationsAuditEvent.created_at < end,
        activity_filter,
    ]
    events = session.scalars(
        select(OperationsAuditEvent)
        .where(*activity_filters)
        .order_by(
            OperationsAuditEvent.created_at.desc(), OperationsAuditEvent.id.desc()
        )
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "timezone": "Asia/Kolkata",
        "date_from": start,
        "date_to_exclusive": end,
        "metrics": {
            "total_bookings": sum(counts.values()),
            "pending_bookings": counts.get("requested", 0),
            "active_bookings": sum(
                v
                for k, v in counts.items()
                if k not in {"requested", "completed", "cancelled"}
            ),
            "completed_bookings": counts.get("completed", 0),
            "cancelled_bookings": counts.get("cancelled", 0),
            "unassigned_bookings": count(
                Booking,
                *filters,
                Booking.assigned_technician_user_id.is_(None),
                Booking.status.not_in(["completed", "cancelled"]),
            ),
            "technicians_awaiting_approval": count(
                TechnicianProfile,
                TechnicianProfile.verification_status == "pending_review",
            ),
            "approved_active_technicians": session.scalar(
                select(func.count())
                .select_from(TechnicianProfile)
                .join(AppUser, AppUser.id == TechnicianProfile.user_id)
                .where(
                    TechnicianProfile.verification_status == "approved",
                    AppUser.status == "active",
                )
            )
            or 0,
            "open_support_tickets": count(
                SupportTicket,
                SupportTicket.status.not_in(["resolved", "closed"]),
                SupportTicket.booking_id.in_(ids),
            )
            if category_id
            else count(
                SupportTicket, SupportTicket.status.not_in(["resolved", "closed"])
            ),
            "pending_warranty_claims": count(
                WarrantyClaim,
                WarrantyClaim.status.in_(
                    ["submitted", "under_review", "additional_information_requested"]
                ),
            ),
        },
        "quality": {
            "published_review_count": rating[0],
            "average_rating": round(float(rating[1]), 2) if rating[0] >= 3 else None,
            "minimum_rating_sample": 3,
        },
        "scope_note": "Booking and review metrics use booking creation dates in Asia/Kolkata and selected category. Technician/warranty counts are current global queues. Support is current global queue unless category selected; then linked bookings only. Activity uses event creation dates; category filters booking-entity events only. No revenue or automatic performance scores.",
        "activity": [
            {
                "id": e.id,
                "action": e.action,
                "entity_type": e.entity_type,
                "entity_id": e.entity_id,
                "created_at": e.created_at,
                "path": f"/admin/bookings/{e.entity_id}"
                if e.entity_type == "booking"
                else "/admin/audit",
            }
            for e in events
        ],
        "activity_total": count(OperationsAuditEvent, *activity_filters),
        "limit": limit,
        "offset": offset,
    }


def search_bookings(
    session: Session,
    *,
    search=None,
    status=None,
    category_id=None,
    technician_id=None,
    date_from=None,
    date_to=None,
    unassigned=False,
    limit=25,
    offset=0,
):
    filters = booking_filters(
        date_from=date_from, date_to=date_to, category_id=category_id
    )
    if status:
        filters.append(Booking.status == status)
    if technician_id:
        filters.append(Booking.assigned_technician_user_id == technician_id)
    if unassigned:
        filters.append(Booking.assigned_technician_user_id.is_(None))
    if search:
        term = (
            "%"
            + search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            + "%"
        )
        matches = [
            Booking.service_title_snapshot.ilike(term, escape="\\"),
            Booking.locality.ilike(term, escape="\\"),
        ]
        try:
            matches.append(Booking.id == UUID(search))
        except ValueError:
            pass
        filters.append(or_(*matches))
    rows = session.scalars(
        select(Booking)
        .where(*filters)
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "items": [
            {
                "id": b.id,
                "status": b.status,
                "service": b.service_title_snapshot,
                "locality": b.locality,
                "technician_id": b.assigned_technician_user_id,
                "preferred_date": b.preferred_date,
                "created_at": b.created_at,
            }
            for b in rows
        ],
        "total": session.scalar(
            select(func.count()).select_from(Booking).where(*filters)
        )
        or 0,
        "limit": limit,
        "offset": offset,
    }


def check_assignment_preferences(
    session: Session, booking: Booking, technician_id: UUID, *, lock: bool = True
):
    # Serialize assignments for one technician on PostgreSQL. Reads do not lock.
    if lock:
        session.scalar(
            select(TechnicianProfile)
            .where(TechnicianProfile.user_id == technician_id)
            .with_for_update()
        )
    requested_start = datetime.combine(
        booking.preferred_date, booking.preferred_start, ZoneInfo(booking.timezone_name)
    ).astimezone(UTC)
    requested_end = datetime.combine(
        booking.preferred_date, booking.preferred_end, ZoneInfo(booking.timezone_name)
    ).astimezone(UTC)
    neighbors = session.scalars(
        select(Booking).where(
            Booking.id != booking.id,
            Booking.assigned_technician_user_id == technician_id,
            Booking.status.not_in(["completed", "cancelled"]),
            Booking.preferred_date >= booking.preferred_date - timedelta(days=2),
            Booking.preferred_date <= booking.preferred_date + timedelta(days=2),
        ).limit(1001)
    ).all()
    if len(neighbors) > 1000:
        raise error(503, "Schedule checks are temporarily unavailable.")
    for other in neighbors:
        other_start = datetime.combine(
            other.preferred_date, other.preferred_start, ZoneInfo(other.timezone_name)
        ).astimezone(UTC)
        other_end = datetime.combine(
            other.preferred_date, other.preferred_end, ZoneInfo(other.timezone_name)
        ).astimezone(UTC)
        if requested_start < other_end and requested_end > other_start:
            raise error(
                409,
                "Technician already has an overlapping active booking preference window.",
            )
    preference = session.scalar(
        select(TechnicianAvailabilityPreference).where(
            TechnicianAvailabilityPreference.technician_user_id == technician_id
        )
    )
    if not preference:
        return  # Unknown is not a promise. Acceptance is still required.
    start = datetime.combine(
        booking.preferred_date, booking.preferred_start, ZoneInfo(booking.timezone_name)
    ).astimezone(ZoneInfo(preference.timezone_name))
    end = datetime.combine(
        booking.preferred_date, booking.preferred_end, ZoneInfo(booking.timezone_name)
    ).astimezone(ZoneInfo(preference.timezone_name))
    day = preference.weekly_schedule.get(start.strftime("%A").lower())
    if not day or not day.get("available") or start.date() != end.date():
        raise error(
            409,
            "Requested window is outside declared recurring preferences (not live availability).",
        )
    if (
        not day.get("start")
        or not day.get("end")
        or start.time() < time.fromisoformat(day["start"])
        or end.time() > time.fromisoformat(day["end"])
    ):
        raise error(
            409,
            "Requested window is outside declared recurring preferences (not live availability).",
        )


def booking_operations(session: Session, actor: AppUser, booking_id: UUID):
    require_admin(actor)
    booking = bookings._get_booking(session, booking_id)
    sharing = session.scalar(
        select(BookingLocationSharing).where(
            BookingLocationSharing.booking_id == booking_id
        )
    )
    # Return status only, never location coordinates, trails or raw sharing timestamps.
    effective = "not_enabled"
    if (
        sharing
        and sharing.technician_user_id == booking.assigned_technician_user_id
        and sharing.booking_version == booking.version
        and booking.status not in {"completed", "cancelled"}
    ):
        effective = sharing.state
    notes = session.scalars(
        select(OperationsAuditEvent)
        .where(
            OperationsAuditEvent.entity_type == "booking",
            OperationsAuditEvent.entity_id == booking_id,
        )
        .order_by(OperationsAuditEvent.created_at.desc())
        .limit(100)
    ).all()
    refunds = session.scalars(
        select(RefundReviewRequest)
        .where(RefundReviewRequest.booking_id == booking_id)
        .order_by(RefundReviewRequest.created_at.desc())
        .limit(100)
    ).all()
    tickets = session.scalars(
        select(SupportTicket)
        .where(SupportTicket.booking_id == booking_id)
        .order_by(SupportTicket.created_at.desc())
        .limit(100)
    ).all()
    return {
        "booking_id": booking_id,
        "location_sharing_status": effective,
        "internal_activity": [
            {"action": e.action, "reason": e.note, "created_at": e.created_at}
            for e in notes
        ],
        "refund_requests": [refund_payload(r) for r in refunds],
        "support_tickets": [
            {"id": t.id, "status": t.status, "subject": t.subject} for t in tickets
        ],
        "cancellation": {
            "actor_id": booking.cancelled_by_user_id,
            "reason": booking.cancellation_reason,
            "time": booking.cancelled_at,
        },
        "note": "Private evidence uses existing authorized media routes. No precise location history is returned. Internal activity and related lists show the latest 100 records.",
    }


def add_note(session: Session, actor: AppUser, booking_id: UUID, reason: str) -> UUID:
    require_admin(actor)
    bookings._get_booking(session, booking_id, lock=True)
    event = record_operations_audit(
        session,
        actor=actor,
        entity_type="booking",
        entity_id=booking_id,
        action="booking.internal_note",
        note=reason,
        is_internal=True,
    )
    return event.id


def escalate(session: Session, actor: AppUser, booking_id: UUID, reason: str) -> UUID:
    require_admin(actor)
    booking = bookings._get_booking(session, booking_id, lock=True)
    from app.schemas.booking_management import BookingEscalationRequest

    if booking.escalation_status != "escalated":
        bookings.update_booking_escalation(
            session,
            actor=actor,
            booking_id=booking_id,
            request=BookingEscalationRequest(status="escalated", reason=reason),
        )
    existing = session.scalar(
        select(SupportTicket).where(
            SupportTicket.booking_id == booking_id,
            SupportTicket.escalation_status == "escalated",
            SupportTicket.status.not_in(["resolved", "closed"]),
        )
    )
    if existing:
        raise error(
            409, "An open escalated support ticket already exists for this booking."
        )
    ticket = SupportTicket(
        customer_user_id=booking.customer_user_id,
        booking_id=booking_id,
        technician_user_id=booking.assigned_technician_user_id,
        category="booking_issue",
        subject="Booking operational review",
        description="FixNear operations opened this booking review. Contact support for customer-visible details.",
        status="open",
        escalation_status="escalated",
    )
    session.add(ticket)
    session.flush()
    session.add(
        SupportInternalNote(ticket_id=ticket.id, author_user_id=actor.id, body=reason)
    )
    session.add(
        SupportTicketEvent(
            ticket_id=ticket.id, actor_user_id=actor.id, event_type="ticket.created"
        )
    )
    event = record_operations_audit(
        session,
        actor=actor,
        entity_type="booking",
        entity_id=booking_id,
        action="booking.support_escalated",
        note=reason,
        is_internal=True,
    )
    notify(
        session,
        event,
        booking.customer_user_id,
        title="Support review opened",
        path="/dashboard/support",
    )
    return ticket.id


def refund_payload(item: RefundReviewRequest):
    return {
        key: getattr(item, key)
        for key in (
            "id",
            "booking_id",
            "payment_attempt_id",
            "amount_paise",
            "reason",
            "status",
            "decision_reason",
            "created_at",
            "reviewed_at",
        )
    } | {
        "financial_execution": False,
        "amount_basis": "simulation_only_not_money_paid"
        if item.payment_attempt_id
        else "unverified_no_payment_record",
    }


def request_refund(session: Session, actor: AppUser, booking_id: UUID, body) -> UUID:
    require_admin(actor)
    booking = bookings._get_booking(session, booking_id, lock=True)
    if session.scalar(
        select(RefundReviewRequest.id).where(
            RefundReviewRequest.booking_id == booking_id,
            RefundReviewRequest.status.in_(["requested", "under_review"]),
        )
    ):
        raise error(409, "An open refund review already exists for this booking.")
    if body.payment_attempt_id:
        payment = session.scalar(
            select(SimulatedPaymentAttempt)
            .join(
                SimulatedPaymentIntent,
                SimulatedPaymentIntent.id == SimulatedPaymentAttempt.intent_id,
            )
            .where(
                SimulatedPaymentAttempt.id == body.payment_attempt_id,
                SimulatedPaymentIntent.booking_id == booking_id,
                SimulatedPaymentIntent.customer_user_id == booking.customer_user_id,
                SimulatedPaymentAttempt.state == "verified_success_simulation",
            )
        )
        if (
            payment is None
            or body.amount_paise is None
            or body.amount_paise > payment.amount_paise
        ):
            raise error(
                422,
                "Only an existing verified successful simulation for this booking can bound an illustrative review amount. No actual paid amount is established.",
            )
    elif body.amount_paise is not None:
        raise error(
            422,
            "No reliable payment record. Leave amount empty; financial validation is unavailable.",
        )
    item = RefundReviewRequest(
        booking_id=booking_id,
        payment_attempt_id=body.payment_attempt_id,
        amount_paise=body.amount_paise,
        reason=body.reason,
        requested_by_user_id=actor.id,
        status="requested",
    )
    session.add(item)
    session.flush()
    record_operations_audit(
        session,
        actor=actor,
        entity_type="refund_review",
        entity_id=item.id,
        action="refund.review_requested",
        note=body.reason,
        is_internal=True,
    )
    return item.id


def review_refund(session: Session, actor: AppUser, request_id: UUID, body) -> UUID:
    require_admin(actor)
    item = session.scalar(
        select(RefundReviewRequest)
        .where(RefundReviewRequest.id == request_id)
        .with_for_update()
    )
    if item is None:
        raise error(404, "Refund review not found.")
    if item.status == "rejected" or item.status == body.status:
        raise error(
            409,
            "Only requested reviews can be moved to under review or rejected; no financial completion state exists.",
        )
    item.status, item.decision_reason = body.status, body.reason
    item.reviewed_by_user_id, item.reviewed_at = actor.id, datetime.now(UTC)
    event = record_operations_audit(
        session,
        actor=actor,
        entity_type="refund_review",
        entity_id=item.id,
        action=f"refund.{body.status}",
        note=body.reason,
        is_internal=True,
    )
    booking = session.get(Booking, item.booking_id)
    notify(
        session,
        event,
        booking.customer_user_id,
        title="Refund review updated — no refund executed",
        path="/dashboard/support",
    )
    return item.id


def quality(session: Session, *, limit=25, offset=0):
    # Separate correlated aggregates avoid multiplying bookings by reviews/complaints.
    def count(model, *where):
        return (
            select(func.count())
            .select_from(model)
            .where(*where)
            .correlate(TechnicianProfile)
            .scalar_subquery()
        )

    rows = session.execute(
        select(
            TechnicianProfile.user_id,
            TechnicianProfile.display_name,
            count(
                Booking,
                Booking.assigned_technician_user_id == TechnicianProfile.user_id,
                Booking.status == "completed",
            ),
            count(
                Booking,
                Booking.assigned_technician_user_id == TechnicianProfile.user_id,
                Booking.status == "cancelled",
            ),
            count(
                Review,
                Review.technician_user_id == TechnicianProfile.user_id,
                Review.status == "published",
            ),
            select(func.avg(Review.rating))
            .where(
                Review.technician_user_id == TechnicianProfile.user_id,
                Review.status == "published",
            )
            .correlate(TechnicianProfile)
            .scalar_subquery(),
            count(
                SupportTicket,
                SupportTicket.technician_user_id == TechnicianProfile.user_id,
            ),
        )
        .order_by(TechnicianProfile.display_name, TechnicianProfile.user_id)
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "items": [
            {
                "technician_id": r[0],
                "name": r[1],
                "completed": r[2],
                "cancelled": r[3],
                "review_count": r[4],
                "average_rating": round(float(r[5]), 2) if r[4] >= 3 else None,
                "support_ticket_count": r[6],
            }
            for r in rows
        ],
        "total": session.scalar(select(func.count()).select_from(TechnicianProfile))
        or 0,
        "note": "All-time raw counts, current assigned technician attribution, published review samples only. Average requires 3 reviews. Complaints are not findings. No automatic score or disciplinary action.",
    }


def coverage_list(session: Session, *, technician_id=None, limit=25, offset=0):
    conditions = (
        [TechnicianCoverageArea.technician_user_id == technician_id]
        if technician_id
        else []
    )
    areas = session.scalars(
        select(TechnicianCoverageArea)
        .where(*conditions)
        .order_by(TechnicianCoverageArea.city, TechnicianCoverageArea.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "items": [
            {
                "id": a.id,
                "technician_id": a.technician_user_id,
                "area_name": a.area_name,
                "city": a.city,
                "state": a.state,
                "postal_code": a.postal_code,
                "is_active": a.is_active,
                "center_latitude": a.center_latitude,
                "center_longitude": a.center_longitude,
                "service_ids": list(
                    session.scalars(
                        select(TechnicianSkill.service_id).where(
                            TechnicianSkill.technician_user_id == a.technician_user_id
                        )
                    )
                ),
            }
            for a in areas
        ],
        "total": session.scalar(
            select(func.count()).select_from(TechnicianCoverageArea).where(*conditions)
        )
        or 0,
        "note": "Approximate declared area centers, not exact service boundaries, live location or confirmed availability. Only active saved coverage is used in discovery and assignment.",
    }


def toggle_coverage(session: Session, actor: AppUser, area_id: UUID, body) -> UUID:
    require_admin(actor)
    area = session.scalar(
        select(TechnicianCoverageArea)
        .where(TechnicianCoverageArea.id == area_id)
        .with_for_update()
    )
    if area is None:
        raise error(404, "Coverage not found.")
    area.is_active = body.is_active
    record_operations_audit(
        session,
        actor=actor,
        entity_type="technician_coverage",
        entity_id=area.id,
        action="coverage.status_changed",
        note=body.reason,
        is_internal=True,
    )
    return area.id
