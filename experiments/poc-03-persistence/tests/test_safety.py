from __future__ import annotations

import pytest

from poc03_persistence.test_safety import (
    UnsafeTestDatabaseError,
    validate_dedicated_test_database,
)


def test_destructive_operations_require_explicit_opt_in():
    with pytest.raises(UnsafeTestDatabaseError, match="ALLOW_DESTRUCTIVE"):
        validate_dedicated_test_database(
            "postgresql+psycopg://poc03@postgres:5432/noxh_poc03",
            allow_destructive=None,
        )


def test_database_name_guard_does_not_rely_on_hostname():
    with pytest.raises(UnsafeTestDatabaseError, match="noxh_poc03"):
        validate_dedicated_test_database(
            "postgresql+psycopg://poc03@postgres:5432/another_project",
            allow_destructive="1",
        )


def test_only_dedicated_poc_database_is_accepted():
    assert (
        validate_dedicated_test_database(
            "postgresql+psycopg://poc03@postgres:5432/noxh_poc03",
            allow_destructive="1",
            expected_database="noxh_poc03",
        )
        == "postgresql+psycopg://poc03@postgres:5432/noxh_poc03"
    )
