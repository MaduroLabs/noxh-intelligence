from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, Select, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from .schema import (
    audit_log,
    collection_run,
    content_version,
    evidence_anchor,
    normalized_data,
    observation,
    observation_content_link,
    raw_evidence,
    source,
    source_entry_point,
    source_item,
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def digest(value: bytes | str) -> str:
    if isinstance(value, str):
        value = value.encode("utf-8")
    return sha256(value).hexdigest()


def canonicalize_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    return urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path or "/",
            parsed.query,
            "",
        )
    )


class ObservationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_key: str = Field(min_length=1, max_length=500)
    source_id: UUID
    entry_point_id: UUID
    collection_run_id: UUID
    locator: str = Field(min_length=1)
    observation_state: str = "succeeded"
    observed_at: datetime
    source_item_id: UUID | None = None
    raw_evidence_id: UUID | None = None
    failure_reason: str | None = None


def create_source(conn: Connection, *, business_key: str, name: str) -> UUID:
    source_id = uuid4()
    conn.execute(
        insert(source).values(
            id=source_id,
            business_key=business_key,
            name=name,
            publisher_type="official_or_candidate",
            created_at=now_utc(),
        )
    )
    return source_id


def create_entry_point(conn: Connection, *, source_id: UUID, locator: str) -> UUID:
    entry_point_id = uuid4()
    conn.execute(
        insert(source_entry_point).values(
            id=entry_point_id,
            source_id=source_id,
            entry_point_kind="seed",
            locator=locator,
            canonical_url=canonicalize_url(locator),
            created_at=now_utc(),
        )
    )
    return entry_point_id


def create_collection_run(
    conn: Connection,
    *,
    source_id: UUID,
    entry_point_id: UUID,
    mode: str = "incremental",
) -> UUID:
    run_id = uuid4()
    conn.execute(
        insert(collection_run).values(
            id=run_id,
            source_id=source_id,
            entry_point_id=entry_point_id,
            run_mode=mode,
            run_state="running",
            started_at=now_utc(),
        )
    )
    return run_id


def create_raw_evidence(
    conn: Connection,
    *,
    source_id: UUID,
    payload: bytes,
    storage_key: str,
    availability_state: str = "available",
) -> UUID:
    raw_id = uuid4()
    conn.execute(
        insert(raw_evidence).values(
            id=raw_id,
            source_id=source_id,
            storage_key=storage_key,
            raw_hash=digest(payload),
            content_type="text/plain",
            size_bytes=len(payload),
            availability_state=availability_state,
            created_at=now_utc(),
        )
    )
    return raw_id


def source_item_identity(*, native_id: str | None, canonical_url: str | None) -> str:
    if native_id:
        return f"native:{native_id}"
    if not canonical_url:
        raise ValueError("Source Item requires native_id or canonical_url")
    return f"url:{canonicalize_url(canonical_url)}"


def get_or_create_source_item(
    conn: Connection,
    *,
    source_id: UUID,
    native_id: str | None,
    canonical_url: str | None,
) -> UUID:
    identity_key = source_item_identity(native_id=native_id, canonical_url=canonical_url)
    source_item_id = uuid4()
    stmt = (
        pg_insert(source_item)
        .values(
            id=source_item_id,
            source_id=source_id,
            identity_key=identity_key,
            native_id=native_id,
            canonical_url=canonicalize_url(canonical_url) if canonical_url else None,
            created_at=now_utc(),
        )
        .on_conflict_do_nothing(index_elements=["source_id", "identity_key"])
    )
    conn.execute(stmt)
    row = conn.execute(
        select(source_item.c.id).where(
            source_item.c.source_id == source_id,
            source_item.c.identity_key == identity_key,
        )
    ).one()
    return row.id


def get_or_create_content_version(
    conn: Connection,
    *,
    source_item_id: UUID,
    source_content_hash: str,
) -> UUID:
    content_version_id = uuid4()
    stmt = (
        pg_insert(content_version)
        .values(
            id=content_version_id,
            source_item_id=source_item_id,
            source_content_hash=source_content_hash,
            created_at=now_utc(),
        )
        .on_conflict_do_nothing(index_elements=["source_item_id", "source_content_hash"])
    )
    conn.execute(stmt)
    row = conn.execute(
        select(content_version.c.id).where(
            content_version.c.source_item_id == source_item_id,
            content_version.c.source_content_hash == source_content_hash,
        )
    ).one()
    return row.id


def get_or_create_observation(conn: Connection, data: ObservationInput) -> UUID:
    observation_id = uuid4()
    values = data.model_dump()
    values["id"] = observation_id
    stmt = pg_insert(observation).values(values).on_conflict_do_nothing(
        index_elements=["observation_key"]
    )
    conn.execute(stmt)
    row = conn.execute(
        select(observation).where(observation.c.observation_key == data.observation_key)
    ).one()
    existing = row._mapping
    if (
        existing["source_id"] != data.source_id
        or existing["entry_point_id"] != data.entry_point_id
        or existing["collection_run_id"] != data.collection_run_id
        or existing["locator"] != data.locator
    ):
        raise ValueError("observation_key reused with a different observation payload")
    return existing["id"]


