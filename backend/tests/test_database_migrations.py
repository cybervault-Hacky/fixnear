"""Offline migration checks that do not require a Neon connection."""

from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.core.config import get_settings

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_CONFIG = BACKEND_ROOT / "alembic.ini"
EXPECTED_TABLES = {
    "booking_messages",
    "communication_reports",
    "technician_job_reports",
    "technician_presence",
    "booking_completion_evidence",
    "booking_completions",
    "booking_issue_reports",
    "booking_progress_evidence",
    "booking_progress_updates",
    "booking_reschedules",
    "warranty_revisions",
    "household_profiles",
    "booking_matching",
    "booking_match_offers",
    "auth_session_revocations",
    "refund_review_requests",
    "alembic_version",
    "appliance_documents",
    "appliance_service_history",
    "appliances",
    "app_users",
    "booking_attachments",
    "booking_events",
    "booking_invoices",
    "booking_invoice_credit_notes",
    "booking_invoice_lines",
    "booking_location_access_events",
    "booking_location_sharing",
    "in_app_notifications",
    "invoice_number_sequences",
    "notification_preferences",
    "notification_deliveries",
    "notification_delivery_attempts",
    "pricing_rules",
    "pricing_rule_audit_events",
    "service_base_prices",
    "booking_quote_line_items",
    "booking_quotes",
    "booking_visits",
    "bookings",
    "customer_addresses",
    "customer_profiles",
    "homepassport_audit_events",
    "maintenance_reminders",
    "operations_audit_events",
    "review_reports",
    "reviews",
    "support_internal_notes",
    "support_messages",
    "support_ticket_events",
    "support_tickets",
    "mutation_idempotency",
    "replaced_parts",
    "roles",
    "service_categories",
    "service_catalog_audit_events",
    "services",
    "simulated_payment_intents",
    "simulated_payment_attempts",
    "mock_webhook_events",
    "simulated_ledger_accounts",
    "simulated_ledger_journals",
    "simulated_ledger_entries",
    "technician_availability_preferences",
    "technician_coverage_areas",
    "technician_profiles",
    "technician_skills",
    "technician_verification_reviews",
    "user_audit_events",
    "user_roles",
    "warranty_claim_history",
    "warranty_claims",
    "warranty_records",
}


def _alembic_config() -> Config:
    return Config(str(ALEMBIC_CONFIG))


