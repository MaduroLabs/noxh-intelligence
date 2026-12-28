from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from poc05_queue import (
    CheckpointScope,
    ConsumerEnvelope,
    IncompatiblePayloadError,
    InvalidEnvelopeError,
    JobSpec,
    MissingReceiptError,
    StaleLeaseError,
    advance_processing_watermark,
    claim_one,
    consume,
    durable_coverage_basis,
    enqueue_job,
    fail_claim,
    heartbeat,
    reconcile,
    record_collection_checkpoint,
    request_cancel,
    recover_expired,
)
from poc05_queue.schema import (
    checkpoint_item,
    checkpoint_scope,
    consumer_receipt,
    execution,
    execution_lease,
    intent_bridge,
    job_association,
    logical_job,
    protected_mutation,
    protected_state,
)
from poc05_queue.queue import _guard


def envelope(claim, *, actual_input="immutable text", value=None, provenance=None):
    return ConsumerEnvelope(
        logical_key=claim.logical_key,
        actual_immutable_input=actual_input,
        protected_value=value or {"normalized": "ok"},
        processor_version=claim.processor_version,
        normalizer_version=claim.normalizer_version,
        provenance=provenance or json.loads(claim.provenance_json),
    )


def advance_from_durable_basis(engine, claim):
    marker, rank = durable_coverage_basis(engine, claim.checkpoint_scope)
    return advance_processing_watermark(engine, claim, marker, rank)


def test_idempotent_enqueue_and_bounded_identity(engine, spec_factory):
    spec = spec_factory(stable_item_key="x" * 100_000)
    first_id, created = enqueue_job(engine, spec)
    second_id, created_again = enqueue_job(engine, spec)
    assert created is True
    assert created_again is False
    assert second_id == first_id
    assert len(spec.logical_key) <= 128

    incompatible = spec_factory(stable_item_key=spec.stable_item_key, immutable_input="different")
    with pytest.raises(IncompatiblePayloadError):
        enqueue_job(engine, incompatible)


def test_enqueue_after_success_does_not_resurrect_pending_or_regress_rank(engine, spec_factory):
    spec = spec_factory(resource_scope_key="scope:enqueue-success", disposition_rank=2)
    job_id, _ = enqueue_job(engine, spec)
    claim = claim_one(engine, "worker-a")
    consume(engine, claim, envelope(claim))
    assert advance_from_durable_basis(engine, claim) is True

    replay_id, replay_created = enqueue_job(engine, spec)
    assert replay_id == job_id and replay_created is False
    alternate = spec_factory(
        entry_point_key="entry:detail",
        mode="backfill",
        resource_scope_key="scope:enqueue-success",
        provenance={
            "source_key": "source:demo",
            "entry_point_key": "entry:detail",
            "mode": "backfill",
            "stable_item_key": "native:item-1",
            "stage_key": "normalize",
            "content_hash": "a" * 64,
            "collection_run_id": "run-2",
        },
        disposition_rank=2,
    )
    alternate_id, alternate_created = enqueue_job(engine, alternate)
    assert alternate_id == job_id and alternate_created is False
    newer, _ = enqueue_job(engine, spec_factory(resource_scope_key="scope:enqueue-success", disposition_rank=3))
    assert newer == job_id
    historical, _ = enqueue_job(engine, spec_factory(resource_scope_key="scope:enqueue-success", disposition_rank=1))
    assert historical == job_id
    with engine.connect() as conn:
        rows = conn.execute(select(checkpoint_item.c.disposition, checkpoint_item.c.disposition_rank)).fetchall()
        assert rows and all(row.disposition == "succeeded" for row in rows)
        assert max(row.disposition_rank for row in rows) == 3
        assert conn.execute(select(job_association.c.job_id)).fetchall().__len__() == 2


