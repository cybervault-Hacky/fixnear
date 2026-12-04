"""Migrated PostgreSQL preservation and concurrent technician operational review."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4
import pytest
from fastapi import HTTPException
from sqlalchemy import MetaData, Table, func, select, text
from sqlalchemy.orm import Session
from app.models import (
    AppUser,
    Booking,
    BookingEvent,
    BookingMatchOffer,
    Service,
    TechnicianJobReport,
)
from app.schemas.booking_management import (
    BookingAssignmentDecisionRequest,
    BookingAssignmentRequest,
    BookingCreateRequest,
)
from app.schemas.technician_jobs import JobReportRequest, JobReportReview
from app.services import booking_management as bookings
from app.services import technician_jobs as jobs
from tests.test_booking_management import (
    _add_technician_eligibility,
    _booking_request,
    _create_user,
)
from tests.test_phase10_lifecycle import _availability
from tests.test_postgresql_migrations import migrated_database as migrated_database


def test_phase12_upgrade_preserves_legacy_offer_and_blocks_audit_loss(
    migrated_database,
):
    engine, migrate, _ = migrated_database
    migrate("0022_booking_lifecycle")
    with Session(engine, expire_on_commit=False) as session:
        owner = _create_user(session, ("customer",), display_name="Migration owner")
        technician = _create_user(
            session, ("technician",), display_name="Migration technician"
        )
        # Seed the historical 0022 schema using its reflected table, not the
        # current ORM model (which now includes Phase14 columns). This preserves
        # the original legacy-upgrade assertions without adding future columns.
        legacy = Table("bookings", MetaData(), autoload_with=engine)
        request = BookingCreateRequest.model_validate(_booking_request())
        service = session.scalar(
            select(Service).where(Service.slug == request.service_slug)
        )
        address = request.new_address.model_dump()
        label = address.pop("label")
        address = {key: value for key, value in address.items() if key in legacy.c}
        bid = uuid4()
        session.execute(
            legacy.insert().values(
                id=bid,
                customer_user_id=owner.id,
                service_id=service.id,
                service_slug_snapshot=service.slug,
                service_title_snapshot=service.title,
                address_label=label,
                **address,
                problem_description=request.problem_description,
                preferred_date=request.preferred_date,
                preferred_start=request.preferred_start,
                preferred_end=request.preferred_end,
                timezone_name=request.timezone_name,
                status="requested",
                version=1,
                event_sequence=0,
            )
        )
        offer_id = uuid4()
        session.execute(
            text(
                "INSERT INTO booking_match_offers (id, booking_id, technician_user_id, attempt, state, expires_at) VALUES (:id, :bid, :tech, 1, 'declined', :expires)"
            ),
            {
                "id": offer_id,
                "bid": bid,
                "tech": technician.id,
                "expires": datetime.now(UTC) + timedelta(minutes=5),
            },
        )
        session.commit()
    migrate()
    with Session(engine) as session:
        offer = session.get(BookingMatchOffer, offer_id)
        assert (
            offer.state == "declined"
            and offer.rejection_reason is None
            and offer.rejection_note is None
        )
        offer.rejection_reason = "other"
        session.commit()
    from alembic import command

    # Fixture supplies the migration config as its third value.
    _, _, config = migrated_database
    with pytest.raises(RuntimeError, match="Preserve technician"):
        command.downgrade(config, "0022_booking_lifecycle")
    with Session(engine) as session:
        assert session.get(BookingMatchOffer, offer_id).rejection_reason == "other"


def test_concurrent_reports_deduplicate_and_only_one_admin_review_commits(
    migrated_database,
):
    engine, migrate, _ = migrated_database
    migrate()
    with Session(engine, expire_on_commit=False) as session:
        owner = _create_user(session, ("customer",), display_name="Concurrent owner")
        technician = _create_user(
            session,
            ("technician",),
            display_name="Concurrent technician",
            verification_status="approved",
        )
        admin = _create_user(session, ("admin",), display_name="Concurrent reviewer")
        service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
        _add_technician_eligibility(session, technician, service)
        _availability(session, technician)
        bid = bookings.create_booking(
            session, owner, BookingCreateRequest.model_validate(_booking_request())
        )
        bookings.assign_booking(
            session,
            actor=admin,
            booking_id=bid,
            request=BookingAssignmentRequest(
                technician_user_id=technician.id,
                note="Reviewed assignment for concurrency test.",
            ),
        )
        bookings.decide_assignment(
            session,
            actor=technician,
            booking_id=bid,
            request=BookingAssignmentDecisionRequest(decision="accept"),
        )
        session.commit()
        tech_id, admin_id = technician.id, admin.id
    barrier = Barrier(2)

    def create():
        with Session(engine) as session:
            actor = session.get(AppUser, tech_id)
            barrier.wait(timeout=10)
            result = jobs.create_report(
                session,
                actor,
                bid,
                JobReportRequest(kind="cannot_complete", reason_code="equipment"),
            )
            session.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(lambda _: create(), range(2)))
    assert ids[0] == ids[1]
    barrier = Barrier(2)

    def review():
        with Session(engine) as session:
            actor = session.get(AppUser, admin_id)
            barrier.wait(timeout=10)
            try:
                jobs.review_report(
                    session,
                    actor,
                    bid,
                    ids[0],
                    JobReportReview(
                        decision="resolved",
                        note="Reviewed equipment availability with the technician.",
                    ),
                )
                session.commit()
                return 200
            except HTTPException as exc:
                session.rollback()
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: review(), range(2))) == [200, 409]
    with Session(engine) as session:
        assert (
            session.scalar(select(func.count()).select_from(TechnicianJobReport)) == 1
        )
        assert (
            session.scalar(
                select(func.count())
                .select_from(BookingEvent)
                .where(
                    BookingEvent.booking_id == bid,
                    BookingEvent.event_type == "booking.technician_request.reviewed",
                )
            )
            == 1
        )
        assert session.get(Booking, bid).status == "accepted"
