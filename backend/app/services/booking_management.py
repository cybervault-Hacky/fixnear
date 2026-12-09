"""Transactional, owner-scoped booking, assignment, and PriceLock operations."""

import hashlib
import json
import re
import unicodedata
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.models import (
    Appliance,
    ApplianceServiceHistory,
    AppUser,
    Booking,
    BookingAttachment,
    BookingCompletion,
    BookingCompletionEvidence,
    BookingEvent,
    BookingIssueReport,
    BookingLocationAccessEvent,
    BookingProgressEvidence,
    BookingProgressUpdate,
    BookingQuote,
    BookingQuoteLineItem,
    BookingReschedule,
    BookingVisit,
    CustomerAddress,
    CustomerProfile,
    MutationIdempotency,
    Service,
    ServiceCategory,
    TechnicianAvailabilityPreference,
    TechnicianCoverageArea,
    TechnicianProfile,
    TechnicianSkill,
    UserRole,
)
from app.schemas.booking_management import (
    BookingAssignmentDecisionRequest,
    BookingAssignmentRequest,
    BookingCancelRequest,
    BookingCompletionReviewRequest,
    BookingCreateRequest,
    BookingEscalationRequest,
    BookingProgressCreateRequest,
    BookingQuoteCreateRequest,
    BookingRescheduleRequest,
    BookingTransitionRequest,
    BookingVisitUpdateRequest,
    CustomerAddressInput,
    CustomerAddressUpdateRequest,
    QuoteDecisionRequest,
)
from app.services.booking_storage import BookingAttachmentStorage
from app.services.homepassport import create_service_history_for_booking
from app.services.notifications import create_booking_event_notifications

MAX_QUOTE_TOTAL_PAISE = 1_000_000_000_000
CUSTOMER_CANCELLABLE = {
    "requested",
    "assigned",
    "accepted",
    "preparing",
    "inspection_pending",
    "quote_pending",
    "quote_rejected",
    "approved",
}
RESCHEDULABLE = {
    "requested",
    "assigned",
    "accepted",
    "preparing",
    "inspection_pending",
    "quote_pending",
    "quote_rejected",
    "approved",
}
PROGRESS_RECORDABLE = {
    "accepted",
    "preparing",
    "inspection_pending",
    "quote_pending",
    "quote_rejected",
    "approved",
    "in_progress",
}
QUOTE_EDITABLE_STATES = {
    "inspection_pending",
    "quote_pending",
    "quote_rejected",
    "approved",
}
TECHNICIAN_LOCATION_STATUSES = {
    "accepted",
    "preparing",
    "inspection_pending",
    "quote_pending",
    "quote_rejected",
    "approved",
    "in_progress",
}
TECHNICIAN_TRANSITIONS: dict[str, tuple[set[str], str]] = {
    "start_preparation": ({"accepted"}, "preparing"),
    "start_inspection": ({"accepted", "preparing"}, "inspection_pending"),
    "start_work": ({"approved"}, "in_progress"),
    "complete": ({"in_progress"}, "completed"),
}


def _error(
    code: str, message: str, status_code: int = status.HTTP_409_CONFLICT
) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message},
    )


def _not_found() -> HTTPException:
    return _error(
        "not_found", "The requested record was not found.", status.HTTP_404_NOT_FOUND
    )


def _utc(value: datetime) -> datetime:
    """SQLite drops timezone metadata; treat stored quote timestamps as UTC."""

    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _normalized(value: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value).strip()).casefold()


def _roles(actor: AppUser) -> set[str]:
    return {assignment.role_code for assignment in actor.roles}


def _record_location_access(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID | None = None,
    address_id: UUID | None = None,
    actor_role: Literal["customer", "technician", "admin"] | None = None,
    has_coordinates: bool = False,
) -> None:
    roles = _roles(actor)
    actor_role = actor_role or next(
        (role for role in ("admin", "technician", "customer") if role in roles), None
    )
    if actor_role is None:
        raise _error(
            "forbidden",
            "A customer, assigned technician, or admin role is required.",
            status.HTTP_403_FORBIDDEN,
        )
    fields_accessed = ["address"]
    if has_coordinates:
        fields_accessed.append("coordinates")
    session.add(
        BookingLocationAccessEvent(
            booking_id=booking_id,
            address_id=address_id,
            actor_user_id=actor.id,
            actor_role=actor_role,
            fields_accessed=fields_accessed,
        )
    )


def _fingerprint(payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def execute_idempotent(
    session: Session,
    *,
    actor: AppUser,
    operation: str,
    key: UUID,
    payload: dict[str, Any],
    resource_type: str,
    mutation: Callable[[], UUID],
) -> UUID:
    """Commit a mutation and its request fingerprint atomically; safe to retry by key."""

    payload_hash = _fingerprint(payload)
    actor_id = actor.id

    def existing_record() -> MutationIdempotency | None:
        return session.scalar(
            select(MutationIdempotency).where(
                MutationIdempotency.actor_user_id == actor_id,
                MutationIdempotency.operation == operation,
                MutationIdempotency.key == key,
            )
        )

    def replay_or_conflict(record: MutationIdempotency) -> UUID:
        if record.request_hash != payload_hash or record.resource_type != resource_type:
            raise _error(
                "idempotency_key_reused",
                "This idempotency key was already used for a different request.",
            )
        return record.resource_id

    record = existing_record()
    if record is not None:
        return replay_or_conflict(record)

    try:
        resource_id = mutation()
        session.flush()
        session.add(
            MutationIdempotency(
                actor_user_id=actor_id,
                operation=operation,
                key=key,
                request_hash=payload_hash,
                resource_type=resource_type,
                resource_id=resource_id,
            )
        )
        session.flush()
        session.commit()
        return resource_id
    except HTTPException:
        session.rollback()
        record = existing_record()
        if record is not None:
            return replay_or_conflict(record)
        raise
    except StaleDataError:
        session.rollback()
        record = existing_record()
        if record is not None:
            return replay_or_conflict(record)
        raise _error(
            "concurrent_booking_change",
            "This booking changed in another request. Refresh it and try again.",
        ) from None
    except IntegrityError:
        session.rollback()
        record = existing_record()
        if record is not None:
            return replay_or_conflict(record)
        raise _error(
            "booking_conflict",
            "The request conflicts with the latest booking state. Refresh and try again.",
        ) from None


def _event(
    session: Session,
    *,
    booking: Booking,
    actor_id: UUID | None,
    event_type: str,
    target_user_id: UUID | None = None,
    from_status: str | None = None,
    to_status: str | None = None,
    reference_id: UUID | None = None,
    note: str | None = None,
    is_internal: bool = False,
) -> BookingEvent:
    booking.event_sequence += 1
    event = BookingEvent(
        id=uuid4(),
        booking_id=booking.id,
        sequence=booking.event_sequence,
        actor_user_id=actor_id,
        target_user_id=target_user_id,
        event_type=event_type,
        from_status=from_status,
        to_status=to_status,
        reference_id=reference_id,
        note=note[:1000] if note else None,
        is_internal=is_internal,
    )
    session.add(event)
    create_booking_event_notifications(session, booking, event)
    return event


def _set_status(
    session: Session,
    *,
    booking: Booking,
    actor: AppUser,
    new_status: str,
) -> None:
    if booking.status == new_status:
        return
    previous = booking.status
    booking.status = new_status
    if new_status in {'cancelled', 'completed'}:
        from app.models import BookingLocationSharing
        sharing = session.scalar(select(BookingLocationSharing).where(BookingLocationSharing.booking_id == booking.id).with_for_update())
        if sharing:
            sharing.state = 'stopped'
            sharing.latitude = sharing.longitude = sharing.accuracy_meters = sharing.location_updated_at = None
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type="booking.status_changed",
        from_status=previous,
        to_status=new_status,
    )


def _get_booking(session: Session, booking_id: UUID, *, lock: bool = False) -> Booking:
    statement = select(Booking).where(Booking.id == booking_id)
    if lock:
        statement = statement.with_for_update().execution_options(
            populate_existing=True
        )
    booking = session.scalar(statement)
    if booking is None:
        raise _not_found()
    return booking


