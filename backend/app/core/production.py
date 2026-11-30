"""Deterministic fail-closed production shape checks; not connectivity certification."""

import ipaddress
import re
from urllib.parse import parse_qsl, unquote, urlsplit

from app.core.config import Settings

DNS_NAME = re.compile(
    r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*"
)


def validate_production_settings(settings: Settings) -> None:
    if settings.app_env not in {"development", "test", "production"}:
        raise RuntimeError("APP_ENV must name a supported environment")
    if settings.app_env != "production":
        return
    failures = []

    def strong_secret(value):
        decoded = unquote(value or "")
        return (
            len(decoded) >= 24
            and len(set(decoded)) >= 8
            and not re.search(r"[\s\x00-\x1f]", decoded)
        )

    def require(condition, code):
        if not condition:
            failures.append(code)

    def https_url(value: str | None, *, origin: bool = False) -> bool:
        try:
            parsed = urlsplit(value or "")
            _ = parsed.port
            return bool(
                value
                and not re.search(r"[\s\\]", value)
                and parsed.scheme == "https"
                and parsed.hostname
                and not parsed.username
                and not parsed.password
                and not parsed.query
                and not parsed.fragment
                and (not origin or parsed.path in {"", "/"})
                and DNS_NAME.fullmatch(parsed.hostname)
            )
        except ValueError:
            return False

    require(https_url(settings.frontend_url, origin=True), "FRONTEND_URL")
    require(https_url(settings.backend_url, origin=True), "BACKEND_URL")
    require(
        all(
            https_url(url, origin=True)
            and url.rstrip("/") == settings.frontend_url.rstrip("/")
            for url in settings.cors_origins
        ),
        "CORS_ORIGINS",
    )
    require(
        bool(settings.backend_allowed_hosts)
        and all(DNS_NAME.fullmatch(host) for host in settings.backend_allowed_hosts),
        "BACKEND_ALLOWED_HOSTS",
    )
    if https_url(settings.backend_url, origin=True):
        require(
            urlsplit(settings.backend_url).hostname in settings.backend_allowed_hosts,
            "BACKEND_HOST_MEMBERSHIP",
        )
    require(https_url(settings.supabase_url, origin=True), "SUPABASE_URL")
    require(https_url(settings.supabase_jwks_url), "SUPABASE_JWKS_URL")
    require(https_url(settings.supabase_jwt_issuer), "SUPABASE_JWT_ISSUER")
    if settings.supabase_url:
        issuer = settings.supabase_url.rstrip("/") + "/auth/v1"
        require(settings.supabase_jwt_issuer == issuer, "SUPABASE_ISSUER_PROJECT")
        require(
            settings.supabase_jwks_url == issuer + "/.well-known/jwks.json",
            "SUPABASE_JWKS_PROJECT",
        )
    require(bool(settings.supabase_jwt_audience.strip()), "SUPABASE_JWT_AUDIENCE")
    require(
        settings.log_level.upper() in {"INFO", "WARNING", "ERROR", "CRITICAL"},
        "LOG_LEVEL",
    )
    require(settings.storage_provider == "disabled", "STORAGE_PROVIDER_UNSUPPORTED")
    require(settings.storage_scanner_mode == "disabled", "STORAGE_SCANNER_UNSUPPORTED")
    require(
        settings.mock_webhook_test_secret is None, "MOCK_WEBHOOK_TEST_SECRET_FORBIDDEN"
    )

    databases = [("DATABASE", settings.database_url)]
    if settings.alembic_database_url is not None:
        databases.append(("ALEMBIC_DATABASE", settings.alembic_database_url))
    for code, value in databases:
        try:
            raw = value.get_secret_value() if value else ""
            database = urlsplit(raw)
            _ = database.port
            query = parse_qsl(database.query, keep_blank_values=True)
            ssl_modes = [value for key, value in query if key == "sslmode"]
            require(
                bool(
                    database.scheme == "postgresql+psycopg"
                    and database.hostname
                    and database.username
                    and database.path not in {"", "/"}
                    and not database.fragment
                    and not re.search(r"[\s\\]", raw)
                    and strong_secret(database.password)
                ),
                f"{code}_URL",
            )
            require(ssl_modes == ["verify-full"], f"{code}_TLS_VERIFY_FULL")
            # libpq query host/service parameters can override the URL authority;
            # Unix sockets would bypass TLS even with sslmode=verify-full.
            require(
                all(
                    key
                    in {
                        "sslmode",
                        "sslrootcert",
                        "sslcert",
                        "sslkey",
                        "channel_binding",
                        "application_name",
                        "connect_timeout",
                    }
                    for key, _ in query
                ),
                f"{code}_QUERY_OPTIONS",
            )
        except ValueError:
            require(False, f"{code}_URL")

    require(settings.rate_limit_enabled, "RATE_LIMIT_ENABLED")
    try:
        raw = (
            settings.rate_limit_redis_url.get_secret_value()
            if settings.rate_limit_redis_url
            else ""
        )
        redis = urlsplit(raw)
        _ = redis.port
        require(
            bool(
                redis.scheme == "rediss"
                and redis.hostname
                and strong_secret(redis.password)
                and not redis.fragment
                and not re.search(r"[\s\\]", raw)
                and not redis.query
                and (redis.path in {"", "/"} or re.fullmatch(r"/\d+", redis.path))
            ),
            "RATE_LIMIT_REDIS_TLS_AUTH",
        )
    except ValueError:
        require(False, "RATE_LIMIT_REDIS_TLS_AUTH")
    for entry in settings.rate_limit_trusted_proxies:
        network = ipaddress.ip_network(entry, strict=False)
        require(
            network.num_addresses == 1
            or (
                network.is_private
                and network.prefixlen >= (16 if network.version == 4 else 48)
            ),
            "RATE_LIMIT_TRUSTED_PROXIES",
        )
    if failures:
        # Codes only: never interpolate URLs, credentials, input values or Settings.
        raise RuntimeError(
            "Unsafe production configuration: " + ", ".join(sorted(set(failures)))
        )


def main() -> int:
    """Offline release gate: codes only, no provider requests or secret output."""
    from app.core.config import get_settings

    try:
        settings = get_settings()
    except Exception:  # noqa: BLE001 - typed validation can contain sensitive input
        print("Invalid typed environment settings; inspect field types privately")
        return 2
    if settings.app_env != "production":
        print("Production configuration check requires APP_ENV=production")
        return 2
    try:
        validate_production_settings(settings)
    except RuntimeError as exc:
        print(str(exc))  # only fixed field codes produced above
        return 2
    print("Production configuration shape valid; external verification still required")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
