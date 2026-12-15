from __future__ import annotations

import os

from sqlalchemy.engine import URL, make_url


DEDICATED_DATABASE = "noxh_poc03"
ALLOWED_HOSTS = {"postgres", "127.0.0.1", "localhost"}
ALLOWED_PORTS = {5432, 55432}


class UnsafeTestDatabaseError(RuntimeError):
    """Raised before a destructive POC-03 test database operation."""


def validate_dedicated_test_database(
    raw_url: str | None,
    *,
    allow_destructive: str | None,
    expected_database: str = DEDICATED_DATABASE,
) -> str:
    if allow_destructive != "1":
        raise UnsafeTestDatabaseError(
            "set POC03_ALLOW_DESTRUCTIVE_TEST_DB=1 for the dedicated POC-03 test database"
        )
    if expected_database != DEDICATED_DATABASE:
        raise UnsafeTestDatabaseError("POC-03 expected database name is fixed")
    if not raw_url:
        raise UnsafeTestDatabaseError("POC03_TEST_DATABASE_URL is required")

    url: URL = make_url(raw_url)
    if url.drivername != "postgresql+psycopg":
        raise UnsafeTestDatabaseError("POC-03 tests require the psycopg PostgreSQL driver")
    if url.database != DEDICATED_DATABASE or url.username != "poc03":
        raise UnsafeTestDatabaseError(
            "POC-03 tests require database noxh_poc03 and user poc03"
        )
    if url.host not in ALLOWED_HOSTS or url.port not in ALLOWED_PORTS:
        raise UnsafeTestDatabaseError("database host/port is not an approved POC-03 endpoint")
    if url.password is not None:
        raise UnsafeTestDatabaseError("POC-03 test URL must not contain a password")
    return url.render_as_string(hide_password=False)


def require_dedicated_test_database() -> str:
    return validate_dedicated_test_database(
        os.environ.get("POC03_TEST_DATABASE_URL"),
        allow_destructive=os.environ.get("POC03_ALLOW_DESTRUCTIVE_TEST_DB"),
        expected_database=os.environ.get("POC03_TEST_DB_NAME", DEDICATED_DATABASE),
    )
