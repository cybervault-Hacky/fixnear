"""Operational requests reuse booking locks/events, authorization and rescheduling.

A report does not release an assignment or waive scheduling/transition checks.
Private technician explanations are visible only to their author and admins.
"""

from datetime import UTC, datetime
from uuid import UUID
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models import (
    AppUser,
    Booking,
    BookingMatching,
    BookingMatchOffer,
    TechnicianJobReport,
)
from app.schemas.technician_jobs import JobReportRequest, JobReportReview
from app.schemas.booking_management import BookingRescheduleRequest
from app.services import booking_management as bookings
from app.services.operations_audit import record_operations_audit


def list_reports(
    session: Session,
    actor: AppUser,
    booking_id: UUID,
    *,
    admin=False,
    limit=25,
    offset=0,
):
    booking = bookings._get_booking(session, booking_id)
    bookings._check_access(booking, actor, "admin" if admin else "technician")
    query = select(TechnicianJobReport).where(
        TechnicianJobReport.booking_id == booking_id
    )
    if not admin:
        query = query.where(TechnicianJobReport.technician_user_id == actor.id)
    return list(
        session.scalars(
            query.order_by(
                TechnicianJobReport.created_at.desc(), TechnicianJobReport.id.desc()
            )
            .limit(limit)
            .offset(offset)
        )
    )


def create_report(
    session: Session, actor: AppUser, booking_id: UUID, request: JobReportRequest
):
    booking = bookings._get_booking(session, booking_id, lock=True)
    bookings._check_access(booking, actor, "technician")
    if booking.status not in {
        "accepted",
        "preparing",
        "inspection_pending",
        "quote_pending",
        "quote_rejected",
        "approved",
        "in_progress",
    }:
        raise bookings._error(
            "job_report_unavailable",
            "Only accepted active jobs can have operational requests.",
        )
    if request.kind == "reschedule" and booking.status == "in_progress":
        raise bookings._error(
            "reschedule_not_available",
            "A job already in progress cannot be rescheduled. Report inability to complete instead.",
        )
    window = (
        request.requested_window.model_dump(mode="json")
        if request.requested_window
        else None
    )
    # Validate future time now; assignment conflicts are checked on actual approval.
    if request.requested_window:
        from app.services.booking_matching import _window

        if _window(request.requested_window)[0] <= datetime.now(UTC):
            raise bookings._error(
                "invalid_service_window", "Propose a future service window.", 422
            )
    existing = session.scalar(
        select(TechnicianJobReport).where(
            TechnicianJobReport.booking_id == booking.id,
            TechnicianJobReport.technician_user_id == actor.id,
            TechnicianJobReport.kind == request.kind,
            TechnicianJobReport.state == "pending",
        )
    )
    if existing:
        if (existing.reason_code, existing.note, existing.requested_window) == (
            request.reason_code,
            request.note,
            window,
        ):
            return existing.id
        raise bookings._error(
            "pending_job_report",
            "This request already awaits admin review. Refresh its status before submitting another.",
        )
    report = TechnicianJobReport(
        booking_id=booking.id,
        technician_user_id=actor.id,
        kind=request.kind,
        reason_code=request.reason_code,
        note=request.note,
        requested_window=window,
        state="pending",
    )
    session.add(report)
    session.flush()
    booking.escalation_status = "escalated"
    # No private explanation is copied into customer-visible event/notification text.
    bookings._event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type=f"booking.technician.{request.kind}",
        reference_id=report.id,
    )
    return report.id


def review_report(
    session: Session,
    actor: AppUser,
    booking_id: UUID,
    report_id: UUID,
    request: JobReportReview,
):
    booking = bookings._get_booking(session, booking_id, lock=True)
    bookings._check_access(booking, actor, "admin")
    report = session.scalar(
        select(TechnicianJobReport)
        .where(
            TechnicianJobReport.id == report_id,
            TechnicianJobReport.booking_id == booking.id,
        )
        .with_for_update()
    )
    if report is None:
        raise bookings._not_found()
    if report.state != "pending":
        raise bookings._error(
            "job_report_already_reviewed",
            "This request was already reviewed. Refresh for its recorded outcome.",
        )
    if request.decision == "resolved" and (
        booking.status in {"completed", "cancelled"}
        or booking.assigned_technician_user_id != report.technician_user_id
    ):
        raise bookings._error(
            "stale_job_report",
            "This assignment is no longer active for the requester. Decline the stale request instead.",
        )
    if request.decision == "resolved" and report.kind == "reschedule":
        if booking.assigned_technician_user_id != report.technician_user_id:
            raise bookings._error(
                "assignment_changed",
                "The requester is no longer assigned. Decline this request and review the new assignment.",
            )
        window = BookingRescheduleRequest.model_validate(report.requested_window)
        # Applies existing state, future-window, eligibility/schedule and overlap rules.
        bookings.reschedule_booking(
            session,
            actor=actor,
            booking_id=booking.id,
            request=window,
            actor_kind="admin",
        )
    report.state = request.decision
    report.review_note = request.note
    report.reviewed_by_user_id = actor.id
    report.reviewed_at = datetime.now(UTC)
    record_operations_audit(
        session,
        actor=actor,
        entity_type="booking",
        entity_id=booking.id,
        action="booking.technician_request.reviewed",
        note=request.note,
        is_internal=True,
    )
    bookings._event(
        session,
        booking=booking,
        actor_id=actor.id,
        target_user_id=report.technician_user_id,
        event_type="booking.technician_request.reviewed",
        reference_id=report.id,
    )
    return report.id


def assignment_metrics(session: Session):
    """Actual all-time persisted outcomes; never availability or earnings estimates."""
    now = datetime.now(UTC)
    counts = dict(
        session.execute(
            select(BookingMatchOffer.state, func.count()).group_by(
                BookingMatchOffer.state
            )
        ).all()
    )
    overdue = (
        session.scalar(
            select(func.count())
            .select_from(BookingMatchOffer)
            .where(
                BookingMatchOffer.state == "pending",
                BookingMatchOffer.expires_at <= now,
            )
        )
        or 0
    )
    accepted = counts.get("accepted", 0)
    declined = counts.get("declined", 0)
    decisions = accepted + declined
    pending_reports = (
        session.scalar(
            select(func.count())
            .select_from(TechnicianJobReport)
            .where(TechnicianJobReport.state == "pending")
        )
        or 0
    )
    failures = (
        session.scalar(
            select(func.count())
            .select_from(BookingMatching)
            .join(Booking, Booking.id == BookingMatching.booking_id)
            .where(
                Booking.status == "requested",
                Booking.assigned_technician_user_id.is_(None),
                (BookingMatching.state.in_(["no_candidates", "expired"]))
                | (
                    (BookingMatching.state == "offers_pending")
                    & (BookingMatching.expires_at <= now)
                ),
            )
        )
        or 0
    )
    return dict(
        matching_failures=failures,
        accepted=accepted,
        declined=declined,
        expired=counts.get("expired", 0) + overdue,
        pending=counts.get("pending", 0) - overdue,
        withdrawn=counts.get("withdrawn", 0),
        decision_count=decisions,
        acceptance_rate=accepted / decisions if decisions else None,
        rejection_rate=declined / decisions if decisions else None,
        pending_reports=pending_reports,
        note="All-time recorded invitations. Rates include accepted and declined decisions only; no availability or earnings estimate.",
    )
