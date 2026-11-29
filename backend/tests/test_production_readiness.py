"""Production gates and observability deliberately require no live cloud services."""

import json
import logging
import re
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.errors import register_exception_handlers
from app.core.logging_config import JsonLogFormatter, SafeTransportLogFilter
from app.core.observability import RequestMetadataMiddleware
from app.core.production import validate_production_settings
from app.main import app


def production_settings(**updates):
    values = {
        "app_env": "production",
        "frontend_url": "https://app.example.invalid",
        "backend_url": "https://api.example.invalid",
        "supabase_url": "https://auth.example.invalid",
        "supabase_jwks_url": "https://auth.example.invalid/auth/v1/.well-known/jwks.json",
        "supabase_jwt_issuer": "https://auth.example.invalid/auth/v1",
        "backend_allowed_hosts": ["api.example.invalid"],
        "database_url": "postgresql+psycopg://test:unit-only-private-marker-for-tests@db.invalid/db?sslmode=verify-full",
        "cors_origins": ["https://app.example.invalid"],
        "rate_limit_redis_url": "rediss://test:unit-only-private-marker-for-tests@redis.invalid/0",
    }
    values.update(updates)
    return Settings(_env_file=None, **values)


def test_valid_production_shape_is_not_a_connectivity_claim():
    validate_production_settings(production_settings())


@pytest.mark.parametrize(
    "updates",
    [
        {"frontend_url": "http://app.example.invalid"},
        {"backend_url": "https://user:private-marker@api.invalid"},
        {"cors_origins": ["*"]},
        {"supabase_url": None},
        {"supabase_jwks_url": None},
        {"supabase_jwt_issuer": None},
        {"backend_allowed_hosts": ["bad host"]},
        {"supabase_jwks_url": "http://auth.invalid/jwks"},
        {"backend_allowed_hosts": []},
        {"backend_allowed_hosts": ["*.invalid"]},
        {"database_url": SecretStr("sqlite://")},
        {"storage_provider": "local"},
        {"storage_provider": "s3"},
        {"storage_scanner_mode": "deterministic"},
        {"mock_webhook_test_secret": SecretStr("private-marker")},
        {"app_env": "Production"},
    ],
)
def test_invalid_production_configuration_is_generic(updates):
    with pytest.raises(RuntimeError) as error:
        validate_production_settings(production_settings(**updates))
    assert "private-marker" not in str(error.value)


def test_request_ids_are_generated_and_logs_exclude_sensitive_inputs(monkeypatch):
    safe_logger = Mock()
    monkeypatch.setattr("app.core.observability.logger", safe_logger)
    local = FastAPI()
    local.add_middleware(RequestMetadataMiddleware)
    register_exception_handlers(local)

    @local.get("/records/{record_id}")
    def record(record_id: str):
        return {"ok": bool(record_id)}

    @local.get("/failure")
    def failure():
        raise RuntimeError("private-marker")

    with TestClient(local, raise_server_exceptions=False) as client:
        first = client.get(
            "/records/private-marker?token=private-marker",
            headers={
                "Authorization": "Bearer private-marker",
                "X-Request-ID": "private-marker",
                "Cookie": "session=private-marker",
            },
        )
        second = client.get("/unknown/private-marker")
        failed = client.get("/failure")
    ids = [response.headers["x-request-id"] for response in (first, second, failed)]
    assert len(set(ids)) == 3
    assert all(re.fullmatch("[0-9a-f]{32}", value) for value in ids)
    assert failed.status_code == 500 and failed.json() == {
        "detail": "Internal server error"
    }
    calls = safe_logger.info.call_args_list
    assert calls[0].kwargs["extra"]["route_template"] == "/records/{record_id}"
    assert calls[1].kwargs["extra"]["route_template"] == "unmatched"
    assert calls[2].kwargs["extra"]["status_code"] == 500
    assert "private-marker" not in repr(calls)
    payload = json.loads(
        JsonLogFormatter().format(
            logging.makeLogRecord(
                {
                    "msg": "Request completed",
                    **calls[0].kwargs["extra"],
                }
            )
        )
    )
    assert payload["request_id"] == ids[0]


@pytest.mark.parametrize(
    "logger_name", ["httpx", "httpcore.connection", "uvicorn.access"]
)
def test_default_transport_logs_cannot_leak_raw_urls(logger_name):
    assert not SafeTransportLogFilter().filter(
        logging.makeLogRecord(
            {
                "name": logger_name,
                "msg": "https://private-marker/?token=private-marker",
            }
        )
    )


def test_readiness_dependency_failure_is_coarse_and_not_cached(monkeypatch):
    def fail():
        raise RuntimeError("postgresql://user:private-marker@host/db")

    monkeypatch.setattr("app.db.session.get_engine", fail)
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")
        assert client.get("/health").status_code == 200
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}
    assert response.headers["cache-control"] == "no-store"
    assert "private-marker" not in response.text


def test_readiness_checks_schema_and_limiter(monkeypatch):
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    monkeypatch.setattr("app.db.session.get_engine", lambda: engine)
    with engine.begin() as connection:
        connection.execute(
            text("CREATE TABLE alembic_version (version_num VARCHAR(64))")
        )
        connection.execute(text("INSERT INTO alembic_version VALUES ('old')"))
    with TestClient(app) as client:
        assert client.get("/api/v1/ready").status_code == 503
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE alembic_version SET version_num='0018_operations_boolean_default'"
                )
            )
        assert client.get("/api/v1/ready").json() == {"status": "ready"}
        store = Mock()
        store.hit.side_effect = RuntimeError("private-marker")
        monkeypatch.setattr("app.core.rate_limit.get_rate_limit_store", lambda: store)
        # Global fail-closed middleware is independently covered by rate-limit tests.
        from app.api.v1.health import readiness_check

        assert readiness_check().status_code == 503
    engine.dispose()