def _address_values(address: CustomerAddress | CustomerAddressInput) -> dict[str, Any]:
    return {
        "label": address.label,
        "recipient_name": address.recipient_name,
        "address_line1": address.address_line1,
        "address_line2": address.address_line2,
        "locality": address.locality,
        "city": address.city,
        "state": address.state,
        "postal_code": address.postal_code,
        "contact_phone": address.contact_phone,
        "latitude": address.latitude,
        "longitude": address.longitude,
        "location_accuracy_meters": address.location_accuracy_meters,
    }


def list_customer_addresses(session: Session, actor: AppUser) -> list[CustomerAddress]:
    addresses = list(
        session.scalars(
            select(CustomerAddress)
            .where(CustomerAddress.customer_user_id == actor.id)
            .order_by(
                CustomerAddress.is_default.desc(), CustomerAddress.updated_at.desc()
            )
        ).all()
    )
    for address in addresses:
        _record_location_access(
            session,
            actor=actor,
            address_id=address.id,
            actor_role="customer",
            has_coordinates=address.latitude is not None
            and address.longitude is not None,
        )
    return addresses


def create_customer_address(
    session: Session,
    actor: AppUser,
    request: CustomerAddressInput,
) -> CustomerAddress:
    if session.get(CustomerProfile, actor.id) is None:
        raise _error(
            "customer_profile_missing",
            "A customer profile is required to save addresses.",
        )
    data = request.model_dump()
    if data["is_default"]:
        session.query(CustomerAddress).filter(
            CustomerAddress.customer_user_id == actor.id
        ).update({CustomerAddress.is_default: False}, synchronize_session=False)
    address = CustomerAddress(customer_user_id=actor.id, **data)
    session.add(address)
    session.flush()
    _record_location_access(
        session,
        actor=actor,
        address_id=address.id,
        actor_role="customer",
        has_coordinates=address.latitude is not None and address.longitude is not None,
    )
    return address


def update_customer_address(
    session: Session,
    actor: AppUser,
    address_id: UUID,
    request: CustomerAddressUpdateRequest,
) -> CustomerAddress:
    address = session.scalar(
        select(CustomerAddress).where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == actor.id,
        )
    )
    if address is None:
        raise _not_found()
    changes = request.model_dump(exclude_unset=True)
    if (
        changes.get("latitude") is None
        and changes.get("longitude") is None
        and "latitude" in changes
    ):
        changes["location_accuracy_meters"] = None
    if changes.get("is_default") is True:
        session.query(CustomerAddress).filter(
            CustomerAddress.customer_user_id == actor.id,
            CustomerAddress.id != address.id,
        ).update({CustomerAddress.is_default: False}, synchronize_session=False)
    for field, value in changes.items():
        setattr(address, field, value)
    session.flush()
    _record_location_access(
        session,
        actor=actor,
        address_id=address.id,
        actor_role="customer",
        has_coordinates=address.latitude is not None and address.longitude is not None,
    )
    return address


def delete_customer_address(session: Session, actor: AppUser, address_id: UUID) -> None:
    address = session.scalar(
        select(CustomerAddress).where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == actor.id,
        )
    )
    if address is None:
        raise _not_found()
    session.delete(address)
    session.flush()