def test_cross_run_associations_reuse_one_receipt_without_new_pending_gap(engine, spec_factory):
    first_spec = spec_factory(
        resource_scope_key="scope:cross-run:listing",
        provenance={
            "source_key": "source:demo",
            "entry_point_key": "entry:listing",
            "mode": "incremental",
            "stable_item_key": "native:item-1",
            "stage_key": "normalize",
            "content_hash": "a" * 64,
            "collection_run_id": "run-1",
        },
    )
    job_id, _ = enqueue_job(engine, first_spec)
    first_claim = claim_one(engine, "cross-run-worker")
    assert consume(engine, first_claim, envelope(first_claim)).disposition == "processed"
    assert advance_from_durable_basis(engine, first_claim) is True
    second_spec = spec_factory(
        entry_point_key="entry:detail",
        mode="backfill",
        resource_scope_key="scope:cross-run:detail",
        provenance={
            "source_key": "source:demo",
            "entry_point_key": "entry:detail",
            "mode": "backfill",
            "stable_item_key": "native:item-1",
            "stage_key": "normalize",
            "content_hash": "a" * 64,
            "collection_run_id": "run-2",
        },
    )
    reused_id, created = enqueue_job(engine, second_spec)
    assert reused_id == job_id and created is False
    with engine.connect() as conn:
        assert conn.execute(select(consumer_receipt.c.id)).fetchall().__len__() == 1
        assert conn.execute(select(protected_mutation.c.id)).fetchall().__len__() == 1
        associations = conn.execute(select(job_association)).mappings().all()
        assert len(associations) == 2
        assert all(row["association_state"] == "succeeded" for row in associations)
        assert conn.execute(select(checkpoint_item.c.unresolved_gap)).fetchall() == [(False,), (False,)]


def test_reconcile_handles_multiple_collection_run_associations_with_exists(engine, spec_factory):
    first = spec_factory(
        resource_scope_key="scope:reconcile-runs",
        provenance={
            "source_key": "source:demo",
            "entry_point_key": "entry:listing",
            "mode": "incremental",
            "stable_item_key": "native:item-1",
            "stage_key": "normalize",
            "content_hash": "a" * 64,
            "collection_run_id": "run-1",
        },
    )
    enqueue_job(engine, first)
    claim = claim_one(engine, "reconcile-worker")
    consume(engine, claim, envelope(claim))
    assert advance_from_durable_basis(engine, claim) is True
    second = spec_factory(
        resource_scope_key="scope:reconcile-runs",
        provenance={**first.provenance, "collection_run_id": "run-2"},
    )
    enqueue_job(engine, second)
    findings = reconcile(engine)
    assert not any(f.issue_kind == "missing_checkpoint_association" for f in findings)


def test_transactional_enqueue_rolls_back_with_caller_transaction(engine, spec_factory):
    spec = spec_factory(resource_scope_key="scope:enqueue-rollback")
    with engine.connect() as conn:
        transaction = conn.begin()
        enqueue_job(conn, spec, poc04_intent_id=uuid4(), poc04_outbox_id=uuid4())
        transaction.rollback()
    with engine.connect() as conn:
        assert conn.execute(select(logical_job.c.id).where(logical_job.c.logical_key == spec.logical_key)).scalar_one_or_none() is None


def test_tampered_claim_cross_job_and_invalid_lease_duration_are_rejected(engine, spec_factory):
    first_id, _ = enqueue_job(engine, spec_factory(resource_scope_key="scope:claim-a"))
    first = claim_one(engine, "worker-a")
    second_id, _ = enqueue_job(engine, spec_factory(stable_item_key="item-2", resource_scope_key="scope:claim-b"))
    second = claim_one(engine, "worker-b")
    assert first.job_id == first_id and second.job_id == second_id
    with pytest.raises(StaleLeaseError):
        consume(engine, replace(first, job_id=second.job_id), envelope(first))
    with pytest.raises(StaleLeaseError):
        heartbeat(engine, replace(first, fencing_token=first.fencing_token + 100))
    with pytest.raises(Exception):
        claim_one(engine, "worker-c", lease_seconds=0)
    with pytest.raises(Exception):
        heartbeat(engine, first, lease_seconds=0)


def test_concurrent_workers_only_one_claims(engine, spec_factory, tmp_path):
    enqueue_job(engine, spec_factory(resource_scope_key="scope:concurrent"))
    gate = tmp_path / "release"
    env = os.environ.copy()
    env["POC05_START_GATE"] = str(gate)
    env["PYTHONPATH"] = f"{Path(__file__).resolve().parents[1] / 'src'}:{env.get('PYTHONPATH', '')}"
    script = Path(__file__).with_name("worker_process.py")
    workers = [
        subprocess.Popen([sys.executable, str(script), "worker-a"], env=env, text=True, stdout=subprocess.PIPE),
        subprocess.Popen([sys.executable, str(script), "worker-b"], env=env, text=True, stdout=subprocess.PIPE),
    ]
    gate.touch()
    outputs = [json.loads(worker.communicate(timeout=15)[0]) for worker in workers]
    assert sum(output is not None for output in outputs) == 1
    assert sum(output is None for output in outputs) == 1
    with engine.connect() as conn:
        assert conn.execute(select(execution.c.id)).fetchall().__len__() == 1


