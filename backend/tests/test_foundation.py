"""Foundation regressions; no provider calls or external database access."""

import runpy
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
from alembic import context
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db import session as database
from app import main


@pytest.mark.parametrize("environment", ["development", "test", "production"])
def test_documentation_is_only_available_outside_production(monkeypatch, environment):
    settings = Settings(_env_file=None, app_env=environment)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    # This tests route registration, not production configuration or connectivity.
    # Those fail-closed guards have their own production-readiness tests.
    monkeypatch.setattr(main, "validate_production_settings", Mock())
    monkeypatch.setattr(main, "init_rate_limit_store", MagicMock())
    application = main.create_app()
    with TestClient(application) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            response = client.get(path)
            assert response.status_code == (404 if environment == "production" else 200)
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/health").status_code == 200


@pytest.mark.parametrize("failure_stage", [None, "connect", "configure", "migrate"])
def test_alembic_disposes_engine_even_on_failure(monkeypatch, failure_stage):
    engine = MagicMock()
    configure = Mock()
    migrate = Mock()
    if failure_stage == "connect":
        engine.connect.side_effect = RuntimeError("controlled migration failure")
    elif failure_stage == "configure":
        configure.side_effect = RuntimeError("controlled migration failure")
    elif failure_stage == "migrate":
        migrate.side_effect = RuntimeError("controlled migration failure")
    monkeypatch.setattr(context, "config", Config(), raising=False)
    monkeypatch.setattr(context, "is_offline_mode", lambda: False)
    monkeypatch.setattr(context, "configure", configure)
    monkeypatch.setattr(context, "begin_transaction", MagicMock())
    monkeypatch.setattr(context, "run_migrations", migrate)
    monkeypatch.setattr("sqlalchemy.engine_from_config", Mock(return_value=engine))
    monkeypatch.setattr(
        "app.core.config.get_settings",
        lambda: Settings(
            _env_file=None, database_url="sqlite://", alembic_database_url=None
        ),
    )
    path = Path(__file__).resolve().parents[1] / "migrations" / "env.py"
    if failure_stage:
        with pytest.raises(RuntimeError, match="controlled migration failure"):
            runpy.run_path(str(path))
    else:
        runpy.run_path(str(path))
        migrate.assert_called_once_with()
    engine.dispose.assert_called_once_with()
    if failure_stage != "connect":
        engine.connect.return_value.__exit__.assert_called_once()


@pytest.mark.parametrize("failure", [False, True])
def test_request_session_closes_and_only_rolls_back_on_error(monkeypatch, failure):
    session = Mock()
    monkeypatch.setattr(database, "get_session_factory", lambda: lambda: session)
    dependency = database.get_db_session()
    assert next(dependency) is session
    if failure:
        with pytest.raises(RuntimeError, match="controlled request failure"):
            dependency.throw(RuntimeError("controlled request failure"))
        session.rollback.assert_called_once_with()
    else:
        with pytest.raises(StopIteration):
            next(dependency)
        session.rollback.assert_not_called()
    session.close.assert_called_once_with()
    session.commit.assert_not_called()


def test_readiness_failure_logs_only_safe_metadata(monkeypatch):
    from app.api.v1 import health

    def unavailable():
        raise RuntimeError("private-connection-marker")

    logger = Mock()
    monkeypatch.setattr(database, "get_engine", unavailable)
    monkeypatch.setattr(health, "logger", logger)
    response = health.readiness_check()
    assert response.status_code == 503
    logger.warning.assert_called_once_with(
        "Readiness dependency check failed",
        extra={"exception_type": "RuntimeError"},
    )
    assert "private-connection-marker" not in repr(logger.mock_calls)
    assert "private-connection-marker" not in response.body.decode()


def test_application_factory_does_not_open_database(monkeypatch):
    monkeypatch.setattr(
        main, "get_settings", lambda: Settings(_env_file=None, app_env="test")
    )
    monkeypatch.setattr(main, "init_rate_limit_store", MagicMock())
    engine = Mock(side_effect=AssertionError("Unexpected database initialization"))
    monkeypatch.setattr(database, "create_engine", engine)
    monkeypatch.setattr(database, "get_engine", engine)
    application = main.create_app()
    with TestClient(application) as client:
        assert client.get("/health").status_code == 200
    engine.assert_not_called()