def create_booking(
    session: Session,
    actor: AppUser,
    request: BookingCreateRequest,
) -> UUID:
    if session.get(CustomerProfile, actor.id) is None:
        raise _error(
            "customer_profile_missing",
            "A customer profile is required to request service.",
        )
    service = session.scalar(
        select(Service)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .where(
            Service.slug == request.service_slug,
            Service.is_active.is_(True),
            ServiceCategory.is_active.is_(True),
        )
    )
    if service is None:
        raise _error(
            "service_unavailable",
            "Choose a service guide that is currently active in the catalog.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    if request.category_slug is not None:
        category = session.get(ServiceCategory, service.category_id)
        if category is None or category.slug != request.category_slug:
            raise _error('invalid_category', 'The selected category does not match this service.', 422)

    appliance_id: UUID | None = None
    if request.appliance_id is not None:
        appliance = session.scalar(
            select(Appliance).where(
                Appliance.id == request.appliance_id,
                Appliance.customer_user_id == actor.id,
            )
        )
        if appliance is None:
            raise _error(
                "invalid_appliance",
                "Select one of your own appliances to link to this booking.",
                status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if appliance.is_archived:
            raise _error(
                "invalid_appliance",
                "This appliance is archived and cannot be linked to a new booking.",
                status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        appliance_id = appliance.id

    timezone = ZoneInfo(request.timezone_name)
    local_now = datetime.now(timezone)
    if request.preferred_date < local_now.date() or (
        request.preferred_date == local_now.date()
        and request.preferred_start <= local_now.time().replace(tzinfo=None)
    ):
        raise _error(
            "invalid_preferred_window",
            "Choose a preferred time window that has not already passed.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    saved_address_id: UUID | None = None
    if request.address_id is not None:
        address = session.scalar(
            select(CustomerAddress).where(
                CustomerAddress.id == request.address_id,
                CustomerAddress.customer_user_id == actor.id,
            )
        )
        if address is None:
            raise _not_found()
        saved_address_id = address.id
        address_values = _address_values(address)
    else:
        assert request.new_address is not None
        address_values = _address_values(request.new_address)
        if request.save_new_address:
            saved_address = CustomerAddress(
                customer_user_id=actor.id,
                **request.new_address.model_dump(),
            )
            session.add(saved_address)
            session.flush()
            saved_address_id = saved_address.id

    booking = Booking(
        id=uuid4(),
        customer_user_id=actor.id,
        service_id=service.id,
        service_slug_snapshot=service.slug,
        service_title_snapshot=service.title,
        appliance_id=appliance_id,
        saved_address_id=saved_address_id,
        address_label=address_values["label"],
        recipient_name=address_values["recipient_name"],
        address_line1=address_values["address_line1"],
        address_line2=address_values["address_line2"],
        locality=address_values["locality"],
        city=address_values["city"],
        state=address_values["state"],
        postal_code=address_values["postal_code"],
        contact_phone=address_values["contact_phone"],
        latitude=address_values["latitude"],
        longitude=address_values["longitude"],
        location_accuracy_meters=address_values["location_accuracy_meters"],
        problem_description=request.problem_description,
        preferred_date=request.preferred_date,
        preferred_start=request.preferred_start,
        preferred_end=request.preferred_end,
        timezone_name=request.timezone_name,
        status="requested",
    )
    session.add(booking)
    session.flush()
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type="booking.created",
        to_status="requested",
    )
    return booking.id


def _eligible_coverage(
    session: Session,
    *,
    technician_user_id: UUID,
    booking: Booking,
) -> tuple[TechnicianCoverageArea, int | None] | None:
    service_is_active = session.scalar(
        select(Service.id)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .where(
            Service.id == booking.service_id,
            Service.is_active.is_(True),
            ServiceCategory.is_active.is_(True),
        )
    )
    if service_is_active is None:
        return None

    profile = session.scalar(
        select(TechnicianProfile)
        .join(AppUser, AppUser.id == TechnicianProfile.user_id)
        .join(UserRole, UserRole.user_id == AppUser.id)
        .where(
            TechnicianProfile.user_id == technician_user_id,
            TechnicianProfile.verification_status == "approved",
            AppUser.status == "active",
            UserRole.role_code == "technician",
        )
    )
    if profile is None:
        return None

    skill = session.scalar(
        select(TechnicianSkill).where(
            TechnicianSkill.technician_user_id == technician_user_id,
            TechnicianSkill.service_id == booking.service_id,
        )
    )
    if skill is None:
        return None

    coverage = session.scalars(
        select(TechnicianCoverageArea).where(
            TechnicianCoverageArea.technician_user_id == technician_user_id,
            TechnicianCoverageArea.is_active.is_(True)
        )
    ).all()
    for area in coverage:
        if (
            _normalized(area.area_name) == _normalized(booking.locality)
            and _normalized(area.city) == _normalized(booking.city)
            and _normalized(area.state) == _normalized(booking.state)
            and (
                not area.postal_code
                or _normalized(area.postal_code) == _normalized(booking.postal_code)
            )
        ):
            return area, skill.years_experience
    return None


def list_eligible_technicians(
    session: Session,
    booking_id: UUID,
) -> list[dict[str, Any]]:
    booking = _get_booking(session, booking_id)
    candidates = session.scalars(
        select(TechnicianProfile)
        .join(AppUser, AppUser.id == TechnicianProfile.user_id)
        .join(UserRole, UserRole.user_id == AppUser.id)
        .where(
            AppUser.status == "active",
            TechnicianProfile.verification_status == "approved",
            UserRole.role_code == "technician",
        )
        .order_by(TechnicianProfile.display_name)
    ).all()
    results = []
    for profile in candidates:
        eligible = _eligible_coverage(
            session,
            technician_user_id=profile.user_id,
            booking=booking,
        )
        if eligible is None:
            continue
        from app.services.marketplace import check_assignment_preferences
        try:
            check_assignment_preferences(session, booking, profile.user_id, lock=False)
        except HTTPException:
            continue
        coverage, years_experience = eligible
        results.append(
            {
                "user_id": profile.user_id,
                "display_name": profile.display_name,
                "coverage_area": coverage.area_name,
                "years_experience": years_experience,
            }
        )
    return results


def assign_booking(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingAssignmentRequest,
) -> UUID:
    if "admin" not in _roles(actor):
        raise _error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    booking = _get_booking(session, booking_id, lock=True)
    if booking.status not in {"requested", "assigned", "accepted", "preparing"}:
        raise _error(
            "invalid_assignment_state",
            "A booking can be assigned or reassigned only before the inspection begins.",
        )
    if booking.assigned_technician_user_id == request.technician_user_id:
        raise _error(
            "technician_already_assigned", "That technician is already assigned."
        )
    eligible = _eligible_coverage(
        session,
        technician_user_id=request.technician_user_id,
        booking=booking,
    )
    if eligible is None:
        raise _error(
            "technician_ineligible",
            "The technician must be active, approved, skilled for this service, and cover the requested area.",
        )

    from app.services.marketplace import check_assignment_preferences
    check_assignment_preferences(session, booking, request.technician_user_id)
    previous = booking.assigned_technician_user_id
    if previous is not None:
        if not request.note or len(request.note.strip()) < 10:
            raise _error('reassignment_reason_required', 'Reassignment requires a meaningful reason.', 422)
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=previous,
            event_type="booking.assignment.removed",
            note=request.note,
            is_internal=True,
        )
    if previous is not None:
        # Previous technician estimates and location consent never transfer.
        from app.models import BookingLocationSharing
        sharing = session.scalar(select(BookingLocationSharing).where(BookingLocationSharing.booking_id == booking.id).with_for_update())
        if sharing:
            sharing.state = 'stopped'
            sharing.latitude = sharing.longitude = sharing.accuracy_meters = sharing.location_updated_at = None
        previous_visit = session.scalar(select(BookingVisit).where(BookingVisit.booking_id == booking.id).with_for_update())
        if previous_visit:
            old_visit_status = previous_visit.status
            previous_visit.status = 'cancelled'
            previous_visit.eta_at = previous_visit.eta_source = None
            previous_visit.eta_updated_at = datetime.now(UTC)
            previous_visit.updated_by_user_id = actor.id
            _event(session, booking=booking, actor_id=actor.id, event_type='booking.visit.updated', from_status=old_visit_status, to_status='cancelled')
    booking.assigned_technician_user_id = request.technician_user_id
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        target_user_id=request.technician_user_id,
        event_type="booking.assignment.reassigned"
        if previous
        else "booking.assignment.assigned",
        is_internal=False,
    )
    from app.services.operations_audit import record_operations_audit
    record_operations_audit(session, actor=actor, entity_type="booking", entity_id=booking.id,
        action="booking.assigned", note=request.note, is_internal=True)
    if booking.status != "assigned":
        _set_status(session, booking=booking, actor=actor, new_status="assigned")
    return booking.id


def decide_assignment(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingAssignmentDecisionRequest,
) -> UUID:
    booking = _get_booking(session, booking_id, lock=True)
    if (
        "technician" not in _roles(actor)
        or booking.assigned_technician_user_id != actor.id
        or booking.status != "assigned"
    ):
        raise _error(
            "assignment_unavailable", "This booking is not assigned to your account."
        )
    if request.decision == 'accept' and request.rejection_reason is not None:
        raise _error('invalid_rejection_reason', 'Rejection reasons cannot accompany acceptance.', 422)
    if request.decision == "accept":
        from app.services.marketplace import check_assignment_preferences
        check_assignment_preferences(session, booking, actor.id)
        if (
            _eligible_coverage(session, technician_user_id=actor.id, booking=booking)
            is None
        ):
            raise _error(
                "technician_ineligible",
                "Your current profile no longer meets assignment requirements.",
            )
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=actor.id,
            event_type="booking.assignment.accepted",
        )
        _set_status(session, booking=booking, actor=actor, new_status="accepted")
    else:
        booking.assigned_technician_user_id = None
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=actor.id,
            event_type="booking.assignment.declined",
            note=f"Reason: {request.rejection_reason or 'not_specified'}." + (f" {request.note}" if request.note else ""),
            is_internal=True,
        )
        _set_status(session, booking=booking, actor=actor, new_status="requested")
    return booking.id


def _validate_technician_evidence(
    session: Session,
    *,
    booking: Booking,
    actor: AppUser,
    attachment_ids: list[UUID],
) -> list[BookingAttachment]:
    """Evidence must be available, private to this booking, and technician-uploaded."""

    if not attachment_ids:
        return []
    unique_ids = set(attachment_ids)
    attachments = list(
        session.scalars(
            select(BookingAttachment).where(
                BookingAttachment.id.in_(unique_ids),
                BookingAttachment.booking_id == booking.id,
                BookingAttachment.uploaded_by_user_id == actor.id,
                BookingAttachment.status == "available",
            )
        ).all()
    )
    if len(attachments) != len(unique_ids):
        raise _error(
            "invalid_evidence",
            "Evidence must be an available attachment uploaded by you to this booking.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    return attachments


def _withdraw_matching_offers(session: Session, booking: Booking) -> None:
    """Close outstanding invitations when the underlying request changes/closes."""

    from app.models import BookingMatching, BookingMatchOffer

    matching = session.get(BookingMatching, booking.id)
    if matching is not None and matching.state == "offers_pending":
        matching.state = "closed"
    session.execute(
        update(BookingMatchOffer)
        .where(
            BookingMatchOffer.booking_id == booking.id,
            BookingMatchOffer.state == "pending",
        )
        .values(state="withdrawn")
    )


def transition_technician_booking(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingTransitionRequest,
) -> UUID:
    booking = _get_booking(session, booking_id, lock=True)
    if (
        "technician" not in _roles(actor)
        or booking.assigned_technician_user_id != actor.id
    ):
        raise _error(
            "booking_unavailable",
            "This booking is not assigned to your account.",
            status.HTTP_404_NOT_FOUND,
        )

    required_statuses, next_status = TECHNICIAN_TRANSITIONS[request.action]
    if booking.status not in required_statuses:
        expected = " or ".join(sorted(required_statuses))
        raise _error(
            "invalid_booking_transition",
            f"This action requires the booking to be in {expected} status.",
        )

    if request.action == "start_work":
        current_quote = session.scalar(
            select(BookingQuote).where(
                BookingQuote.booking_id == booking.id,
                BookingQuote.is_current.is_(True),
                BookingQuote.status == "approved",
                BookingQuote.decision_by_user_id == booking.customer_user_id,
            )
        )
        if current_quote is None or current_quote.decided_at is None:
            raise _error(
                "customer_approval_required",
                "Paid repair work cannot start until the current quotation is approved by the customer.",
            )

    if request.action == "complete":
        if booking.completion_state != "not_submitted":
            raise _error(
                "completion_already_submitted",
                "Completion was already submitted for this booking.",
            )
        completion = BookingCompletion(
            id=uuid4(),
            booking_id=booking.id,
            submitted_by_user_id=actor.id,
            note=request.note,
            state="pending_customer",
        )
        session.add(completion)
        session.flush()
        for attachment in _validate_technician_evidence(
            session,
            booking=booking,
            actor=actor,
            attachment_ids=request.attachment_ids,
        ):
            session.add(
                BookingCompletionEvidence(
                    completion_id=completion.id,
                    attachment_id=attachment.id,
                )
            )
        booking.completion_state = "pending_confirmation"
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=actor.id,
            event_type="booking.completed",
            note=request.note,
        )
        _set_status(session, booking=booking, actor=actor, new_status=next_status)
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=booking.customer_user_id,
            event_type="booking.completion.submitted",
            reference_id=completion.id,
            note=(request.note or "")[:1000] or None,
        )
        create_service_history_for_booking(
            session,
            booking=booking,
            actor=actor,
            work_note=request.note,
        )
    else:
        event_type = {
            "start_preparation": "booking.preparation.started",
            "start_inspection": "booking.inspection.started",
            "start_work": "booking.work.started",
        }[request.action]
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=actor.id,
            event_type=event_type,
            note=request.note,
        )
        _set_status(session, booking=booking, actor=actor, new_status=next_status)
    session.flush()
    return booking.id


