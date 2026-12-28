from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url

from poc03_persistence.db import make_engine

ROOT = Path(__file__).resolve().parents[1]


def _dedicated_url() -> str:
    value = os.environ.get("POC05_TEST_DATABASE_URL")
    if os.environ.get("POC05_ALLOW_DESTRUCTIVE_TEST_DB") != "1":
        raise RuntimeError("set POC05_ALLOW_DESTRUCTIVE_TEST_DB=1 for the dedicated POC-05 database")
    if not value:
        raise RuntimeError("POC05_TEST_DATABASE_URL is required")
    url = make_url(value)
    if url.drivername != "postgresql+psycopg":
        raise RuntimeError("POC-05 tests require the psycopg PostgreSQL driver")
    if url.database != "noxh_poc05" or url.username != "poc05":
        raise RuntimeError("POC-05 tests require database noxh_poc05 and user poc05")
    if url.host not in {"postgres", "127.0.0.1", "localhost"} or url.port not in {5432, 55435}:
        raise RuntimeError("POC-05 tests require the dedicated PostgreSQL host/port")
    if url.password is not None:
        raise RuntimeError("POC-05 test URL must not contain a password")
    return url.render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def engine():
    url = _dedicated_url()
    os.environ["DATABASE_URL"] = url
    engine = make_engine(url)

    # POC-04 is a prerequisite contract layer.  Its own historical migration
    # is deliberately not copied; POC-05 uses a separate Alembic version table.
    poc04_root = ROOT.parent / "poc-04-outbox-recovery"
    poc04_config = Config(str(poc04_root / "alembic.ini"))
    poc04_config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(poc04_config, "head")

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_before_test(request):
    if "engine" not in request.fixturenames:
        return
    engine = request.getfixturevalue("engine")
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE "
                "poc05_reconciliation_issue, poc05_intent_bridge, poc05_checkpoint_item, "
                "poc05_checkpoint_scope, poc05_consumer_receipt, poc05_protected_mutation, "
                "poc05_protected_state, poc05_failure_record, poc05_execution_lease, "
                "poc05_execution, poc05_lease_scope, poc05_job_association, "
                "poc05_logical_job CASCADE"
            )
        )


@pytest.fixture
def spec_factory():
    from poc05_queue import JobSpec

    def make(**overrides):
        values = {
            "job_type": "normalize",
            "source_key": "source:demo",
            "entry_point_key": "entry:listing",
            "mode": "incremental",
            "stable_item_key": "native:item-1",
            "content_hash": "a" * 64,
            "stage_key": "normalize",
            "processor_version": "parser@1",
            "normalizer_version": "normalizer@1",
            "resource_scope_key": "source:demo:entry:listing:incremental",
            "immutable_input": "immutable text",
            "provenance": {
                "source_key": "source:demo",
                "entry_point_key": "entry:listing",
                "mode": "incremental",
                "stable_item_key": "native:item-1",
                "stage_key": "normalize",
                "content_hash": "a" * 64,
            },
            "disposition_rank": 1,
        }
        values.update(overrides)
        return JobSpec(**values)

    return make
