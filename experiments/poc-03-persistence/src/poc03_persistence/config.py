from __future__ import annotations

import os


def database_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://poc03@127.0.0.1:55432/noxh_poc03",
    )