def test_expiry_reclaim_fencing_and_stale_writes_are_rejected(engine, spec_factory):
    job_id, _ = enqueue_job(engine, spec_factory(resource_scope_key="scope:fence"))
    first = claim_one(engine, "worker-a", lease_seconds=30)
    assert first is not None
    with engine.begin() as conn:
        conn.execute(text("UPDATE poc05_execution_lease SET expires_at = now() - interval '1 second' WHERE id = :id"), {"id": first.lease_id})
        conn.execute(text("UPDATE poc05_lease_scope SET lease_expires_at = now() - interval '1 second' WHERE resource_scope_key = 'scope:fence'"))
    second = claim_one(engine, "worker-b", lease_seconds=30)
    assert second is not None
    assert second.fencing_token > first.fencing_token
    with pytest.raises(StaleLeaseError):
        heartbeat(engine, first)
    with pytest.raises(StaleLeaseError):
        consume(engine, first, envelope(first, value={"owner": "stale"}))
    processed = consume(engine, second, envelope(second, value={"owner": "fresh"}))
    assert processed.disposition == "processed"
    assert advance_from_durable_basis(engine, second) is True
    with engine.connect() as conn:
        assert conn.execute(select(protected_state.c.mutation_count)).scalar_one() == 1
        assert conn.execute(select(protected_mutation.c.id)).fetchall().__len__() == 1
        assert conn.execute(select(consumer_receipt.c.id)).fetchall().__len__() == 1
        assert conn.execute(select(logical_job.c.id).where(logical_job.c.id == job_id)).scalar_one() == job_id


def test_heartbeat_uses_database_clock_and_cancellation_blocks_commit(engine, spec_factory):
    job_id, _ = enqueue_job(engine, spec_factory(resource_scope_key="scope:clock"))
    claim = claim_one(engine, "worker-with-skewed-local-clock", lease_seconds=30)
    assert claim is not None
    expires = heartbeat(engine, claim, lease_seconds=60)
    assert expires is not None
    request_cancel(engine, job_id)
    with pytest.raises(Exception) as exc_info:
        consume(engine, claim, envelope(claim))
    assert "cancellation" in str(exc_info.value).lower()
    with engine.connect() as conn:
        assert conn.execute(select(protected_mutation.c.id)).fetchall() == []


def test_stale_guard_rejects_after_lock_wait_using_fresh_postgres_clock(engine, spec_factory):
    enqueue_job(engine, spec_factory(resource_scope_key="scope:fresh-clock"))
    claim = claim_one(engine, "clock-worker", lease_seconds=1)
    assert claim is not None

    owner_connection = engine.connect()
    owner_transaction = owner_connection.begin()
    owner_connection.execute(
        select(execution_lease)
        .where(execution_lease.c.id == claim.lease_id)
        .with_for_update()
    ).mappings().one()

    started = threading.Event()
    result: dict[str, str] = {}

    def blocked_guard() -> None:
        with engine.connect() as waiting_connection:
            waiting_transaction = waiting_connection.begin()
            waiting_connection.execute(text("SELECT 1"))
            started.set()
            try:
                _guard(waiting_connection, claim)
                result["outcome"] = "accepted"
            except StaleLeaseError:
                result["outcome"] = "rejected"
            finally:
                waiting_transaction.rollback()

    worker = threading.Thread(target=blocked_guard)
    worker.start()
    assert started.wait(5)
    owner_connection.execute(text("SELECT pg_sleep(1.2)"))
    owner_transaction.rollback()
    owner_connection.close()
    worker.join(5)
    assert not worker.is_alive()
    assert result["outcome"] == "rejected"


def test_duplicate_delivery_is_noop_and_receipt_is_durable(engine, spec_factory):
    enqueue_job(engine, spec_factory(resource_scope_key="scope:duplicate"))
    claim = claim_one(engine, "worker-a")
    first = consume(engine, claim, envelope(claim, value={"v": 1}))
    second = consume(engine, claim, envelope(claim, value={"v": 1}))
    assert first.disposition == "processed"
    assert second.disposition == "duplicate_noop"
    assert second.receipt_id == first.receipt_id
    assert second.mutation_id == first.mutation_id
    assert advance_from_durable_basis(engine, claim) is True
    with engine.connect() as conn:
        assert conn.execute(select(consumer_receipt.c.id)).fetchall().__len__() == 1
        assert conn.execute(select(protected_mutation.c.id)).fetchall().__len__() == 1


def test_tampered_envelope_rejected_before_mutation(engine, spec_factory):
    enqueue_job(engine, spec_factory(resource_scope_key="scope:tamper"))
    claim = claim_one(engine, "worker-a")
    with pytest.raises(InvalidEnvelopeError):
        consume(engine, claim, replace(envelope(claim), logical_key="tampered-logical-key"))
    with pytest.raises(InvalidEnvelopeError):
        consume(engine, claim, envelope(claim, actual_input="tampered input"))
    with engine.connect() as conn:
        assert conn.execute(select(protected_mutation.c.id)).fetchall() == []
        assert conn.execute(select(consumer_receipt.c.id)).fetchall() == []


