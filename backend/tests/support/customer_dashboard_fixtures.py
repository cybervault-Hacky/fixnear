"""Synthetic dashboard records, only in disposable automated-test databases."""

from datetime import UTC, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Appliance,
    ApplianceServiceHistory,
    Booking,
    BookingEvent,
    WarrantyRecord,
    Service,
)
from app.services.homepassport import service_today
from tests.test_account_authorization import create_user
from tests.test_homepassport import _seed_catalog


def seed_dashboard(session: Session):
    a = create_user(
        session, role_codes=("customer",), customer_name="Isolated Customer A"
    )
    b = create_user(
        session, role_codes=("customer",), customer_name="Isolated Customer B"
    )
    a.email = "customer-a@example.invalid"
    a.email_verified_at = datetime.now(UTC)
    service = session.scalar(
        select(Service).where(Service.slug == "ac-repair")
    ) or _seed_catalog(session)
    today = service_today()
    for owner in (a, b):
        appliance = Appliance(
            customer_user_id=owner.id,
            name=f"{owner.customer_profile.display_name} appliance",
            category="air_conditioner",
            brand="Test-only brand",
            model_number="TEST-ONLY",
        )
        session.add(appliance)
        session.flush()
        session.add(
            WarrantyRecord(
                customer_user_id=owner.id,
                appliance_id=appliance.id,
                warranty_type="manufacturer",
                provider=f"{owner.customer_profile.display_name} warranty",
                start_date=today - timedelta(days=10),
                end_date=today + timedelta(days=20),
                verification_status="unverified",
            )
        )
        session.add(
            ApplianceServiceHistory(
                customer_user_id=owner.id,
                appliance_id=appliance.id,
                source="customer_reported",
                service_date=today,
                service_category="Recorded inspection",
                completion_status="completed",
            )
        )
        for status in ("requested", "quote_pending", "completed"):
            booking = Booking(
                customer_user_id=owner.id,
                service_id=service.id,
                service_slug_snapshot=service.slug,
                service_title_snapshot=f"{owner.customer_profile.display_name} repair",
                status=status,
                address_label="Test only",
                recipient_name="Synthetic recipient",
                address_line1="Isolated fixture address",
                locality="Fixture area",
                city="Pune",
                state="Maharashtra",
                postal_code="411001",
                problem_description="Test-only concern",
                preferred_date=today + timedelta(days=1),
                preferred_start=time(9),
                preferred_end=time(12),
            )
            session.add(booking)
            session.flush()
            if status == "completed":
                session.add(
                    BookingEvent(
                        booking_id=booking.id,
                        sequence=1,
                        event_type="status_changed",
                        to_status="completed",
                        is_internal=False,
                    )
                )
    session.commit()
    return a, b
