"""Actual pg_dump/pg_restore drill; socket-only disposable databases, never production."""

import hashlib
import json
import os
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db_session
from tests.test_postgresql_migrations import HEAD, audit_insert, seed_booking


def snapshot(engine):
    """Compare data via hashes; assertion output never contains row contents."""
    result = {}
    with engine.connect() as connection:
        tables = (
            connection.execute(
                text(
                    "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
                )
            )
            .scalars()
            .all()
        )
        for name in tables:
            quoted = engine.dialect.identifier_preparer.quote(name)
            rows = connection.execute(
                text(f"SELECT row_to_json(t) FROM public.{quoted} t")
            ).scalars()
            canonical = sorted(
                json.dumps(row, sort_keys=True, separators=(",", ":")) for row in rows
            )
            result[name] = {
                "rows": len(canonical),
                "sha256": hashlib.sha256("\n".join(canonical).encode()).hexdigest(),
            }
        result["columns"] = list(
            connection.execute(
                text(
                    "SELECT table_name,column_name,ordinal_position,data_type,udt_name,is_nullable,column_default,character_maximum_length "
                    "FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name,ordinal_position"
                )
            ).tuples()
        )
        result["constraints"] = list(
            connection.execute(
                text(
                    # Dump/reparse normalizes casts; inspect stable catalog structure
                    # and verify real constraint violations, not raw deparser text.
                    "SELECT c.relname, con.conname, con.contype, con.conkey::text, con.confkey::text, "
                    "con.confrelid::regclass::text, con.confupdtype, con.confdeltype, con.confmatchtype, "
                    "con.convalidated, con.condeferrable, con.condeferred "
                    "FROM pg_constraint con JOIN pg_class c ON c.oid=con.conrelid "
                    "WHERE con.connamespace='public'::regnamespace ORDER BY 1,2"
                )
            ).tuples()
        )
        result["indexes"] = list(
            connection.execute(
                text(
                    "SELECT t.relname, i.relname, x.indisunique, x.indisprimary, x.indisvalid, "
                    "x.indkey::text, x.indclass::text, x.indoption::text, x.indnkeyatts, "
                    "x.indexprs IS NOT NULL, x.indpred IS NOT NULL "
                    "FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid "
                    "JOIN pg_class t ON t.oid=x.indrelid "
                    "WHERE t.relnamespace='public'::regnamespace ORDER BY 1,2"
                )
            ).tuples()
        )
    return result


