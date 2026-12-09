"""Real migrated-schema tests. Never accepts a production/remote database.

Every test uses the complete Alembic history in a disposable isolated schema.
No model create_all or stamp is used. Phase13 schema DDL is traversed only;
no payment/ledger service is executed here.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db_session
from app.models import AppUser, Booking, BookingEvent, OperationsAuditEvent, Service
from app.schemas.booking_management import (
    BookingAssignmentRequest,
    BookingCancelRequest,
    BookingCreateRequest,
)
from app.services.booking_management import (
    assign_booking,
    cancel_booking,
    create_booking,
    execute_idempotent,
)
from tests.test_booking_management import (
    _add_technician_eligibility,
    _booking_request,
    _create_user,
)
from tests.test_postgresql_readiness import (
    test_postgres_atomic_idempotency_competing_sessions_and_payload_conflict as assert_atomic_replay,
)
from tests.test_postgresql_readiness import (
    test_postgres_queue_competing_claim_and_stale_lease_fencing as assert_queue_fencing,
)

# The real migration head must match the full current chain, including Phase 15.
HEAD = "0026_pricelock_invoices"


@pytest.fixture
def migrated_database(monkeypatch):
    raw = os.environ.get("FIXNEAR_TEST_POSTGRES_URL")
    if not raw:
        pytest.skip("Disposable Unix-socket FIXNEAR_TEST_POSTGRES_URL required")
    url = make_url(raw)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host
        or not (url.database or "").startswith("fixnear_test_")
        or not str(url.query.get("host", "")).startswith("/tmp/")
    ):
        pytest.fail("Refusing non-disposable or remote PostgreSQL")
    schema = "phase20_test_" + uuid4().hex
    admin = create_engine(url)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    target = url.update_query_dict(
        {"options": f"-c search_path={schema} -c timezone=UTC -c lock_timeout=5000"}
    )
    engine = create_engine(target)
    monkeypatch.setenv(
        "ALEMBIC_DATABASE_URL", target.render_as_string(hide_password=False)
    )
    get_settings.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))

    def migrate(revision="head"):
        get_settings.cache_clear()
        command.upgrade(config, revision)

    try:
        yield engine, migrate, config
    finally:
        get_settings.cache_clear()
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def audit_insert(connection, value=None):
    identifier = uuid4()
    optional_column = ", is_internal" if value is not None else ""
    optional_value = ", :internal" if value is not None else ""
    connection.execute(
        text(
            "INSERT INTO operations_audit_events (id, entity_type, entity_id, action"
            + optional_column
            + ") "
            "VALUES (:id, :kind, :entity, :action" + optional_value + ")"
        ),
        {
            "id": identifier,
            "kind": "test",
            "entity": uuid4(),
            "action": "test.preserved",
            "internal": value,
        },
    )
    return identifier


@pytest.mark.parametrize(
    "start",
    [
        "base",
        "0001_user_management",
        "0006_homepassport",
        "0007_operations",
        "0016_private_media",
        "0017_marketplace_operations",
        HEAD,
    ],
)
def test_fresh_earliest_preceding_and_current_upgrade_preserves_data(
    migrated_database, start
):
    engine, migrate, _ = migrated_database
    migrate(start)
    identifier = uuid4()
    audit_values = {}
    if start != "base":
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO app_users (id, auth_issuer, auth_subject, status) VALUES (:id, :issuer, :subject, 'active')"
                ),
                {
                    "id": identifier,
                    "issuer": "https://test.invalid/auth/v1",
                    "subject": uuid4(),
                },
            )
            if start in {
                "0007_operations",
                "0016_private_media",
                "0017_marketplace_operations",
                HEAD,
            }:
                audit_values = {
                    audit_insert(connection, value): value for value in (True, False)
                }
    migrate()
    migrate()  # current/head upgrade must be idempotent, not rerun history.
    with engine.begin() as connection:
        assert (
            connection.scalar(text("SELECT version_num FROM alembic_version")) == HEAD
        )
        if start != "base":
            assert (
                connection.scalar(
                    text("SELECT status FROM app_users WHERE id=:id"),
                    {"id": identifier},
                )
                == "active"
            )
        for audit_id, expected in audit_values.items():
            assert (
                connection.scalar(
                    text(
                        "SELECT is_internal FROM operations_audit_events WHERE id=:id"
                    ),
                    {"id": audit_id},
                )
                is expected
            )
        default_id = audit_insert(connection)
        assert (
            connection.scalar(
                text("SELECT is_internal FROM operations_audit_events WHERE id=:id"),
                {"id": default_id},
            )
            is False
        )
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM services s JOIN service_categories c ON c.id=s.category_id"
                )
            )
            == 6
        )
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM pg_constraint WHERE connamespace=current_schema()::regnamespace AND NOT convalidated"
                )
            )
            == 0
        )
        assert (
            connection.scalar(
                text(
                    "SELECT data_type FROM information_schema.columns WHERE table_schema=current_schema() AND table_name='operations_audit_events' AND column_name='is_internal'"
                )
            )
            == "boolean"
        )
        assert "false" in connection.scalar(
            text(
                "SELECT column_default FROM information_schema.columns WHERE table_schema=current_schema() AND table_name='operations_audit_events' AND column_name='is_internal'"
            )
        )
    inspector = inspect(engine)
    assert set(Base.metadata.tables) <= set(inspector.get_table_names())
    for table in Base.metadata.sorted_tables:
        assert {column.name for column in table.columns} == {
            column["name"] for column in inspector.get_columns(table.name)
        }
        assert {index.name for index in table.indexes} <= {
            index["name"] for index in inspector.get_indexes(table.name)
        }
        assert {tuple(fk.column_keys) for fk in table.foreign_key_constraints} == {
            tuple(fk["constrained_columns"])
            for fk in inspector.get_foreign_keys(table.name)
        }


def test_forward_default_repair_preserves_true_and_false_and_safe_downgrade(
    migrated_database,
):
    engine, migrate, config = migrated_database
    migrate("0017_marketplace_operations")
    with engine.begin() as connection:
        ids = {audit_insert(connection, value): value for value in (True, False)}
        # Reproduce a PostgreSQL-compatible historical operator workaround.
        connection.execute(
            text(
                "ALTER TABLE operations_audit_events ALTER COLUMN is_internal SET DEFAULT '0'::boolean"
            )
        )
    migrate()
    command.downgrade(config, "0017_marketplace_operations")
    with engine.begin() as connection:
        for identifier, value in ids.items():
            assert (
                connection.scalar(
                    text(
                        "SELECT is_internal FROM operations_audit_events WHERE id=:id"
                    ),
                    {"id": identifier},
                )
                is value
            )
        identifier = audit_insert(connection)
        assert (
            connection.scalar(
                text("SELECT is_internal FROM operations_audit_events WHERE id=:id"),
                {"id": identifier},
            )
            is False
        )
    migrate()


def test_real_postgres_full_empty_downgrade_and_reupgrade(migrated_database):
    engine, migrate, config = migrated_database
    migrate()
    command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    migrate()
    with engine.connect() as connection:
        assert (
            connection.scalar(text("SELECT version_num FROM alembic_version")) == HEAD
        )


def test_migrated_schema_constraints_and_actual_application_startup(
    migrated_database, monkeypatch
):
    engine, migrate, _ = migrated_database
    migrate()
    with engine.begin() as connection:
        with pytest.raises(IntegrityError) as duplicate, connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO roles (code, description) VALUES ('customer', 'Duplicate test')"
                )
            )
        assert duplicate.value.orig.sqlstate == "23505"
        with pytest.raises(IntegrityError) as foreign_key, connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO user_roles (user_id,role_code) VALUES (:id,'customer')"
                ),
                {"id": uuid4()},
            )
        assert foreign_key.value.orig.sqlstate == "23503"
    monkeypatch.setattr("app.db.session.get_engine", lambda: engine)
    from app.main import create_app

    application = create_app()

    def session_dependency():
        with Session(engine) as session:
            yield session

    application.dependency_overrides[get_db_session] = session_dependency
    with TestClient(application) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/ready").json() == {"status": "ready"}
        catalog = client.get("/api/v1/services")
        assert catalog.status_code == 200 and len(catalog.json()) == 6
        assert client.get("/api/v1/customer/bookings").status_code == 401
        assert application.debug is False


def seed_booking(engine):
    with Session(engine) as session:
        owner = _create_user(session, ("customer",), display_name="Synthetic owner")
        request = BookingCreateRequest.model_validate(_booking_request())
        booking_id = create_booking(session, owner, request)
        session.commit()
        return owner.id, booking_id


def test_competing_booking_creation_same_key_rolls_back_loser(migrated_database):
    engine, migrate, _ = migrated_database
    migrate()
    with Session(engine) as session:
        owner_id = _create_user(
            session, ("customer",), display_name="Synthetic owner"
        ).id
    key, barrier = uuid4(), Barrier(2)

    def compete(_):
        with Session(engine) as session:
            actor = session.get(AppUser, owner_id)
            request = BookingCreateRequest.model_validate(_booking_request())

            def mutation():
                result = create_booking(session, actor, request)
                session.flush()
                barrier.wait(timeout=15)
                return result

            return execute_idempotent(
                session,
                actor=actor,
                operation="test.booking.create",
                key=key,
                payload=request.model_dump(mode="json"),
                resource_type="booking",
                mutation=mutation,
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(compete, range(2)))
    assert ids[0] == ids[1]
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Booking)) == 1
        assert (
            session.scalar(
                select(func.count())
                .select_from(BookingEvent)
                .where(BookingEvent.event_type == "booking.created")
            )
            == 1
        )


def test_migrated_queue_competing_claims_expiry_and_fencing(migrated_database):
    engine, migrate, _ = migrated_database
    migrate()
    assert_queue_fencing(engine)


def test_migrated_event_idempotency_and_rollback(migrated_database):
    engine, migrate, _ = migrated_database
    migrate()
    assert_atomic_replay(engine)


def test_competing_cancellation_serializes_status_and_history(migrated_database):
    engine, migrate, _ = migrated_database
    migrate()
    owner_id, booking_id = seed_booking(engine)
    barrier = Barrier(2)

    def compete(_):
        with Session(engine) as session:
            actor = session.get(AppUser, owner_id)
            barrier.wait(timeout=15)
            try:
                cancel_booking(
                    session,
                    actor=actor,
                    actor_kind="customer",
                    booking_id=booking_id,
                    request=BookingCancelRequest(
                        reason="Synthetic cancellation reason"
                    ),
                )
                session.commit()
                return "cancelled"
            except HTTPException as error:
                session.rollback()
                assert error.status_code == 409
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, range(2))) == ["cancelled", "conflict"]
    with Session(engine) as session:
        assert session.get(Booking, booking_id).status == "cancelled"
        assert (
            session.scalar(
                select(func.count())
                .select_from(BookingEvent)
                .where(BookingEvent.event_type == "booking.cancelled")
            )
            == 1
        )


def test_optimistic_concurrent_booking_update_rejects_stale_writer(migrated_database):
    engine, migrate, _ = migrated_database
    migrate()
    _, booking_id = seed_booking(engine)
    barrier = Barrier(2)

    def compete(number):
        with Session(engine) as session:
            booking = session.get(Booking, booking_id)
            original = booking.version
            barrier.wait(timeout=15)
            booking.problem_description = (
                f"Synthetic updated problem description {number}"
            )
            try:
                session.commit()
                assert booking.version == original + 1
                return "updated"
            except StaleDataError:
                session.rollback()
                return "stale"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, range(2))) == ["stale", "updated"]


def test_migrated_overlapping_assignments_are_serialized(migrated_database):
    engine, migrate, _ = migrated_database
    migrate()
    with Session(engine) as session:
        owner = _create_user(session, ("customer",), display_name="Synthetic owner")
        admin_id = _create_user(session, ("admin",), display_name="Synthetic admin").id
        tech = _create_user(
            session,
            ("technician",),
            display_name="Synthetic technician",
            verification_status="approved",
        )
        service = session.scalar(select(Service).where(Service.slug == "ac-repair"))
        _add_technician_eligibility(session, tech, service)
        tech_id = tech.id
        ids = [
            create_booking(
                session, owner, BookingCreateRequest.model_validate(_booking_request())
            )
            for _ in range(2)
        ]
        session.commit()
    barrier = Barrier(2)

    def compete(booking_id):
        with Session(engine) as session:
            actor = session.get(AppUser, admin_id)
            barrier.wait(timeout=15)
            try:
                assign_booking(
                    session,
                    actor=actor,
                    booking_id=booking_id,
                    request=BookingAssignmentRequest(
                        technician_user_id=tech_id,
                        note="Synthetic supervised assignment",
                    ),
                )
                session.commit()
                return "assigned"
            except HTTPException as error:
                session.rollback()
                assert error.status_code == 409
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, ids)) == ["assigned", "conflict"]
    with Session(engine) as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.assigned_technician_user_id == tech_id)
            )
            == 1
        )
        assert (
            session.scalar(
                select(func.count())
                .select_from(OperationsAuditEvent)
                .where(OperationsAuditEvent.action == "booking.assigned")
            )
            == 1
        )


def test_expired_queue_lease_cannot_complete_before_recovery(migrated_database):
    from datetime import UTC, datetime, timedelta

    from app.models import NotificationDelivery
    from app.services.notification_delivery import (
        DeliveryResult,
        claim,
        finish,
        recover_expired,
    )
    from tests.test_postgresql_readiness import seed_delivery

    engine, migrate, _ = migrated_database
    migrate()
    job_id = seed_delivery(engine)
    now = datetime.now(UTC)
    with Session(engine) as session:
        token = claim(session, job_id, now)
        assert token
    with Session(engine) as session:
        assert not finish(
            session, job_id, token, DeliveryResult(True), now + timedelta(seconds=120)
        )
        assert session.get(NotificationDelivery, job_id).state == "processing"
        assert recover_expired(session, now + timedelta(seconds=121)) == 1


def test_failed_incremental_ddl_rolls_back_revision_and_partial_tables(
    migrated_database,
):
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    engine, migrate, _ = migrated_database
    migrate("0006_homepassport")

    def injected_failure(_connection, _cursor, statement, _parameters, _context, _many):
        if "CREATE TABLE operations_audit_events" in statement:
            raise RuntimeError("Injected disposable migration failure")

    event.listen(Engine, "before_cursor_execute", injected_failure)
    try:
        with pytest.raises(RuntimeError, match="Injected disposable migration failure"):
            migrate()
    finally:
        event.remove(Engine, "before_cursor_execute", injected_failure)
    with engine.connect() as connection:
        assert (
            connection.scalar(text("SELECT version_num FROM alembic_version"))
            == "0006_homepassport"
        )
    assert "booking_reviews" not in inspect(engine).get_table_names()
    assert "operations_audit_events" not in inspect(engine).get_table_names()
    migrate()


def test_competing_admin_revocations_preserve_last_active_admin(migrated_database):
    from app.schemas.accounts import RoleCode
    from app.services.admin_user_management import revoke_role

    engine, migrate, _ = migrated_database
    migrate()
    with Session(engine) as session:
        identifiers = [
            _create_user(
                session, ("admin",), display_name=f"Synthetic admin {index}"
            ).id
            for index in range(2)
        ]
    barrier = Barrier(2)

    def compete(identifier):
        with Session(engine) as session:
            actor = session.get(AppUser, identifier)
            barrier.wait(timeout=15)
            try:
                revoke_role(
                    session,
                    actor=actor,
                    subject_id=identifier,
                    role_code=RoleCode.ADMIN,
                    reason="Synthetic concurrent administrator revocation",
                )
                session.commit()
                return "revoked"
            except HTTPException as error:
                session.rollback()
                assert error.status_code == 409
                assert error.detail["code"] == "last_active_admin"
                return "protected"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, identifiers)) == ["protected", "revoked"]
    with engine.connect() as connection:
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM user_roles r JOIN app_users u ON u.id=r.user_id WHERE r.role_code='admin' AND u.status='active'"
                )
            )
            == 1
        )
