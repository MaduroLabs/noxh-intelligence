from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import func, select

from poc03_persistence.schema import normalized_data, observation, raw_evidence
from poc04_outbox.core import Dispatcher, reconcile
from poc04_outbox.schema import consumer_receipt, outbox_message, processing_intent, processing_watermark

from .support import create_context, make_bundle


WORKER = Path(__file__).with_name("crash_worker.py")


def _hard_crash(scenario: str, context, raw_store, stable_item_key: str) -> subprocess.CompletedProcess:
    environment = os.environ.copy()
    return subprocess.run(
        [
            sys.executable,
            str(WORKER),
            scenario,
            str(context.source_id),
            str(context.entry_point_id),
            str(context.collection_run_id),
            str(raw_store.root),
            stable_item_key,
        ],
        cwd=WORKER.parents[1],
        env=environment,
        check=False,
        timeout=30,
    )


def test_crash_injection_matrix_A_to_J_records_durable_state_and_recovery(
    engine, raw_store
):
    results: list[dict[str, str]] = []

    # A: before raw write.
    context = create_context(engine, suffix="matrix-A")
    process = _hard_crash("A", context, raw_store, "matrix-a")
    assert process.returncode == 70
    with engine.connect() as conn:
        raw_count = conn.execute(select(func.count()).select_from(raw_evidence)).scalar_one()
    assert raw_count == 0
    assert not tuple(raw_store.root.rglob("*.blob"))
    results.append({"scenario": "A", "before": "no raw/DB metadata", "after": "no raw/DB metadata", "recovery": "nothing to replay", "actual": "PASS"})

    # B: filesystem write is durable, PostgreSQL metadata transaction has not started.
    context = create_context(engine, suffix="matrix-B")
    process = _hard_crash("B", context, raw_store, "matrix-b")
    assert process.returncode == 70
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(raw_evidence)).scalar_one() == 0
    findings = reconcile(engine, raw_store)
    assert any(f.issue_kind == "orphan_raw_metadata" for f in findings)
    results.append({"scenario": "B", "before": "no artifact", "after": "filesystem artifact only", "recovery": "reconcile; preserve orphan for policy review", "actual": "PASS"})

    # C: hard process termination inside the metadata/intent transaction.
    context = create_context(engine, suffix="matrix-C")
    process = _hard_crash("C", context, raw_store, "matrix-c")
    assert process.returncode == 70
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(raw_evidence)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(observation)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(processing_intent)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(outbox_message)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(consumer_receipt)).scalar_one() == 0
    findings = reconcile(engine, raw_store)
    assert any(f.issue_kind == "orphan_raw_metadata" for f in findings)
    results.append({"scenario": "C", "before": "raw durable; DB txn open", "after": "DB txn rolled back; raw orphan", "recovery": "reconcile then explicit replay", "actual": "PASS"})

    # D: commit has happened; process dies before the first dispatch.
    context = create_context(engine, suffix="matrix-D")
    process = _hard_crash("D", context, raw_store, "matrix-d")
    assert process.returncode == 70
    with engine.connect() as conn:
        committed = conn.execute(
            select(processing_intent).where(processing_intent.c.stable_item_key == "matrix-d")
        ).mappings().one()
        assert conn.execute(outbox_message.select().where(outbox_message.c.intent_id == committed["id"])).mappings().one()["delivery_state"] == "pending"
    recovered_d = Dispatcher(engine).dispatch_once()
    assert recovered_d is not None and recovered_d.disposition == "processed"
    results.append({"scenario": "D", "before": "child owns metadata transaction", "after": "committed pending intent after child exit", "recovery": "scanner dispatches", "actual": "PASS"})

    # E: outbox dispatch state is committed; process dies before consumer handoff.
    context = create_context(engine, suffix="matrix-E")
    bundle = make_bundle(engine, raw_store, context, stable_item_key="matrix-e")
    process = _hard_crash("E", context, raw_store, "matrix-e")
    assert process.returncode == 70
    with engine.connect() as conn:
        assert conn.execute(select(outbox_message.c.delivery_state).where(outbox_message.c.intent_id == bundle.intent_id)).scalar_one() == "dispatched"
        assert conn.execute(select(func.count()).select_from(consumer_receipt).where(consumer_receipt.c.intent_id == bundle.intent_id)).scalar_one() == 0
    recovered_e = Dispatcher(engine).dispatch_once()
    assert recovered_e is not None and recovered_e.disposition == "processed"
    with engine.connect() as conn:
        assert conn.execute(
            select(func.count()).select_from(consumer_receipt).where(
                consumer_receipt.c.intent_id == bundle.intent_id
            )
        ).scalar_one() == 1
        assert conn.execute(
            select(func.count()).select_from(normalized_data).where(
                normalized_data.c.observation_id == bundle.observation_id
            )
        ).scalar_one() == 1
        assert conn.execute(
            select(outbox_message.c.delivery_state).where(
                outbox_message.c.intent_id == bundle.intent_id
            )
        ).scalar_one() == "acked"
    results.append({"scenario": "E", "before": "outbox pending", "after": "dispatched; no receipt", "recovery": "redelivery; consumer idempotency", "actual": "PASS"})

    # F: consumer crashes before protected mutation.
    context = create_context(engine, suffix="matrix-F")
    bundle = make_bundle(engine, raw_store, context, stable_item_key="matrix-f")
    process = _hard_crash("F", context, raw_store, "matrix-f")
    assert process.returncode == 70
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(normalized_data).where(normalized_data.c.observation_id == bundle.observation_id)).scalar_one() == 0
    recovered_f = Dispatcher(engine).dispatch_once()
    assert recovered_f is not None and recovered_f.disposition == "processed"
    with engine.connect() as conn:
        assert conn.execute(
            select(func.count()).select_from(consumer_receipt).where(
                consumer_receipt.c.intent_id == bundle.intent_id
            )
        ).scalar_one() == 1
        assert conn.execute(
            select(func.count()).select_from(normalized_data).where(
                normalized_data.c.observation_id == bundle.observation_id
            )
        ).scalar_one() == 1
        assert conn.execute(
            select(outbox_message.c.delivery_state).where(
                outbox_message.c.intent_id == bundle.intent_id
            )
        ).scalar_one() == "acked"
    results.append({"scenario": "F", "before": "dispatched; mutation absent", "after": "transaction rolled back", "recovery": "redelivery processes once", "actual": "PASS"})

    # G: mutation is attempted, but the consumer transaction is killed before receipt commit.
    context = create_context(engine, suffix="matrix-G")
    bundle = make_bundle(engine, raw_store, context, stable_item_key="matrix-g")
    process = _hard_crash("G", context, raw_store, "matrix-g")
    assert process.returncode == 70
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(normalized_data).where(normalized_data.c.observation_id == bundle.observation_id)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(consumer_receipt).where(consumer_receipt.c.intent_id == bundle.intent_id)).scalar_one() == 0
    recovered_g = Dispatcher(engine).dispatch_once()
    assert recovered_g is not None and recovered_g.disposition == "processed"
    with engine.connect() as conn:
        assert conn.execute(
            select(func.count()).select_from(consumer_receipt).where(
                consumer_receipt.c.intent_id == bundle.intent_id
            )
        ).scalar_one() == 1
        assert conn.execute(
            select(func.count()).select_from(normalized_data).where(
                normalized_data.c.observation_id == bundle.observation_id
            )
        ).scalar_one() == 1
        assert conn.execute(
            select(outbox_message.c.delivery_state).where(
                outbox_message.c.intent_id == bundle.intent_id
            )
        ).scalar_one() == "acked"
    results.append({"scenario": "G", "before": "consumer txn open", "after": "mutation and receipt absent", "recovery": "redelivery commits both", "actual": "PASS"})

    # H: consumer commit is durable, dispatcher acknowledgement is not.
    context = create_context(engine, suffix="matrix-H")
    bundle = make_bundle(engine, raw_store, context, stable_item_key="matrix-h")
    process = _hard_crash("H", context, raw_store, "matrix-h")
    assert process.returncode == 70
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(consumer_receipt).where(consumer_receipt.c.intent_id == bundle.intent_id)).scalar_one() == 1
        assert conn.execute(select(outbox_message.c.delivery_state).where(outbox_message.c.intent_id == bundle.intent_id)).scalar_one() == "dispatched"
    replay = Dispatcher(engine).dispatch_once()
    assert replay is not None and replay.disposition == "duplicate_noop"
    results.append({"scenario": "H", "before": "consumer commit pending ack", "after": "receipt/mutation durable; outbox dispatched", "recovery": "duplicate no-op then ack", "actual": "PASS"})

    # I: processing succeeds, but the processing watermark update is interrupted.
    context = create_context(engine, suffix="matrix-I")
    bundle = make_bundle(engine, raw_store, context, stable_item_key="matrix-i")
    process = _hard_crash("I", context, raw_store, "matrix-i")
    assert process.returncode == 70
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(consumer_receipt).where(consumer_receipt.c.intent_id == bundle.intent_id)).scalar_one() == 1
        assert conn.execute(select(func.count()).select_from(processing_watermark).where(processing_watermark.c.source_id == context.source_id)).scalar_one() == 0
    replay = Dispatcher(engine).dispatch_once(advance_checkpoint=True)
    assert replay is not None and replay.disposition == "duplicate_noop"
    with engine.connect() as conn:
        assert conn.execute(select(processing_watermark.c.coverage_state).where(processing_watermark.c.source_id == context.source_id)).scalar_one() == "covered"
    results.append({"scenario": "I", "before": "receipt durable; watermark absent", "after": "same plus dispatched outbox", "recovery": "reconcile/replay advances watermark", "actual": "PASS"})

    # J: restart with multiple unresolved downstream intents.
    context = create_context(engine, suffix="matrix-J")
    first_j = make_bundle(engine, raw_store, context, stable_item_key="matrix-j-a")
    second_j = make_bundle(engine, raw_store, context, stable_item_key="matrix-j-b")
    process = _hard_crash("J", context, raw_store, "matrix-j")
    assert process.returncode == 70
    findings = reconcile(engine, raw_store)
    assert any(f.issue_kind == "dispatched_without_receipt" for f in findings)
    first_recovery = Dispatcher(engine).dispatch_once()
    second_recovery = Dispatcher(engine).dispatch_once()
    assert first_recovery is not None and first_recovery.disposition == "processed"
    assert second_recovery is not None and second_recovery.disposition == "processed"
    assert Dispatcher(engine).dispatch_once() is None
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(consumer_receipt).where(consumer_receipt.c.intent_id.in_([first_j.intent_id, second_j.intent_id]))).scalar_one() == 2
    results.append({"scenario": "J", "before": "two downstream intents pending", "after": "one dispatched and one pending after restart", "recovery": "scanner drains both with durable receipts", "actual": "PASS"})

    assert len(results) == 10
