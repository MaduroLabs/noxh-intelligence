from __future__ import annotations

from sqlalchemy import func, select

from poc03_persistence.schema import normalized_data
from poc03_persistence.service import create_collection_run, create_entry_point
from poc04_outbox.core import Dispatcher, advance_processing_watermark, reconcile
from poc04_outbox.schema import consumer_receipt, intent_observation, processing_intent, processing_watermark

from .support import FixtureContext, create_context, make_bundle, next_run


def test_same_content_cross_run_and_A_B_A_reuses_execution_without_duplicate_mutation(
    engine, raw_store
):
    first_context = create_context(engine, suffix="identity-cross-run")
    first_a = make_bundle(engine, raw_store, first_context, stable_item_key="item-a", payload=b"A")
    first_result = Dispatcher(engine).dispatch_once(advance_checkpoint=True)
    assert first_result is not None and first_result.disposition == "processed"

    same_run_replay = make_bundle(
        engine, raw_store, first_context, stable_item_key="item-a", payload=b"A"
    )
    assert same_run_replay.intent_id == first_a.intent_id
    assert same_run_replay.observation_id == first_a.observation_id
    assert Dispatcher(engine).dispatch_once() is None

    second_context = next_run(engine, first_context)
    second_a = make_bundle(engine, raw_store, second_context, stable_item_key="item-a", payload=b"A")
    assert second_a.intent_id == first_a.intent_id
    assert second_a.observation_id != first_a.observation_id
    assert Dispatcher(engine).dispatch_once() is None

    third_context = next_run(engine, first_context)
    first_b = make_bundle(engine, raw_store, third_context, stable_item_key="item-a", payload=b"B")
    b_result = Dispatcher(engine).dispatch_once(advance_checkpoint=True)
    assert b_result is not None and b_result.disposition == "processed"
    fourth_context = next_run(engine, first_context)
    fourth_a = make_bundle(engine, raw_store, fourth_context, stable_item_key="item-a", payload=b"A")
    assert fourth_a.intent_id == first_a.intent_id
    assert Dispatcher(engine).dispatch_once() is None
    assert advance_processing_watermark(engine, fourth_a.intent_id) is True
    findings = reconcile(engine, raw_store)
    assert not any(
        finding.issue_kind in {"metadata_missing_intent", "metadata_invalid_intent_association"}
        for finding in findings
    )

    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(processing_intent)).scalar_one() == 2
        assert conn.execute(select(func.count()).select_from(consumer_receipt)).scalar_one() == 2
        assert conn.execute(select(func.count()).select_from(normalized_data)).scalar_one() == 2
        assert conn.execute(
            select(func.count()).select_from(intent_observation).where(
                intent_observation.c.intent_id == first_a.intent_id
            )
        ).scalar_one() == 3
        watermark = conn.execute(
            select(processing_watermark).where(
                processing_watermark.c.source_id == first_context.source_id,
                processing_watermark.c.entry_point_id == first_context.entry_point_id,
                processing_watermark.c.mode == first_context.mode,
            )
        ).mappings().one()
    assert watermark["last_collection_run_id"] == fourth_context.collection_run_id
    assert watermark["last_stable_item_key"] == fourth_a.stable_item_key


def test_same_item_from_multiple_entry_points_and_modes_keeps_one_content_execution(
    engine, raw_store
):
    first = create_context(engine, suffix="identity-scopes")
    with engine.begin() as conn:
        second_entry = create_entry_point(
            conn, source_id=first.source_id, locator="https://fixture.invalid/other-entry"
        )
        second_run = create_collection_run(
            conn,
            source_id=first.source_id,
            entry_point_id=second_entry,
            mode="backfill",
        )
        third_run = create_collection_run(
            conn,
            source_id=first.source_id,
            entry_point_id=first.entry_point_id,
            mode="incremental",
        )
    second = FixtureContext(first.source_id, second_entry, second_run, "backfill")
    third = FixtureContext(first.source_id, first.entry_point_id, third_run, "incremental")

    first_bundle = make_bundle(engine, raw_store, first, stable_item_key="same-native", payload=b"same")
    second_bundle = make_bundle(engine, raw_store, second, stable_item_key="same-native", payload=b"same")
    third_bundle = make_bundle(engine, raw_store, third, stable_item_key="same-native", payload=b"same")
    assert first_bundle.intent_id == second_bundle.intent_id == third_bundle.intent_id
    result = Dispatcher(engine).dispatch_once(advance_checkpoint=True)
    assert result is not None and result.disposition == "processed"
    findings = reconcile(engine, raw_store)
    assert not any(
        finding.issue_kind in {"metadata_missing_intent", "metadata_invalid_intent_association"}
        for finding in findings
    )

    with engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(processing_intent)).scalar_one() == 1
        assert conn.execute(select(func.count()).select_from(normalized_data)).scalar_one() == 1
        assert conn.execute(select(func.count()).select_from(intent_observation)).scalar_one() == 3
        watermarks = conn.execute(select(processing_watermark)).mappings().all()
    assert len(watermarks) == 3
    assert {
        (row["entry_point_id"], row["mode"], row["last_collection_run_id"])
        for row in watermarks
    } == {
        (first.entry_point_id, first.mode, first.collection_run_id),
        (second.entry_point_id, second.mode, second.collection_run_id),
        (third.entry_point_id, third.mode, third.collection_run_id),
    }


def test_native_identity_survives_locator_change_without_payload_conflict(engine, raw_store):
    first = create_context(engine, suffix="identity-url-change")
    old_url = "https://fixture.invalid/items/native-1"
    old = make_bundle(
        engine,
        raw_store,
        first,
        stable_item_key="same-native-url-change",
        payload=b"unchanged content",
        locator=old_url,
    )
    assert Dispatcher(engine).dispatch_once() is not None

    second = next_run(engine, first)
    newer = make_bundle(
        engine,
        raw_store,
        second,
        stable_item_key="same-native-url-change",
        payload=b"unchanged content",
        locator="https://fixture.invalid/items/native-1-renamed",
    )
    assert newer.intent_id == old.intent_id
    assert newer.observation_id != old.observation_id
    assert Dispatcher(engine).dispatch_once() is None


def test_long_stable_item_key_uses_bounded_execution_key(engine, raw_store):
    context = create_context(engine, suffix="identity-long")
    stable_item_key = "https://fixture.invalid/" + ("nested/" * 900) + "item"
    bundle = make_bundle(
        engine,
        raw_store,
        context,
        stable_item_key=stable_item_key,
        payload=b"long stable key payload",
    )
    with engine.connect() as conn:
        row = conn.execute(
            select(processing_intent.c.logical_execution_key, processing_intent.c.stable_item_key)
            .where(processing_intent.c.id == bundle.intent_id)
        ).one()
    assert len(row.logical_execution_key) < 100
    assert row.stable_item_key == stable_item_key
