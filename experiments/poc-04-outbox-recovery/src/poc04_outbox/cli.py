from __future__ import annotations

import argparse
import json
from pathlib import Path

from poc01_collection.raw_store import LocalFilesystemRawEvidenceStore

from .core import reconcile
from .db import make_engine


def main() -> None:
    parser = argparse.ArgumentParser(description="POC-04 recovery/reconciliation helper")
    subparsers = parser.add_subparsers(dest="command", required=True)
    reconcile_parser = subparsers.add_parser("reconcile")
    reconcile_parser.add_argument("--raw-root", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "reconcile":
        findings = reconcile(make_engine(), LocalFilesystemRawEvidenceStore(args.raw_root))
        print(json.dumps([finding.__dict__ for finding in findings], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