def add_booking_progress(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingProgressCreateRequest,
) -> UUID:
    """Record a technician progress note without changing lifecycle state."""

    booking = _get_booking(session, booking_id, lock=True)
    if (
        "technician" not in _roles(actor)
        or booking.assigned_technician_user_id != actor.id
    ):
        raise _error(
            "booking_unavailable",
            "This booking is not assigned to your account.",
            status.HTTP_404_NOT_FOUND,
        )
    if booking.status not in PROGRESS_RECORDABLE:
        raise _error(
            "progress_not_available",
            "Progress can be recorded only while the booking is active.",
        )
    progress = BookingProgressUpdate(
        id=uuid4(),
        booking_id=booking.id,
        author_user_id=actor.id,
        note=request.note,
    )
    session.add(progress)
    session.flush()
    for attachment in _validate_technician_evidence(
        session,
        booking=booking,
        actor=actor,
        attachment_ids=request.attachment_ids,
    ):
        session.add(
            BookingProgressEvidence(
                progress_id=progress.id,
                attachment_id=attachment.id,
            )
        )
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        target_user_id=booking.customer_user_id,
        event_type="booking.progress.recorded",
        reference_id=progress.id,
        note=request.note[:1000],
    )
    session.flush()
    return booking.id


def review_booking_completion(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingCompletionReviewRequest,
) -> UUID:
    """Customer confirms completion or reports an unresolved issue; never decides fault."""

    booking = _get_booking(session, booking_id, lock=True)
    if "customer" not in _roles(actor) or booking.customer_user_id != actor.id:
        raise _not_found()
    if booking.status != "completed":
        raise _error(
            "completion_not_available",
            "Completion review is available only after the technician marks work completed.",
        )
    target_state = (
        "confirmed" if request.decision == "confirm" else "issue_reported"
    )
    if booking.completion_state == target_state:
        return booking.id  # Safe repeated submission; no duplicate event or issue.
    if booking.completion_state != "pending_confirmation":
        raise _error(
            "completion_review_closed",
            "This completion has already been reviewed or is not awaiting review.",
        )
    completion = session.scalar(
        select(BookingCompletion)
        .where(BookingCompletion.booking_id == booking.id)
        .with_for_update()
    )
    if completion is None:
        raise _error(
            "completion_not_available",
            "No technician completion submission exists for this booking.",
        )
    now = datetime.now(UTC)
    completion.reviewed_by_user_id = actor.id
    completion.reviewed_at = now
    completion.review_note = request.note
    if request.decision == "confirm":
        completion.state = "confirmed"
        booking.completion_state = "confirmed"
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=booking.assigned_technician_user_id,
            event_type="booking.completion.confirmed",
            reference_id=completion.id,
            note=request.note,
        )
    else:
        completion.state = "issue_reported"
        booking.completion_state = "issue_reported"
        issue = BookingIssueReport(
            id=uuid4(),
            booking_id=booking.id,
            completion_id=completion.id,
            reported_by_user_id=actor.id,
            category=request.category,
            details=request.note or "",
            state="open",
        )
        session.add(issue)
        session.flush()
        history = session.scalar(
            select(ApplianceServiceHistory).where(
                ApplianceServiceHistory.booking_id == booking.id
            )
        )
        if history is not None:
            history.completion_status = "disputed"
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            target_user_id=booking.assigned_technician_user_id,
            event_type="booking.completion.issue_reported",
            reference_id=issue.id,
            note=(request.note or "")[:1000],
        )
    session.flush()
    return booking.id


