"""Real migrated PostgreSQL tests; inherit the existing disposable-socket guard."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AppUser,
    Service,
    TechnicianCoverageArea,
    TechnicianProfile,
    TechnicianSkill,
    TechnicianVerificationReview,
)
from app.schemas.technician_management import (
    AdminVerificationDecisionRequest,
    TechnicianProfileUpdateRequest,
)
from app.services.service_catalog import list_public_services
from app.services.technician_management import (
    review_technician_verification,
    update_technician_profile,
)
from tests.test_account_authorization import create_user
from tests.test_postgresql_migrations import migrated_database as migrated_database


@pytest.mark.parametrize('competing_action', ['review', 'owner_edit'])
def test_postgres_phase7_search_and_profile_review_serialization(
    migrated_database, competing_action
):
    engine, migrate, _config = migrated_database
    migrate()
    with Session(engine, expire_on_commit=False) as session:
        tech = create_user(session, role_codes=('technician',), technician_name='Isolated PG applicant')
        admin = create_user(session, role_codes=('admin',))
        service = session.scalar(select(Service).where(Service.is_active.is_(True)).limit(1))
        # Exercise the new SQL search path with native PostgreSQL JSON columns.
        result = list_public_services(session, query=service.title, limit=1)
        assert result and result[0].id == service.id
        assert list_public_services(session, query='%_') == []
        profile = session.get(TechnicianProfile, tech.id)
        profile.professional_description = 'Isolated complete application for PostgreSQL race verification.'
        profile.years_experience = 3
        profile.verification_status = 'pending_review'
        session.add(TechnicianSkill(technician_user_id=tech.id, service_id=service.id))
        session.add(TechnicianCoverageArea(
            technician_user_id=tech.id, area_name='Isolated area', area_key='isolated-area',
            city='Pune', state='Maharashtra', postal_code='411001', is_active=True,
        ))
        session.commit()
        tech_id, admin_id = tech.id, admin.id

    barrier = Barrier(2)

    def act(action):
        with Session(engine, expire_on_commit=False) as session:
            actor = session.get(AppUser, tech_id if action == 'owner_edit' else admin_id)
            barrier.wait(timeout=10)
            try:
                if action == 'owner_edit':
                    update_technician_profile(session, actor, TechnicianProfileUpdateRequest(
                        professional_description='Changed professional statement invalidates a previous review.',
                    ))
                    outcome = 'edited'
                else:
                    review_technician_verification(
                        session, reviewer=actor, technician_user_id=tech_id,
                        request=AdminVerificationDecisionRequest(decision='approved'),
                    )
                    outcome = 'approved'
                session.commit()
                return outcome
            except HTTPException as exc:
                session.rollback()
                assert exc.status_code == 409
                return exc.detail['code']

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(act, 'review')
        second = pool.submit(act, competing_action)
        outcomes = [first.result(timeout=20), second.result(timeout=20)]
    with Session(engine) as session:
        reviews = session.scalar(select(func.count()).select_from(TechnicianVerificationReview))
        if competing_action == 'review':
            assert sorted(outcomes) == ['approved', 'verification_not_pending']
            assert reviews == 1
        else:
            assert 'edited' in outcomes
            assert session.get(TechnicianProfile, tech_id).verification_status == 'not_submitted'
            assert reviews in {0, 1}
