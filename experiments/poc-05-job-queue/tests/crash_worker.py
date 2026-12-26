from __future__ import annotations

import os
import sys

from poc05_job_queue.core import JobQueue
from poc03_persistence.db import make_engine


CRASH_EXIT_CODE = 70


def crash_after(point: str):
    def hook(observed: str) -> None:
        if observed == point:
            os._exit(CRASH_EXIT_CODE)

    return hook


def main() -> int:
    if len(sys.argv) != 2:
        return 64
    scenario = sys.argv[1]
    engine = make_engine(os.environ["DATABASE_URL"])
    queue = JobQueue(engine)

    if scenario == "after_claim_before_commit":
        queue.claim_next(owner_id="crashed-worker", fault_hook=crash_after("after_claim_before_commit"))
        return 65
    if scenario == "after_claim_commit":
        claim = queue.claim_next(owner_id="crashed-worker", lease_seconds=60)
        return CRASH_EXIT_CODE if claim is not None else 66
    if scenario == "after_mutation_before_commit":
        claim = queue.claim_next(owner_id="crashed-worker", lease_seconds=60)
        if claim is None:
            return 67
        queue.complete(
            claim,
            result_text="must roll back",
            fault_hook=crash_after("after_protected_mutation_before_commit"),
        )
        return 68
    return 69


if __name__ == "__main__":
    raise SystemExit(main())
