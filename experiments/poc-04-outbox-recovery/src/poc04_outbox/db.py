from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from .config import database_url


def make_engine(url: str | None = None) -> Engine:
    return create_engine(
        url or database_url(),
        future=True,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=2,
    )


def migrate(engine: Engine, config_path: str | Path) -> None:
    config = Config(str(config_path))
    config.set_main_option("sqlalchemy.url", str(engine.url).replace("%", "%%"))
    command.upgrade(config, "head")
