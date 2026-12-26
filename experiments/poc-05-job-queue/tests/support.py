from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from poc03_persistence.service import (
    create_collection_run,
    create_entry_point,
    create_source,
)
from poc05_job_queue.core import JobQueue, create_checkpoint


@dataclass(frozen=True)
class FixtureContext:
    source_id: UUID
    entry_point_id: UUID
    collection_run_id: UUID
    checkpoint_id: UUID
    scope_key: str
    mode: str = "backfill"
    stage_key: str = "synthetic_stage"


def create_context(engine, *, suffix: str = "default", mode: str = "backfill") -> FixtureContext:
    with engine.begin() as conn:
        source_id = create_source(
            conn,
            business_key=f"poc05-fixture-{suffix}",
            name=f"POC-05 fixture source {suffix}",
        )
        entry_point_id = create_entry_point(
            conn,
            source_id=source_id,
            locator=f"https://fixture.invalid/poc05/{suffix}",
        )
        collection_run_id = create_collection_run(
            conn,
            source_id=source_id,
            entry_point_id=entry_point_id,
            mode=mode,
        )
        scope_key = f"poc05:{source_id}:{entry_point_id}:{mode}:synthetic_stage"
        checkpoint_id = create_checkpoint(
            conn,
            scope_key=scope_key,
            source_id=source_id,
            entry_point_id=entry_point_id,
            mode=mode,
            stage_key="synthetic_stage",
        )
    return FixtureContext(source_id, entry_point_id, collection_run_id, checkpoint_id, scope_key, mode)


def enqueue(context: FixtureContext, engine, stable_item_key: str, *, value: str | None = None, max_attempts: int = 3) -> UUID:
    queue = JobQueue(engine)
    value = value or f"payload-{stable_item_key}"
    return queue.enqueue(
        checkpoint_id=context.checkpoint_id,
        stable_item_key=stable_item_key,
        payload={"stable_item_key": stable_item_key, "value": value},
        idempotency_key=f"{context.scope_key}:{stable_item_key}",
        max_attempts=max_attempts,
    )
