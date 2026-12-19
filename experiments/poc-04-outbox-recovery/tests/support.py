from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from poc03_persistence.schema import source_item
from poc03_persistence.service import (
    ObservationInput,
    create_collection_run,
    create_entry_point,
    create_source,
    get_or_create_source_item,
    now_utc,
)
from poc04_outbox.core import persist_observation_and_intent
from poc03_persistence.service import digest


@dataclass(frozen=True)
class FixtureContext:
    source_id: UUID
    entry_point_id: UUID
    collection_run_id: UUID
    mode: str = "backfill"


@dataclass(frozen=True)
class FixtureBundle:
    context: FixtureContext
    stable_item_key: str
    raw_id: UUID
    observation_id: UUID
    content_version_id: UUID
    link_id: UUID
    intent_id: UUID


def create_context(engine, *, mode: str = "backfill", suffix: str = "default") -> FixtureContext:
    with engine.begin() as conn:
        source_id = create_source(
            conn,
            business_key=f"poc04-fixture-{suffix}",
            name=f"POC-04 fixture source {suffix}",
        )
        entry_point_id = create_entry_point(conn, source_id=source_id, locator="https://fixture.invalid/seed")
        collection_run_id = create_collection_run(
            conn, source_id=source_id, entry_point_id=entry_point_id, mode=mode
        )
    return FixtureContext(source_id, entry_point_id, collection_run_id, mode)


def next_run(engine, context: FixtureContext) -> FixtureContext:
    with engine.begin() as conn:
        collection_run_id = create_collection_run(
            conn,
            source_id=context.source_id,
            entry_point_id=context.entry_point_id,
            mode=context.mode,
        )
    return FixtureContext(context.source_id, context.entry_point_id, collection_run_id, context.mode)


def make_bundle(
    engine,
    raw_store,
    context: FixtureContext,
    *,
    stable_item_key: str = "item-a",
    payload: bytes = b"raw fixture A",
    normalized_text: str = "normalized fixture A",
    processor_version: str = "parser-normalizer-v1",
    normalizer_version: str = "normalizer-v1",
    locator: str | None = None,
) -> FixtureBundle:
    stable_digest = digest(stable_item_key)
    native_id = f"NATIVE-{stable_digest}"
    locator = locator or f"https://fixture.invalid/items/{stable_digest}"
    raw_artifact = raw_store.put(
        f"poc04:{context.source_id}:{stable_item_key}:{digest(payload)}",
        payload,
        content_type="text/plain",
        source_url=locator,
    )
    with engine.begin() as conn:
        source_item_id = get_or_create_source_item(
            conn,
            source_id=context.source_id,
            native_id=native_id,
            canonical_url=locator,
        )
        observation_input = ObservationInput(
            observation_key=(
                f"poc04:fixture-observation:{context.collection_run_id}:"
                f"{stable_digest}:{digest(payload)}"
            ),
            source_id=context.source_id,
            entry_point_id=context.entry_point_id,
            collection_run_id=context.collection_run_id,
            locator=locator,
            observed_at=now_utc(),
            source_item_id=source_item_id,
        )
        raw_id, observation_id, content_id, link_id, intent_id = persist_observation_and_intent(
            conn,
            raw_artifact=raw_artifact,
            raw_payload=payload,
            content_type="text/plain",
            observation_input=observation_input,
            source_item_id=source_item_id,
            source_content_hash=digest(payload),
            stable_item_key=stable_item_key,
            mode=context.mode,
            stage_key="parse_normalize",
            processor_version=processor_version,
            normalizer_version=normalizer_version,
            normalized_text=normalized_text,
        )
    return FixtureBundle(context, stable_item_key, raw_id, observation_id, content_id, link_id, intent_id)
