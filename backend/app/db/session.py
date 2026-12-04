"""Lazy SQLAlchemy engine and request-scoped session helpers."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create the process engine only when database access is first requested."""

    database_url = get_settings().database_url
    if database_url is None:
        raise RuntimeError("DATABASE_URL is required for database access.")

    url = database_url.get_secret_value()
    options = {}
    if url.startswith("postgresql+psycopg:"):
        settings = get_settings()
        options = {
            "pool_size": settings.database_pool_size,
            "max_overflow": settings.database_max_overflow,
            "pool_timeout": settings.database_pool_timeout_seconds,
            "connect_args": {
                "connect_timeout": 5,
                "options": "-c timezone=UTC -c statement_timeout=15000 -c lock_timeout=5000",
            },
        }
    return create_engine(url, pool_pre_ping=True, hide_parameters=True, **options)


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return a reusable factory; individual sessions remain request-scoped."""

    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db_session() -> Iterator[Session]:
    """Yield a session and always close it without implicitly committing."""

    session = get_session_factory()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_database_caches() -> None:
    """Dispose cached engine resources; intended for controlled shutdown and tests."""

    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_session_factory.cache_clear()
    get_engine.cache_clear()