def test_disposable_backup_restore_integrity_and_application(monkeypatch, tmp_path):
    raw = os.environ.get("FIXNEAR_TEST_POSTGRES_URL")
    tools = os.environ.get("FIXNEAR_TEST_PG_BIN")
    if not raw or not tools:
        pytest.skip(
            "Disposable PostgreSQL URL and pg_dump/pg_restore directory required"
        )
    url = make_url(raw)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host
        or not (url.database or "").startswith("fixnear_test_")
        or not str(url.query.get("host", "")).startswith("/tmp/")
        or set(url.query) - {"host", "port"}
    ):
        pytest.fail(
            "Refusing remote/non-disposable or overridden PostgreSQL connection"
        )
    executables = [Path(tools) / name for name in ("pg_dump", "pg_restore")]
    if not all(path.is_file() and os.access(path, os.X_OK) for path in executables):
        pytest.fail("Configured PostgreSQL client executables unavailable")
    names = [
        "fixnear_test_backup_" + uuid4().hex,
        "fixnear_test_restore_" + uuid4().hex,
    ]
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    engines = []
    created = []
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    try:
        with admin.connect() as connection:
            for name in names:
                # Generated identifiers only; never source from a supplied database name.
                connection.execute(text(f'CREATE DATABASE "{name}"'))
                created.append(name)
                engines.append(create_engine(url.set(database=name)))
        source, restored = engines
        monkeypatch.setenv(
            "ALEMBIC_DATABASE_URL",
            url.set(database=names[0]).render_as_string(hide_password=False),
        )
        get_settings.cache_clear()
        command.upgrade(config, "head")
        _, booking_id = seed_booking(source)
        with source.begin() as connection:
            audit_insert(connection, True)
            audit_insert(connection, False)
        before = snapshot(source)
        dump = tmp_path / "disposable.dump"
        env = {
            **os.environ,
            "PGHOST": str(url.query["host"]),
            "PGPORT": str(url.query.get("port", "5432")),
            "PGUSER": url.username or "",
            "PGPASSWORD": url.password or "",
            "PGCONNECT_TIMEOUT": "5",
        }
        # Clear ambient libpq overrides. Only the guarded generated targets are used.
        for key in (
            "PGSERVICE",
            "PGSERVICEFILE",
            "PGHOSTADDR",
            "PGOPTIONS",
            "PGDATABASE",
        ):
            env.pop(key, None)
        versions = []
        for executable in executables:
            versions.append(
                subprocess.run(
                    [str(executable), "--version"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()
            )
        result = subprocess.run(
            [
                str(executables[0]),
                "--dbname",
                names[0],
                "--format=custom",
                "--no-owner",
                "--no-privileges",
                "--file",
                str(dump),
            ],
            env=env,
            capture_output=True,
            timeout=60,
            check=False,
        )
        assert result.returncode == 0, (
            "Disposable pg_dump failed; no backup success claimed"
        )
        result = subprocess.run(
            [
                str(executables[1]),
                "--dbname",
                names[1],
                "--exit-on-error",
                "--single-transaction",
                "--no-owner",
                "--no-privileges",
                str(dump),
            ],
            env=env,
            capture_output=True,
            timeout=60,
            check=False,
        )
        assert result.returncode == 0, (
            "Disposable pg_restore failed; no restore success claimed"
        )
        assert snapshot(restored) == before
        with restored.connect() as connection:
            assert (
                connection.scalar(text("SELECT version_num FROM alembic_version"))
                == HEAD
            )
            assert (
                connection.scalar(
                    text("SELECT count(*) FROM bookings WHERE id=:id"),
                    {"id": booking_id},
                )
                == 1
            )
        # SAVEPOINT failures prove invalid writes are still rejected after restore.
        with restored.begin() as connection:
            for statement, parameters, state in [
                (
                    "INSERT INTO roles (code,description) VALUES ('customer','Synthetic duplicate')",
                    {},
                    "23505",
                ),
                (
                    "INSERT INTO user_roles (user_id,role_code) VALUES (:id,'customer')",
                    {"id": uuid4()},
                    "23503",
                ),
                (
                    "UPDATE bookings SET status='invalid_restored_status' WHERE id=:id",
                    {"id": booking_id},
                    "23514",
                ),
            ]:
                with pytest.raises(IntegrityError) as error, connection.begin_nested():
                    connection.execute(text(statement), parameters)
                assert error.value.orig.sqlstate == state
        assert snapshot(restored) == before
        monkeypatch.setenv(
            "ALEMBIC_DATABASE_URL",
            url.set(database=names[1]).render_as_string(hide_password=False),
        )
        get_settings.cache_clear()
        command.upgrade(config, "head")
        assert snapshot(restored) == before
        monkeypatch.setattr("app.db.session.get_engine", lambda: restored)
        from app.main import create_app

        application = create_app()

        def session_dependency():
            with Session(restored) as session:
                yield session

        application.dependency_overrides[get_db_session] = session_dependency
        with TestClient(application) as client:
            assert client.get("/health").status_code == 200
            assert client.get("/api/v1/ready").json() == {"status": "ready"}
            response = client.get("/api/v1/services")
            assert response.status_code == 200 and len(response.json()) == 6
            assert client.get("/api/v1/customer/bookings").status_code == 401
        evidence = {
            "status": "passed",
            "scope": "local disposable only",
            "clients": versions,
            "tables": len(before) - 3,
            "columns": len(before["columns"]),
            "constraints": len(before["constraints"]),
            "indexes": len(before["indexes"]),
            "rows_by_table": {
                key: value["rows"]
                for key, value in before.items()
                if isinstance(value, dict)
            },
            "migration_head": HEAD,
            "row_hashes_and_structural_schema_equal": True,
            "restored_unique_fk_check_violations_verified": True,
            "restored_app_health": 200,
            "restored_app_ready": "ready",
            "restored_private_route": 401,
            "dump_bytes": dump.stat().st_size,
            "dump_sha256": hashlib.sha256(dump.read_bytes()).hexdigest(),
        }
        evidence_path = os.environ.get("FIXNEAR_BACKUP_EVIDENCE_PATH")
        if evidence_path:
            Path(evidence_path).write_text(json.dumps(evidence, indent=2))
    finally:
        get_settings.cache_clear()
        for engine in engines:
            engine.dispose()
        with admin.connect() as connection:
            for name in reversed(created):
                connection.execute(text(f'DROP DATABASE "{name}"'))
        admin.dispose()
