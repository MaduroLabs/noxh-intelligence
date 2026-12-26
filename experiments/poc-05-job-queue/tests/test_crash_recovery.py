from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import func, select, text

from poc05_job_queue.core import JobQueue
from poc05_job_queue.schema import execution, logical_job, protected_mutation

from .support import create_context, enqueue


ROOT = Path(__file__).resolve().parents[1]
CRASH_WORKER = Path(__file__).with_name("crash_worker.py")


def run_crash_worker(engine, scenario: str) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["DATABASE_URL"] = str(engine.url)
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), environment.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)
    return subprocess.run(
        [sys.executable, str(CRASH_WORKER), scenario],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def expire_scope(engine, scope_key: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE poc05_execution_lease "
                "SET lease_expires_at = clock_timestamp() - interval '1 second' "
                "WHERE lease_scope_id = (SELECT id FROM poc05_lease_scope WHERE scope_key = :scope_key)"
            ),
            {"scope_key": scope_key},
        )


def test_process_crash_before_claim_commit_leaves_no_ghost_lease(engine):
    context = create_context(engine, suffix="crash-before-claim")
    enqueue(context, engine, "item-a")

    result = run_crash_worker(engine, "after_claim_before_commit")
    assert result.returncode == 70, result.stderr

    queue = JobQueue(engine)
    claim = queue.claim_next(owner_id="recovery-worker")
    assert claim is not None
    assert claim.fencing_token == 1
    queue.complete(claim, result_text="recovered after rollback")

    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(protected_mutation)).scalar_one() == 1
        assert conn.execute(select(func.count()).select_from(execution)).scalar_one() == 1


def test_process_crash_after_claim_commit_is_reclaimed_with_new_fence(engine):
    context = create_context(engine, suffix="crash-after-claim")
    enqueue(context, engine, "item-a")

    result = run_crash_worker(engine, "after_claim_commit")
    assert result.returncode == 70, result.stderr
    expire_scope(engine, context.scope_key)

    queue = JobQueue(engine)
    assert queue.reap_expired() == 1
    replacement = queue.claim_next(owner_id="recovery-worker")
    assert replacement is not None
    assert replacement.fencing_token == 2
    queue.complete(replacement, result_text="recovered after worker death")

    with engine.connect() as conn:
        states = conn.execute(select(execution.c.execution_state).order_by(execution.c.attempt_no)).scalars().all()
        assert states == ["stale", "completed"]
        assert conn.execute(select(func.count()).select_from(protected_mutation)).scalar_one() == 1


def test_process_crash_after_protected_write_before_commit_rolls_back_mutation(engine):
    context = create_context(engine, suffix="crash-during-complete")
    job_id = enqueue(context, engine, "item-a")

    result = run_crash_worker(engine, "after_mutation_before_commit")
    assert result.returncode == 70, result.stderr
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(protected_mutation)).scalar_one() == 0
        assert conn.execute(select(logical_job.c.job_state).where(logical_job.c.id == job_id)).scalar_one() == "running"

    expire_scope(engine, context.scope_key)
    queue = JobQueue(engine)
    assert queue.reap_expired() == 1
    replacement = queue.claim_next(owner_id="recovery-worker")
    assert replacement is not None
    queue.complete(replacement, result_text="single committed result")

    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(protected_mutation)).scalar_one() == 1
