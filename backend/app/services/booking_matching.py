"""Bounded, advisory matching; only a technician's transactional acceptance assigns.

No external position lookup, ETA inference, or customer identity in offer payloads.
"""

from datetime import UTC, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    Booking,
    BookingMatching,
    BookingMatchOffer,
    Service,
    ServiceCategory,
    TechnicianAvailabilityPreference,
    TechnicianCoverageArea,
    TechnicianProfile,
    TechnicianSkill,
    UserRole,
)
from app.services import booking_management as bookings
from app.services.technician_discovery import haversine_km

OFFER_LIFETIME = timedelta(minutes=5)
MAX_CANDIDATES = 200
MAX_OFFERS = 20
CRITERIA = [
    "Active account and approved technician profile",
    "Active service/category and matching skill",
    "Active area/city/state/PIN coverage",
    "Declared weekly preferences cover the requested window; no known overlapping job",
    "Distance, when usable, is only to a coverage-area center, never a live position",
    "A technician must accept; no availability or arrival time is guaranteed",
]


def _error(code: str, message: str, status: int = 409) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def _window(booking: Booking) -> tuple[datetime, datetime]:
    zone = ZoneInfo(booking.timezone_name)
    return (
        datetime.combine(
            booking.preferred_date, booking.preferred_start, zone
        ).astimezone(UTC),
        datetime.combine(
            booking.preferred_date, booking.preferred_end, zone
        ).astimezone(UTC),
    )


def _declared_available(
    booking: Booking, preference: TechnicianAvailabilityPreference | None
) -> bool:
    if preference is None:
        return False  # Unknown is not eligible for automatic invitation.
    start, end = _window(booking)
    zone = ZoneInfo(preference.timezone_name)
    start, end = start.astimezone(zone), end.astimezone(zone)
    day = preference.weekly_schedule.get(start.strftime("%A").lower(), {})
    return bool(
        start.date() == end.date()
        and day.get("available")
        and day.get("start")
        and day.get("end")
        and time.fromisoformat(str(day["start"])) <= start.time()
        and end.time() <= time.fromisoformat(str(day["end"]))
    )


def _candidates(session: Session, booking: Booking) -> list[UUID]:
    def text_matches(column, value: str):
        return func.lower(func.trim(column)) == value.strip().lower()

    rows = session.execute(
        select(
            TechnicianProfile, TechnicianCoverageArea, TechnicianAvailabilityPreference
        )
        .join(AppUser, AppUser.id == TechnicianProfile.user_id)
        .join(
            UserRole,
            (UserRole.user_id == AppUser.id) & (UserRole.role_code == "technician"),
        )
        .join(TechnicianSkill, TechnicianSkill.technician_user_id == AppUser.id)
        .join(Service, Service.id == TechnicianSkill.service_id)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .join(
            TechnicianCoverageArea,
            TechnicianCoverageArea.technician_user_id == AppUser.id,
        )
        .join(
            TechnicianAvailabilityPreference,
            TechnicianAvailabilityPreference.technician_user_id == AppUser.id,
        )
        .where(
            AppUser.status == "active",
            TechnicianProfile.verification_status == "approved",
            Service.id == booking.service_id,
            Service.is_active.is_(True),
            ServiceCategory.is_active.is_(True),
            TechnicianCoverageArea.is_active.is_(True),
            text_matches(TechnicianCoverageArea.area_name, booking.locality),
            text_matches(TechnicianCoverageArea.city, booking.city),
            text_matches(TechnicianCoverageArea.state, booking.state),
            (TechnicianCoverageArea.postal_code == "")
            | text_matches(TechnicianCoverageArea.postal_code, booking.postal_code),
        )
        .order_by(TechnicianProfile.user_id, TechnicianCoverageArea.id)
        .limit(MAX_CANDIDATES + 1)
    ).all()
    if len(rows) > MAX_CANDIDATES:
        raise _error(
            "matching_capacity",
            "This area has too many coverage records to evaluate safely. Please try again later.",
            503,
        )
    ids = {profile.user_id for profile, _, _ in rows}
    if not ids:
        return []
    declined = set(
        session.scalars(
            select(BookingMatchOffer.technician_user_id)
            .distinct()
            .where(
                BookingMatchOffer.booking_id == booking.id,
                BookingMatchOffer.state == "declined",
                BookingMatchOffer.technician_user_id.in_(ids),
            )
        ).all()
    )
    neighbors = session.scalars(
        select(Booking)
        .where(
            Booking.assigned_technician_user_id.in_(ids),
            Booking.id != booking.id,
            Booking.status.not_in(["completed", "cancelled"]),
            Booking.preferred_date >= booking.preferred_date - timedelta(days=2),
            Booking.preferred_date <= booking.preferred_date + timedelta(days=2),
        )
        .limit(1001)
    ).all()
    if len(neighbors) > 1000:
        raise _error(
            "matching_capacity",
            "Schedule checks are temporarily unavailable. No assignment was made.",
            503,
        )
    start, end = _window(booking)
    if start <= datetime.now(UTC):
        raise _error(
            "window_elapsed",
            "The preferred service window has started. Create a request for a future window.",
        )
    busy = {
        other.assigned_technician_user_id
        for other in neighbors
        if start < _window(other)[1] and end > _window(other)[0]
    }
    ranked: dict[UUID, float] = {}
    for profile, area, preference in rows:
        if (
            profile.user_id in declined
            or profile.user_id in busy
            or not _declared_available(booking, preference)
        ):
            continue
        distance = float("inf")
        if (
            booking.latitude is not None
            and booking.longitude is not None
            and booking.location_accuracy_meters is not None
            and booking.location_accuracy_meters <= 1000
            and area.center_latitude is not None
            and area.center_longitude is not None
        ):
            distance = haversine_km(
                booking.latitude,
                booking.longitude,
                area.center_latitude,
                area.center_longitude,
            )
        ranked[profile.user_id] = min(
            ranked.get(profile.user_id, float("inf")), distance
        )
    return sorted(ranked, key=lambda uid: (ranked[uid], str(uid)))[:MAX_OFFERS]