def test_full_migration_chain_upgrades_and_downgrades_sqlite(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Exercise migration ordering, seeded roles, and rollback on a local DB."""

    database_path = tmp_path / "migration-test.sqlite3"
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", database_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()

    try:
        config = _alembic_config()
        command.upgrade(config, "head")
        command.check(config)

        engine = create_engine(database_url)
        with engine.connect() as connection:
            assert set(inspect(connection).get_table_names()) == EXPECTED_TABLES
            role_codes = set(connection.scalars(text("SELECT code FROM roles")).all())
            assert role_codes == {"customer", "technician", "admin"}
            assert (
                connection.scalar(text("SELECT COUNT(*) FROM service_categories")) == 2
            )
            assert connection.scalar(text("SELECT COUNT(*) FROM services")) == 6
            service_slugs = set(
                connection.scalars(text("SELECT slug FROM services")).all()
            )
            assert service_slugs == {
                "ac-repair",
                "refrigerator-repair",
                "washing-machine-repair",
                "ro-repair",
                "electrical",
                "plumbing",
            }
            assert {"latitude", "longitude", "location_accuracy_meters"} <= {
                column["name"]
                for column in inspect(connection).get_columns("customer_addresses")
            }
            assert {"latitude", "longitude", "location_accuracy_meters"} <= {
                column["name"] for column in inspect(connection).get_columns("bookings")
            }
            assert {"center_latitude", "center_longitude"} <= {
                column["name"]
                for column in inspect(connection).get_columns(
                    "technician_coverage_areas"
                )
            }
            assert connection.scalar(text("SELECT COUNT(*) FROM booking_visits")) == 0
            assert connection.scalar(text("SELECT COUNT(*) FROM appliances")) == 0
            assert connection.scalar(text("SELECT COUNT(*) FROM warranty_records")) == 0
            assert "appliance_id" in {
                column["name"] for column in inspect(connection).get_columns("bookings")
            }
            assert (
                connection.scalar(
                    text("SELECT COUNT(*) FROM booking_location_access_events")
                )
                == 0
            )
            technician_columns = {
                column["name"]
                for column in inspect(connection).get_columns("technician_profiles")
            }
            assert "verification_status" in technician_columns
            audit_columns = {
                column["name"]
                for column in inspect(connection).get_columns(
                    "service_catalog_audit_events"
                )
            }
            assert audit_columns == {
                "id",
                "actor_user_id",
                "entity_type",
                "entity_id",
                "action",
                "changed_fields",
                "created_at",
            }
        engine.dispose()

        command.downgrade(_alembic_config(), "base")
        engine = create_engine(database_url)
        with engine.connect() as connection:
            assert set(inspect(connection).get_table_names()) == {"alembic_version"}
            assert connection.scalar(text("SELECT COUNT(*) FROM alembic_version")) == 0
        engine.dispose()
    finally:
        get_settings.cache_clear()


def test_phase7_migration_downgrade_preserves_phase6_accounts_and_profiles(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Upgrade and roll back only the new phase without damaging Phase 6 rows."""

    database_path = tmp_path / "phase-rollback.sqlite3"
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", database_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    user_id = uuid4()
    auth_subject = uuid4()

    try:
        command.upgrade(_alembic_config(), "0001_user_management")
        engine = create_engine(database_url)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO app_users (id, auth_issuer, auth_subject, status) "
                    "VALUES (:id, :issuer, :subject, :status)"
                ),
                {
                    "id": str(user_id),
                    "issuer": "https://supabase.invalid/auth/v1",
                    "subject": str(auth_subject),
                    "status": "active",
                },
            )
            connection.execute(
                text(
                    "INSERT INTO technician_profiles (user_id, display_name) "
                    "VALUES (:id, :name)"
                ),
                {"id": str(user_id), "name": "Phase 6 profile"},
            )
        engine.dispose()

        command.upgrade(_alembic_config(), "head")
        engine = create_engine(database_url)
        with engine.connect() as connection:
            assert (
                "service_catalog_audit_events" in inspect(connection).get_table_names()
            )
            assert (
                connection.scalar(
                    text(
                        "SELECT display_name FROM technician_profiles WHERE user_id = :id"
                    ),
                    {"id": str(user_id)},
                )
                == "Phase 6 profile"
            )
            assert (
                connection.scalar(
                    text(
                        "SELECT verification_status FROM technician_profiles WHERE user_id = :id"
                    ),
                    {"id": str(user_id)},
                )
                == "not_submitted"
            )
        engine.dispose()

        command.downgrade(_alembic_config(), "0002_service_technician")
        engine = create_engine(database_url)
        with engine.connect() as connection:
            table_names = set(inspect(connection).get_table_names())
            assert "service_catalog_audit_events" not in table_names
            assert "services" in table_names
            assert "technician_skills" in table_names
            assert (
                connection.scalar(
                    text(
                        "SELECT display_name FROM technician_profiles WHERE user_id = :id"
                    ),
                    {"id": str(user_id)},
                )
                == "Phase 6 profile"
            )
        engine.dispose()

        command.downgrade(_alembic_config(), "0001_user_management")
        engine = create_engine(database_url)
        with engine.connect() as connection:
            table_names = set(inspect(connection).get_table_names())
            assert "app_users" in table_names
            assert "technician_profiles" in table_names
            assert "services" not in table_names
            assert (
                connection.scalar(
                    text(
                        "SELECT display_name FROM technician_profiles WHERE user_id = :id"
                    ),
                    {"id": str(user_id)},
                )
                == "Phase 6 profile"
            )
            columns = {
                column["name"]
                for column in inspect(connection).get_columns("technician_profiles")
            }
            assert "verification_status" not in columns
        engine.dispose()
    finally:
        get_settings.cache_clear()


