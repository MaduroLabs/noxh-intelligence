from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    select,
)
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.dialects.postgresql import insert as pg_insert

from poc03_persistence.schema import collection_run, observation, source, source_entry_point


metadata = MetaData()

collection_item_ledger = Table(
    "poc01_collection_item_ledger",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("source_id", Uuid(as_uuid=True), ForeignKey(source.c.id), nullable=False),
    Column(
        "collection_run_id",
        Uuid(as_uuid=True),
        ForeignKey(collection_run.c.id),
        nullable=False,
    ),
    Column("stable_item_key", String(1200), nullable=False),
    Column("item_kind", String(30), nullable=False),
    Column("parent_stable_item_key", String(1200), nullable=True),
    Column("parent_observation_id", Uuid(as_uuid=True), ForeignKey(observation.c.id), nullable=True),
    Column("locator", Text, nullable=False),
    Column("disposition", String(40), nullable=False),
    Column("error_code", String(100), nullable=True),
    Column("error_detail", Text, nullable=True),
    Column("source_item_id", Uuid(as_uuid=True), nullable=True),
    Column("observation_id", Uuid(as_uuid=True), nullable=True),
    Column("content_version_id", Uuid(as_uuid=True), nullable=True),
    Column("etag", String(500), nullable=True),
    Column("last_modified", String(500), nullable=True),
    Column("response_status", String(20), nullable=True),
    Column("response_bytes", String(30), nullable=True),
    Column("unresolved_gap", String(5), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "collection_run_id",
        "stable_item_key",
        name="uq_poc01_collection_item_run_key",
    ),
    Index("ix_poc01_collection_item_source_key", "source_id", "stable_item_key"),
)

collection_checkpoint = Table(
    "poc01_collection_checkpoint",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("source_id", Uuid(as_uuid=True), ForeignKey(source.c.id), nullable=False),
    Column(
        "entry_point_id",
        Uuid(as_uuid=True),
        ForeignKey(source_entry_point.c.id),
        nullable=False,
    ),
    Column("mode", String(20), nullable=False),
    Column("cursor", Text, nullable=True),
    Column("last_stable_item_key", String(1200), nullable=True),
    Column("coverage_state", String(30), nullable=False),
    Column("unresolved_gap", String(5), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "source_id",
        "entry_point_id",
        "mode",
        name="uq_poc01_checkpoint_scope",
    ),
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def create_tables(engine: Engine) -> None:
    metadata.create_all(engine)


def record_item(
    conn: Connection,
    *,
    source_id: UUID,
    collection_run_id: UUID,
    stable_item_key: str,
    item_kind: str = "content",
    parent_stable_item_key: str | None = None,
    parent_observation_id: UUID | None = None,
    locator: str,
    disposition: str,
    error_code: str | None = None,
    error_detail: str | None = None,
    source_item_id: UUID | None = None,
    observation_id: UUID | None = None,
    content_version_id: UUID | None = None,
    etag: str | None = None,
    last_modified: str | None = None,
    response_status: int | None = None,
    response_bytes: int | None = None,
    unresolved_gap: bool = False,
) -> UUID:
    item_id = uuid4()
    timestamp = now_utc()
    values = {
        "id": item_id,
        "source_id": source_id,
        "collection_run_id": collection_run_id,
        "stable_item_key": stable_item_key,
        "item_kind": item_kind,
        "parent_stable_item_key": parent_stable_item_key,
        "parent_observation_id": parent_observation_id,
        "locator": locator,
        "disposition": disposition,
        "error_code": error_code,
        "error_detail": error_detail,
        "source_item_id": source_item_id,
        "observation_id": observation_id,
        "content_version_id": content_version_id,
        "etag": etag,
        "last_modified": last_modified,
        "response_status": str(response_status) if response_status is not None else None,
        "response_bytes": str(response_bytes) if response_bytes is not None else None,
        "unresolved_gap": "true" if unresolved_gap else "false",
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    stmt = pg_insert(collection_item_ledger).values(values)
    stmt = stmt.on_conflict_do_update(
        index_elements=["collection_run_id", "stable_item_key"],
        set_={key: value for key, value in values.items() if key not in {"id", "created_at"}},
    )
    conn.execute(stmt)
    return conn.execute(
        select(collection_item_ledger.c.id).where(
            collection_item_ledger.c.collection_run_id == collection_run_id,
            collection_item_ledger.c.stable_item_key == stable_item_key,
        )
    ).scalar_one()


def set_checkpoint(
    conn: Connection,
    *,
    source_id: UUID,
    entry_point_id: UUID,
    mode: str,
    cursor: str | None,
    last_stable_item_key: str | None,
    coverage_state: str,
    unresolved_gap: bool,
    resolved_stable_item_keys: set[str] | None = None,
) -> UUID:
    unresolved_dispositions = {
        "failed_retryable",
        "blocked",
        "needs_review",
        "not_found",
    }
    historical_rows = conn.execute(
        select(
            collection_item_ledger.c.stable_item_key,
            collection_item_ledger.c.unresolved_gap,
            collection_item_ledger.c.disposition,
            collection_item_ledger.c.error_code,
        )
        .select_from(
            collection_item_ledger.join(
                collection_run,
                collection_item_ledger.c.collection_run_id == collection_run.c.id,
            )
        )
        .where(
            collection_run.c.source_id == source_id,
            collection_run.c.entry_point_id == entry_point_id,
            collection_run.c.run_mode == mode,
        )
        .order_by(
            collection_item_ledger.c.updated_at.desc(),
            collection_run.c.started_at.desc(),
            collection_item_ledger.c.id.desc(),
        )
    ).mappings()
    latest_by_item: dict[str, dict] = {}
    for row in historical_rows:
        latest_by_item.setdefault(row["stable_item_key"], row)
    unresolved_from_latest = any(
        row["unresolved_gap"] == "true"
        or row["disposition"] in unresolved_dispositions
        or row["error_code"] is not None
        for row in latest_by_item.values()
    )
    # resolved_stable_item_keys remains accepted for caller compatibility, but
    # latest ledger disposition is authoritative and prevents old gaps from
    # being resurrected by a later run that processes a different item.
    unresolved_gap = unresolved_gap or unresolved_from_latest
    if unresolved_gap and coverage_state == "covered":
        coverage_state = "partial"
    checkpoint_id = uuid4()
    values = {
        "id": checkpoint_id,
        "source_id": source_id,
        "entry_point_id": entry_point_id,
        "mode": mode,
        "cursor": cursor,
        "last_stable_item_key": last_stable_item_key,
        "coverage_state": coverage_state,
        "unresolved_gap": "true" if unresolved_gap else "false",
        "updated_at": now_utc(),
    }
    stmt = pg_insert(collection_checkpoint).values(values).on_conflict_do_update(
        index_elements=["source_id", "entry_point_id", "mode"],
        set_={key: value for key, value in values.items() if key != "id"},
    )
    conn.execute(stmt)
    return conn.execute(
        select(collection_checkpoint.c.id).where(
            collection_checkpoint.c.source_id == source_id,
            collection_checkpoint.c.entry_point_id == entry_point_id,
            collection_checkpoint.c.mode == mode,
        )
    ).scalar_one()