def _settle(session: Session, booking: Booking, matching: BookingMatching) -> None:
    if matching.state != "offers_pending":
        return
    if booking.status != "requested" or booking.assigned_technician_user_id is not None:
        matching.state = (
            "accepted"
            if booking.assigned_technician_user_id
            and booking.status != "assigned"
            and booking.status != "cancelled"
            else "closed"
        )
        next_state = "withdrawn"
    elif bookings._utc(matching.expires_at) <= datetime.now(UTC):
        matching.state = "expired"
        next_state = "expired"
        bookings._event(
            session,
            booking=booking,
            actor_id=None,
            event_type="booking.matching.expired",
            is_internal=False,
        )
    else:
        return
    session.execute(
        update(BookingMatchOffer)
        .where(
            BookingMatchOffer.booking_id == booking.id,
            BookingMatchOffer.attempt == matching.attempt,
            BookingMatchOffer.state == "pending",
        )
        .values(state=next_state)
    )
    session.flush()


def _owned(session: Session, actor: AppUser, booking_id: UUID) -> Booking:
    booking = bookings._get_booking(session, booking_id, lock=True)
    bookings._check_access(booking, actor, "customer")
    return booking


def start_matching(session: Session, actor: AppUser, booking_id: UUID) -> UUID:
    booking = _owned(session, actor, booking_id)
    if booking.status != "requested" or booking.assigned_technician_user_id is not None:
        raise _error(
            "matching_not_available",
            "Matching is only available for an unassigned requested booking.",
        )
    matching = session.get(BookingMatching, booking.id)
    if matching:
        _settle(session, booking, matching)
        if matching.state == "offers_pending":
            return booking.id  # Repeated clicks never fan out duplicate offers.
    eligible = _candidates(session, booking)
    now = datetime.now(UTC)
    if matching is None:
        matching = BookingMatching(booking_id=booking.id, attempt=1)
        session.add(matching)
    else:
        matching.attempt += 1
    matching.state = "offers_pending" if eligible else "no_candidates"
    matching.started_at = now
    matching.expires_at = now + OFFER_LIFETIME
    session.add_all(
        [
            BookingMatchOffer(
                booking_id=booking.id,
                attempt=matching.attempt,
                technician_user_id=uid,
                state="pending",
                expires_at=matching.expires_at,
            )
            for uid in eligible
        ]
    )
    bookings._event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type="booking.matching.started"
        if eligible
        else "booking.matching.no_candidates",
    )
    session.flush()
    return booking.id


