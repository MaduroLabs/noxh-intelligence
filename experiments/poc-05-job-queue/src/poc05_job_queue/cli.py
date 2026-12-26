from __future__ import annotations

import argparse
import json
from pathlib import Path

from .db import make_engine, migrate
from .core import JobQueue


def main() -> None:
    parser = argparse.ArgumentParser(description="POC-05 queue operations")
    parser.add_argument("command", choices=["migrate", "reap"])
    parser.add_argument("--alembic-config", default=str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    args = parser.parse_args()
    engine = make_engine()
    if args.command == "migrate":
        migrate(engine, args.alembic_config)
        print(json.dumps({"status": "migrated", "head": "0002_poc05_job_queue"}))
    else:
        print(json.dumps({"expired": JobQueue(engine).reap_expired()}))


if __name__ == "__main__":
    main()
