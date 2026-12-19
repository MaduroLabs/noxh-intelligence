from __future__ import annotations

from dataclasses import replace

import pytest
from sqlalchemy import func, select, update

from poc03_persistence.schema import normalized_data, observation, raw_evidence
from poc03_persistence.service import (
    ObservationInput,
    create_collection_run,
    create_entry_point,
    create_raw_evidence,
    now_utc,
)
from poc04_outbox.core import (
    Dispatcher,
    IdempotentConsumer,
    IncompatiblePayloadError,
    IntentPayload,
    _claim_next,
    create_processing_intent,
    reconcile,
)
from poc04_outbox.schema import (
    consumer_receipt,
    failure_record,
    outbox_message,
    intent_observation,
    processing_intent,
    processing_watermark,
    reconciliation_issue,
)

from .support import create_context, make_bundle


class HardCrash(BaseException):
    pass


def test_happy_path_commits_mutation_receipt_and_outbox_ack(engine, raw_store):
    context = create_context(engine)
    bundle = make_bundle(engine, raw_store, context)

    dispatcher = Dispatcher(engine)
    result = dispatcher.dispatch_once(advance_checkpoint=True)

    assert result is not None
    assert result.disposition == "processed"
    with engine.connect() as conn:
        outbox = conn.execute(select(outbox_message)).mappings().one()
        intent = conn.execute(select(processing_intent)).mappings().one()
        receipt = conn.execute(select(consumer_receipt)).mappings().one()
        normalized_count = conn.execute(select(func.count()).select_from(normalized_data)).scalar_one()
        watermark = conn.execute(select(processing_watermark)).mappings().one()
    assert outbox["delivery_state"] == "acked"
    assert intent["intent_state"] == "succeeded"
    assert receipt["normalized_data_id"] == result.normalized_data_id
    assert normalized_count == 1
    assert watermark["coverage_state"] == "covered"
    assert watermark["unresolved_gap"] is False
    assert bundle.intent_id == intent["id"]


def test_metadata_and_intent_rollback_leaves_only_reconcilable_raw_artifact(engine, raw_store):
    context = create_context(engine)
    payload = b"transaction rollback payload"
    artifact = raw_store.put(
        "poc04:rollback:raw",
        payload,
        content_type="text/plain",
        source_url="https://fixture.invalid/rollback",
    )
    with pytest.raises(RuntimeError, match="injected transaction failure"):
        with engine.begin() as conn:
            raw_id = create_raw_evidence(
                conn,
                source_id=context.source_id,
                payload=payload,
                storage_key=artifact.storage_key,
                content_type="text/plain",
            )
            assert raw_id
            raise RuntimeError("injected transaction failure")
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(raw_evidence)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(processing_intent)).scalar_one() == 0
    assert raw_store.read_storage_key(artifact.storage_key) == payload
    findings = reconcile(engine, raw_store)
    assert any(f.issue_kind == "metadata_missing_intent" for f in findings) is False


def test_duplicate_dispatch_is_normal_and_does_not_duplicate_protected_mutation(engine, raw_store):
    context = create_context(engine)
    make_bundle(engine, raw_store, context)
    dispatcher = Dispatcher(engine)
    first = dispatcher.dispatch_once()
    second = dispatcher.dispatch_once()

    assert first is not None and first.disposition == "processed"
    assert second is None
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(normalized_data)).scalar_one() == 1
        assert conn.execute(select(func.count()).select_from(consumer_receipt)).scalar_one() == 1
        assert conn.execute(select(outbox_message.c.attempt_count)).scalar_one() == 1


def test_crash_after_consumer_commit_before_outbox_ack_redelivers_as_noop(engine, raw_store):
    context = create_context(engine)
    make_bundle(engine, raw_store, context)

    def crash(point: str) -> None:
        if point == "after_consumer_commit_before_ack":
            raise HardCrash(point)

    dispatcher = Dispatcher(engine)
    with pytest.raises(HardCrash):
        dispatcher.dispatch_once(fault_hook=crash)

    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(consumer_receipt)).scalar_one() == 1
        assert conn.execute(select(outbox_message.c.delivery_state)).scalar_one() == "dispatched"
    replay = Dispatcher(engine).dispatch_once()
    assert replay is not None and replay.disposition == "duplicate_noop"
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(normalized_data)).scalar_one() == 1
        assert conn.execute(select(outbox_message.c.delivery_state)).scalar_one() == "acked"