def test_incompatible_durable_receipt_and_association_are_rejected(engine, spec_factory):
    enqueue_job(engine, spec_factory(resource_scope_key="scope:receipt-integrity"))
    claim = claim_one(engine, "worker-a")
    consume(engine, claim, envelope(claim))
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE poc05_consumer_receipt SET provenance_json = '{}' WHERE logical_key = :key"),
            {"key": claim.logical_key},
        )
    with pytest.raises(InvalidEnvelopeError):
        consume(engine, claim, envelope(claim))

    enqueue_job(engine, spec_factory(resource_scope_key="scope:association-integrity", stable_item_key="association-item"))
    association_claim = claim_one(engine, "worker-b")
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE poc05_job_association SET provenance_json = '{}' WHERE id = :id"),
            {"id": association_claim.association_id},
        )
    with pytest.raises(StaleLeaseError):
        heartbeat(engine, association_claim)


def test_permanent_failure_does_not_starve_independent_job(engine, spec_factory):
    enqueue_job(engine, spec_factory(stable_item_key="A", resource_scope_key="scope:A"))
    enqueue_job(engine, spec_factory(stable_item_key="B", resource_scope_key="scope:B", disposition_rank=2))
    first = claim_one(engine, "worker-a")
    assert first is not None
    fail_claim(engine, first, ValueError("immutable conflict"), retryable=False)
    second = claim_one(engine, "worker-b")
    assert second is not None
    assert second.job_id != first.job_id
    assert consume(engine, second, envelope(second)).disposition == "processed"
    # B is processed and released even though A leaves the shared processing
    # scope unresolved; the watermark must retain the gap.
    assert advance_from_durable_basis(engine, second) is False
    with engine.connect() as conn:
        assert conn.execute(select(logical_job.c.state).where(logical_job.c.id == first.job_id)).scalar_one() == "dead_letter"


def test_retry_keeps_job_identity_and_fencing_token_monotonic(engine, spec_factory):
    job_id, _ = enqueue_job(engine, spec_factory(resource_scope_key="scope:retry"))
    first = claim_one(engine, "worker-a")
    fail_claim(engine, first, TimeoutError("temporary"), retryable=True)
    second = claim_one(engine, "worker-b")
    assert second.job_id == job_id
    assert second.attempt_no == 2
    assert second.fencing_token > first.fencing_token
    assert consume(engine, second, envelope(second)).disposition == "processed"
    assert advance_from_durable_basis(engine, second) is True


def test_watermark_requires_all_items_and_collection_is_independent(engine, spec_factory):
    scope = CheckpointScope("source:demo", "entry:listing", "incremental", "normalize")
    record_collection_checkpoint(engine, scope, "collection-9", 9)
    enqueue_job(engine, spec_factory(stable_item_key="A", resource_scope_key="scope:wm:A", disposition_rank=1))
    enqueue_job(engine, spec_factory(stable_item_key="B", resource_scope_key="scope:wm:B", disposition_rank=2))
    first = claim_one(engine, "worker-a")
    consume(engine, first, envelope(first))
    assert advance_from_durable_basis(engine, first) is False
    with engine.connect() as conn:
        row = conn.execute(select(checkpoint_scope)).mappings().one()
        assert row["collection_checkpoint"] == "collection-9"
        assert row["processing_watermark"] is None
        assert row["coverage_state"] == "partial"
    second = claim_one(engine, "worker-b")
    consume(engine, second, envelope(second))
    assert advance_from_durable_basis(engine, second) is True
    assert record_collection_checkpoint(engine, scope, "old-collection", 8) is False
    with engine.connect() as conn:
        row = conn.execute(select(checkpoint_scope)).mappings().one()
        assert row["collection_checkpoint"] == "collection-9"
        expected_marker, _ = durable_coverage_basis(engine, second.checkpoint_scope)
        assert row["processing_watermark"] == expected_marker