def link_observation_source_item(
    conn: Connection,
    *,
    observation_id: UUID,
    source_item_id: UUID,
    reason: str,
) -> None:
    obs = conn.execute(
        select(observation.c.source_id, observation.c.source_item_id).where(
            observation.c.id == observation_id
        )
    ).one()
    item = conn.execute(
        select(source_item.c.source_id).where(source_item.c.id == source_item_id)
    ).one()
    if obs.source_id != item.source_id:
        raise ValueError("observation and source item belong to different sources")
    if obs.source_item_id is not None and obs.source_item_id != source_item_id:
        raise ValueError("observation source item link cannot be silently replaced")
    if obs.source_item_id == source_item_id:
        return
    conn.execute(
        update(observation)
        .where(observation.c.id == observation_id, observation.c.source_item_id.is_(None))
        .values(source_item_id=source_item_id)
    )
    conn.execute(
        insert(audit_log).values(
            id=uuid4(),
            aggregate_type="Observation",
            aggregate_id=str(observation_id),
            operation="link_source_item",
            before_ref="source_item_id:null",
            after_ref=f"source_item_id:{source_item_id}",
            reason=reason,
            created_at=now_utc(),
        )
    )


def link_observation_content(
    conn: Connection,
    *,
    observation_id: UUID,
    content_version_id: UUID,
    link_kind: str = "observed",
) -> UUID:
    obs = conn.execute(
        select(observation.c.source_id, observation.c.source_item_id).where(
            observation.c.id == observation_id
        )
    ).one()
    version = conn.execute(
        select(content_version.c.source_item_id).where(
            content_version.c.id == content_version_id
        )
    ).one()
    item = conn.execute(
        select(source_item.c.source_id).where(source_item.c.id == version.source_item_id)
    ).one()
    if obs.source_id != item.source_id:
        raise ValueError("observation and content version belong to different sources")
    if obs.source_item_id is not None and obs.source_item_id != version.source_item_id:
        raise ValueError("content version is not in the observation provenance chain")
    link_id = uuid4()
    stmt = (
        pg_insert(observation_content_link)
        .values(
            id=link_id,
            observation_id=observation_id,
            content_version_id=content_version_id,
            link_kind=link_kind,
            linked_at=now_utc(),
        )
        .on_conflict_do_nothing(
            index_elements=["observation_id", "content_version_id", "link_kind"]
        )
    )
    conn.execute(stmt)
    return conn.execute(
        select(observation_content_link.c.id).where(
            observation_content_link.c.observation_id == observation_id,
            observation_content_link.c.content_version_id == content_version_id,
            observation_content_link.c.link_kind == link_kind,
        )
    ).scalar_one()


def create_normalized_data(
    conn: Connection,
    *,
    observation_id: UUID,
    normalized_text: str,
    normalizer_version: str,
    content_version_id: UUID | None = None,
) -> UUID:
    if content_version_id is not None:
        link_observation_content(
            conn,
            observation_id=observation_id,
            content_version_id=content_version_id,
            link_kind="derived",
        )
    normalized_id = uuid4()
    conn.execute(
        insert(normalized_data).values(
            id=normalized_id,
            observation_id=observation_id,
            content_version_id=content_version_id,
            normalizer_version=normalizer_version,
            normalized_hash=digest(normalized_text),
            normalized_text=normalized_text,
            created_at=now_utc(),
        )
    )
    return normalized_id


def create_evidence_anchor(
    conn: Connection,
    *,
    observation_id: UUID,
    raw_evidence_id: UUID | None = None,
    content_version_id: UUID | None = None,
    normalized_data_id: UUID | None = None,
    locator: str,
    evidence_kind: str = "text",
) -> UUID:
    if not any((raw_evidence_id, content_version_id, normalized_data_id)):
        raise ValueError("Evidence anchor requires at least one artifact")
    obs = conn.execute(
        select(observation.c.source_id, observation.c.source_item_id).where(
            observation.c.id == observation_id
        )
    ).one()
    if raw_evidence_id is not None:
        raw = conn.execute(
            select(raw_evidence.c.source_id).where(raw_evidence.c.id == raw_evidence_id)
        ).one()
        if raw.source_id != obs.source_id:
            raise ValueError("raw evidence is outside observation provenance chain")
    if content_version_id is not None:
        version = conn.execute(
            select(content_version.c.source_item_id).where(
                content_version.c.id == content_version_id
            )
        ).one()
        if obs.source_item_id is not None and version.source_item_id != obs.source_item_id:
            raise ValueError("content version is outside observation provenance chain")
        linked = conn.execute(
            select(observation_content_link.c.id).where(
                observation_content_link.c.observation_id == observation_id,
                observation_content_link.c.content_version_id == content_version_id,
            )
        ).first()
        if linked is None:
            raise ValueError("content version must be linked before it can be evidence")
    if normalized_data_id is not None:
        normalized = conn.execute(
            select(normalized_data.c.observation_id).where(
                normalized_data.c.id == normalized_data_id
            )
        ).one()
        if normalized.observation_id != observation_id:
            raise ValueError("normalized data is outside observation provenance chain")
    anchor_id = uuid4()
    conn.execute(
        insert(evidence_anchor).values(
            id=anchor_id,
            observation_id=observation_id,
            raw_evidence_id=raw_evidence_id,
            content_version_id=content_version_id,
            normalized_data_id=normalized_data_id,
            evidence_kind=evidence_kind,
            locator=locator,
        )
    )
    return anchor_id


def mark_raw_availability(conn: Connection, *, raw_evidence_id: UUID, state: str) -> None:
    conn.execute(
        update(raw_evidence)
        .where(raw_evidence.c.id == raw_evidence_id)
        .values(availability_state=state, purged_at=now_utc() if state == "purged" else None)
    )