def reschedule_booking(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingRescheduleRequest,
    actor_kind: Literal["customer", "admin"],
) -> UUID:
    """Apply an authorized preferred-window change while preserving old/new history."""

    booking = _get_booking(session, booking_id, lock=True)
    if actor_kind == "customer":
        if "customer" not in _roles(actor) or booking.customer_user_id != actor.id:
            raise _not_found()
        actor_role = "customer"
    else:
        if "admin" not in _roles(actor):
            raise _error(
                "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
            )
        actor_role = "admin"
    if booking.status not in RESCHEDULABLE:
        raise _error(
            "reschedule_not_allowed",
            "Only bookings that have not started repair work can be rescheduled.",
        )
    zone = ZoneInfo(request.timezone_name)
    new_start = datetime.combine(
        request.preferred_date, request.preferred_start, zone
    ).astimezone(UTC)
    if new_start <= datetime.now(UTC):
        raise _error(
            "reschedule_window_elapsed",
            "Choose a future preferred service window.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    visit = session.scalar(
        select(BookingVisit).where(BookingVisit.booking_id == booking.id)
    )
    if visit is not None and visit.status in {"en_route", "arrived", "completed"}:
        raise _error(
            "reschedule_visit_active",
            "This visit is already underway. Contact support instead of rescheduling.",
        )

    from app.services import booking_matching

    if booking.assigned_technician_user_id is not None:
        session.scalar(
            select(TechnicianProfile)
            .where(
                TechnicianProfile.user_id == booking.assigned_technician_user_id
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        preference = session.scalar(
            select(TechnicianAvailabilityPreference)
            .where(
                TechnicianAvailabilityPreference.technician_user_id
                == booking.assigned_technician_user_id
            )
            .execution_options(populate_existing=True)
        )
        probe = SimpleNamespace(
            preferred_date=request.preferred_date,
            preferred_start=request.preferred_start,
            preferred_end=request.preferred_end,
            timezone_name=request.timezone_name,
        )
        if not booking_matching._declared_available(probe, preference):
            raise _error(
                "technician_unavailable_for_reschedule",
                "The assigned technician's declared schedule does not cover the new window.",
            )
        start_utc, end_utc = booking_matching._window(probe)
        neighbors = session.scalars(
            select(Booking)
            .where(
                Booking.assigned_technician_user_id
                == booking.assigned_technician_user_id,
                Booking.id != booking.id,
                Booking.status.not_in(["completed", "cancelled"]),
                Booking.preferred_date
                >= request.preferred_date - timedelta(days=2),
                Booking.preferred_date
                <= request.preferred_date + timedelta(days=2),
            )
            .limit(1001)
        ).all()
        if len(neighbors) > 1000:
            raise _error(
                "reschedule_capacity",
                "Schedule checks are temporarily unavailable. Please try again.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if any(
            start_utc < booking_matching._window(other)[1]
            and end_utc > booking_matching._window(other)[0]
            for other in neighbors
        ):
            raise _error(
                "technician_unavailable_for_reschedule",
                "The assigned technician has another booking in the new window.",
            )

    previous = (
        booking.preferred_date,
        booking.preferred_start,
        booking.preferred_end,
        booking.timezone_name,
    )
    reschedule = BookingReschedule(
        id=uuid4(),
        booking_id=booking.id,
        actor_user_id=actor.id,
        actor_role=actor_role,
        previous_date=previous[0],
        previous_start=previous[1],
        previous_end=previous[2],
        previous_timezone=previous[3],
        new_date=request.preferred_date,
        new_start=request.preferred_start,
        new_end=request.preferred_end,
        new_timezone=request.timezone_name,
        reason=request.reason,
    )
    session.add(reschedule)
    booking.preferred_date = request.preferred_date
    booking.preferred_start = request.preferred_start
    booking.preferred_end = request.preferred_end
    booking.timezone_name = request.timezone_name
    if visit is not None and visit.status == "scheduled":
        # A stale ETA must not be presented as a fresh estimate after a reschedule.
        visit.status = "scheduled"
        visit.eta_at = None
        visit.eta_source = None
        visit.eta_updated_at = None
        visit.updated_by_user_id = actor.id
    _withdraw_matching_offers(session, booking)
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        target_user_id=booking.assigned_technician_user_id,
        event_type="booking.rescheduled",
        from_status=booking.status,
        to_status=booking.status,
        reference_id=reschedule.id,
        note=(
            f"Preferred window changed from {previous[0].isoformat()} "
            f"{previous[1].isoformat()}-{previous[2].isoformat()} {previous[3]} "
            f"to {request.preferred_date.isoformat()} "
            f"{request.preferred_start.isoformat()}-{request.preferred_end.isoformat()} "
            f"{request.timezone_name}. Reason: {request.reason}"
        )[:1000],
    )
    session.flush()
    return booking.id


def update_booking_visit(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingVisitUpdateRequest,
) -> UUID:
    """Record a technician/admin-submitted visit update without acquiring live location."""

    booking = _get_booking(session, booking_id, lock=True)
    roles = _roles(actor)
    is_admin = "admin" in roles
    is_assigned_technician = (
        "technician" in roles and booking.assigned_technician_user_id == actor.id
    )
    if not is_admin and not is_assigned_technician:
        raise _not_found()
    if booking.status not in {
        "accepted",
        "preparing",
        "inspection_pending",
        "quote_pending",
        "quote_rejected",
        "approved",
        "in_progress",
    }:
        raise _error(
            "visit_not_available",
            "Visit updates are available only after the assigned technician accepts the booking.",
        )

    visit = session.scalar(
        select(BookingVisit)
        .where(BookingVisit.booking_id == booking.id)
        .with_for_update()
    )
    previous_status = visit.status if visit is not None else None
    allowed_next = {
        None: {"scheduled"},
        "scheduled": {"scheduled", "en_route", "cancelled"},
        "en_route": {"en_route", "arrived", "cancelled"},
        "arrived": {"arrived", "completed"},
        "completed": set(),
        "cancelled": set(),
    }
    if request.status not in allowed_next.get(previous_status, set()):
        raise _error(
            "invalid_visit_transition",
            "Visit status must progress from scheduled to en route, arrived, then completed; a visit may also be cancelled.",
        )

    eta_at = request.eta_at.astimezone(UTC) if request.eta_at is not None else None
    if visit is None:
        visit = BookingVisit(
            booking_id=booking.id,
            status=request.status,
            eta_at=eta_at,
            updated_by_user_id=actor.id,
        )
        session.add(visit)
        session.flush()
    else:
        visit.status = request.status
        visit.eta_at = eta_at
        visit.updated_by_user_id = actor.id
        session.flush()

    # Only label estimates as manual, attributed to the authenticated role.
    visit.eta_source = ("admin_manual" if is_admin else "technician_manual") if eta_at else None
    visit.eta_updated_at = datetime.now(UTC) if eta_at else None

    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        target_user_id=booking.assigned_technician_user_id,
        event_type="booking.visit.updated",
        from_status=previous_status,
        to_status=request.status,
        reference_id=visit.id,
        note=f"Visit status updated to {request.status}.",
    )
    session.flush()
    return visit.id


def cancel_booking(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingCancelRequest,
    actor_kind: Literal["customer", "admin"],
) -> UUID:
    booking = _get_booking(session, booking_id, lock=True)
    if actor_kind == "customer":
        if "customer" not in _roles(actor) or booking.customer_user_id != actor.id:
            raise _not_found()
        if booking.status not in CUSTOMER_CANCELLABLE:
            raise _error(
                "cancellation_not_allowed",
                "Customers may cancel only before work begins. Contact an admin for help after work starts.",
            )
    elif "admin" not in _roles(actor):
        raise _error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )

    if booking.status in {"cancelled", "completed"}:
        raise _error(
            "booking_already_closed",
            "A completed or cancelled booking cannot be cancelled again.",
        )
    previous = booking.status
    booking.cancellation_reason = request.reason
    booking.cancelled_by_user_id = actor.id
    booking.cancelled_by_role = actor_kind
    booking.cancelled_at = datetime.now(UTC)
    _withdraw_matching_offers(session, booking)
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type="booking.cancelled",
        from_status=previous,
        to_status="cancelled",
        note=request.reason,
    )
    _set_status(session, booking=booking, actor=actor, new_status="cancelled")
    return booking.id


def update_booking_escalation(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingEscalationRequest,
) -> UUID:
    if "admin" not in _roles(actor):
        raise _error(
            "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
        )
    booking = _get_booking(session, booking_id, lock=True)
    if request.status == "resolved" and booking.escalation_status != "escalated":
        raise _error(
            "invalid_escalation_transition",
            "Only an escalated booking can be resolved.",
        )
    if request.status == "escalated" and booking.escalation_status == "escalated":
        raise _error("already_escalated", "This booking is already escalated.")

    previous = booking.escalation_status
    booking.escalation_status = request.status
    booking.escalation_reason = request.reason
    booking.escalation_updated_by_user_id = actor.id
    booking.escalation_updated_at = datetime.now(UTC)
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type=f"booking.escalation.{request.status}",
        note=request.reason,
        is_internal=True,
    )
    if previous == "resolved" and request.status == "escalated":
        _event(
            session,
            booking=booking,
            actor_id=actor.id,
            event_type="booking.escalation.reopened",
            is_internal=True,
        )
    return booking.id


