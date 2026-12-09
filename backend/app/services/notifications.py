"""Server-controlled in-app notifications from selected persisted booking events.

The event and notification are added to the same caller-owned transaction.
The existing durable delivery outbox is reused; no external sender is enabled.
"""

from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    Booking,
    BookingEvent,
    BookingMatchOffer,
    BookingMatching,
    InAppNotification,
    NotificationPreference,
    UserRole,
)
from app.models.notification_delivery import NotificationDelivery

# Static copy only. Never include customer notes, addresses or personal data.
COPY = {
    "booking.created": (
        "booking",
        "Booking requested",
        "Your booking request was recorded.",
        "customer",
    ),
    "booking.assignment.removed": (
        "booking",
        "Assignment removed",
        "You are no longer assigned to this booking.",
        "removed",
    ),
    "booking.escalation.escalated": (
        "support",
        "Booking escalated",
        "Your booking was escalated for support review.",
        "customer",
    ),
    "booking.escalation.resolved": (
        "support",
        "Escalation reviewed",
        "The booking escalation was reviewed.",
        "customer",
    ),
    "booking.assignment.assigned": (
        "booking",
        "Technician assigned",
        "A technician was assigned to the booking.",
        "both",
    ),
    "booking.assignment.reassigned": (
        "booking",
        "Technician reassigned",
        "The booking assignment was updated.",
        "both",
    ),
    "booking.assignment.accepted": (
        "booking",
        "Assignment accepted",
        "The assigned technician accepted the booking.",
        "customer",
    ),
    "booking.assignment.declined": (
        "booking",
        "Assignment declined",
        "The technician declined the assignment. The booking remains open.",
        "customer",
    ),
    "booking.preparation.started": (
        "booking",
        "Technician preparing",
        "The assigned technician is preparing for the job.",
        "customer",
    ),
    "booking.inspection.started": (
        "booking",
        "Inspection started",
        "The technician started the inspection.",
        "customer",
    ),
    "booking.work.started": (
        "booking",
        "Repair work started",
        "The technician started the approved repair work.",
        "customer",
    ),
    "booking.completed": (
        "booking",
        "Work marked complete",
        "The technician marked the work complete. Review and confirm it.",
        "customer",
    ),
    "booking.completion.submitted": (
        "booking",
        "Completion submitted for your review",
        "The technician submitted the completed work for customer review.",
        "admin",
    ),
    "booking.progress.recorded": (
        "booking",
        "Job progress update",
        "The technician recorded a progress update.",
        "customer",
    ),
    "booking.completion.confirmed": (
        "booking",
        "Completion confirmed",
        "The customer confirmed the completed work.",
        "technician",
    ),
    "booking.completion.issue_reported": (
        "booking",
        "Completion issue reported",
        "The customer reported an unresolved issue for support review.",
        "technician",
    ),
    "booking.rescheduled": (
        "booking",
        "Booking rescheduled",
        "The preferred service window changed. Review the new window.",
        "both",
    ),
    "booking.visit.updated": (
        "booking",
        "Visit update",
        "A manual visit status or estimate was updated.",
        "customer",
    ),
    "booking.cancelled": (
        "booking",
        "Booking cancelled",
        "The booking was cancelled.",
        "both",
    ),
    "quote.created": (
        "quote",
        "Quote submitted",
        "A quote is ready for your review.",
        "customer",
    ),
    "quote.revised": (
        "quote",
        "Quote revised",
        "A revised quote is ready for your review.",
        "customer",
    ),
    "quote.approved": (
        "quote",
        "Quote approved",
        "The customer approved the quote.",
        "technician",
    ),
    "quote.rejected": (
        "quote",
        "Quote declined",
        "The customer declined the quote.",
        "technician",
    ),
    # Phase15 invoice lifecycle events reuse the booking-event notification path.
    "invoice.issued": (
        "quote",
        "Invoice issued",
        "An invoice was issued for this booking from the accepted quote.",
        "both",
    ),
    "invoice.credit_noted": (
        "quote",
        "Invoice credit note",
        "A correction credit note was recorded against this booking's invoice.",
        "both",
    ),
}
# Matching uses the same committed event as the source for invitation recipients.
COPY.update(
    {
        "booking.matching.started": (
            "booking",
            "Matching started",
            "Invitations were sent to eligible technicians.",
            "customer",
        ),
        "booking.matching.no_candidates": (
            "support",
            "Matching needs attention",
            "No eligible technician is currently available. Review the request.",
            "customer",
        ),
        "booking.matching.expired": (
            "booking",
            "Invitations expired",
            "The matching window expired. Review the request.",
            "customer",
        ),
        "booking.matching.declined": (
            "booking",
            "Invitation declined",
            "A technician declined an invitation. Review matching progress.",
            "customer",
        ),
        "booking.escalation.reopened": (
            "support",
            "Support review reopened",
            "An operational review was reopened.",
            "both",
        ),
    }
)
# The completed event retains the customer review prompt; submitted alerts admins only.

