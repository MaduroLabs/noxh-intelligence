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


def _require_dedicated_database() -> str:
    value = os.environ.get("POC04_TEST_DATABASE_URL")
    if os.environ.get("POC04_ALLOW_DESTRUCTIVE_TEST_DB") != "1":
        raise RuntimeError("set POC04_ALLOW_DESTRUCTIVE_TEST_DB=1 for the dedicated POC-04 database")
    if not value:
        raise RuntimeError("POC04_TEST_DATABASE_URL is required")
    url = make_url(value)
    if url.drivername != "postgresql+psycopg":
        raise RuntimeError("POC-04 tests require the psycopg PostgreSQL driver")
    if url.database != "noxh_poc04" or url.username != "poc04":
        raise RuntimeError("POC-04 tests require database noxh_poc04 and user poc04")
    if url.host not in {"postgres", "127.0.0.1", "localhost"}:
        raise RuntimeError("POC-04 tests require an approved dedicated database host")
    if url.port not in {5432, 55434}:
        raise RuntimeError("POC-04 tests require the dedicated POC-04 port")
    if url.password is not None:
        raise RuntimeError("POC-04 test URL must not contain a password")
    return url.render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def engine():
    url = _require_dedicated_database()
    os.environ["DATABASE_URL"] = url
    engine = make_engine(url)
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
                "poc04_processing_watermark, poc04_reconciliation_issue, "
                "poc04_failure_record, poc04_consumer_receipt, poc04_outbox_message, "
                "poc04_processing_intent, "
                "poc04_intent_observation, "
                "source, source_entry_point, raw_evidence, source_item, content_version, "
                "collection_run, observation, observation_content_link, normalized_data, "
                "execution, processing_run, evidence_anchor, audit_log CASCADE"
            )
        )


@pytest.fixture
def raw_store(tmp_path):
    from poc01_collection.raw_store import LocalFilesystemRawEvidenceStore

    return LocalFilesystemRawEvidenceStore(tmp_path / "raw")