def create_booking_quote(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    request: BookingQuoteCreateRequest,
) -> UUID:
    booking = _get_booking(session, booking_id, lock=True)
    actor_roles = _roles(actor)
    if "admin" not in actor_roles:
        if (
            "technician" not in actor_roles
            or booking.assigned_technician_user_id != actor.id
        ):
            raise _error(
                "booking_unavailable",
                "Only the assigned technician or an admin may prepare a quote.",
                status.HTTP_404_NOT_FOUND,
            )
        if (
            _eligible_coverage(session, technician_user_id=actor.id, booking=booking)
            is None
        ):
            raise _error(
                "technician_ineligible",
                "Your current profile no longer meets assignment requirements.",
            )
    if booking.status not in QUOTE_EDITABLE_STATES:
        raise _error(
            "quote_not_allowed",
            "A quotation can be created after inspection and revised only before work begins.",
        )

    latest_version = (
        session.scalar(
            select(func.max(BookingQuote.version)).where(
                BookingQuote.booking_id == booking.id
            )
        )
        or 0
    )
    revision_reason = (
        request.revision_reason.strip() if request.revision_reason else None
    )
    if latest_version and (revision_reason is None or len(revision_reason) < 10):
        # Phase15: every revision of an existing quotation must carry a
        # recorded reason; the audit event and quote row keep it permanently.
        raise _error(
            "quote_revision_reason_required",
            "Revising an existing quotation requires a reason of at least 10 "
            "characters so the customer and auditors can see why the price "
            "changed.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    items_total = sum(item.quantity * item.unit_amount_paise for item in request.items)

    # Phase15: platform-managed lines come only from enabled, audited pricing
    # rules; technicians can never author them. Phase 15 emits no discount or
    # wallet-credit lines (reserved Phase 49 decision).
    from app.services import pricing as pricing_service

    platform_lines = pricing_service.configured_platform_lines(
        session, technician_total_paise=items_total
    )
    platform_total = sum(line["line_total_paise"] for line in platform_lines)
    if items_total + platform_total > MAX_QUOTE_TOTAL_PAISE:
        raise _error(
            "quote_total_too_large",
            "The quotation exceeds the supported amount.",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    current_quote = session.scalar(
        select(BookingQuote).where(
            BookingQuote.booking_id == booking.id,
            BookingQuote.is_current.is_(True),
        )
    )
    if current_quote is not None:
        if current_quote.status == "pending" and _utc(
            current_quote.expires_at
        ) <= datetime.now(UTC):
            current_quote.status = "expired"
        else:
            current_quote.status = "superseded"
        current_quote.is_current = False

    # Technician-supplied parts always name their seller. A technician quotes
    # as themselves; an admin-issued quote names the responsible assigned
    # technician, because FixNear never sells parts.
    if "technician" in actor_roles and booking.assigned_technician_user_id == actor.id:
        parts_seller_user_id = actor.id
    else:
        parts_seller_user_id = booking.assigned_technician_user_id or actor.id

    quote = BookingQuote(
        id=uuid4(),
        booking_id=booking.id,
        version=latest_version + 1,
        status="pending",
        is_current=True,
        currency="INR",
        total_paise=items_total + platform_total,
        technician_notes=request.technician_notes,
        revision_reason=revision_reason,
        expires_at=request.expires_at,
        created_by_user_id=actor.id,
    )
    quote.line_items = [
        BookingQuoteLineItem(
            position=position,
            line_type=item.line_type,
            line_source="technician",
            description=item.description,
            quantity=item.quantity,
            unit_amount_paise=item.unit_amount_paise,
            line_total_paise=item.quantity * item.unit_amount_paise,
            seller_user_id=(
                parts_seller_user_id if item.line_type == "part" else None
            ),
            warranty_note=(
                item.warranty_note if item.line_type == "part" else None
            ),
            return_note=item.return_note if item.line_type == "part" else None,
            availability_note=(
                item.availability_note if item.line_type == "part" else None
            ),
        )
        for position, item in enumerate(request.items)
    ] + [
        BookingQuoteLineItem(
            position=len(request.items) + offset,
            line_type=line["line_type"],
            line_source="platform",
            description=line["description"],
            quantity=line["quantity"],
            unit_amount_paise=line["unit_amount_paise"],
            line_total_paise=line["line_total_paise"],
        )
        for offset, line in enumerate(platform_lines)
    ]
    session.add(quote)
    session.flush()
    old_status = booking.status
    _set_status(session, booking=booking, actor=actor, new_status="quote_pending")
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type="quote.revised" if latest_version else "quote.created",
        reference_id=quote.id,
        from_status=old_status if old_status != "quote_pending" else None,
        to_status="quote_pending" if old_status != "quote_pending" else None,
        note=(
            f"Revision reason: {revision_reason}" if latest_version and revision_reason else None
        ),
    )
    return quote.id


def decide_booking_quote(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    quote_id: UUID,
    request: QuoteDecisionRequest,
) -> UUID:
    booking = _get_booking(session, booking_id, lock=True)
    if "customer" not in _roles(actor) or booking.customer_user_id != actor.id:
        raise _not_found()
    quote = session.scalar(
        select(BookingQuote).where(
            BookingQuote.id == quote_id,
            BookingQuote.booking_id == booking.id,
            BookingQuote.is_current.is_(True),
        )
    )
    if quote is None:
        raise _error(
            "quote_unavailable",
            "Only the current quotation can be approved or rejected.",
        )
    if booking.status != "quote_pending" or quote.status != "pending":
        raise _error(
            "quote_not_pending",
            "This quotation is no longer awaiting a customer decision.",
        )
    if _utc(quote.expires_at) <= datetime.now(UTC):
        raise _error(
            "quote_expired", "This quotation has expired. Ask for a revised quotation."
        )

    previous_status = booking.status
    quote.status = request.decision
    quote.decision_by_user_id = actor.id
    quote.decided_at = datetime.now(UTC)
    quote.decision_note = request.note
    next_status = "approved" if request.decision == "approved" else "quote_rejected"
    _set_status(session, booking=booking, actor=actor, new_status=next_status)
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type=f"quote.{request.decision}",
        reference_id=quote.id,
        from_status=previous_status,
        to_status=next_status,
        note=request.note,
    )
    return booking.id


def _check_access(
    booking: Booking, actor: AppUser, viewer: Literal["customer", "technician", "admin"]
) -> None:
    if viewer == "admin":
        if "admin" not in _roles(actor):
            raise _error(
                "forbidden", "An admin role is required.", status.HTTP_403_FORBIDDEN
            )
    elif viewer == "customer":
        if "customer" not in _roles(actor) or booking.customer_user_id != actor.id:
            raise _not_found()
    elif (
        "technician" not in _roles(actor)
        or booking.assigned_technician_user_id != actor.id
    ):
        raise _not_found()


def _quote_payload(
    quote: BookingQuote, session: Session | None = None
) -> dict[str, Any]:
    expired = quote.status == "pending" and _utc(quote.expires_at) <= datetime.now(UTC)
    seller_names: dict[UUID, str | None] = {}
    if session is not None:
        for item in quote.line_items:
            if item.seller_user_id is not None and item.seller_user_id not in seller_names:
                profile = session.get(TechnicianProfile, item.seller_user_id)
                seller_names[item.seller_user_id] = (
                    profile.display_name if profile else None
                )
    return {
        "id": quote.id,
        "version": quote.version,
        "status": "expired" if expired else quote.status,
        "is_current": quote.is_current,
        "currency": quote.currency,
        "total_paise": quote.total_paise,
        "technician_notes": quote.technician_notes,
        "revision_reason": quote.revision_reason,
        "issued_at": quote.issued_at,
        "expires_at": quote.expires_at,
        "is_expired": expired,
        "created_by_user_id": quote.created_by_user_id,
        "decision_by_user_id": quote.decision_by_user_id,
        "decided_at": quote.decided_at,
        "decision_note": quote.decision_note,
        "line_items": [
            {
                "id": item.id,
                "position": item.position,
                "line_type": item.line_type,
                "line_source": item.line_source,
                "description": item.description,
                "quantity": item.quantity,
                "unit_amount_paise": item.unit_amount_paise,
                "line_total_paise": item.line_total_paise,
                "seller_user_id": item.seller_user_id,
                "seller_name": (
                    seller_names.get(item.seller_user_id)
                    if item.seller_user_id is not None
                    else None
                ),
                "warranty_note": item.warranty_note,
                "return_note": item.return_note,
                "availability_note": item.availability_note,
            }
            for item in quote.line_items
        ],
    }


def _summary_payload(
    session: Session,
    booking: Booking,
    *,
    include_location: bool = True,
) -> dict[str, Any]:
    quote = session.scalar(
        select(BookingQuote).where(
            BookingQuote.booking_id == booking.id,
            BookingQuote.is_current.is_(True),
        )
    )
    assigned_name = None
    if booking.assigned_technician_user_id is not None:
        profile = session.get(TechnicianProfile, booking.assigned_technician_user_id)
        assigned_name = profile.display_name if profile else None
    quote_status = None
    if quote:
        quote_status = _quote_payload(quote, session)["status"]
    return {
        "id": booking.id,
        "booking_reference": f"FN-{str(booking.id).upper()}",
        "service_slug": booking.service_slug_snapshot,
        "service_title": booking.service_title_snapshot,
        "appliance_id": booking.appliance_id,
        "status": booking.status,
        "completion_state": booking.completion_state,
        "preferred_date": booking.preferred_date,
        "preferred_start": booking.preferred_start,
        "preferred_end": booking.preferred_end,
        "timezone_name": booking.timezone_name,
        "address_locality": booking.locality if include_location else None,
        "city": booking.city if include_location else None,
        "assigned_technician_user_id": booking.assigned_technician_user_id,
        "assigned_technician_name": assigned_name,
        "current_quote_total_paise": quote.total_paise if quote else None,
        "current_quote_status": quote_status,
        "escalation_status": booking.escalation_status,
        "created_at": booking.created_at,
        "updated_at": booking.updated_at,
        "version": booking.version,
    }