CATEGORIES = ("booking", "quote", "warranty", "maintenance", "support", "security")


def create_booking_event_notifications(
    session: Session, booking: Booking, event: BookingEvent
) -> None:
    item = COPY.get(event.event_type)
    if item is None:
        return
    session.flush()
    category, title, message, audience = item
    recipients: list[tuple[UUID, str]] = []
    if audience in ("customer", "both"):
        recipients.append((booking.customer_user_id, f"/bookings/{booking.id}"))
    if audience in ("technician", "both") and booking.assigned_technician_user_id:
        recipients.append(
            (booking.assigned_technician_user_id, f"/technician/bookings/{booking.id}")
        )
    if audience == "removed" and event.target_user_id:
        recipients.append((event.target_user_id, "/technician/bookings"))
    # Static invitation copy never grants booking-detail access before assignment.
    invitations: set[UUID] = set()
    matching = session.get(BookingMatching, booking.id)
    if matching and event.event_type in {
        "booking.matching.started",
        "booking.assignment.accepted",
        "booking.matching.expired",
        "booking.cancelled",
        "booking.rescheduled",
    }:
        invitations = set(
            session.scalars(
                select(BookingMatchOffer.technician_user_id).where(
                    BookingMatchOffer.booking_id == booking.id,
                    BookingMatchOffer.attempt == matching.attempt,
                    BookingMatchOffer.state.in_(["pending", "withdrawn", "expired"]),
                )
            )
        )
        for invited in invitations:
            if invited != booking.assigned_technician_user_id:
                recipients.append((invited, "/technician/bookings"))
    if event.event_type == "booking.matching.declined" and event.actor_user_id:
        recipients.append((event.actor_user_id, "/technician/bookings"))
    if (
        event.event_type == "booking.assignment.accepted"
        and booking.assigned_technician_user_id
    ):
        recipients.append(
            (booking.assigned_technician_user_id, f"/technician/bookings/{booking.id}")
        )
    admins = set(
        session.scalars(
            select(UserRole.user_id)
            .join(AppUser, AppUser.id == UserRole.user_id)
            .where(
                UserRole.role_code == "admin",
                AppUser.status == "active",
            )
        )
    )
    for admin in admins:
        # Avoid self-notifications; completion has a dedicated submitted event.
        if admin != event.actor_user_id and event.event_type != "booking.completed":
            recipients.append((admin, f"/admin/bookings/{booking.id}"))
    seen: set[UUID] = set()
    for user_id, path in recipients:
        if user_id in seen:
            continue
        seen.add(user_id)
        if (
            session.scalar(
                select(InAppNotification.id).where(
                    InAppNotification.booking_event_id == event.id,
                    InAppNotification.recipient_user_id == user_id,
                )
            )
            is not None
        ):
            continue
        recipient_title, recipient_message = title, message
        if user_id in invitations and user_id != booking.assigned_technician_user_id:
            recipient_title = (
                "New booking invitation"
                if event.event_type == "booking.matching.started"
                else "Invitation status changed"
            )
            recipient_message = (
                "Open job requests to review the current invitation status."
            )
        preference = session.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id,
                NotificationPreference.category == category,
            )
        )
        if preference is not None and not preference.enabled:
            continue
        notification_id = uuid4()
        session.add(
            InAppNotification(
                id=notification_id,
                booking_event_id=event.id,
                recipient_user_id=user_id,
                category=category,
                title=recipient_title,
                message=recipient_message,
                action_path=path,
                state="unread",
            )
        )
        session.flush()  # Persist the event and notification before its dependent delivery.
        session.add(
            NotificationDelivery(
                id=uuid4(),
                notification_id=notification_id,
                idempotency_key=f"in_app:{event.id}:{user_id}",
                channel="in_app",
                state="pending",
                attempt_count=0,
                max_attempts=3,
            )
        )


# Operational requests are visible as static facts, never private explanations.
COPY.update({
    "booking.technician.cannot_attend": ("support", "Technician cannot attend", "Your technician reported inability to attend. Support must review the assignment; no replacement or new time is confirmed.", "customer"),
    "booking.technician.cannot_complete": ("support", "Technician needs assistance", "Your technician reported inability to complete the job. Support review is required.", "customer"),
    "booking.technician.reschedule": ("booking", "Technician requested rescheduling", "A rescheduling request awaits admin review. The current window has not changed.", "customer"),
    "booking.technician_request.reviewed": ("support", "Technician request reviewed", "An admin reviewed the operational request. Open the booking for its authoritative status and window.", "both"),
})