def read_matching(
    session: Session, actor: AppUser, booking_id: UUID
) -> dict[str, object]:
    booking = _owned(session, actor, booking_id)
    matching = session.get(BookingMatching, booking.id)
    if matching:
        _settle(session, booking, matching)
    state = matching.state if matching else "not_started"
    if booking.assigned_technician_user_id is not None or booking.status in {
        "cancelled",
        "completed",
    }:
        state = (
            "accepted"
            if booking.status not in {"assigned", "cancelled"}
            and booking.assigned_technician_user_id
            else "closed"
        )
    count = (
        session.scalar(
            select(func.count())
            .select_from(BookingMatchOffer)
            .where(
                BookingMatchOffer.booking_id == booking.id,
                BookingMatchOffer.state == "pending",
                BookingMatchOffer.expires_at > datetime.now(UTC),
            )
        )
        if state == "offers_pending"
        else 0
    )
    message = {
        "not_started": "Find Technician checks declared schedules and supported coverage. Availability is not guaranteed.",
        "offers_pending": "Searching for available technicians. Waiting for an invited technician to accept. Matching time is not arrival time; no reliable timing history is available.",
        "no_candidates": "No eligible technician is currently available for this service, location and preferred window. No assignment was made. You may retry later.",
        "expired": "The invitation response window expired without acceptance. No technician was assigned. You may search again.",
        "accepted": "A technician accepted this booking. The preferred window is not an arrival ETA.",
        "closed": "Matching is closed for the current booking state. Refresh booking details for the authoritative status.",
    }[state]
    return dict(
        booking_id=booking.id,
        state=state,
        pending_offers=int(count or 0),
        started_at=matching.started_at if matching else None,
        expires_at=matching.expires_at
        if matching and state == "offers_pending"
        else None,
        estimated_matching_seconds=None,
        message=message,
        criteria=CRITERIA,
    )


def list_offers(
    session: Session, actor: AppUser, *, limit: int = 25, offset: int = 0
) -> list[dict[str, object]]:
    skill = (
        select(TechnicianSkill.id)
        .join(Service, Service.id == TechnicianSkill.service_id)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .where(
            TechnicianSkill.technician_user_id == actor.id,
            Service.id == Booking.service_id,
            Service.is_active.is_(True),
            ServiceCategory.is_active.is_(True),
        )
        .exists()
    )
    coverage = (
        select(TechnicianCoverageArea.id)
        .where(
            TechnicianCoverageArea.technician_user_id == actor.id,
            TechnicianCoverageArea.is_active.is_(True),
            func.lower(func.trim(TechnicianCoverageArea.area_name))
            == func.lower(func.trim(Booking.locality)),
            func.lower(func.trim(TechnicianCoverageArea.city))
            == func.lower(func.trim(Booking.city)),
            func.lower(func.trim(TechnicianCoverageArea.state))
            == func.lower(func.trim(Booking.state)),
            (TechnicianCoverageArea.postal_code == "")
            | (TechnicianCoverageArea.postal_code == Booking.postal_code),
        )
        .exists()
    )
    rows = session.execute(
        select(
            BookingMatchOffer,
            Booking,
            TechnicianAvailabilityPreference,
            Service,
            ServiceCategory,
        )
        .join(Booking, Booking.id == BookingMatchOffer.booking_id)
        .join(Service, Service.id == Booking.service_id)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .join(
            TechnicianAvailabilityPreference,
            TechnicianAvailabilityPreference.technician_user_id == actor.id,
        )
        .where(
            BookingMatchOffer.technician_user_id == actor.id,
            BookingMatchOffer.state == "pending",
            BookingMatchOffer.expires_at > datetime.now(UTC),
            Booking.status == "requested",
            Booking.assigned_technician_user_id.is_(None),
            skill,
            coverage,
        )
        .order_by(BookingMatchOffer.created_at, BookingMatchOffer.id)
        .limit(201)
    ).all()
    if len(rows) > 200:
        raise _error(
            "matching_capacity",
            "Too many pending invitations to evaluate safely. Please try later.",
            503,
        )
    # Single bounded overlap projection for the whole inbox, not a query per offer.
    neighbors = session.scalars(
        select(Booking)
        .where(
            Booking.assigned_technician_user_id == actor.id,
            Booking.status.not_in(["completed", "cancelled"]),
        )
        .limit(1001)
    ).all()
    if len(neighbors) > 1000:
        raise _error(
            "matching_capacity", "Schedule checks are temporarily unavailable.", 503
        )
    result = []
    for offer, booking, preference, service, category in rows:
        start, end = _window(booking)
        if start <= datetime.now(UTC) or not _declared_available(booking, preference):
            continue
        if any(
            start < _window(other)[1] and end > _window(other)[0] for other in neighbors
        ):
            continue
        result.append(
            dict(
                id=offer.id,
                service_title=booking.service_title_snapshot,
                category=category.title,
                service_description=service.listing_description,
                area=f"{booking.city}, {booking.state}",
                state=offer.state,
                city=booking.city,
                preferred_date=booking.preferred_date,
                preferred_start=booking.preferred_start,
                preferred_end=booking.preferred_end,
                timezone_name=booking.timezone_name,
                expires_at=offer.expires_at,
                explanation="Your declared service skill, active coverage and weekly preferences match. Eligibility is checked again on acceptance. No address, contact, free-text issue or live position is disclosed before acceptance.",
            )
        )
    return result[offset : offset + limit]


