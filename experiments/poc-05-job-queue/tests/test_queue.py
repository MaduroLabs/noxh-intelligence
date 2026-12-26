from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text, update

from poc05_job_queue.core import InvariantViolation, JobQueue, StaleExecutionError
from poc05_job_queue.schema import (
    checkpoint_item,
    checkpoint_item_disposition,
    execution,
    execution_lease,
    lease_event,
    logical_job,
    protected_mutation,
)

from .support import create_context, enqueue


def test_claim_is_exclusive_and_fencing_token_increases_after_release(engine):
    context = create_context(engine, suffix="exclusive")
    first_job = enqueue(context, engine, "item-a")
    second_job = enqueue(context, engine, "item-b")
    queue = JobQueue(engine)

    first = queue.claim_next(owner_id="worker-a")
    assert first is not None
    assert first.job_id == first_job
    assert queue.claim_next(owner_id="worker-b") is None

    queue.heartbeat(first, lease_seconds=20)
    queue.complete(first, result_text="mutation-a")
    second = queue.claim_next(owner_id="worker-b")
    assert second is not None
    assert second.job_id == second_job
    assert second.fencing_token > first.fencing_token
    queue.complete(second, result_text="mutation-b")

    checkpoint = queue.checkpoint(context.scope_key)
    assert checkpoint["coverage_state"] == "covered"
    assert checkpoint["unresolved_gap"] is False
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(protected_mutation)).scalar_one() == 2
        assert conn.execute(select(func.count()).select_from(execution)).scalar_one() == 2


def test_enqueue_is_idempotent_and_rejects_payload_reuse(engine):
    context = create_context(engine, suffix="enqueue-idempotency")
    queue = JobQueue(engine)
    first = enqueue(context, engine, "item-a", value="original")
    duplicate = queue.enqueue(
        checkpoint_id=context.checkpoint_id,
        stable_item_key="item-a",
        payload={"stable_item_key": "item-a", "value": "original"},
        idempotency_key=f"{context.scope_key}:item-a",
    )
    assert duplicate == first

    with pytest.raises(InvariantViolation):
        queue.enqueue(
            checkpoint_id=context.checkpoint_id,
            stable_item_key="item-a",
            payload={"stable_item_key": "item-a", "value": "tampered"},
            idempotency_key=f"{context.scope_key}:item-a",
        )

    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(logical_job)).scalar_one() == 1
        assert conn.execute(select(func.count()).select_from(checkpoint_item)).scalar_one() == 1


def test_concurrent_claims_same_scope_have_one_owner(engine):
    context = create_context(engine, suffix="concurrent")
    enqueue(context, engine, "item-a")
    enqueue(context, engine, "item-b")
    queue = JobQueue(engine)

    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(
            pool.map(
                lambda owner: queue.claim_next(owner_id=owner),
                ("worker-a", "worker-b"),
            )
        )

    owned = [claim for claim in claims if claim is not None]
    assert len(owned) == 1
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(execution)).scalar_one() == 1
        current = conn.execute(
            select(logical_job.c.job_state).where(logical_job.c.id == owned[0].job_id)
        ).scalar_one()
    assert current == "running"


def test_retry_keeps_execution_key_and_increments_attempt(engine):
    context = create_context(engine, suffix="retry")
    job_id = enqueue(context, engine, "item-a", max_attempts=3)
    queue = JobQueue(engine)
    first = queue.claim_next(owner_id="worker-a")
    assert first is not None
    failed = queue.fail(
        first,
        failure_code="TRANSIENT",
        detail="synthetic timeout",
        retryable=True,
    )
    assert failed.retry_scheduled is True

    second = queue.claim_next(owner_id="worker-b")
    assert second is not None
    assert second.job_id == job_id
    assert second.execution_key == first.execution_key
    assert second.attempt_no == 2
    assert second.fencing_token > first.fencing_token
    queue.complete(second, result_text="recovered")

    with engine.connect() as conn:
        attempts = conn.execute(
            select(execution.c.execution_key, execution.c.attempt_no)
            .where(execution.c.logical_job_id == job_id)
            .order_by(execution.c.attempt_no)
        ).all()
        dispositions = conn.execute(
            select(checkpoint_item_disposition.c.disposition)
            .where(checkpoint_item_disposition.c.job_id == job_id)
        ).scalars().all()
    assert [row.execution_key for row in attempts] == [first.execution_key, first.execution_key]
    assert [row.attempt_no for row in attempts] == [1, 2]
    assert "failed_retryable" in dispositions
    assert "completed" in dispositions


