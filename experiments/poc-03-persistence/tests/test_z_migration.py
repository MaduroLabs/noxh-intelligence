from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from poc03_persistence.schema import TABLES


def test_migration_upgrade_downgrade_upgrade(engine):
    root = Path(__file__).resolve().parents[1]
    cfg = Config(os.environ.get("ALEMBIC_CONFIG", str(root / "alembic.ini")))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    assert {table.name for table in TABLES} | {"alembic_version"} == table_names

    observation_fks = {
        fk["name"] for fk in inspector.get_foreign_keys("observation")
    }
    assert {
        "fk_observation_entry_point_source",
        "fk_observation_collection_run_entry_point_source",
        "fk_observation_source_item_source",
        "fk_observation_raw_evidence_source",
        "fk_observation_source_item_snapshot_source",
    }.issubset(observation_fks)

    link_columns = {column["name"] for column in inspector.get_columns("observation_content_link")}
    assert {"source_item_id", "observation_id", "content_version_id"}.issubset(link_columns)
    link_fks = {
        fk["name"] for fk in inspector.get_foreign_keys("observation_content_link")
    }
    assert {
        "fk_content_link_observation_source_item",
        "fk_content_link_content_source_item",
    }.issubset(link_fks)

    normalized_fks = {
        fk["name"] for fk in inspector.get_foreign_keys("normalized_data")
    }
    assert {
        "fk_normalized_content_link_observation",
        "fk_normalized_content_link_content",
    }.issubset(normalized_fks)

    anchor_fks = {
        fk["name"] for fk in inspector.get_foreign_keys("evidence_anchor")
    }
    assert {
        "fk_anchor_observation_raw_evidence",
        "fk_anchor_content_link_observation",
        "fk_anchor_content_link_content",
        "fk_anchor_normalized_chain",
    }.issubset(anchor_fks)

    check_names = {
        check["name"]
        for check in inspector.get_check_constraints("raw_evidence")
        + inspector.get_check_constraints("evidence_anchor")
    }
    assert "ck_raw_evidence_purged_at_matches_availability" in check_names
    assert "ck_evidence_anchor_anchor_has_artifact" in check_names
