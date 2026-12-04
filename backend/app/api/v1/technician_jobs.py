"""Authorized technician operational reports and admin review/metrics."""

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.auth.authorization import require_admin_role, require_approved_technician
from app.db.session import get_db_session
from app.models import (
    AppUser,
    Booking,
    BookingMatching,
    BookingMatchOffer,
    TechnicianJobReport,
)
from app.schemas.technician_jobs import JobReportRequest, JobReportReview, JobReportView
from app.services import technician_jobs as service
from app.services.booking_management import execute_idempotent

router = APIRouter(tags=["technician job management"])
DB = Annotated[Session, Depends(get_db_session)]
Tech = Annotated[AppUser, Depends(require_approved_technician)]
Admin = Annotated[AppUser, Depends(require_admin_role)]
Key = Annotated[UUID, Header(alias="Idempotency-Key")]
Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0, le=100000)]


@router.get(
    "/technician/bookings/{booking_id}/job-reports", response_model=list[JobReportView]
)
def technician_reports(
    booking_id: UUID, actor: Tech, session: DB, limit: Limit = 25, offset: Offset = 0
):
    return service.list_reports(session, actor, booking_id, limit=limit, offset=offset)


@router.post(
    "/technician/bookings/{booking_id}/job-reports", response_model=JobReportView
)
def create_report(
    booking_id: UUID, request: JobReportRequest, actor: Tech, session: DB, key: Key
):
    result = execute_idempotent(
        session,
        actor=actor,
        operation="technician.job-report.create",
        key=key,
        payload={"booking_id": str(booking_id), **request.model_dump(mode="json")},
        resource_type="job_report",
        mutation=lambda: service.create_report(session, actor, booking_id, request),
    )
    return session.get(TechnicianJobReport, result)


@router.get(
    "/admin/bookings/{booking_id}/job-reports", response_model=list[JobReportView]
)
def admin_reports(
    booking_id: UUID, actor: Admin, session: DB, limit: Limit = 25, offset: Offset = 0
):
    return service.list_reports(
        session, actor, booking_id, admin=True, limit=limit, offset=offset
    )


@router.post(
    "/admin/bookings/{booking_id}/job-reports/{report_id}/review",
    response_model=JobReportView,
)
def review_report(
    booking_id: UUID,
    report_id: UUID,
    request: JobReportReview,
    actor: Admin,
    session: DB,
    key: Key,
):
    result = execute_idempotent(
        session,
        actor=actor,
        operation="admin.job-report.review",
        key=key,
        payload={
            "booking_id": str(booking_id),
            "report_id": str(report_id),
            **request.model_dump(),
        },
        resource_type="job_report",
        mutation=lambda: service.review_report(
            session, actor, booking_id, report_id, request
        ),
    )
    return session.get(TechnicianJobReport, result)


@router.get("/admin/technician-job-management")
def operational_queue(actor: Admin, session: DB, limit: Limit = 25, offset: Offset = 0):
    reports = list(
        session.scalars(
            select(TechnicianJobReport)
            .where(TechnicianJobReport.state == "pending")
            .order_by(TechnicianJobReport.created_at, TechnicianJobReport.id)
            .limit(limit)
            .offset(offset)
        )
    )
    from datetime import UTC, datetime
    from sqlalchemy import or_

    offers = session.scalars(
        select(BookingMatchOffer)
        .where(
            or_(
                BookingMatchOffer.state.in_(["declined", "expired"]),
                (BookingMatchOffer.state == "pending")
                & (BookingMatchOffer.expires_at <= datetime.now(UTC)),
            )
        )
        .order_by(BookingMatchOffer.created_at.desc(), BookingMatchOffer.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    failures = session.scalars(
        select(BookingMatching)
        .join(Booking, Booking.id == BookingMatching.booking_id)
        .where(
            Booking.status == "requested",
            Booking.assigned_technician_user_id.is_(None),
            (BookingMatching.state.in_(["no_candidates", "expired"]))
            | (
                (BookingMatching.state == "offers_pending")
                & (BookingMatching.expires_at <= datetime.now(UTC))
            ),
        )
        .order_by(BookingMatching.started_at, BookingMatching.booking_id)
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "matching_failures": [
            dict(
                booking_id=row.booking_id,
                state="expired" if row.state == "offers_pending" else row.state,
                expires_at=row.expires_at,
            )
            for row in failures
        ],
        "metrics": service.assignment_metrics(session),
        "reports": [JobReportView.model_validate(row) for row in reports],
        "invitations": [
            dict(
                id=offer.id,
                booking_id=offer.booking_id,
                technician_user_id=offer.technician_user_id,
                state="expired" if offer.state == "pending" else offer.state,
                expires_at=offer.expires_at,
                rejection_reason=offer.rejection_reason,
                rejection_note=offer.rejection_note,
            )
            for offer in offers
        ],
        "limit": limit,
        "offset": offset,
    }
