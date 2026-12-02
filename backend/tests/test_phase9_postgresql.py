"""Phase9 real migrated PostgreSQL preservation and owner-profile writes."""

from uuid import UUID
from alembic import command
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import WarrantyRecord, WarrantyRevision
from app.schemas.homepassport import HouseholdRequest, WarrantyUpdateRequest
from app.services.homepassport import save_household, read_household, update_warranty
from tests.test_postgresql_migrations import migrated_database as migrated_database
from tests.test_booking_management import _create_user
from app.models import Appliance
from datetime import date


def test_phase9_migrated_profile_and_warranty_revision_survive_sessions(
    migrated_database,
):
    engine, migrate, config = migrated_database
    migrate("0020_booking_matching")
    with Session(engine, expire_on_commit=False) as session:
        owner = _create_user(session, ("customer",), display_name="Migrated owner")
        appliance = Appliance(
            customer_user_id=owner.id,
            name="Isolated equipment",
            category="other",
            brand="Owner-entered",
            model_number="Unknown model",
        )
        session.add(appliance)
        session.flush()
        warranty = WarrantyRecord(
            customer_user_id=owner.id,
            appliance_id=appliance.id,
            warranty_type="manufacturer",
            provider="Original customer terms",
            start_date=date(2025, 1, 1),
            end_date=date(2027, 1, 1),
            verification_status="verified",
        )
        session.add(warranty)
        session.commit()
        owner_id, warranty_id = owner.id, warranty.id
    migrate()
    with Session(engine) as session:
        from app.models import AppUser

        actor = session.get(AppUser, owner_id)
        assert (
            session.get(WarrantyRecord, warranty_id).provider
            == "Original customer terms"
        )
        save_household(
            session, actor, HouseholdRequest(name="Persisted home", notes="Private")
        )
        update_warranty(
            session,
            actor,
            warranty_id,
            WarrantyUpdateRequest(provider="Updated customer terms"),
        )
        session.commit()
    with Session(engine) as session:
        from app.models import AppUser

        assert (
            read_household(session, session.get(AppUser, owner_id)).name
            == "Persisted home"
        )
        revision = session.scalar(
            select(WarrantyRevision).where(
                WarrantyRevision.warranty_id == UUID(str(warranty_id))
            )
        )
        assert revision.previous_values["provider"] == "Original customer terms"
        assert (
            session.get(WarrantyRecord, warranty_id).verification_status == "unverified"
        )
    command.check(config)
