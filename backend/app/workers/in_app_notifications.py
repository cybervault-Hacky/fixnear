"""Production-safe bounded inbox outbox drain. No external provider or simulation.

Schedule `python -m app.workers.in_app_notifications` with normal database config.
Delivered means the committed inbox record is available, never read/seen by a user.
"""

from datetime import UTC, datetime

from sqlalchemy import or_, select

from app.db.session import get_session_factory
from app.models import NotificationDelivery
from app.services.notification_delivery import process_in_app, recover_expired


def run_once(limit: int = 100) -> int:
    if not 1 <= limit <= 100:
        raise ValueError("Batch size must be between 1 and 100")
    with get_session_factory()() as session:
        recover_expired(session, channel="in_app")
        ids = list(
            session.scalars(
                select(NotificationDelivery.id)
                .where(
                    NotificationDelivery.channel == "in_app",
                    NotificationDelivery.state.in_(["pending", "retry_pending"]),
                    NotificationDelivery.attempt_count
                    < NotificationDelivery.max_attempts,
                    or_(
                        NotificationDelivery.next_attempt_at.is_(None),
                        NotificationDelivery.next_attempt_at <= datetime.now(UTC),
                    ),
                )
                .order_by(NotificationDelivery.created_at, NotificationDelivery.id)
                .limit(limit)
            )
        )
        return sum(process_in_app(session, job_id) for job_id in ids)


if __name__ == "__main__":
    print(
        f"Verified {run_once()} persisted in-app inbox records; no external delivery attempted."
    )