def test_consumer_mutation_and_receipt_rollback_together(engine, raw_store):
    context = create_context(engine)
    make_bundle(engine, raw_store, context)

    def fail_after_mutation(point: str) -> None:
        if point == "after_consumer_mutation_before_commit":
            raise RuntimeError("consumer crash before receipt commit")

    first = Dispatcher(engine).dispatch_once(consumer_fault_hook=fail_after_mutation)
    assert first is not None and first.disposition == "failed"
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(normalized_data)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(consumer_receipt)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(failure_record)).scalar_one() == 1
    second = Dispatcher(engine).dispatch_once()
    assert second is not None and second.disposition == "processed"


def test_tampered_envelope_with_old_hash_is_rejected_before_mutation(engine, raw_store):
    context = create_context(engine, suffix="tampered-envelope")
    make_bundle(engine, raw_store, context)
    envelope = _claim_next(engine)
    assert envelope is not None
    tampered_key = replace(envelope, logical_execution_key="poc04:execution:v2:tampered")
    with pytest.raises(IncompatiblePayloadError):
        IdempotentConsumer(engine).process(tampered_key)
    tampered = replace(envelope, normalized_text="tampered immutable input")
    with pytest.raises(IncompatiblePayloadError):
        IdempotentConsumer(engine).process(tampered)
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(normalized_data)).scalar_one() == 0
        assert conn.execute(select(func.count()).select_from(consumer_receipt)).scalar_one() == 0
    recovered = Dispatcher(engine).dispatch_once()
    assert recovered is not None and recovered.disposition == "processed"
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(normalized_data)).scalar_one() == 1
        assert conn.execute(select(func.count()).select_from(consumer_receipt)).scalar_one() == 1
        assert conn.execute(select(outbox_message.c.delivery_state)).scalar_one() == "acked"


def test_invalid_intent_association_is_rejected_before_consumer_mutation(engine, raw_store):
    context = create_context(engine, suffix="invalid-association")
    bundle = make_bundle(engine, raw_store, context)
    with engine.begin() as conn:
        wrong_entry = create_entry_point(
            conn,
            source_id=context.source_id,
            locator="https://fixture.invalid/invalid-association-entry",
        )
        wrong_run = create_collection_run(
            conn,
            source_id=context.source_id,
            entry_point_id=wrong_entry,
            mode=context.mode,
        )
    with pytest.raises(IncompatiblePayloadError):
        with engine.begin() as conn:
            create_processing_intent(
                conn,
                IntentPayload(
                    source_id=context.source_id,
                    entry_point_id=wrong_entry,
                    collection_run_id=wrong_run,
                    mode=context.mode,
                    stable_item_key=bundle.stable_item_key,
                    observation_id=bundle.observation_id,
                    content_version_id=bundle.content_version_id,
                    observation_content_link_id=bundle.link_id,
                    stage_key="parse_normalize",
                    processor_version="parser-normalizer-v1",
                    normalizer_version="normalizer-v1",
                    normalized_text="normalized fixture A",
                ),
            )

    envelope = _claim_next(engine)
    assert envelope is not None
    with engine.begin() as conn:
        conn.execute(
            update(intent_observation)
            .where(
                intent_observation.c.intent_id == bundle.intent_id,
                intent_observation.c.observation_id == bundle.observation_id,
            )
            .values(mode="incremental")
        )
    with pytest.raises(IncompatiblePayloadError):
        IdempotentConsumer(engine).process(envelope)
    with engine.connect() as conn:
        assert conn.execute(
            select(func.count()).select_from(normalized_data)
        ).scalar_one() == 0
    with engine.begin() as conn:
        conn.execute(
            update(intent_observation)
            .where(
                intent_observation.c.intent_id == bundle.intent_id,
                intent_observation.c.observation_id == bundle.observation_id,
            )
            .values(mode=context.mode)
        )
    recovered = Dispatcher(engine).dispatch_once()
    assert recovered is not None and recovered.disposition == "processed"


