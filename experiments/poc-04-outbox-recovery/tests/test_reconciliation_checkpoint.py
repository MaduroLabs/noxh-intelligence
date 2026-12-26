from __future__ import annotations

from sqlalchemy import delete, func, select, update

from poc03_persistence.schema import normalized_data
from poc03_persistence.service import create_collection_run, create_entry_point, now_utc
from poc04_outbox.core import Dispatcher, advance_processing_watermark, reconcile
from poc04_outbox.schema import (
    consumer_receipt,
    failure_record,
    intent_observation,
    outbox_message,
    processing_intent,
    processing_watermark,
)

from .support import create_context, make_bundle, next_run


def test_reconciliation_detects_missing_intent_and_corrupt_raw_without_restoring_it(
    engine, raw_store
):
    context = create_context(engine, suffix="reconciliation-gap")
    bundle = make_bundle(engine, raw_store, context)
    with engine.begin() as conn:
        conn.execute(delete(processing_intent).where(processing_intent.c.id == bundle.intent_id))
    blob_path = next(raw_store.root.rglob("*.blob"))
    blob_path.write_bytes(b"corrupt and not silently restored")

    findings = reconcile(engine, raw_store)
    kinds = {finding.issue_kind for finding in findings}
    assert "metadata_missing_intent" in kinds
    assert "corrupt_raw_blob" in kinds
    assert blob_path.read_bytes() == b"corrupt and not silently restored"


def test_watermark_does_not_advance_over_unresolved_work_and_resolved_gap_stays_resolved(
    engine, raw_store
):
    first_context = create_context(engine, suffix="watermark-history")
    failed_bundle = make_bundle(
        engine,
        raw_store,
        first_context,
        stable_item_key="item-a",
        payload=b"item A failed representation",
    )

    def fail_before_mutation(point: str) -> None:
        if point == "before_consumer_mutation":
            raise RuntimeError("parser failure")

    failed = Dispatcher(engine).dispatch_once(consumer_fault_hook=fail_before_mutation)
    assert failed is not None and failed.disposition == "failed"
    assert advance_processing_watermark(engine, failed_bundle.intent_id) is False
    with engine.connect() as conn:
        watermark = conn.execute(
            select(processing_watermark).where(processing_watermark.c.source_id == first_context.source_id)
        ).mappings().one()
    assert watermark["coverage_state"] == "partial"
    assert watermark["unresolved_gap"] is True

    second_context = next_run(engine, first_context)
    resolved_bundle = make_bundle(
        engine,
        raw_store,
        second_context,
        stable_item_key="item-a",
        payload=b"item A later successful representation",
    )
    # The scanner first drains the historical failed intent, then the newer
    # intent. Both are safe because the consumer is idempotent.
    dispatcher = Dispatcher(engine)
    assert dispatcher.dispatch_once(advance_checkpoint=True) is not None
    assert dispatcher.dispatch_once(advance_checkpoint=True) is not None

    third_context = next_run(engine, first_context)
    later_bundle = make_bundle(
        engine,
        raw_store,
        third_context,
        stable_item_key="item-b",
        payload=b"item B successful representation",
    )
    assert Dispatcher(engine).dispatch_once(advance_checkpoint=True) is not None
    with engine.connect() as conn:
        watermark = conn.execute(
            select(processing_watermark).where(processing_watermark.c.source_id == first_context.source_id)
        ).mappings().one()
        failures = conn.execute(select(func.count()).select_from(failure_record)).scalar_one()
        failure = conn.execute(select(failure_record)).mappings().one()
        normalized_a = conn.execute(
            select(func.count()).select_from(normalized_data).where(
                normalized_data.c.observation_id == resolved_bundle.observation_id
            )
        ).scalar_one()
        normalized_b = conn.execute(
            select(func.count()).select_from(normalized_data).where(
                normalized_data.c.observation_id == later_bundle.observation_id
            )
        ).scalar_one()
    assert watermark["coverage_state"] == "covered"
    assert watermark["unresolved_gap"] is False
    assert failures == 1  # failure history remains for audit
    assert failure["disposition"] == "resolved"
    assert failure["resolved_at"] is not None
    assert normalized_a == 1
    assert normalized_b == 1
    assert advance_processing_watermark(engine, failed_bundle.intent_id) is True
    with engine.connect() as conn:
        replayed_watermark = conn.execute(
            select(processing_watermark).where(
                processing_watermark.c.source_id == first_context.source_id
            )
        ).mappings().one()
    assert replayed_watermark["coverage_state"] == "covered"
    assert replayed_watermark["last_collection_run_id"] == third_context.collection_run_id
    assert replayed_watermark["last_stable_item_key"] == later_bundle.stable_item_key