def test_phase8_migration_downgrade_preserves_phase7_catalog_and_user_rows(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Remove only booking tables and preserve all Phase 1–7 data and audit tables."""

    database_path = tmp_path / "phase8-rollback.sqlite3"
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", database_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    user_id = uuid4()
    auth_subject = uuid4()
    audit_id = uuid4()

    try:
        command.upgrade(_alembic_config(), "0003_service_catalog_audit")
        engine = create_engine(database_url)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO app_users (id, auth_issuer, auth_subject, status) "
                    "VALUES (:id, :issuer, :subject, :status)"
                ),
                {
                    "id": str(user_id),
                    "issuer": "https://supabase.invalid/auth/v1",
                    "subject": str(auth_subject),
                    "status": "active",
                },
            )
            connection.execute(
                text(
                    "INSERT INTO customer_profiles (user_id, display_name) VALUES (:id, :name)"
                ),
                {"id": str(user_id), "name": "Phase 7 customer"},
            )
            service_id = connection.scalar(
                text("SELECT id FROM services WHERE slug = 'ac-repair'")
            )
            connection.execute(
                text(
                    "INSERT INTO service_catalog_audit_events "
                    "(id, actor_user_id, entity_type, entity_id, action, changed_fields) "
                    "VALUES (:id, :actor, :entity_type, :entity_id, :action, :fields)"
                ),
                {
                    "id": str(audit_id),
                    "actor": str(user_id),
                    "entity_type": "service",
                    "entity_id": str(service_id),
                    "action": "updated",
                    "fields": "[]",
                },
            )
        engine.dispose()

        command.upgrade(_alembic_config(), "head")
        engine = create_engine(database_url)
        with engine.connect() as connection:
            table_names = set(inspect(connection).get_table_names())
            assert {"bookings", "booking_quotes", "booking_events"} <= table_names
            assert connection.scalar(text("SELECT COUNT(*) FROM bookings")) == 0
        engine.dispose()

        command.downgrade(_alembic_config(), "0003_service_catalog_audit")
        engine = create_engine(database_url)
        with engine.connect() as connection:
            table_names = set(inspect(connection).get_table_names())
            assert "bookings" not in table_names
            assert "customer_addresses" not in table_names
            assert "booking_quotes" not in table_names
            assert "mutation_idempotency" not in table_names
            assert "services" in table_names
            assert "technician_profiles" in table_names
            assert "service_catalog_audit_events" in table_names
            assert (
                connection.scalar(
                    text(
                        "SELECT display_name FROM customer_profiles WHERE user_id = :id"
                    ),
                    {"id": str(user_id)},
                )
                == "Phase 7 customer"
            )
            assert (
                connection.scalar(
                    text(
                        "SELECT COUNT(*) FROM service_catalog_audit_events WHERE id = :id"
                    ),
                    {"id": str(audit_id)},
                )
                == 1
            )
        engine.dispose()
    finally:
        get_settings.cache_clear()


def test_postgresql_migration_sql_compiles_without_a_database_connection(
    monkeypatch,
    capsys,
) -> None:
    """Generate PostgreSQL DDL offline; this does not claim a live DB test."""

    monkeypatch.setenv(
        "ALEMBIC_DATABASE_URL",
        "postgresql+psycopg://user:password@localhost/fixnear_test",
    )
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()

    try:
        command.upgrade(_alembic_config(), "head", sql=True)
        sql = capsys.readouterr().out
        assert "CREATE TABLE app_users" in sql
        assert "CREATE TABLE user_roles" in sql
        assert "CREATE TABLE user_audit_events" in sql
        assert "CREATE TABLE service_categories" in sql
        assert "CREATE TABLE services" in sql
        assert "CREATE TABLE technician_skills" in sql
        assert "CREATE TABLE technician_availability_preferences" in sql
        assert "CREATE TABLE customer_addresses" in sql
        assert "CREATE TABLE bookings" in sql
        assert "CREATE TABLE booking_quotes" in sql
        assert "CREATE TABLE booking_events" in sql
        assert "CREATE TABLE mutation_idempotency" in sql
        assert "CREATE TABLE booking_visits" in sql
        assert "CREATE TABLE booking_location_access_events" in sql
        assert "center_latitude" in sql
        assert "location_accuracy_meters" in sql
        assert "'ac-repair'" in sql
        assert "'not_submitted'" in sql
        assert "'admin'" in sql
    finally:
        get_settings.cache_clear()


def test_phase16_upgrade_downgrade_preserves_document_rows_and_foreign_keys(
    tmp_path, monkeypatch
):
    """Legacy metadata stays private/unvalidated; downgrade keeps business rows."""
    database_url = f"sqlite:///{tmp_path / 'phase16.sqlite3'}"
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", database_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    owner, document = uuid4().hex, uuid4().hex
    engine = create_engine(database_url)
    try:
        command.upgrade(_alembic_config(), "0015_notification_delivery")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO app_users (id, auth_issuer, auth_subject, status) VALUES (:owner, 'https://auth.invalid', :owner, 'active')"
                ),
                {"owner": owner},
            )
            connection.execute(
                text(
                    "INSERT INTO customer_profiles (user_id, display_name) VALUES (:owner, 'Owner')"
                ),
                {"owner": owner},
            )
            connection.execute(
                text(
                    "INSERT INTO appliance_documents (id, owner_user_id, document_type, original_filename, content_type, size_bytes, status, storage_provider, storage_key) VALUES (:id, :owner, 'other', 'legacy.pdf', 'application/pdf', 50, 'uploaded', 'legacy', 'opaque-private-key')"
                ),
                {"id": document, "owner": owner},
            )
        with engine.connect() as connection:
            legacy_fk_errors = connection.execute(
                text("PRAGMA foreign_key_check")
            ).all()
        command.upgrade(_alembic_config(), "head")
        with engine.begin() as connection:
            row = connection.execute(
                text(
                    "SELECT id, owner_user_id, status, scan_status, checksum_sha256 FROM appliance_documents"
                )
            ).one()
            assert tuple(row) == (document, owner, "uploaded", "not_scanned", None)
            assert (
                connection.execute(text("PRAGMA foreign_key_check")).all()
                == legacy_fk_errors
            )
            assert (
                connection.execute(
                    text("PRAGMA foreign_key_check(appliance_documents)")
                ).all()
                == []
            )
            assert (
                connection.execute(
                    text("PRAGMA foreign_key_check(booking_attachments)")
                ).all()
                == []
            )
            indexes = {
                index["name"]
                for index in inspect(connection).get_indexes("appliance_documents")
            }
            assert {
                "uq_appliance_documents_storage",
                "ix_appliance_documents_cleanup",
            } <= indexes
            connection.execute(
                text(
                    "UPDATE appliance_documents SET status = 'quarantined', scan_status = 'suspicious'"
                )
            )
        command.downgrade(_alembic_config(), "0015_notification_delivery")
        with engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT id, owner_user_id, status, storage_key FROM appliance_documents"
                )
            ).one()
            assert tuple(row) == (document, owner, "failed", "opaque-private-key")
            assert "checksum_sha256" not in {
                col["name"]
                for col in inspect(connection).get_columns("appliance_documents")
            }
            assert (
                connection.execute(text("PRAGMA foreign_key_check")).all()
                == legacy_fk_errors
            )
            assert (
                connection.execute(
                    text("PRAGMA foreign_key_check(appliance_documents)")
                ).all()
                == []
            )
            assert (
                connection.execute(
                    text("PRAGMA foreign_key_check(booking_attachments)")
                ).all()
                == []
            )
        command.upgrade(_alembic_config(), "head")
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_phase17_preserves_coverage_and_protects_populated_review_downgrade(
    tmp_path, monkeypatch
):
    """Upgrade keeps prior records; populated operational history blocks lossy rollback."""
    import pytest

    url = f"sqlite:///{tmp_path / 'phase17.sqlite3'}"
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    engine = create_engine(url)
    owner, area = uuid4().hex, uuid4().hex
    try:
        command.upgrade(_alembic_config(), "0016_private_media")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO app_users (id, auth_issuer, auth_subject, status) VALUES (:id, 'https://auth.invalid', :id, 'active')"
                ),
                {"id": owner},
            )
            connection.execute(
                text(
                    "INSERT INTO technician_profiles (user_id, display_name) VALUES (:id, 'Technician')"
                ),
                {"id": owner},
            )
            connection.execute(
                text(
                    "INSERT INTO technician_coverage_areas (id, technician_user_id, area_name, area_key, city, state, postal_code) VALUES (:area, :id, 'Kothrud', 'kothrud|pune|mh|', 'Pune', 'MH', '')"
                ),
                {"id": owner, "area": area},
            )
        command.upgrade(_alembic_config(), "head")
        with engine.begin() as connection:
            assert (
                connection.scalar(
                    text(
                        "SELECT is_active FROM technician_coverage_areas WHERE id=:id"
                    ),
                    {"id": area},
                )
                == 1
            )
            event_id, notification_id = uuid4().hex, uuid4().hex
            connection.execute(
                text(
                    "INSERT INTO operations_audit_events (id, actor_user_id, entity_type, entity_id, action, changed_fields, is_internal) VALUES (:event, :owner, 'technician', :owner, 'technician.approved', '[]', 1)"
                ),
                {"event": event_id, "owner": owner},
            )
            connection.execute(
                text(
                    "INSERT INTO in_app_notifications (id, operations_event_id, recipient_user_id, category, title, message, action_path, state) VALUES (:id, :event, :owner, 'security', 'Application review updated', 'Operational update', '/technician/manage', 'unread')"
                ),
                {"id": notification_id, "event": event_id, "owner": owner},
            )
            assert (
                connection.execute(
                    text("PRAGMA foreign_key_check(in_app_notifications)")
                ).all()
                == []
            )
        with pytest.raises(RuntimeError, match="Operational notifications exist"):
            command.downgrade(_alembic_config(), "0016_private_media")
        with engine.begin() as connection:
            assert (
                connection.scalar(
                    text("SELECT COUNT(*) FROM in_app_notifications WHERE id=:id"),
                    {"id": notification_id},
                )
                == 1
            )
            # Test-only fixture removal after verifying refusal; no application data is purged by downgrade.
            connection.execute(
                text("DELETE FROM in_app_notifications WHERE id=:id"),
                {"id": notification_id},
            )
        command.downgrade(_alembic_config(), "0016_private_media")
        with engine.connect() as connection:
            assert (
                connection.scalar(
                    text(
                        "SELECT area_name FROM technician_coverage_areas WHERE id=:id"
                    ),
                    {"id": area},
                )
                == "Kothrud"
            )
        command.upgrade(_alembic_config(), "head")
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_phase15_preserves_legacy_quotes_and_protects_populated_invoice_downgrade(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Upgrade keeps pre-Phase15 quotes; populated invoices block lossy rollback."""
    import pytest

    url = f"sqlite:///{tmp_path / 'phase15.sqlite3'}"
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    engine = create_engine(url)
    customer_id, technician_id, admin_id = uuid4().hex, uuid4().hex, uuid4().hex
    booking_id, quote_id, line_id = uuid4().hex, uuid4().hex, uuid4().hex
    invoice_id, credit_id, audit_id = (uuid4().hex for _ in range(3))
    try:
        # Start below Phase 15: insert a legacy quote with the pre-Phase15 schema.
        command.upgrade(_alembic_config(), "0025_booking_communication")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO app_users (id, auth_issuer, auth_subject, status) VALUES "
                    "(:id, 'https://auth.invalid', :id, 'active')"
                ),
                {"id": customer_id},
            )
            connection.execute(
                text(
                    "INSERT INTO app_users (id, auth_issuer, auth_subject, status) VALUES "
                    "(:id, 'https://auth.invalid', :id, 'active')"
                ),
                {"id": technician_id},
            )
            connection.execute(
                text(
                    "INSERT INTO app_users (id, auth_issuer, auth_subject, status) VALUES "
                    "(:id, 'https://auth.invalid', :id, 'active')"
                ),
                {"id": admin_id},
            )
            connection.execute(
                text(
                    "INSERT INTO customer_profiles (user_id, display_name) "
                    "VALUES (:id, 'Phase15 Customer')"
                ),
                {"id": customer_id},
            )
            service_id = connection.scalar(text("SELECT id FROM services LIMIT 1"))
            connection.execute(
                text(
                    "INSERT INTO bookings (id, customer_user_id, service_id, "
                    "service_slug_snapshot, service_title_snapshot, address_label, "
                    "recipient_name, address_line1, locality, city, state, postal_code, "
                    "problem_description, preferred_date, preferred_start, preferred_end) "
                    "VALUES (:id, :customer, :service, 'ac-repair', 'AC Repair', 'Home', "
                    "'Phase15 Customer', '15 Test Layout', 'Kothrud', 'Pune', 'MH', "
                    "'411038', 'Migration acceptance booking', '2026-12-05', '09:00:00', "
                    "'12:00:00')"
                ),
                {"id": booking_id, "customer": customer_id, "service": service_id},
            )
            connection.execute(
                text(
                    "INSERT INTO booking_quotes (id, booking_id, version, total_paise, "
                    "expires_at, created_by_user_id) "
                    "VALUES (:id, :booking, 1, 245000, '2030-01-01T00:00:00+00:00', :tech)"
                ),
                {"id": quote_id, "booking": booking_id, "tech": technician_id},
            )
            connection.execute(
                text(
                    "INSERT INTO booking_quote_line_items (id, quote_id, position, "
                    "line_type, description, quantity, unit_amount_paise, line_total_paise) "
                    "VALUES (:id, :quote, 1, 'inspection', 'Inspection charge', 1, 25000, 25000)"
                ),
                {"id": line_id, "quote": quote_id},
            )

        # Upgrade to head: legacy rows survive and the Phase 15 schema lands.
        command.upgrade(_alembic_config(), "head")
        with engine.begin() as connection:
            assert connection.scalar(
                text("SELECT total_paise FROM booking_quotes WHERE id=:id"), {"id": quote_id}
            ) == 245000
            assert (
                connection.scalar(
                    text("SELECT line_source FROM booking_quote_line_items WHERE id=:id"),
                    {"id": line_id},
                )
                == "technician"
            )
            assert (
                connection.scalar(
                    text("SELECT revision_reason FROM booking_quotes WHERE id=:id"),
                    {"id": quote_id},
                )
                is None
            )
            rule_states = dict(
                connection.execute(
                    text("SELECT rule_key, is_enabled FROM pricing_rules")
                ).all()
            )
            assert rule_states == {"platform_fee": 0, "tax": 0, "discount": 0}

            # Populate Phase 15 billing records so the guarded downgrade must refuse.
            connection.execute(
                text(
                    "INSERT INTO booking_invoices (id, invoice_number, booking_id, quote_id, "
                    "quote_version, subtotal_paise, platform_fee_paise, tax_paise, "
                    "discount_paise, total_paise, service_slug_snapshot, "
                    "service_title_snapshot, created_by_user_id) "
                    "VALUES (:id, 'FN-INV-2026-900001', :booking, :quote, 1, 245000, 0, 0, 0, "
                    "245000, 'ac-repair', 'AC Repair', :admin)"
                ),
                {"id": invoice_id, "booking": booking_id, "quote": quote_id, "admin": admin_id},
            )
            connection.execute(
                text(
                    "INSERT INTO booking_invoice_lines (id, invoice_id, position, line_type, "
                    "line_source, description, quantity, unit_amount_paise, line_total_paise) "
                    "VALUES (:id, :invoice, 1, 'inspection', 'technician', 'Inspection charge', "
                    "1, 25000, 25000)"
                ),
                {"id": uuid4().hex, "invoice": invoice_id},
            )
            connection.execute(
                text(
                    "INSERT INTO booking_invoice_credit_notes (id, credit_number, invoice_id, "
                    "amount_paise, reason, created_by_user_id) "
                    "VALUES (:id, 'FN-CN-2026-900001', :invoice, 10000, "
                    "'Migration acceptance credit fixture', :admin)"
                ),
                {"id": credit_id, "invoice": invoice_id, "admin": admin_id},
            )
            connection.execute(
                text(
                    "INSERT INTO pricing_rule_audit_events (id, entity_type, entity_key, "
                    "action, reason, actor_user_id) "
                    "VALUES (:id, 'pricing_rule', 'platform_fee', 'updated', "
                    "'Migration acceptance audit fixture', :admin)"
                ),
                {"id": audit_id, "admin": admin_id},
            )

        with pytest.raises(RuntimeError, match="Preserve Phase15"):
            command.downgrade(_alembic_config(), "0025_booking_communication")

        # After removing only the test fixtures, the guarded downgrade succeeds
        # and the legacy quote survives the round trip.
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM booking_invoice_credit_notes WHERE id=:id"),
                {"id": credit_id},
            )
            connection.execute(
                text("DELETE FROM booking_invoices WHERE id=:id"), {"id": invoice_id}
            )
            connection.execute(
                text("DELETE FROM pricing_rule_audit_events WHERE id=:id"),
                {"id": audit_id},
            )
        command.downgrade(_alembic_config(), "0025_booking_communication")
        with engine.connect() as connection:
            tables = set(inspect(connection).get_table_names())
            assert "booking_invoices" not in tables
            assert "pricing_rules" not in tables
            assert (
                connection.scalar(
                    text("SELECT total_paise FROM booking_quotes WHERE id=:id"),
                    {"id": quote_id},
                )
                == 245000
            )
        command.upgrade(_alembic_config(), "head")
        with engine.connect() as connection:
            assert (
                connection.scalar(
                    text("SELECT total_paise FROM booking_quotes WHERE id=:id"),
                    {"id": quote_id},
                )
                == 245000
            )
            assert (
                connection.scalar(
                    text("SELECT COUNT(*) FROM pricing_rules"),
                )
                == 3
            )
    finally:
        engine.dispose()
        get_settings.cache_clear()
