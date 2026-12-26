from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect


def test_migration_upgrade_and_downgrade_round_trip(engine):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", str(engine.url).replace("%", "%%"))

    command.downgrade(config, "base")
    assert not any(name.startswith("poc05_") for name in inspect(engine).get_table_names())

    command.upgrade(config, "head")
    tables = set(inspect(engine).get_table_names())
    expected = {
        "poc05_checkpoint",
        "poc05_lease_scope",
        "poc05_logical_job",
        "poc05_checkpoint_item",
        "poc05_execution",
        "poc05_execution_lease",
        "poc05_checkpoint_item_disposition",
        "poc05_protected_mutation",
        "poc05_lease_event",
    }
    assert expected <= tables
