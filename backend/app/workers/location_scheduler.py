"""Run `python -m app.workers.location_scheduler` as a supervised worker.

Cleans expired location and presence rows every 30s, with bounded transactions.
No GPS collection or provider requests. Safe to run multiple workers; all rows
are rechecked under locks. --once supports scheduled one-shot execution.
"""

import argparse
import logging
import threading
from datetime import UTC, datetime
from sqlalchemy import select, update
from app.db.session import get_session_factory
from app.models import TechnicianPresence
from app.workers.location_retention import cleanup

logger = logging.getLogger(__name__)


def run_once() -> int:
    with get_session_factory()() as session:
        count = cleanup(session, 100)
        expired = (
            select(TechnicianPresence.technician_user_id)
            .where(
                TechnicianPresence.state == "online",
                TechnicianPresence.expires_at <= datetime.now(UTC),
            )
            .order_by(TechnicianPresence.expires_at)
            .limit(100)
            .with_for_update(skip_locked=True)
        )
        session.execute(
            update(TechnicianPresence)
            .where(TechnicianPresence.technician_user_id.in_(expired))
            .values(state="offline", expires_at=None)
        )
        from app.workers.communication_retention import cleanup as communication_cleanup

        count += communication_cleanup(session, 100)
        session.commit()
        return count


def run(stop: threading.Event, interval: float = 30) -> None:
    if not 0 < interval <= 60:
        raise ValueError("Cleanup interval must be within 60 seconds")
    while not stop.is_set():
        try:
            run_once()
        except Exception:
            # Failures are observable, but no SQL parameters/coordinates/secrets
            # enter worker logs. Failed transactions roll back and next tick retries.
            logger.error("Location retention tick failed; retrying on next interval")
        stop.wait(interval)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.once:
        print(f"Location records expired: {run_once()}")
    else:
        import signal

        stop = threading.Event()
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
        signal.signal(signal.SIGINT, lambda *_: stop.set())
        run(stop)


if __name__ == "__main__":
    main()