def test_pending_intent_after_covered_watermark_forces_partial_without_regress(
    engine, raw_store
):
    context = create_context(engine, suffix="watermark-pending")
    first = make_bundle(engine, raw_store, context, stable_item_key="item-a", payload=b"A")
    assert Dispatcher(engine).dispatch_once(advance_checkpoint=True) is not None
    with engine.connect() as conn:
        covered = conn.execute(select(processing_watermark)).mappings().one()
    second_context = next_run(engine, context)
    second = make_bundle(engine, raw_store, second_context, stable_item_key="item-b", payload=b"B")
    assert advance_processing_watermark(engine, second.intent_id) is False
    with engine.connect() as conn:
        partial = conn.execute(select(processing_watermark)).mappings().one()
    assert partial["coverage_state"] == "partial"
    assert partial["unresolved_gap"] is True
    assert partial["last_completed_intent_id"] == covered["last_completed_intent_id"] == first.intent_id


def test_ack_without_watermark_is_reconciled_and_recovered(engine, raw_store):
    context = create_context(engine, suffix="watermark-ack-gap")
    bundle = make_bundle(engine, raw_store, context)
    result = Dispatcher(engine).dispatch_once(advance_checkpoint=False)
    assert result is not None and result.disposition == "processed"
    findings = reconcile(engine, raw_store)
    assert any(
        finding.issue_kind == "ack_without_watermark" and finding.entity_key == str(bundle.intent_id)
        for finding in findings
    )
    assert advance_processing_watermark(engine, bundle.intent_id) is True
    with engine.connect() as conn:
        assert conn.execute(select(processing_watermark.c.coverage_state)).scalar_one() == "covered"


def test_old_intent_replay_does_not_regress_newer_watermark(engine, raw_store):
    context = create_context(engine, suffix="watermark-replay")
    old = make_bundle(engine, raw_store, context, stable_item_key="item-a", payload=b"A")
    assert Dispatcher(engine).dispatch_once(advance_checkpoint=True) is not None
    newer_context = next_run(engine, context)
    newer = make_bundle(engine, raw_store, newer_context, stable_item_key="item-a", payload=b"B")
    assert Dispatcher(engine).dispatch_once(advance_checkpoint=True) is not None
    with engine.connect() as conn:
        before = conn.execute(select(processing_watermark)).mappings().one()
    assert advance_processing_watermark(engine, old.intent_id) is True
    with engine.connect() as conn:
        after = conn.execute(select(processing_watermark)).mappings().one()
    assert after["last_completed_intent_id"] == before["last_completed_intent_id"] == newer.intent_id
    assert after["last_completed_at"] == before["last_completed_at"]


def test_missing_intent_blocks_watermark_and_purged_raw_is_not_missing(
    engine, raw_store
):
    context = create_context(engine, suffix="watermark-missing-intent")
    missing = make_bundle(engine, raw_store, context, stable_item_key="item-a", payload=b"A")
    artifact_metadata = next(raw_store.root.rglob("*.json"))
    metadata = raw_store._read_metadata(artifact_metadata)
    raw_store.purge(metadata.stable_key)
    with engine.begin() as conn:
        conn.execute(delete(processing_intent).where(processing_intent.c.id == missing.intent_id))
    pending = make_bundle(engine, raw_store, context, stable_item_key="item-b", payload=b"B")
    assert advance_processing_watermark(engine, pending.intent_id) is False
    findings = reconcile(engine, raw_store)
    assert any(finding.issue_kind == "metadata_missing_intent" for finding in findings)
    assert not any(
        finding.issue_kind in {"missing_raw_blob", "corrupt_raw_blob"}
        and finding.entity_key == str(missing.raw_id)
        for finding in findings
    )


