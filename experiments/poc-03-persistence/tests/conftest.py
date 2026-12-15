from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from poc03_persistence.db import make_engine
from poc03_persistence.test_safety import require_dedicated_test_database


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def engine():
    test_database_url = require_dedicated_test_database()
    os.environ["DATABASE_URL"] = test_database_url
    engine = make_engine(test_database_url)
    cfg = Config(os.environ.get("ALEMBIC_CONFIG", str(ROOT / "alembic.ini")))
    command.upgrade(cfg, "head")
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
                "source, source_entry_point, raw_evidence, source_item, content_version, "
                "collection_run, observation, observation_content_link, normalized_data, "
                "execution, processing_run, evidence_anchor, audit_log CASCADE"
            )
        )
