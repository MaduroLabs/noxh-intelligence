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
    if not parsed.scheme or not parsed.netloc:
        raise ValueError("locator must be an absolute URL")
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
    canonical_locator = canonicalize_url(locator)
    conn.execute(
        insert(source_entry_point).values(
            id=entry_point_id,
            source_id=source_id,
            entry_point_kind="seed",
            locator=canonical_locator,
            canonical_url=canonical_locator,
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
    content_type: str | None = None,
    availability_state: str = "available",
) -> UUID:
    raw_id = uuid4()
    purged_at = now_utc() if availability_state == "purged" else None
    conn.execute(
        insert(raw_evidence).values(
            id=raw_id,
            source_id=source_id,
            storage_key=storage_key,
            raw_hash=digest(payload),
            content_type=content_type or "text/plain",
            size_bytes=len(payload),
            availability_state=availability_state,
            purged_at=purged_at,
            created_at=now_utc(),
        )
    )
    return raw_id


def source_item_identity(*, native_id: str | None, canonical_url: str | None) -> str:
    if native_id and native_id.strip():
        return f"native:{native_id.strip()}"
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
    native_id = native_id.strip() if native_id and native_id.strip() else None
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
    values["source_item_id_snapshot"] = data.source_item_id
    stmt = pg_insert(observation).values(values).on_conflict_do_nothing(
        index_elements=["observation_key"]
    )
    conn.execute(stmt)
    row = conn.execute(
        select(observation).where(observation.c.observation_key == data.observation_key)
    ).one()
    existing = row._mapping
    immutable_fields = (
        "source_id",
        "entry_point_id",
        "collection_run_id",
        "locator",
        "source_item_id_snapshot",
        "raw_evidence_id",
        "observation_state",
        "observed_at",
        "failure_reason",
    )
    expected_values = {
        **{field: getattr(data, field) for field in immutable_fields if field != "source_item_id_snapshot"},
        "source_item_id_snapshot": data.source_item_id,
    }
    if any(existing[field] != expected_values[field] for field in immutable_fields):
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
    result = conn.execute(
        update(observation)
        .where(observation.c.id == observation_id, observation.c.source_item_id.is_(None))
        .values(source_item_id=source_item_id)
    )
    if result.rowcount != 1:
        current = conn.execute(
            select(observation.c.source_item_id).where(observation.c.id == observation_id)
        ).scalar_one()
        if current != source_item_id:
            raise ValueError("observation source item link changed concurrently")
        return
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
    link_reason: str | None = None,
) -> UUID:
    if link_kind not in {"observed", "derived", "relinked"}:
        raise ValueError(f"unsupported observation content link kind: {link_kind}")
    if link_kind != "observed" and (
        not link_reason or not link_reason.strip()
    ):
        raise ValueError("derived and relinked content associations require link_reason")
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
    if obs.source_item_id is None:
        raise ValueError("observation source item must be linked before content version")
    if obs.source_item_id is not None and obs.source_item_id != version.source_item_id:
        raise ValueError("content version is not in the observation provenance chain")
    link_id = uuid4()
    stmt = (
        pg_insert(observation_content_link)
        .values(
            id=link_id,
            observation_id=observation_id,
            content_version_id=content_version_id,
            source_item_id=obs.source_item_id,
            link_kind=link_kind,
            linked_at=now_utc(),
            link_reason=link_reason.strip() if link_reason else None,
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
    observation_content_link_id: UUID | None = None,
    correction_reason: str | None = None,
) -> UUID:
    expected_hash = digest(normalized_text)
    requested_link_id = observation_content_link_id
    if requested_link_id is not None:
        requested_link = conn.execute(
            select(
                observation_content_link.c.observation_id,
                observation_content_link.c.content_version_id,
            ).where(observation_content_link.c.id == requested_link_id)
        ).first()
        if requested_link is None:
            raise ValueError("content link does not exist")
        if requested_link.observation_id != observation_id:
            raise ValueError("content link is outside observation provenance chain")
        if (
            content_version_id is not None
            and requested_link.content_version_id != content_version_id
        ):
            raise ValueError("content link is outside content provenance chain")
        if content_version_id is None:
            content_version_id = requested_link.content_version_id

    existing = conn.execute(
        select(normalized_data).where(
            normalized_data.c.observation_id == observation_id,
            normalized_data.c.normalizer_version == normalizer_version,
        )
    ).first()
    if existing is not None:
        existing = existing._mapping
        if (
            existing["normalized_hash"] != expected_hash
            or existing["normalized_text"] != normalized_text
            or existing["content_version_id"] != content_version_id
            or (
                requested_link_id is not None
                and existing["observation_content_link_id"] != requested_link_id
            )
        ):
            raise ValueError("normalizer version reused with different normalized payload")
        return existing["id"]

    with conn.begin_nested():
        link_id = requested_link_id
        if content_version_id is not None:
            if link_id is None:
                matching_links = conn.execute(
                    select(observation_content_link.c.id, observation_content_link.c.link_kind)
                    .where(
                        observation_content_link.c.observation_id == observation_id,
                        observation_content_link.c.content_version_id == content_version_id,
                    )
                    .order_by(observation_content_link.c.linked_at, observation_content_link.c.id)
                ).all()
                if len(matching_links) == 1:
                    link_id = matching_links[0].id
                elif len(matching_links) > 1:
                    observed_links = [
                        link for link in matching_links if link.link_kind == "observed"
                    ]
                    if len(observed_links) == 1:
                        link_id = observed_links[0].id
                    else:
                        raise ValueError(
                            "explicit observation_content_link_id is required for ambiguous content associations"
                        )
                else:
                    if not correction_reason or not correction_reason.strip():
                        raise ValueError(
                            "derived content association requires correction_reason"
                        )
                    link_id = link_observation_content(
                        conn,
                        observation_id=observation_id,
                        content_version_id=content_version_id,
                        link_kind="derived",
                        link_reason=correction_reason,
                    )
        normalized_id = uuid4()
        stmt = (
            pg_insert(normalized_data)
            .values(
                id=normalized_id,
                observation_id=observation_id,
                content_version_id=content_version_id,
                observation_content_link_id=link_id,
                normalizer_version=normalizer_version,
                normalized_hash=expected_hash,
                normalized_text=normalized_text,
                created_at=now_utc(),
            )
            .on_conflict_do_nothing(index_elements=["observation_id", "normalizer_version"])
        )
        conn.execute(stmt)
        existing = conn.execute(
            select(normalized_data).where(
                normalized_data.c.observation_id == observation_id,
                normalized_data.c.normalizer_version == normalizer_version,
            )
        ).one()._mapping
        if (
            existing["normalized_hash"] != expected_hash
            or existing["normalized_text"] != normalized_text
            or existing["content_version_id"] != content_version_id
            or existing["observation_content_link_id"] != link_id
        ):
            raise ValueError("normalizer version reused with different normalized payload")
        return existing["id"]


def create_evidence_anchor(
    conn: Connection,
    *,
    observation_id: UUID,
    raw_evidence_id: UUID | None = None,
    content_version_id: UUID | None = None,
    normalized_data_id: UUID | None = None,
    observation_content_link_id: UUID | None = None,
    locator: str,
    evidence_kind: str = "text",
    page_number: int | None = None,
    char_start: int | None = None,
    char_end: int | None = None,
    quote_hash: str | None = None,
) -> UUID:
    if not any((raw_evidence_id, content_version_id, normalized_data_id)):
        raise ValueError("Evidence anchor requires at least one artifact")
    obs = conn.execute(
        select(
            observation.c.source_id,
            observation.c.source_item_id,
            observation.c.raw_evidence_id,
        ).where(
            observation.c.id == observation_id
        )
    ).one()
    if raw_evidence_id is not None:
        raw = conn.execute(
            select(raw_evidence.c.source_id).where(raw_evidence.c.id == raw_evidence_id)
        ).one()
        if raw.source_id != obs.source_id:
            raise ValueError("raw evidence is outside observation provenance chain")
        if obs.raw_evidence_id != raw_evidence_id:
            raise ValueError("raw evidence is outside observation provenance chain")
    selected_link = None
    if observation_content_link_id is not None:
        selected_link = conn.execute(
            select(
                observation_content_link.c.id,
                observation_content_link.c.observation_id,
                observation_content_link.c.content_version_id,
            ).where(observation_content_link.c.id == observation_content_link_id)
        ).first()
        if selected_link is None or selected_link.observation_id != observation_id:
            raise ValueError("content link is outside observation provenance chain")
        if (
            content_version_id is not None
            and selected_link.content_version_id != content_version_id
        ):
            raise ValueError("content link is outside content provenance chain")
        if content_version_id is None:
            content_version_id = selected_link.content_version_id

    if normalized_data_id is not None:
        normalized = conn.execute(
            select(
                normalized_data.c.observation_id,
                normalized_data.c.content_version_id,
                normalized_data.c.observation_content_link_id,
            ).where(
                normalized_data.c.id == normalized_data_id
            )
        ).one()
        if normalized.observation_id != observation_id:
            raise ValueError("normalized data is outside observation provenance chain")
        if (
            content_version_id is not None
            and normalized.content_version_id != content_version_id
        ):
            raise ValueError("normalized data is outside content provenance chain")
        if normalized.observation_content_link_id is None:
            raise ValueError("normalized data has no content provenance link")
        if normalized.content_version_id is None:
            raise ValueError("normalized data has no content provenance version")
        if (
            observation_content_link_id is not None
            and normalized.observation_content_link_id != observation_content_link_id
        ):
            raise ValueError("normalized data is outside content link provenance chain")
        if content_version_id is None:
            content_version_id = normalized.content_version_id
        observation_content_link_id = normalized.observation_content_link_id

    if content_version_id is not None and observation_content_link_id is None:
        version = conn.execute(
            select(content_version.c.source_item_id).where(
                content_version.c.id == content_version_id
            )
        ).one()
        if obs.source_item_id is None or version.source_item_id != obs.source_item_id:
            raise ValueError("content version is outside observation provenance chain")
        matching_links = conn.execute(
            select(observation_content_link.c.id).where(
                observation_content_link.c.observation_id == observation_id,
                observation_content_link.c.content_version_id == content_version_id,
            )
        ).all()
        if not matching_links:
            raise ValueError("content version must be linked before it can be evidence")
        if len(matching_links) > 1:
            raise ValueError(
                "explicit observation_content_link_id is required for ambiguous content associations"
            )
        observation_content_link_id = matching_links[0].id

    if selected_link is not None and normalized_data_id is not None:
        if observation_content_link_id != selected_link.id:
            raise ValueError("content link is outside normalized provenance chain")

    # Evidence anchors are immutable facts of one observation.  A processing
    # retry must return the existing anchor rather than append a second row;
    # a changed payload at the same semantic location is a contract violation.
    def nullable_equal(column, value):
        return column.is_(None) if value is None else column == value

    semantic_match = conn.execute(
        select(evidence_anchor).where(
            evidence_anchor.c.observation_id == observation_id,
            evidence_anchor.c.evidence_kind == evidence_kind,
            evidence_anchor.c.locator == locator,
            nullable_equal(evidence_anchor.c.page_number, page_number),
            nullable_equal(evidence_anchor.c.char_start, char_start),
            nullable_equal(evidence_anchor.c.char_end, char_end),
        )
    ).first()
    if semantic_match is not None:
        existing = semantic_match._mapping
        immutable_fields = {
            "raw_evidence_id": raw_evidence_id,
            "content_version_id": content_version_id,
            "observation_content_link_id": observation_content_link_id,
            "normalized_data_id": normalized_data_id,
            "quote_hash": quote_hash,
        }
        if any(existing[field] != value for field, value in immutable_fields.items()):
            raise ValueError("evidence anchor reused with different immutable payload")
        return existing["id"]

    anchor_id = uuid4()
    conn.execute(
        insert(evidence_anchor).values(
            id=anchor_id,
            observation_id=observation_id,
            raw_evidence_id=raw_evidence_id,
            content_version_id=content_version_id,
            observation_content_link_id=observation_content_link_id,
            normalized_data_id=normalized_data_id,
            evidence_kind=evidence_kind,
            locator=locator,
            page_number=page_number,
            char_start=char_start,
            char_end=char_end,
            quote_hash=quote_hash,
        )
    )
    return anchor_id


def mark_raw_availability(conn: Connection, *, raw_evidence_id: UUID, state: str) -> None:
    existing = conn.execute(
        select(raw_evidence.c.availability_state, raw_evidence.c.purged_at).where(
            raw_evidence.c.id == raw_evidence_id
        )
        .with_for_update()
    ).one()
    allowed_transitions = {
        "available": {"available", "unavailable", "missing", "purged"},
        "unavailable": {"unavailable", "missing", "purged"},
        "missing": {"missing", "unavailable", "purged"},
        "purged": {"purged"},
    }
    if state not in allowed_transitions[existing.availability_state]:
        raise ValueError(
            f"raw availability transition {existing.availability_state!r} -> {state!r} is not allowed"
        )
    if existing.availability_state == state:
        return
    conn.execute(
        update(raw_evidence)
        .where(raw_evidence.c.id == raw_evidence_id)
        .values(availability_state=state, purged_at=now_utc() if state == "purged" else None)
    )
    conn.execute(
        insert(audit_log).values(
            id=uuid4(),
            aggregate_type="RawEvidence",
            aggregate_id=str(raw_evidence_id),
            operation="mark_availability",
            before_ref=f"availability_state:{existing.availability_state}",
            after_ref=f"availability_state:{state}",
            reason="retention/purge lifecycle transition",
            created_at=now_utc(),
        )
    )
