"""Read-only, independently verified real-browser PostgreSQL outcomes."""
import json
import os
from collections import Counter
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.models import (Booking, BookingEvent, BookingLocationSharing, BookingMatchOffer,
                        InAppNotification, TechnicianJobReport)

url = make_url(os.environ['FIXNEAR_PHASE12_DATABASE_URL'])
if (url.drivername != 'postgresql+psycopg' or url.host
        or not (url.database or '').startswith('fixnear_test_')
        or not str(url.query.get('host', '')).startswith('/tmp/fixnear-')):
    raise RuntimeError('Disposable Unix-socket database required')
engine = create_engine(url)
with Session(engine) as session:
    reports = session.scalars(select(TechnicianJobReport)).all()
    booking_ids = {row.booking_id for row in reports}
    assert len(reports) == 8 and len(booking_ids) == 4
    assert all(row.state == 'resolved' and row.reviewed_at and row.reviewed_by_user_id for row in reports)
    assert all(session.get(Booking, row.booking_id).assigned_technician_user_id != row.technician_user_id for row in reports)
    sharing = session.scalars(select(BookingLocationSharing).where(BookingLocationSharing.booking_id.in_(booking_ids))).all()
    assert len(sharing) == 4
    assert all(row.state == 'stopped' and row.latitude is None and row.longitude is None for row in sharing)
    events = session.scalars(select(BookingEvent).where(BookingEvent.booking_id.in_(booking_ids), BookingEvent.event_type.like('booking.technician%'))).all()
    assert len(events) == 16
    assert all(not row.note or 'PRIVATE_' not in row.note for row in events)
    for event in events:
        booking = session.get(Booking, event.booking_id)
        notification = session.scalar(select(InAppNotification).where(InAppNotification.booking_event_id == event.id, InAppNotification.recipient_user_id == booking.customer_user_id))
        assert notification is not None and 'PRIVATE_' not in notification.message
    offers = session.scalars(select(BookingMatchOffer)).all()
    assert sum(row.state == 'declined' and row.rejection_reason == 'equipment' for row in offers) == 1
    assert any(row.state == 'expired' for row in offers)
    result = {
        'operational_reports': len(reports),
        'report_kinds': dict(Counter(row.kind for row in reports)),
        'resolved_reports_with_reviewer_and_time': len(reports),
        'reassigned_bookings': len(booking_ids),
        'stopped_location_rows_with_coordinates_cleared': len(sharing),
        'customer_notifications_for_operational_events': len(events),
        'private_notes_absent_from_operational_events_and_customer_notifications': True,
        'structured_decline_persisted': True,
        'expired_offers_persisted': True,
    }
engine.dispose()
print(json.dumps(result, indent=2))
