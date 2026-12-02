"""Phase 7 regression coverage using isolated database/API identities only."""

from sqlalchemy import event, select

from app.models import ServiceCategory, TechnicianCoverageArea, TechnicianVerificationReview
from app.services.technician_management import list_admin_technicians
from tests.test_service_catalog import (
    _create_user as create_catalog_user,
    _identity as catalog_identity,
    _seed_catalog,
    catalog_api as catalog_api,
)
from tests.test_technician_management import (
    _complete_technician_profile,
    _create_user,
    _identity,
    _seed_services,
    technician_api as technician_api,
)


def test_catalog_pages_are_bounded_stable_and_search_is_literal(catalog_api):
    client, identity, session = catalog_api
    _seed_catalog(session)
    first = client.get('/api/v1/services?limit=1').json()
    second = client.get('/api/v1/services?limit=1&offset=1').json()
    assert [first[0]['slug'], second[0]['slug']] == ['ac-repair', 'plumbing']
    assert client.get('/api/v1/services?q=%25').json() == []
    assert client.get('/api/v1/services?q=_').json() == []
    assert client.get('/api/v1/services?limit=1&q=tap%20leaking').json()[0]['slug'] == 'plumbing'
    assert client.get('/api/v1/services/categories?limit=1&offset=1').json()[0]['slug'] == 'home-systems'
    for path in ['services', 'services/categories']:
        for query in ['limit=0', 'limit=101', 'offset=-1', 'offset=100001']:
            assert client.get(f'/api/v1/{path}?{query}').status_code == 422
    admin = create_catalog_user(session, 'admin')
    identity['value'] = catalog_identity(admin.auth_subject)
    for path in ['categories', 'services']:
        one = client.get(f'/api/v1/admin/service-catalog/{path}?limit=1').json()
        two = client.get(f'/api/v1/admin/service-catalog/{path}?limit=1&offset=1').json()
        assert len(one) == len(two) == 1
        assert one[0]['id'] != two[0]['id']
        assert client.get(f'/api/v1/admin/service-catalog/{path}?limit=101').status_code == 422


def test_inactive_coverage_does_not_complete_onboarding(technician_api):
    client, identity, session = technician_api
    _seed_services(session)
    tech = _create_user(session, ('technician',))
    identity['value'] = _identity(tech.auth_subject)
    _complete_technician_profile(client)
    area = session.scalar(select(TechnicianCoverageArea))
    area.is_active = False
    session.commit()
    assert 'coverage_areas' in client.get('/api/v1/technician/onboarding').json()['missing_requirements']
    assert client.post('/api/v1/technician/verification/submit', json={}).status_code == 409


def test_approval_rechecks_catalog_and_account_status(technician_api):
    client, identity, session = technician_api
    _seed_services(session)
    tech = _create_user(session, ('technician',))
    identity['value'] = _identity(tech.auth_subject)
    _complete_technician_profile(client)
    assert client.post('/api/v1/technician/verification/submit', json={}).status_code == 200
    admin = _create_user(session, ('admin',), email='admin-phase7@example.test')
    identity['value'] = _identity(admin.auth_subject)
    category = session.scalar(select(ServiceCategory).where(ServiceCategory.slug == 'appliance-repair'))
    category.is_active = False
    session.commit()
    path = f'/api/v1/admin/technicians/{tech.id}/verification'
    assert client.patch(path, json={'decision': 'approved'}).status_code == 409
    assert session.scalar(select(TechnicianVerificationReview)) is None
    category.is_active = True
    tech.status = 'suspended'
    session.commit()
    assert client.patch(path, json={'decision': 'approved'}).status_code == 409
    assert client.get(f'/api/v1/admin/technicians/{tech.id}').json()['account_status'] == 'suspended'
    tech.status = 'active'
    session.commit()
    assert client.patch(path, json={'decision': 'approved'}).status_code == 200
    assert client.patch(path, json={'decision': 'approved'}).status_code == 409
    assert len(session.scalars(select(TechnicianVerificationReview)).all()) == 1


def test_admin_queue_query_count_is_constant_and_pages_are_private(technician_api):
    client, identity, session = technician_api
    for index in range(8):
        _create_user(session, ('technician',), email=f'phase7-{index}@example.test')
    admin = _create_user(session, ('admin',), email='phase7-admin@example.test')
    identity['value'] = _identity(admin.auth_subject)
    counts = []
    for size in [1, 8]:
        session.expire_all()
        statements = []

        def record(_conn, _cursor, statement, _params, _context, _many):
            statements.append(statement)

        engine = session.get_bind()
        event.listen(engine, 'before_cursor_execute', record)
        try:
            result = list_admin_technicians(session, limit=size)
            assert len(result) == size
        finally:
            event.remove(engine, 'before_cursor_execute', record)
        counts.append(len(statements))
    assert counts[0] == counts[1]
    assert counts[1] <= 6
    first = client.get('/api/v1/admin/technicians?limit=3').json()
    second = client.get('/api/v1/admin/technicians?limit=3&offset=3').json()
    assert not {x['user_id'] for x in first} & {x['user_id'] for x in second}
    assert client.get('/api/v1/admin/technicians?limit=101').status_code == 422
    identity['value'] = _identity(_create_user(session, ('customer',)).auth_subject)
    assert client.get('/api/v1/admin/technicians?offset=3').status_code == 403


def test_review_history_is_paged_without_dropping_records(technician_api):
    client, identity, session = technician_api
    tech = _create_user(session, ('technician',))
    admin = _create_user(session, ('admin',), email='history-admin@example.test')
    for index in range(51):
        session.add(TechnicianVerificationReview(
            technician_user_id=tech.id, reviewer_user_id=admin.id,
            decision='rejected', note=f'Isolated review {index}',
        ))
    session.commit()
    identity['value'] = _identity(admin.auth_subject)
    path = f'/api/v1/admin/technicians/{tech.id}'
    first = client.get(path).json()['reviews']
    second = client.get(path + '?review_offset=50').json()['reviews']
    assert len(first) == 50 and len(second) == 1
    assert len({x['id'] for x in first + second}) == 51
    assert client.get(path + '?review_offset=-1').status_code == 422