def decide_offer(
    session: Session,
    actor: AppUser,
    offer_id: UUID,
    decision: str,
    rejection_reason: str | None = None,
    rejection_note: str | None = None,
) -> UUID:
    offer = session.get(BookingMatchOffer, offer_id)
    if offer is None or offer.technician_user_id != actor.id:
        raise bookings._not_found()
    booking = bookings._get_booking(session, offer.booking_id, lock=True)
    session.refresh(offer)
    matching = session.get(BookingMatching, booking.id)
    if offer.state == ("accepted" if decision == "accept" else "declined"):
        return offer.id
    if (
        offer.state != "pending"
        or not matching
        or matching.attempt != offer.attempt
        or bookings._utc(offer.expires_at) <= datetime.now(UTC)
        or booking.status != "requested"
        or booking.assigned_technician_user_id is not None
    ):
        raise _error(
            "offer_unavailable",
            "This invitation expired or is no longer available. Refresh requests.",
        )
    now = datetime.now(UTC)
    if decision == "decline":
        offer.rejection_reason = rejection_reason or "not_specified"
        offer.rejection_note = rejection_note
        offer.state = "declined"
        offer.responded_at = now
        session.flush()
        remaining = session.scalar(
            select(func.count())
            .select_from(BookingMatchOffer)
            .where(
                BookingMatchOffer.booking_id == booking.id,
                BookingMatchOffer.attempt == matching.attempt,
                BookingMatchOffer.state == "pending",
            )
        )
        if not remaining:
            matching.state = "no_candidates"
        bookings._event(
            session,
            booking=booking,
            actor_id=actor.id,
            event_type="booking.matching.declined",
            is_internal=True,
        )
    else:
        # Same profile lock/order as existing admin assignments; serialize overlaps
        # for one technician accepting different bookings at the same time.
        from app.services.marketplace import check_assignment_preferences

        session.scalar(
            select(TechnicianProfile)
            .where(TechnicianProfile.user_id == actor.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if not bookings._eligible_coverage(
            session, technician_user_id=actor.id, booking=booking
        ):
            raise _error(
                "technician_ineligible",
                "Your current account, skill, approval or coverage is not eligible.",
            )
        preference = session.scalar(
            select(TechnicianAvailabilityPreference)
            .where(TechnicianAvailabilityPreference.technician_user_id == actor.id)
            .execution_options(populate_existing=True)
        )
        if _window(booking)[0] <= now or not _declared_available(booking, preference):
            raise _error(
                "technician_unavailable",
                "Your declared schedule no longer covers this future preferred window.",
            )
        check_assignment_preferences(session, booking, actor.id)
        booking.assigned_technician_user_id = actor.id
        bookings._set_status(
            session, booking=booking, actor=actor, new_status="accepted"
        )
        bookings._event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=actor.id,
            event_type="booking.assignment.accepted",
            reference_id=offer.id,
        )
        matching.state = "accepted"
        offer.state = "accepted"
        offer.responded_at = now
        session.execute(
            update(BookingMatchOffer)
            .where(
                BookingMatchOffer.booking_id == booking.id,
                BookingMatchOffer.state == "pending",
                BookingMatchOffer.id != offer.id,
            )
            .values(state="withdrawn")
        )
    session.flush()
    return offer.id


def offer_history(session: Session, actor: AppUser, *, limit=25, offset=0):
    """Owner-only history, including expired/withdrawn records without private booking data.

    Expiry is projected from the persisted deadline, not invented as a decision.
    History never re-enables acceptance or discloses a winning technician.
    """
    rows = session.execute(
        select(BookingMatchOffer, Booking, Service, ServiceCategory)
        .join(Booking, Booking.id == BookingMatchOffer.booking_id)
        .join(Service, Service.id == Booking.service_id)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .where(BookingMatchOffer.technician_user_id == actor.id)
        .order_by(BookingMatchOffer.created_at.desc(), BookingMatchOffer.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        dict(
            id=offer.id,
            service_title=booking.service_title_snapshot,
            category=category.title,
            service_description=service.listing_description,
            city=booking.city,
            area=f"{booking.city}, {booking.state}",
            preferred_date=booking.preferred_date,
            preferred_start=booking.preferred_start,
            preferred_end=booking.preferred_end,
            timezone_name=booking.timezone_name,
            expires_at=offer.expires_at,
            state="expired"
            if offer.state == "pending"
            and bookings._utc(offer.expires_at) <= datetime.now(UTC)
            else offer.state,
            rejection_reason=offer.rejection_reason,
            rejection_note=offer.rejection_note,
            explanation="Historical invitation status. No address or customer free text is disclosed.",
        )
        for offer, booking, service, category in rows
    ]
