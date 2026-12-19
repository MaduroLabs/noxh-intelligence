from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from poc01_collection.raw_store import LocalFilesystemRawEvidenceStore
from poc03_persistence.service import (
    ObservationInput,
    get_or_create_source_item,
    now_utc,
)
from poc04_outbox.core import (
    Dispatcher,
    IdempotentConsumer,
    _claim_next,
    persist_observation_and_intent,
)
from poc04_outbox.db import make_engine
from poc04_outbox.schema import processing_intent
from poc03_persistence.service import digest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.support import FixtureContext, make_bundle


CRASH_EXIT = 70


def _crash() -> None:
    os._exit(CRASH_EXIT)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=list("ABCDEFGHIJ"))
    parser.add_argument("source_id")
    parser.add_argument("entry_point_id")
    parser.add_argument("collection_run_id")
    parser.add_argument("raw_root")
    parser.add_argument("stable_item_key")
    args = parser.parse_args()

    engine = make_engine()
    store = LocalFilesystemRawEvidenceStore(Path(args.raw_root))
    source_id = UUID(args.source_id)
    entry_point_id = UUID(args.entry_point_id)
    collection_run_id = UUID(args.collection_run_id)
    stable_item_key = args.stable_item_key

    if args.scenario == "A":
        _crash()
    if args.scenario == "B":
        store.put(
            f"poc04:crash:{stable_item_key}:raw",
            b"raw written before metadata transaction",
            content_type="text/plain",
            source_url=f"https://fixture.invalid/{stable_item_key}",
        )
        _crash()
    if args.scenario == "C":
        payload = b"metadata transaction crash payload"
        artifact = store.put(
            f"poc04:crash:{stable_item_key}:raw",
            payload,
            content_type="text/plain",
            source_url=f"https://fixture.invalid/{stable_item_key}",
        )
        with engine.begin() as conn:
            source_item_id = get_or_create_source_item(
                conn,
                source_id=source_id,
                native_id=f"NATIVE-{stable_item_key}",
                canonical_url=f"https://fixture.invalid/{stable_item_key}",
            )
            observation_input = ObservationInput(
                observation_key=f"poc04:crash:{collection_run_id}:{stable_item_key}",
                source_id=source_id,
                entry_point_id=entry_point_id,
                collection_run_id=collection_run_id,
                locator=f"https://fixture.invalid/{stable_item_key}",
                observed_at=now_utc(),
                source_item_id=source_item_id,
            )
            persist_observation_and_intent(
                conn,
                raw_artifact=artifact,
                raw_payload=payload,
                content_type="text/plain",
                observation_input=observation_input,
                source_item_id=source_item_id,
                source_content_hash=digest(payload),
                stable_item_key=stable_item_key,
                mode="backfill",
                stage_key="parse_normalize",
                processor_version="parser-normalizer-v1",
                normalizer_version="normalizer-v1",
                normalized_text="crash transaction normalized text",
            )
            _crash()
    if args.scenario == "D":
        make_bundle(
            engine,
            store,
            FixtureContext(source_id, entry_point_id, collection_run_id, "backfill"),
            stable_item_key=stable_item_key,
            payload=b"crash D committed payload",
        )
        with engine.connect() as conn:
            conn.execute(select(processing_intent.c.id)).first()
        _crash()
    if args.scenario in {"E", "F", "G", "J"}:
        envelope = _claim_next(engine)
        if envelope is None:
            raise RuntimeError("expected committed outbox work before crash")
        if args.scenario in {"E", "J"}:
            _crash()
        consumer = IdempotentConsumer(engine)

        def crash_hook(point: str) -> None:
            if args.scenario == "F" and point == "before_consumer_mutation":
                _crash()
            if args.scenario == "G" and point == "after_consumer_mutation_before_commit":
                _crash()

        consumer.process(envelope, fault_hook=crash_hook)
        return
    if args.scenario == "H":
        def after_commit(point: str) -> None:
            if point == "after_consumer_commit_before_ack":
                _crash()

        Dispatcher(engine).dispatch_once(fault_hook=after_commit)
        return
    if args.scenario == "I":
        def before_checkpoint(point: str) -> None:
            if point == "before_checkpoint_update":
                _crash()

        Dispatcher(engine).dispatch_once(fault_hook=before_checkpoint, advance_checkpoint=True)
        return


if __name__ == "__main__":
    main()