def _visit_payload(visit: BookingVisit | None) -> dict[str, Any] | None:
    if visit is None:
        return None
    return {
        "id": visit.id,
        "booking_id": visit.booking_id,
        "status": visit.status,
        "eta_at": visit.eta_at if visit.eta_source and visit.eta_updated_at else None,
        "eta_source": visit.eta_source,
        "eta_updated_at": visit.eta_updated_at,
        "updated_by_user_id": visit.updated_by_user_id,
        "updated_at": visit.updated_at,
        "live_tracking_status": "unavailable",
    }


def _evidence_payload(attachment: BookingAttachment) -> dict[str, Any]:
    return {
        "attachment_id": attachment.id,
        "original_filename": attachment.original_filename,
        "content_type": attachment.content_type,
        "size_bytes": attachment.size_bytes,
        "status": attachment.status,
    }


def _completion_payload(
    session: Session, booking: Booking
) -> dict[str, Any] | None:
    completion = session.scalar(
        select(BookingCompletion).where(BookingCompletion.booking_id == booking.id)
    )
    if completion is None:
        return None
    evidence = session.scalars(
        select(BookingAttachment)
        .join(
            BookingCompletionEvidence,
            BookingCompletionEvidence.attachment_id == BookingAttachment.id,
        )
        .where(BookingCompletionEvidence.completion_id == completion.id)
        .order_by(BookingAttachment.created_at)
    ).all()
    issue = session.scalar(
        select(BookingIssueReport)
        .where(BookingIssueReport.completion_id == completion.id)
        .order_by(BookingIssueReport.created_at.desc())
        .limit(1)
    )
    technician = session.get(TechnicianProfile, completion.submitted_by_user_id)
    return {
        "id": completion.id,
        "state": completion.state,
        "note": completion.note,
        "submitted_by_user_id": completion.submitted_by_user_id,
        "submitted_by_name": technician.display_name if technician else None,
        "submitted_at": completion.submitted_at,
        "reviewed_by_user_id": completion.reviewed_by_user_id,
        "reviewed_at": completion.reviewed_at,
        "review_note": completion.review_note,
        "evidence": [_evidence_payload(item) for item in evidence],
        "issue": (
            {
                "id": issue.id,
                "category": issue.category,
                "details": issue.details,
                "state": issue.state,
                "created_at": issue.created_at,
            }
            if issue is not None
            else None
        ),
    }


def _progress_payloads(
    session: Session, booking: Booking
) -> list[dict[str, Any]]:
    rows = list(
        session.scalars(
            select(BookingProgressUpdate)
            .where(BookingProgressUpdate.booking_id == booking.id)
            .order_by(
                BookingProgressUpdate.created_at.desc(),
                BookingProgressUpdate.id,
            )
            .limit(100)
        ).all()
    )
    if not rows:
        return []
    progress_ids = [row.id for row in rows]
    evidence_rows = session.execute(
        select(BookingProgressEvidence, BookingAttachment)
        .join(
            BookingAttachment,
            BookingAttachment.id == BookingProgressEvidence.attachment_id,
        )
        .where(BookingProgressEvidence.progress_id.in_(progress_ids))
        .order_by(BookingProgressEvidence.created_at)
    ).all()
    evidence_by_progress: dict[UUID, list[dict[str, Any]]] = {
        progress_id: [] for progress_id in progress_ids
    }
    for link, attachment in evidence_rows:
        evidence_by_progress[link.progress_id].append(_evidence_payload(attachment))
    author_ids = {row.author_user_id for row in rows}
    authors = {
        profile.user_id: profile.display_name
        for profile in session.scalars(
            select(TechnicianProfile).where(
                TechnicianProfile.user_id.in_(author_ids)
            )
        ).all()
    }
    return [
        {
            "id": row.id,
            "note": row.note,
            "author_user_id": row.author_user_id,
            "author_name": authors.get(row.author_user_id),
            "created_at": row.created_at,
            "evidence": evidence_by_progress[row.id],
        }
        for row in rows
    ]


def _reschedule_payloads(
    session: Session, booking: Booking
) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(BookingReschedule)
        .where(BookingReschedule.booking_id == booking.id)
        .order_by(BookingReschedule.created_at.desc(), BookingReschedule.id)
        .limit(100)
    ).all()
    return [
        {
            "id": row.id,
            "actor_user_id": row.actor_user_id,
            "actor_role": row.actor_role,
            "previous_date": row.previous_date,
            "previous_start": row.previous_start,
            "previous_end": row.previous_end,
            "previous_timezone": row.previous_timezone,
            "new_date": row.new_date,
            "new_start": row.new_start,
            "new_end": row.new_end,
            "new_timezone": row.new_timezone,
            "reason": row.reason,
            "created_at": row.created_at,
        }
        for row in rows
    ]


def read_booking_detail(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    viewer: Literal["customer", "technician", "admin"],
) -> dict[str, Any]:
    booking = _get_booking(session, booking_id)
    _check_access(booking, actor, viewer)
    technician_can_view_location = (
        viewer == "technician" and booking.status in TECHNICIAN_LOCATION_STATUSES
    )
    can_view_exact_location = (
        viewer in {"customer", "admin"} or technician_can_view_location
    )
    if can_view_exact_location:
        _record_location_access(
            session,
            actor=actor,
            booking_id=booking.id,
            actor_role=viewer,
            has_coordinates=booking.latitude is not None
            and booking.longitude is not None,
        )
    visit = session.scalar(
        select(BookingVisit).where(BookingVisit.booking_id == booking.id)
    )
    quotes = session.scalars(
        select(BookingQuote)
        .where(BookingQuote.booking_id == booking.id)
        .order_by(BookingQuote.version)
    ).all()
    events_statement = (
        select(BookingEvent)
        .where(BookingEvent.booking_id == booking.id)
        .order_by(BookingEvent.sequence)
    )
    if viewer != "admin":
        events_statement = events_statement.where(BookingEvent.is_internal.is_(False))
    events = session.scalars(events_statement).all()
    customer = session.get(CustomerProfile, booking.customer_user_id)
    appliance = session.scalar(select(Appliance).where(Appliance.id == booking.appliance_id,
        Appliance.customer_user_id == booking.customer_user_id)) if booking.appliance_id and can_view_exact_location else None
    pre_acceptance = viewer == 'technician' and booking.status == 'assigned'
    completion = _completion_payload(session, booking)
    progress_updates = _progress_payloads(session, booking)
    reschedules = _reschedule_payloads(session, booking)
    service_history = session.scalar(
        select(ApplianceServiceHistory).where(
            ApplianceServiceHistory.booking_id == booking.id
        )
    )
    # Local import breaks the booking_invoices -> booking_management cycle.
    from app.services.booking_invoices import booking_invoice_payloads

    return {
        **_summary_payload(
            session,
            booking,
            include_location=can_view_exact_location,
        ),
        "appliance": {field: getattr(appliance, field) for field in ['name', 'category', 'brand', 'model_number']} if appliance else None,
        "customer_user_id": booking.customer_user_id,
        "customer_display_name": customer.display_name if customer else None,
        "service_id": booking.service_id,
        "address": (
            {
                "label": booking.address_label,
                "recipient_name": booking.recipient_name,
                "address_line1": booking.address_line1,
                "address_line2": booking.address_line2,
                "locality": booking.locality,
                "city": booking.city,
                "state": booking.state,
                "postal_code": booking.postal_code,
                # Phase14: a blocked calling integration must not reveal a
                # customer's personal number through the legacy detail path.
                "contact_phone": None if viewer == "technician" else booking.contact_phone,
                "latitude": booking.latitude,
                "longitude": booking.longitude,
                "location_accuracy_meters": booking.location_accuracy_meters,
            }
            if can_view_exact_location
            else None
        ),
        "location_access_limited": viewer == "technician"
        and not can_view_exact_location,
        "problem_description": booking.problem_description if can_view_exact_location else "Customer issue details become available after accepting this assignment.",
        "cancellation_reason": booking.cancellation_reason,
        "cancelled_at": booking.cancelled_at,
        "cancelled_by_user_id": booking.cancelled_by_user_id,
        "cancelled_by_role": booking.cancelled_by_role,
        "escalation_reason": booking.escalation_reason if viewer == "admin" else None,
        "visit": _visit_payload(visit) if can_view_exact_location else None,
        "quotes": [] if pre_acceptance else [_quote_payload(quote, session) for quote in quotes],
        # Phase15 invoices are authorized through this same participant check.
        "invoices": (
            [] if pre_acceptance else booking_invoice_payloads(session, booking.id)
        ),
        "completion": completion,
        "progress_updates": [] if pre_acceptance else progress_updates,
        "reschedules": [] if pre_acceptance else reschedules,
        "service_record": (
            {
                "appliance_id": service_history.appliance_id,
                "service_history_id": service_history.id,
            }
            if service_history is not None
            else None
        ),
        "events": [
            {
                "id": event.id,
                "sequence": event.sequence,
                "event_type": event.event_type,
                "actor_user_id": event.actor_user_id,
                "target_user_id": event.target_user_id,
                "from_status": event.from_status,
                "to_status": event.to_status,
                "reference_id": event.reference_id,
                "note": event.note
                if not pre_acceptance and (viewer == "admin" or not event.is_internal)
                else None,
                "is_internal": event.is_internal if viewer == "admin" else False,
                "created_at": event.created_at,
            }
            for event in events
        ],
    }