def test_stale_worker_cannot_commit_after_reclaim(engine):
    context = create_context(engine, suffix="stale")
    enqueue(context, engine, "item-a")
    queue = JobQueue(engine)
    stale = queue.claim_next(owner_id="worker-a", lease_seconds=60)
    assert stale is not None

    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE poc05_execution_lease "
                "SET lease_expires_at = clock_timestamp() - interval '1 second' "
                "WHERE execution_id = :execution_id"
            ),
            {"execution_id": stale.execution_id},
        )

    assert queue.reap_expired() == 1
    replacement = queue.claim_next(owner_id="worker-b")
    assert replacement is not None
    assert replacement.fencing_token > stale.fencing_token
    with pytest.raises(StaleExecutionError):
        queue.complete(stale, result_text="late mutation")
    queue.complete(replacement, result_text="authoritative mutation")

    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(protected_mutation)).scalar_one() == 1
        assert conn.execute(select(func.count()).select_from(lease_event).where(lease_event.c.event_type == "stale_rejected")).scalar_one() == 1


def test_heartbeat_renews_lease_and_stale_heartbeat_is_rejected(engine):
    context = create_context(engine, suffix="heartbeat")
    enqueue(context, engine, "item-a")
    queue = JobQueue(engine)
    stale = queue.claim_next(owner_id="worker-a", lease_seconds=1)
    assert stale is not None

    with engine.connect() as conn:
        before = conn.execute(
            select(execution_lease.c.lease_expires_at).where(execution_lease.c.execution_id == stale.execution_id)
        ).scalar_one()
    renewed = queue.heartbeat(stale, lease_seconds=30)
    assert renewed > before

    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE poc05_execution_lease "
                "SET lease_expires_at = clock_timestamp() - interval '1 second' "
                "WHERE execution_id = :execution_id"
            ),
            {"execution_id": stale.execution_id},
        )
    assert queue.reap_expired() == 1
    replacement = queue.claim_next(owner_id="worker-b")
    assert replacement is not None
    with pytest.raises(StaleExecutionError):
        queue.heartbeat(stale, lease_seconds=30)
    queue.complete(replacement, result_text="heartbeat recovery")


def test_checkpoint_never_skips_terminal_gap_and_cancel_is_not_retried(engine):
    context = create_context(engine, suffix="gap")
    enqueue(context, engine, "item-a", max_attempts=1)
    enqueue(context, engine, "item-b")
    queue = JobQueue(engine)

    first = queue.claim_next(owner_id="worker-a")
    assert first is not None
    queue.fail(first, failure_code="PERMANENT", detail="bad payload", retryable=False)
    second = queue.claim_next(owner_id="worker-b")
    assert second is not None
    queue.cancel(second, reason="operator pause")
    assert queue.claim_next(owner_id="worker-c") is None

    checkpoint = queue.checkpoint(context.scope_key)
    assert checkpoint["coverage_state"] == "partial"
    assert checkpoint["unresolved_gap"] is True
    with engine.connect() as conn:
        states = conn.execute(
            select(checkpoint_item.c.stable_item_key, checkpoint_item.c.current_disposition)
            .where(checkpoint_item.c.checkpoint_id == context.checkpoint_id)
            .order_by(checkpoint_item.c.stable_item_key)
        ).all()
    assert states == [("item-a", "needs_review"), ("item-b", "cancelled")]


def test_checkpoint_watermark_does_not_advance_past_unresolved_gap(engine):
    context = create_context(engine, suffix="watermark")
    queue = JobQueue(engine)
    now = datetime.now(timezone.utc)
    enqueue(
        context,
        engine,
        "item-b",
        value="second",
    )
    # Make item-a available later, while item-b is still the first claimable
    # item.  The stable-key order remains item-a < item-b.
    queue.enqueue(
        checkpoint_id=context.checkpoint_id,
        stable_item_key="item-a",
        payload={"stable_item_key": "item-a", "value": "first"},
        idempotency_key=f"{context.scope_key}:item-a",
        available_at=now + timedelta(seconds=1),
    )

    first = queue.claim_next(owner_id="worker-a")
    assert first is not None
    assert first.stable_item_key == "item-b"
    queue.complete(first, result_text="second committed")

    checkpoint = queue.checkpoint(context.scope_key)
    assert checkpoint["last_stable_item_key"] is None
    assert checkpoint["coverage_state"] == "partial"
    assert checkpoint["unresolved_gap"] is True

    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE poc05_logical_job "
                "SET available_at = clock_timestamp() "
                "WHERE checkpoint_id = :checkpoint_id AND stable_item_key = 'item-a'"
            ),
            {"checkpoint_id": context.checkpoint_id},
        )
    second = queue.claim_next(owner_id="worker-b")
    assert second is not None
    assert second.stable_item_key == "item-a"
    queue.complete(second, result_text="first committed")

    checkpoint = queue.checkpoint(context.scope_key)
    assert checkpoint["last_stable_item_key"] == "item-b"
    assert checkpoint["coverage_state"] == "covered"
    assert checkpoint["unresolved_gap"] is False