def test_backend_host_policy_rejects_untrusted_host():
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    local = FastAPI()
    local.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["api.example.invalid"], www_redirect=False
    )
    with TestClient(local, base_url="https://api.example.invalid") as client:
        assert client.get("/health").status_code == 404
        assert (
            client.get("/health", headers={"Host": "evil.invalid"}).status_code == 400
        )


def test_simulated_delivery_worker_cannot_mark_production_jobs_delivered(monkeypatch):
    from types import SimpleNamespace

    from app.workers import notification_delivery

    monkeypatch.setattr(
        notification_delivery,
        "get_settings",
        lambda: SimpleNamespace(app_env="production"),
    )
    monkeypatch.setattr(
        notification_delivery,
        "get_session_factory",
        lambda: pytest.fail("Must not access real jobs"),
    )
    with pytest.raises(RuntimeError, match="Simulation worker is disabled"):
        notification_delivery.run_once()


def test_postgres_runtime_pool_and_timeouts_are_bounded(monkeypatch):
    from app.db import session as database

    database.reset_database_caches()
    settings = production_settings(
        database_pool_size=3, database_max_overflow=2, database_pool_timeout_seconds=4
    )
    factory = Mock()
    monkeypatch.setattr(database, "get_settings", lambda: settings)
    monkeypatch.setattr(database, "create_engine", factory)
    try:
        database.get_engine()
        options = factory.call_args.kwargs
        assert options["pool_pre_ping"] is True
        assert options["pool_size"] == 3 and options["max_overflow"] == 2
        assert options["pool_timeout"] == 4
        assert options["connect_args"]["connect_timeout"] == 5
        assert "timezone=UTC" in options["connect_args"]["options"]
        assert "statement_timeout=15000" in options["connect_args"]["options"]
        assert "lock_timeout=5000" in options["connect_args"]["options"]
    finally:
        database.reset_database_caches()


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"app_env": "staging"}, "APP_ENV"),
        (
            {"database_url": "postgresql+psycopg://u:private-marker@db.invalid/db"},
            "DATABASE_TLS_VERIFY_FULL",
        ),
        (
            {
                "database_url": "postgresql+psycopg://u:unit-only-private-marker-for-tests@db.invalid/db?sslmode=verify-full&sslmode=disable"
            },
            "DATABASE_TLS_VERIFY_FULL",
        ),
        (
            {"rate_limit_redis_url": "redis://u:private-marker@redis.invalid/0"},
            "RATE_LIMIT_REDIS_TLS_AUTH",
        ),
        ({"rate_limit_enabled": False}, "RATE_LIMIT_ENABLED"),
        (
            {"frontend_url": "https://u:private-marker@app.example.invalid"},
            "FRONTEND_URL",
        ),
        ({"backend_allowed_hosts": ["*.example.invalid"]}, "BACKEND_ALLOWED_HOSTS"),
        (
            {"supabase_jwt_issuer": "https://other.invalid/auth/v1"},
            "SUPABASE_ISSUER_PROJECT",
        ),
        ({"supabase_jwks_url": "https://other.invalid/keys"}, "SUPABASE_JWKS_PROJECT"),
        ({"rate_limit_trusted_proxies": ["10.0.0.0/8"]}, "RATE_LIMIT_TRUSTED_PROXIES"),
        ({"storage_provider": "local"}, "STORAGE_PROVIDER_UNSUPPORTED"),
    ],
)
def test_strict_production_shape_errors_are_fixed_codes(overrides, code):
    with pytest.raises(RuntimeError, match=code) as error:
        validate_production_settings(production_settings(**overrides))
    assert "private-marker" not in str(error.value)


def test_typed_configuration_diagnostics_hide_input_values():
    from pydantic import ValidationError

    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, database_pool_size="private-marker")
    assert "private-marker" not in str(error.value)


def test_alternate_migration_url_cannot_bypass_production_tls_gate():
    with pytest.raises(RuntimeError, match="ALEMBIC_DATABASE") as error:
        validate_production_settings(
            production_settings(alembic_database_url="sqlite:///private-marker")
        )
    assert "private-marker" not in str(error.value)


@pytest.mark.parametrize(
    "suffix",
    [
        "host=/tmp/private-marker",
        "hostaddr=127.0.0.1",
        "service=private-marker",
        "user=private-marker",
    ],
)
def test_database_query_cannot_override_verified_authority(suffix):
    with pytest.raises(RuntimeError, match="DATABASE_QUERY_OPTIONS") as error:
        validate_production_settings(
            production_settings(
                database_url="postgresql+psycopg://test:unit-only-private-marker-for-tests@db.invalid/db?sslmode=verify-full&"
                + suffix
            )
        )
    assert "private-marker" not in str(error.value)


def test_backend_origin_requires_host_membership():
    with pytest.raises(RuntimeError, match="BACKEND_HOST_MEMBERSHIP"):
        validate_production_settings(
            production_settings(backend_allowed_hosts=["other.invalid"])
        )


def test_redis_url_requires_numeric_database():
    with pytest.raises(RuntimeError, match="RATE_LIMIT_REDIS_TLS_AUTH") as error:
        validate_production_settings(
            production_settings(
                rate_limit_redis_url="rediss://test:unit-only-private-marker-for-tests@redis.invalid/private-marker"
            )
        )
    assert "private-marker" not in str(error.value)