def test_ack_without_watermark_recovers_after_restart(engine, spec_factory):
    enqueue_job(engine, spec_factory(resource_scope_key="scope:restart"))
    first = claim_one(engine, "worker-a", lease_seconds=30)
    result = consume(engine, first, envelope(first))
    assert result.disposition == "processed"
    with engine.begin() as conn:
        conn.execute(text("UPDATE poc05_execution_lease SET expires_at = now() - interval '1 second' WHERE id = :id"), {"id": first.lease_id})
        conn.execute(text("UPDATE poc05_lease_scope SET lease_expires_at = now() - interval '1 second' WHERE resource_scope_key = 'scope:restart'"))
    recovered = claim_one(engine, "recovery-worker")
    assert recovered is not None
    duplicate = consume(engine, recovered, envelope(recovered))
    assert duplicate.disposition == "duplicate_noop"
    assert advance_from_durable_basis(engine, recovered) is True
    with engine.connect() as conn:
        assert conn.execute(select(consumer_receipt.c.id)).fetchall().__len__() == 1
        assert conn.execute(select(protected_mutation.c.id)).fetchall().__len__() == 1


def test_pending_item_after_covered_watermark_and_old_replay_do_not_regress(engine, spec_factory):
    original = spec_factory(stable_item_key="same-item", resource_scope_key="scope:watermark-replay", disposition_rank=3)
    enqueue_job(engine, original)
    claim = claim_one(engine, "worker-new")
    consume(engine, claim, envelope(claim))
    assert advance_from_durable_basis(engine, claim) is True
    with engine.connect() as conn:
        covered_before = conn.execute(select(checkpoint_scope)).mappings().one()
        covered_marker = covered_before["processing_watermark"]

    newer_pending = spec_factory(
        stable_item_key="new-item",
        resource_scope_key="scope:watermark-replay-new",
        disposition_rank=4,
    )
    enqueue_job(engine, newer_pending)
    with engine.connect() as conn:
        scope = conn.execute(select(checkpoint_scope)).mappings().one()
        assert scope["coverage_state"] == "partial"
    pending_claim = claim_one(engine, "worker-pending")
    with pytest.raises(MissingReceiptError):
        advance_from_durable_basis(engine, pending_claim)
    with engine.connect() as conn:
        assert conn.execute(select(logical_job.c.state).where(logical_job.c.id == pending_claim.job_id)).scalar_one() == "running"

    old_replay = spec_factory(
        stable_item_key="same-item",
        resource_scope_key="scope:watermark-replay",
        content_hash="b" * 64,
        immutable_input="old replay input",
        disposition_rank=2,
    )
    enqueue_job(engine, old_replay)
    replay_claim = claim_one(engine, "worker-replay")
    assert consume(engine, replay_claim, envelope(replay_claim, actual_input="old replay input"))
    assert advance_from_durable_basis(engine, replay_claim) is False
    with engine.connect() as conn:
        row = conn.execute(
            select(checkpoint_scope).where(checkpoint_scope.c.source_key == "source:demo")
        ).mappings().first()
        assert row["processing_watermark_rank"] == 3
        assert row["processing_watermark"] == covered_marker


def test_restart_resumes_multiple_unresolved_jobs(engine, spec_factory):
    first_job_id, _ = enqueue_job(engine, spec_factory(stable_item_key="A", resource_scope_key="scope:restart:A", disposition_rank=1, priority=1))
    enqueue_job(engine, spec_factory(stable_item_key="B", resource_scope_key="scope:restart:B", disposition_rank=2, priority=0))
    first = claim_one(engine, "worker-crashed")
    assert first.job_id == first_job_id
    with engine.begin() as conn:
        conn.execute(text("UPDATE poc05_execution_lease SET expires_at = now() - interval '1 second' WHERE id = :id"), {"id": first.lease_id})
        conn.execute(text("UPDATE poc05_lease_scope SET lease_expires_at = now() - interval '1 second' WHERE resource_scope_key = 'scope:restart:A'"))
        conn.execute(text("UPDATE poc05_logical_job SET priority = -1 WHERE id = :id"), {"id": first.job_id})
    assert recover_expired(engine) == 1
    second = claim_one(engine, "worker-restart")
    assert second is not None
    assert second.job_id != first.job_id
    consume(engine, second, envelope(second))
    assert advance_from_durable_basis(engine, second) is False
    third = claim_one(engine, "worker-restart")
    assert third is not None
    assert third.job_id == first.job_id
    consume(engine, third, envelope(third))
    assert advance_from_durable_basis(engine, third) is True


def test_reconciliation_finds_missing_outbox_and_stale_covered_marker(engine, spec_factory):
    fake_intent = uuid4()
    fake_outbox = uuid4()
    enqueue_job(engine, spec_factory(resource_scope_key="scope:reconcile"), poc04_intent_id=fake_intent, poc04_outbox_id=fake_outbox)
    findings = reconcile(engine)
    assert any(f.issue_kind == "missing_outbox" for f in findings)
    with engine.begin() as conn:
        conn.execute(text("UPDATE poc05_checkpoint_scope SET coverage_state = 'covered', unresolved_gap = false"))
    findings = reconcile(engine)
    assert any(f.issue_kind == "stale_covered_watermark" for f in findings)