def test_reconciliation_detects_missing_association_without_false_positive_reuse(
    engine, raw_store
):
    first_context = create_context(engine, suffix="association-aware")
    first = make_bundle(engine, raw_store, first_context, stable_item_key="item-a", payload=b"A")
    second_context = next_run(engine, first_context)
    second = make_bundle(engine, raw_store, second_context, stable_item_key="item-a", payload=b"A")
    assert second.intent_id == first.intent_id
    findings = reconcile(engine, raw_store)
    assert not any(
        finding.issue_kind in {"metadata_missing_intent", "metadata_invalid_intent_association"}
        for finding in findings
    )

    with engine.begin() as conn:
        conn.execute(
            delete(intent_observation).where(
                intent_observation.c.observation_id == second.observation_id
            )
        )
    findings = reconcile(engine, raw_store)
    assert any(
        finding.issue_kind == "metadata_missing_intent"
        and finding.entity_key == str(second.observation_id)
        for finding in findings
    )


def test_acked_reused_execution_updates_new_scope_watermark(engine, raw_store):
    first_context = create_context(engine, suffix="association-watermark-recovery")
    first = make_bundle(engine, raw_store, first_context, stable_item_key="item-a", payload=b"A")
    assert Dispatcher(engine).dispatch_once(advance_checkpoint=True) is not None
    second_context = next_run(engine, first_context)
    second = make_bundle(engine, raw_store, second_context, stable_item_key="item-a", payload=b"A")
    assert second.intent_id == first.intent_id
    assert Dispatcher(engine).dispatch_once() is None
    findings = reconcile(engine, raw_store)
    assert any(
        finding.issue_kind == "ack_without_watermark"
        and finding.entity_key == str(first.intent_id)
        for finding in findings
    )
    assert advance_processing_watermark(engine, second.intent_id) is True
    with engine.connect() as conn:
        watermark = conn.execute(
            select(processing_watermark).where(
                processing_watermark.c.source_id == first_context.source_id,
                processing_watermark.c.entry_point_id == first_context.entry_point_id,
                processing_watermark.c.mode == first_context.mode,
            )
        ).mappings().one()
    assert watermark["coverage_state"] == "covered"
    assert watermark["last_collection_run_id"] == second_context.collection_run_id


