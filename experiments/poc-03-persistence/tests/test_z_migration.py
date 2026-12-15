from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect


def test_migration_upgrade_downgrade_upgrade(engine):
    root = Path(__file__).resolve().parents[1]
    cfg = Config(os.environ.get("ALEMBIC_CONFIG", str(root / "alembic.ini")))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    table_names = set(inspect(engine).get_table_names())
    assert {"source", "observation", "observation_content_link", "alembic_version"}.issubset(
        table_names
    )