def test_real_poc04_intent_outbox_bridge_acknowledges_matching_receipt(engine, tmp_path):
    from poc01_collection.raw_store import LocalFilesystemRawEvidenceStore

    support_root = Path(__file__).resolve().parents[1].parent / "poc-04-outbox-recovery" / "tests"
    sys.path.insert(0, str(support_root))
    from support import create_context, make_bundle

    raw_store = LocalFilesystemRawEvidenceStore(tmp_path / "raw")
    context = create_context(engine, mode="backfill", suffix=f"poc05-bridge-{uuid4().hex}")
    bundle = make_bundle(
        engine,
        raw_store,
        context,
        normalized_text="immutable text",
        processor_version="parser@1",
        normalizer_version="normalizer@1",
        stable_item_key="bridge-item",
    )
    with engine.connect() as conn:
        outbox_id = conn.execute(
            text("SELECT id FROM poc04_outbox_message WHERE intent_id = :id"),
            {"id": bundle.intent_id},
        ).scalar_one()
    from poc03_persistence.service import digest

    spec = JobSpec(
        job_type="normalize",
        source_key=str(context.source_id),
        entry_point_key=str(context.entry_point_id),
        mode="backfill",
        stable_item_key="bridge-item",
        content_hash=digest(b"raw fixture A"),
        stage_key="parse_normalize",
        processor_version="parser@1",
        normalizer_version="normalizer@1",
        resource_scope_key="scope:real-poc04-bridge",
        immutable_input="immutable text",
        provenance={
            "source_key": str(context.source_id),
            "entry_point_key": str(context.entry_point_id),
            "mode": "backfill",
            "stable_item_key": "bridge-item",
            "stage_key": "parse_normalize",
            "content_hash": digest(b"raw fixture A"),
            "collection_run_id": str(context.collection_run_id),
        },
        disposition_rank=1,
    )
    enqueue_job(engine, spec, poc04_intent_id=bundle.intent_id, poc04_outbox_id=outbox_id)
    claim = claim_one(engine, "bridge-consumer")
    result = consume(engine, claim, envelope(claim))
    assert result.disposition == "processed" and result.acknowledged_outbox is True
    assert advance_from_durable_basis(engine, claim) is True
    with engine.connect() as conn:
        assert conn.execute(text("SELECT delivery_state FROM poc04_outbox_message WHERE id = :id"), {"id": outbox_id}).scalar_one() == "acked"
        assert conn.execute(text("SELECT intent_state FROM poc04_processing_intent WHERE id = :id"), {"id": bundle.intent_id}).scalar_one() == "succeeded"


