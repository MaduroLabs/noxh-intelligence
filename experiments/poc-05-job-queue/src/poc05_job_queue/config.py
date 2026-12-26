from __future__ import annotations

import os


def database_url() -> str:
    value = os.environ.get("DATABASE_URL") or os.environ.get("POC05_TEST_DATABASE_URL")
    if not value:
        raise RuntimeError("DATABASE_URL or POC05_TEST_DATABASE_URL is required")
    return value