def _list_response(
    session: Session,
    bookings: list[Booking],
    total: int,
    *,
    viewer: Literal["customer", "technician", "admin"],
) -> dict[str, Any]:
    return {
        "items": [
            _summary_payload(
                session,
                booking,
                # Technician list cards stay location-free; exact reads occur only in the
                # audited detail endpoint after the assignment has been accepted.
                include_location=viewer != "technician",
            )
            for booking in bookings
        ],
        "total": total,
    }


def list_customer_bookings(
    session: Session,
    *,
    actor: AppUser,
    booking_status: str | None,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    statement = select(Booking).where(Booking.customer_user_id == actor.id)
    count_statement = (
        select(func.count())
        .select_from(Booking)
        .where(Booking.customer_user_id == actor.id)
    )
    if booking_status:
        statement = statement.where(Booking.status == booking_status)
        count_statement = count_statement.where(Booking.status == booking_status)
    total = session.scalar(count_statement) or 0
    bookings = list(
        session.scalars(
            statement.order_by(Booking.created_at.desc()).limit(limit).offset(offset)
        ).all()
    )
    return _list_response(session, bookings, total, viewer="customer")


def list_technician_bookings(
    session: Session,
    *,
    actor: AppUser,
    booking_status: str | None,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    statement = select(Booking).where(Booking.assigned_technician_user_id == actor.id)
    count_statement = (
        select(func.count())
        .select_from(Booking)
        .where(Booking.assigned_technician_user_id == actor.id)
    )
    if booking_status:
        statement = statement.where(Booking.status == booking_status)
        count_statement = count_statement.where(Booking.status == booking_status)
    total = session.scalar(count_statement) or 0
    bookings = list(
        session.scalars(
            statement.order_by(Booking.created_at.desc()).limit(limit).offset(offset)
        ).all()
    )
    return _list_response(session, bookings, total, viewer="technician")


def list_admin_bookings(
    session: Session,
    *,
    booking_status: str | None,
    escalation_status: str | None,
    service_slug: str | None,
    technician_user_id: UUID | None,
    date_from: date | None,
    date_to: date | None,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    statement = select(Booking)
    filters = []
    if booking_status:
        filters.append(Booking.status == booking_status)
    if escalation_status:
        filters.append(Booking.escalation_status == escalation_status)
    if service_slug:
        filters.append(Booking.service_slug_snapshot == service_slug)
    if technician_user_id:
        filters.append(Booking.assigned_technician_user_id == technician_user_id)
    if date_from:
        filters.append(Booking.preferred_date >= date_from)
    if date_to:
        filters.append(Booking.preferred_date <= date_to)
    if filters:
        from sqlalchemy import and_

        condition = and_(*filters)
        statement = statement.where(condition)
        count_statement = select(func.count()).select_from(Booking).where(condition)
    else:
        count_statement = select(func.count()).select_from(Booking)
    total = session.scalar(count_statement) or 0
    bookings = list(
        session.scalars(
            statement.order_by(Booking.created_at.desc()).limit(limit).offset(offset)
        ).all()
    )
    return _list_response(session, bookings, total, viewer="admin")


def _create_attachment_intent(
    session: Session,
    *,
    actor: AppUser,
    booking: Booking,
    original_filename: str,
    content_type: str,
    size_bytes: int,
    storage: BookingAttachmentStorage | None,
) -> dict[str, Any]:
    if storage is None:
        raise _error(
            "attachment_storage_unavailable",
            "File uploads are not configured. You can still submit a booking without attachments.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    attachment_id = uuid4()
    intent = storage.create_upload_intent(
        booking_id=booking.id,
        attachment_id=attachment_id,
        original_filename=original_filename,
        content_type=content_type,
        size_bytes=size_bytes,
    )
    attachment = BookingAttachment(
        id=attachment_id,
        booking_id=booking.id,
        uploaded_by_user_id=actor.id,
        original_filename=original_filename,
        content_type=content_type,
        size_bytes=size_bytes,
        status="pending_upload",
        storage_provider=intent.provider,
        storage_key=intent.object_key,
    )
    from app.services.private_media import register_intent

    register_intent(session, actor, attachment, intent)
    session.add(attachment)
    _event(
        session,
        booking=booking,
        actor_id=actor.id,
        event_type="booking.attachment.upload_intent_created",
        reference_id=attachment.id,
    )
    session.flush()
    return {
        "attachment_id": attachment.id,
        "upload_url": intent.upload_url,
        "headers": intent.headers,
        "expires_at": intent.expires_at,
    }


def create_booking_attachment_intent(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    original_filename: str,
    content_type: str,
    size_bytes: int,
    storage: BookingAttachmentStorage | None,
) -> dict[str, Any]:
    """Customer-owned booking attachment intent."""

    booking = _get_booking(session, booking_id)
    _check_access(booking, actor, "customer")
    return _create_attachment_intent(
        session,
        actor=actor,
        booking=booking,
        original_filename=original_filename,
        content_type=content_type,
        size_bytes=size_bytes,
        storage=storage,
    )


def create_technician_attachment_intent(
    session: Session,
    *,
    actor: AppUser,
    booking_id: UUID,
    original_filename: str,
    content_type: str,
    size_bytes: int,
    storage: BookingAttachmentStorage | None,
) -> dict[str, Any]:
    """Assigned-technician evidence upload intent for active work only."""

    booking = _get_booking(session, booking_id)
    if (
        "technician" not in _roles(actor)
        or booking.assigned_technician_user_id != actor.id
    ):
        raise _not_found()
    if booking.status not in PROGRESS_RECORDABLE:
        raise _error(
            "attachment_not_available",
            "Evidence can be added only while the booking is active.",
        )
    return _create_attachment_intent(
        session,
        actor=actor,
        booking=booking,
        original_filename=original_filename,
        content_type=content_type,
        size_bytes=size_bytes,
        storage=storage,
    )