def test_late_real_poc04_association_reuses_receipt_and_finalizes_new_scope(engine, tmp_path):
    from poc01_collection.raw_store import LocalFilesystemRawEvidenceStore

    support_root = Path(__file__).resolve().parents[1].parent / "poc-04-outbox-recovery" / "tests"
    sys.path.insert(0, str(support_root))
    from support import FixtureContext, create_context, make_bundle

    from poc03_persistence.service import create_collection_run, create_entry_point, digest

    raw_store = LocalFilesystemRawEvidenceStore(tmp_path / "raw")
    context = create_context(engine, mode="backfill", suffix=f"poc05-late-{uuid4().hex}")
    bundle = make_bundle(
        engine,
        raw_store,
        context,
        normalized_text="immutable text",
        processor_version="parser@1",
        normalizer_version="normalizer@1",
        stable_item_key="late-item",
    )
    with engine.connect() as conn:
        outbox_id = conn.execute(
            text("SELECT id FROM poc04_outbox_message WHERE intent_id = :id"),
            {"id": bundle.intent_id},
        ).scalar_one()
    content_hash = digest(b"raw fixture A")
    first_spec = JobSpec(
        job_type="normalize",
        source_key=str(context.source_id),
        entry_point_key=str(context.entry_point_id),
        mode="backfill",
        stable_item_key="late-item",
        content_hash=content_hash,
        stage_key="parse_normalize",
        processor_version="parser@1",
        normalizer_version="normalizer@1",
        resource_scope_key="scope:late-real:first",
        immutable_input="immutable text",
        provenance={
            "source_key": str(context.source_id),
            "entry_point_key": str(context.entry_point_id),
            "mode": "backfill",
            "stable_item_key": "late-item",
            "stage_key": "parse_normalize",
            "content_hash": content_hash,
            "collection_run_id": str(context.collection_run_id),
        },
        disposition_rank=1,
    )
    job_id, _ = enqueue_job(engine, first_spec, poc04_intent_id=bundle.intent_id, poc04_outbox_id=outbox_id)
    first_claim = claim_one(engine, "late-first")
    assert consume(engine, first_claim, envelope(first_claim)).disposition == "processed"
    assert advance_from_durable_basis(engine, first_claim) is True

    with engine.begin() as conn:
        late_entry_point_id = create_entry_point(
            conn,
            source_id=context.source_id,
            locator=f"https://fixture.invalid/late/{uuid4().hex}",
        )
        late_collection_run_id = create_collection_run(
            conn,
            source_id=context.source_id,
            entry_point_id=late_entry_point_id,
            mode="incremental",
        )
    late_context = FixtureContext(
        context.source_id,
        late_entry_point_id,
        late_collection_run_id,
        "incremental",
    )
    late_bundle = make_bundle(
        engine,
        raw_store,
        late_context,
        normalized_text="immutable text",
        processor_version="parser@1",
        normalizer_version="normalizer@1",
        stable_item_key="late-item",
    )
    assert late_bundle.intent_id == bundle.intent_id
    late_spec = replace(
        first_spec,
        entry_point_key=str(late_entry_point_id),
        mode="incremental",
        resource_scope_key="scope:late-real:second",
        provenance={
            **first_spec.provenance,
            "entry_point_key": str(late_entry_point_id),
            "mode": "incremental",
            "collection_run_id": str(late_collection_run_id),
        },
    )
    reused_id, created = enqueue_job(
        engine,
        late_spec,
        poc04_intent_id=late_bundle.intent_id,
        poc04_outbox_id=outbox_id,
    )
    assert reused_id == job_id and created is False
    with engine.connect() as conn:
        bridges = conn.execute(
            select(intent_bridge).where(intent_bridge.c.job_id == job_id)
        ).mappings().all()
        assert len(bridges) == 2
        assert all(row["bridge_state"] == "acked" for row in bridges)
        assert conn.execute(select(consumer_receipt.c.id)).fetchall().__len__() == 1
        assert conn.execute(select(protected_mutation.c.id)).fetchall().__len__() == 1
        late_scope = conn.execute(
            select(checkpoint_scope).where(
                checkpoint_scope.c.entry_point_key == str(late_entry_point_id),
                checkpoint_scope.c.mode == "incremental",
            )
        ).mappings().one()
        assert late_scope["coverage_state"] == "covered"
        assert late_scope["processing_watermark"] is not None
        assert conn.execute(
            text("SELECT delivery_state FROM poc04_outbox_message WHERE id = :id"),
            {"id": outbox_id},
        ).scalar_one() == "acked"


def test_hard_crash_after_claim_recovers_without_lost_job(engine, spec_factory):
    job_id, _ = enqueue_job(engine, spec_factory(resource_scope_key="scope:hard-crash"))
    env = os.environ.copy()
    env["DATABASE_URL"] = env["POC05_TEST_DATABASE_URL"]
    env["PYTHONPATH"] = f"{Path(__file__).resolve().parents[1] / 'src'}:{env.get('PYTHONPATH', '')}"
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("worker_process.py")), "crashed-worker", "crash_after_claim"],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 70
    assert json.loads(proc.stdout)["job_id"] == str(job_id)
    with engine.begin() as conn:
        conn.execute(text("UPDATE poc05_execution_lease SET expires_at = now() - interval '1 second'"))
        conn.execute(text("UPDATE poc05_lease_scope SET lease_expires_at = now() - interval '1 second'"))
    assert recover_expired(engine) == 1
    recovered = claim_one(engine, "recovery-worker")
    assert recovered is not None
    assert consume(engine, recovered, envelope(recovered)).disposition == "processed"


def test_hard_crash_inside_protected_transaction_rolls_back(engine, spec_factory):
    enqueue_job(engine, spec_factory(resource_scope_key="scope:transaction-crash"))
    env = os.environ.copy()
    env["DATABASE_URL"] = env["POC05_TEST_DATABASE_URL"]
    env["PYTHONPATH"] = f"{Path(__file__).resolve().parents[1] / 'src'}:{env.get('PYTHONPATH', '')}"
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("worker_process.py")), "tx-crashed-worker", "crash_in_transaction"],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 70
    assert json.loads(proc.stdout)["job_id"]
    with engine.connect() as conn:
        assert conn.execute(select(protected_state.c.id)).fetchall() == []
    with engine.begin() as conn:
        conn.execute(text("UPDATE poc05_execution_lease SET expires_at = now() - interval '1 second'"))
        conn.execute(text("UPDATE poc05_lease_scope SET lease_expires_at = now() - interval '1 second'"))
    assert recover_expired(engine) == 1