def test_duplicate_noop_rejects_incompatible_protected_mutation(engine, raw_store):
    context = create_context(engine, suffix="incompatible-receipt-mutation")
    bundle = make_bundle(engine, raw_store, context)
    first = Dispatcher(engine).dispatch_once()
    assert first is not None and first.disposition == "processed"
    with engine.connect() as conn:
        mutation_id = conn.execute(
            select(consumer_receipt.c.normalized_data_id).where(
                consumer_receipt.c.intent_id == bundle.intent_id
            )
        ).scalar_one()
    with engine.begin() as conn:
        conn.execute(
            update(normalized_data)
            .where(normalized_data.c.id == mutation_id)
            .values(normalized_text="tampered protected mutation")
        )
        conn.execute(
            update(outbox_message)
            .where(outbox_message.c.intent_id == bundle.intent_id)
            .values(delivery_state="dispatched", acknowledged_at=None)
        )
    replay = Dispatcher(engine).dispatch_once()
    assert replay is not None and replay.disposition == "failed"
    with engine.connect() as conn:
        assert conn.execute(
            select(func.count()).select_from(consumer_receipt).where(
                consumer_receipt.c.intent_id == bundle.intent_id
            )
        ).scalar_one() == 1
        assert conn.execute(
            select(func.count()).select_from(normalized_data).where(
                normalized_data.c.id == mutation_id
            )
        ).scalar_one() == 1
        assert conn.execute(
            select(outbox_message.c.delivery_state).where(
                outbox_message.c.intent_id == bundle.intent_id
            )
        ).scalar_one() == "failed"


def test_permanent_failure_is_deferred_and_does_not_starve_next_item(engine, raw_store):
    context = create_context(engine, suffix="failure-fairness")
    failing = make_bundle(engine, raw_store, context, stable_item_key="item-a")
    succeeding = make_bundle(engine, raw_store, context, stable_item_key="item-b")

    def permanent_conflict(point: str) -> None:
        if point == "before_consumer_mutation":
            raise IncompatiblePayloadError("immutable payload conflict")

    failed_result = Dispatcher(engine).dispatch_once(consumer_fault_hook=permanent_conflict)
    assert failed_result is not None and failed_result.disposition == "failed"
    next_result = Dispatcher(engine).dispatch_once()
    assert next_result is not None and next_result.disposition == "processed"
    assert Dispatcher(engine).dispatch_once() is None
    with engine.connect() as conn:
        failed_outbox = conn.execute(
            select(outbox_message).where(outbox_message.c.intent_id == failing.intent_id)
        ).mappings().one()
        successful_outbox = conn.execute(
            select(outbox_message).where(outbox_message.c.intent_id == succeeding.intent_id)
        ).mappings().one()
        failure = conn.execute(select(failure_record)).mappings().one()
        assert conn.execute(select(func.count()).select_from(consumer_receipt)).scalar_one() == 1
    assert failed_outbox["delivery_state"] == "failed"
    assert failed_outbox["retry_eligible_at"] is None
    assert successful_outbox["delivery_state"] == "acked"
    assert failure["retryable"] is False
    assert failure["disposition"] == "needs_review"


def test_incompatible_logical_execution_payload_is_rejected(engine, raw_store):
    context = create_context(engine)
    bundle = make_bundle(engine, raw_store, context, normalized_text="immutable payload")
    with engine.begin() as conn:
        with pytest.raises(IncompatiblePayloadError):
            create_processing_intent(
                conn,
                IntentPayload(
                    source_id=context.source_id,
                    entry_point_id=context.entry_point_id,
                    collection_run_id=context.collection_run_id,
                    mode=context.mode,
                    stable_item_key=bundle.stable_item_key,
                    observation_id=bundle.observation_id,
                    content_version_id=bundle.content_version_id,
                    observation_content_link_id=bundle.link_id,
                    stage_key="parse_normalize",
                    processor_version="parser-normalizer-v1",
                    normalizer_version="normalizer-v1",
                    normalized_text="different immutable payload",
                ),
            )
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(processing_intent)).scalar_one() == 1


def test_reconciliation_detects_orphan_corrupt_raw_and_undispatched_intent(engine, raw_store):
    context = create_context(engine)
    bundle = make_bundle(engine, raw_store, context)
    orphan = raw_store.put(
        "poc04:orphan:blob",
        b"orphan",
        content_type="text/plain",
        source_url="https://fixture.invalid/orphan",
    )
    raw_store._paths(orphan.stable_key)[0].write_bytes(b"corrupt orphan")
    findings = reconcile(engine, raw_store)
    kinds = {finding.issue_kind for finding in findings}
    assert "committed_intent_undispatched" in kinds
    assert "corrupt_raw_blob" in kinds or "orphan_raw_blob" in kinds
    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(reconciliation_issue)).scalar_one() >= 2
        assert conn.execute(select(func.count()).select_from(processing_intent)).scalar_one() == 1
    assert bundle.raw_id is not None
