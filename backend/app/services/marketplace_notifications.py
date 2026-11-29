"""Static operational copy in the existing in-app delivery pipeline. No external delivery."""

from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InAppNotification, NotificationPreference
from app.models.notification_delivery import NotificationDelivery
from app.models.operations import OperationsAuditEvent


def notify(
    session: Session,
    event: OperationsAuditEvent,
    recipient: UUID,
    *,
    title: str,
    path: str,
    category: str = "support",
) -> None:
    session.flush()
    preference = session.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == recipient,
            NotificationPreference.category == category,
        )
    )
    if preference is not None and not preference.enabled:
        return
    if session.scalar(
        select(InAppNotification.id).where(
            InAppNotification.operations_event_id == event.id,
            InAppNotification.recipient_user_id == recipient,
        )
    ):
        return
    identifier = uuid4()
    session.add(
        InAppNotification(
            id=identifier,
            operations_event_id=event.id,
            recipient_user_id=recipient,
            category=category,
            title=title,
            message="A persisted operational update is available. Open the record for details.",
            action_path=path,
            state="unread",
        )
    )
    session.flush()
    session.add(
        NotificationDelivery(
            id=uuid4(),
            notification_id=identifier,
            idempotency_key=f"in_app:operation:{event.id}:{recipient}",
            channel="in_app",
            state="pending",
            attempt_count=0,
            max_attempts=3,
        )
    )