def test_hard_crash_inside_real_consumer_transaction_rolls_back_everything(engine, spec_factory):
    job_id, _ = enqueue_job(engine, spec_factory(resource_scope_key="scope:consumer-crash"))
    env = os.environ.copy()
    env["DATABASE_URL"] = env["POC05_TEST_DATABASE_URL"]
    env["PYTHONPATH"] = f"{Path(__file__).resolve().parents[1] / 'src'}:{env.get('PYTHONPATH', '')}"
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("worker_process.py")), "consumer-crashed-worker", "crash_in_consumer_transaction"],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 70
    assert json.loads(proc.stdout)["job_id"] == str(job_id)
    with engine.connect() as conn:
        assert conn.execute(select(protected_state.c.id)).fetchall() == []
        assert conn.execute(select(protected_mutation.c.id)).fetchall() == []
        assert conn.execute(select(consumer_receipt.c.id)).fetchall() == []
        item = conn.execute(select(checkpoint_item)).mappings().one()
        assert item["disposition"] == "pending" and item["unresolved_gap"] is True
    with engine.begin() as conn:
        conn.execute(text("UPDATE poc05_execution_lease SET expires_at = now() - interval '1 second'"))
        conn.execute(text("UPDATE poc05_lease_scope SET lease_expires_at = now() - interval '1 second'"))
    assert recover_expired(engine) == 1
    recovered = claim_one(engine, "consumer-recovery")
    assert recovered is not None
    assert consume(engine, recovered, envelope(recovered)).disposition == "processed"
    assert advance_from_durable_basis(engine, recovered) is True
    with engine.connect() as conn:
        assert conn.execute(select(protected_mutation.c.id)).fetchall().__len__() == 1
        assert conn.execute(select(consumer_receipt.c.id)).fetchall().__len__() == 1
        assert conn.execute(select(protected_state.c.mutation_count)).scalar_one() == 1
        assert conn.execute(select(checkpoint_item.c.disposition)).scalar_one() == "succeeded"
        assert conn.execute(select(logical_job.c.state).where(logical_job.c.id == job_id)).scalar_one() == "succeeded"


def test_renewal_and_reclaim_race_has_one_valid_owner(engine, spec_factory, tmp_path):
    enqueue_job(engine, spec_factory(resource_scope_key="scope:renew-reclaim"))
    stale = claim_one(engine, "worker-a")
    with engine.begin() as conn:
        conn.execute(text("UPDATE poc05_execution_lease SET expires_at = now() - interval '1 second' WHERE id = :id"), {"id": stale.lease_id})
        conn.execute(text("UPDATE poc05_lease_scope SET lease_expires_at = now() - interval '1 second' WHERE resource_scope_key = 'scope:renew-reclaim'"))
    claim_payload = {
        "job_id": str(stale.job_id),
        "association_id": str(stale.association_id),
        "execution_id": str(stale.execution_id),
        "lease_id": str(stale.lease_id),
        "logical_key": stale.logical_key,
        "attempt_no": stale.attempt_no,
        "owner_id": stale.owner_id,
        "resource_scope_key": stale.resource_scope_key,
        "fencing_token": stale.fencing_token,
        "input_hash": stale.input_hash,
        "processor_version": stale.processor_version,
        "normalizer_version": stale.normalizer_version,
        "provenance_json": stale.provenance_json,
        "checkpoint_scope": stale.checkpoint_scope.__dict__,
    }
    gate = tmp_path / "release-race"
    base_env = os.environ.copy()
    base_env["POC05_START_GATE"] = str(gate)
    base_env["PYTHONPATH"] = f"{Path(__file__).resolve().parents[1] / 'src'}:{base_env.get('PYTHONPATH', '')}"
    heartbeat_env = {**base_env, "POC05_CLAIM_JSON": json.dumps(claim_payload)}
    script = Path(__file__).with_name("worker_process.py")
    heartbeat_proc = subprocess.Popen(
        [sys.executable, str(script), "stale-heartbeat", "heartbeat"],
        env=heartbeat_env,
        text=True,
        stdout=subprocess.PIPE,
    )
    reclaim_proc = subprocess.Popen(
        [sys.executable, str(script), "reclaimer", "claim"],
        env=base_env,
        text=True,
        stdout=subprocess.PIPE,
    )
    gate.touch()
    heartbeat_output = json.loads(heartbeat_proc.communicate(timeout=15)[0])
    reclaim_output = json.loads(reclaim_proc.communicate(timeout=15)[0])
    assert heartbeat_output["heartbeat"] == "rejected"
    assert reclaim_output is not None