def test_reconciliation_detects_missing_outbox_ack_receipt_success_and_mutation_gaps(
    engine, raw_store
):
    missing_outbox_context = create_context(engine, suffix="reconcile-missing-outbox")
    missing_outbox = make_bundle(engine, raw_store, missing_outbox_context)
    with engine.begin() as conn:
        conn.execute(delete(outbox_message).where(outbox_message.c.intent_id == missing_outbox.intent_id))
    findings = reconcile(engine, raw_store)
    assert any(
        finding.issue_kind == "missing_outbox"
        and finding.entity_key == str(missing_outbox.intent_id)
        for finding in findings
    )
    with engine.begin() as conn:
        conn.execute(delete(processing_intent).where(processing_intent.c.id == missing_outbox.intent_id))

    ack_context = create_context(engine, suffix="reconcile-ack-without-receipt")
    ack_gap = make_bundle(engine, raw_store, ack_context)
    with engine.begin() as conn:
        conn.execute(
            update(outbox_message)
            .where(outbox_message.c.intent_id == ack_gap.intent_id)
            .values(delivery_state="acked", acknowledged_at=now_utc())
        )
    findings = reconcile(engine, raw_store)
    assert any(finding.issue_kind == "ack_without_receipt" for finding in findings)
    with engine.begin() as conn:
        conn.execute(delete(processing_intent).where(processing_intent.c.id == ack_gap.intent_id))

    success_context = create_context(engine, suffix="reconcile-success-without-receipt")
    success_gap = make_bundle(engine, raw_store, success_context)
    with engine.begin() as conn:
        conn.execute(
            update(processing_intent)
            .where(processing_intent.c.id == success_gap.intent_id)
            .values(intent_state="succeeded", unresolved_gap=False, completed_at=now_utc())
        )
    findings = reconcile(engine, raw_store)
    assert any(
        finding.issue_kind == "succeeded_intent_without_receipt"
        and finding.entity_key == str(success_gap.intent_id)
        for finding in findings
    )
    with engine.begin() as conn:
        conn.execute(delete(processing_intent).where(processing_intent.c.id == success_gap.intent_id))

    mutation_context = create_context(engine, suffix="reconcile-mutation-incompatibility")
    mutation_gap = make_bundle(engine, raw_store, mutation_context)
    assert Dispatcher(engine).dispatch_once() is not None
    with engine.connect() as conn:
        mutation_id = conn.execute(
            select(consumer_receipt.c.normalized_data_id).where(
                consumer_receipt.c.intent_id == mutation_gap.intent_id
            )
        ).scalar_one()
    with engine.begin() as conn:
        conn.execute(
            update(normalized_data)
            .where(normalized_data.c.id == mutation_id)
            .values(normalized_text="tampered protected mutation")
        )
    findings = reconcile(engine, raw_store)
    assert any(finding.issue_kind == "receipt_mutation_incompatibility" for finding in findings)


def test_reconciliation_detects_stale_covered_watermark(engine, raw_store):
    context = create_context(engine, suffix="reconcile-stale-watermark")
    first = make_bundle(engine, raw_store, context, stable_item_key="item-a")
    assert Dispatcher(engine).dispatch_once(advance_checkpoint=True) is not None
    make_bundle(engine, raw_store, context, stable_item_key="item-b")
    findings = reconcile(engine, raw_store)
    assert any(finding.issue_kind == "stale_covered_watermark" for finding in findings)


def test_watermark_rejects_tampered_scope_association(engine, raw_store):
    context = create_context(engine, suffix="watermark-tampered-association")
    bundle = make_bundle(engine, raw_store, context)
    assert Dispatcher(engine).dispatch_once() is not None

    with engine.begin() as conn:
        wrong_entry_point_id = create_entry_point(
            conn,
            source_id=context.source_id,
            locator="https://fixture.invalid/wrong-watermark-entry",
        )
        wrong_run_id = create_collection_run(
            conn,
            source_id=context.source_id,
            entry_point_id=wrong_entry_point_id,
            mode=context.mode,
        )
        conn.execute(
            update(intent_observation)
            .where(
                intent_observation.c.intent_id == bundle.intent_id,
                intent_observation.c.observation_id == bundle.observation_id,
            )
            .values(
                entry_point_id=wrong_entry_point_id,
                collection_run_id=wrong_run_id,
            )
        )

    assert advance_processing_watermark(engine, bundle.intent_id) is False
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(processing_watermark)).scalar_one() == 0
    findings = reconcile(engine, raw_store)
    assert any(
        finding.issue_kind == "metadata_invalid_intent_association"
        for finding in findings
    )


def test_watermark_rejects_success_without_durable_outbox(engine, raw_store):
    context = create_context(engine, suffix="watermark-missing-outbox-after-success")
    bundle = make_bundle(engine, raw_store, context)
    assert Dispatcher(engine).dispatch_once() is not None
    with engine.begin() as conn:
        conn.execute(delete(outbox_message).where(outbox_message.c.intent_id == bundle.intent_id))

    assert advance_processing_watermark(engine, bundle.intent_id) is False
    with engine.connect() as conn:
        watermark = conn.execute(select(processing_watermark)).mappings().one()
    assert watermark["coverage_state"] == "partial"
    assert watermark["unresolved_gap"] is True
    findings = reconcile(engine, raw_store)
    assert any(
        finding.issue_kind == "missing_outbox"
        and finding.entity_key == str(bundle.intent_id)
        for finding in findings
    )
