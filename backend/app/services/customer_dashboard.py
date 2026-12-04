"""Bounded projections over existing customer-owned records; no duplicated domain state."""

from fastapi import HTTPException
from sqlalchemy import and_, func, not_, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models import (
    Appliance,
    ApplianceServiceHistory,
    AppUser,
    Booking,
    BookingEvent,
    CustomerProfile,
    WarrantyClaim,
    WarrantyRecord,
)
from app.schemas.customer_dashboard import (
    CustomerDashboardResponse,
    DashboardAppliance,
    DashboardBooking,
    DashboardCounts,
    DashboardHistory,
    DashboardProfile,
    DashboardWarranty,
)
from app.services.homepassport import compute_warranty_status, service_today

PREVIEW_LIMIT = 3


def read_customer_dashboard(
    session: Session, actor: AppUser
) -> CustomerDashboardResponse:
    """Identity is supplied only by the verified backend dependency, never a browser ID."""
    # A distinct workspace must not accidentally grant customer access to privileged roles,
    # including accounts that carry more than one explicit grant.
    if {grant.role_code for grant in actor.roles} != {"customer"}:
        raise HTTPException(
            403, detail={"code": "forbidden", "message": "Customer access required."}
        )
    profile = session.get(CustomerProfile, actor.id)
    if profile is None:
        raise HTTPException(
            403,
            detail={"code": "profile_missing", "message": "Customer profile required."},
        )
    today = service_today()
    owned = Booking.customer_user_id == actor.id
    open_booking = Booking.status.not_in(("completed", "cancelled"))
    upcoming = and_(
        open_booking,
        Booking.preferred_date >= today,
        Booking.status.in_(("requested", "assigned", "accepted", "preparing")),
    )
    active = and_(open_booking, not_(upcoming))
    completed = Booking.status == "completed"

    def booking_count(condition: ColumnElement[bool]) -> int:
        return (
            session.scalar(
                select(func.count()).select_from(Booking).where(owned, condition)
            )
            or 0
        )

    # Completion dates come from lifecycle events, never guessed from updated_at.
    completed_at = (
        select(func.max(BookingEvent.created_at))
        .where(
            BookingEvent.booking_id == Booking.id,
            BookingEvent.to_status == "completed",
        )
        .correlate(Booking)
        .scalar_subquery()
    )

    def booking_preview(condition: ColumnElement[bool]) -> list[DashboardBooking]:
        rows = session.execute(
            select(Booking, completed_at)
            .where(owned, condition)
            .order_by(
                Booking.updated_at.desc(),
                Booking.id.desc(),
            )
            .limit(PREVIEW_LIMIT)
        ).all()
        return [
            DashboardBooking(
                id=item.id,
                service_title=item.service_title_snapshot,
                status=item.status,
                preferred_date=item.preferred_date,
                preferred_start=item.preferred_start,
                preferred_end=item.preferred_end,
                timezone_name=item.timezone_name,
                technician_assigned=item.assigned_technician_user_id is not None,
                completed_at=completion,
            )
            for item, completion in rows
        ]

    appliance_owned = and_(
        Appliance.customer_user_id == actor.id, Appliance.is_archived.is_(False)
    )
    appliances = session.scalars(
        select(Appliance)
        .where(appliance_owned)
        .order_by(
            Appliance.updated_at.desc(),
            Appliance.id.desc(),
        )
        .limit(PREVIEW_LIMIT)
    ).all()
    appliance_total = (
        session.scalar(
            select(func.count()).select_from(Appliance).where(appliance_owned)
        )
        or 0
    )
    # Exclude archived/foreign appliances, retaining legitimate booking-only warranties.
    visible_warranty = and_(
        WarrantyRecord.customer_user_id == actor.id,
        or_(
            WarrantyRecord.appliance_id.is_(None),
            WarrantyRecord.appliance_id.in_(
                select(Appliance.id).where(appliance_owned)
            ),
        ),
    )
    latest_claim = (
        select(WarrantyClaim.status)
        .where(
            WarrantyClaim.warranty_id == WarrantyRecord.id,
            WarrantyClaim.customer_user_id == actor.id,
        )
        .order_by(WarrantyClaim.submitted_at.desc(), WarrantyClaim.id.desc())
        .limit(1)
        .correlate(
            WarrantyRecord,
        )
        .scalar_subquery()
    )
    warranties = session.execute(
        select(WarrantyRecord, Appliance.name, latest_claim)
        .outerjoin(
            Appliance,
            and_(Appliance.id == WarrantyRecord.appliance_id, appliance_owned),
        )
        .where(visible_warranty)
        .order_by(
            WarrantyRecord.end_date.desc(),
            WarrantyRecord.id.desc(),
        )
        .limit(PREVIEW_LIMIT)
    ).all()
    warranty_total = (
        session.scalar(
            select(func.count()).select_from(WarrantyRecord).where(visible_warranty)
        )
        or 0
    )
    history = session.scalars(
        select(ApplianceServiceHistory)
        .join(
            Appliance,
            Appliance.id == ApplianceServiceHistory.appliance_id,
        )
        .where(ApplianceServiceHistory.customer_user_id == actor.id, appliance_owned)
        .order_by(
            ApplianceServiceHistory.service_date.desc(),
            ApplianceServiceHistory.id.desc(),
        )
        .limit(5)
    ).all()
    return CustomerDashboardResponse(
        as_of=today,
        profile=DashboardProfile(
            display_name=profile.display_name or None,
            verified_email=actor.email if actor.email_verified_at else None,
        ),
        counts=DashboardCounts(
            upcoming=booking_count(upcoming),
            active=booking_count(active),
            completed=booking_count(completed),
            appliances=appliance_total,
            warranties=warranty_total,
        ),
        upcoming=booking_preview(upcoming),
        active=booking_preview(active),
        completed=booking_preview(completed),
        appliances=[
            DashboardAppliance(id=item.id, name=item.name, category=item.category)
            for item in appliances
        ],
        warranties=[
            DashboardWarranty(
                id=item.id,
                appliance_name=name,
                provider=item.provider,
                status=compute_warranty_status(
                    start_date=item.start_date,
                    end_date=item.end_date,
                    latest_claim_status=claim_status,
                    as_of=today,
                ),
                end_date=item.end_date,
            )
            for item, name, claim_status in warranties
        ],
        history=[
            DashboardHistory(
                id=item.id,
                appliance_id=item.appliance_id,
                service_category=item.service_category,
                service_date=item.service_date,
                source=item.source,
            )
            for item in history
        ],
    )
