from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable
from uuid import UUID, uuid4

from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.dialects.postgresql import insert as pg_insert

from poc01_collection.raw_store import (
    ArtifactPurgedError,
    LocalFilesystemRawEvidenceStore,
    RawArtifact,
    RawStoreError,
)
from poc03_persistence.schema import (
    collection_run,
    content_version,
    observation,
    observation_content_link,
    normalized_data,
    raw_evidence,
    source_item,
)
from poc03_persistence.service import (
    ObservationInput,
    create_raw_evidence,
    digest,
    get_or_create_content_version,
    get_or_create_observation,
    link_observation_content,
    now_utc,
)

from .schema import (
    consumer_receipt,
    failure_record,
    intent_observation,
    outbox_message,
    processing_intent,
    processing_watermark,
    reconciliation_issue,
)


class POC04Error(RuntimeError):
    pass


class IncompatiblePayloadError(POC04Error):
    pass


class ConsumerProcessingError(POC04Error):
    pass


FaultHook = Callable[[str], None]


def _json(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _scope_key(
    source_id: UUID,
    stable_item_key: str,
    content_version_id: UUID,
    stage_key: str,
    processor_version: str,
    normalizer_version: str,
) -> str:
    """Bounded content-scoped key; observation/run are provenance, not identity."""
    identity = _json(
        {
            "namespace": "poc04:logical-execution:v2",
            "source_id": str(source_id),
            "stable_item_key": stable_item_key,
            "content_version_id": str(content_version_id),
            "stage_key": stage_key,
            "processor_version": processor_version,
            "normalizer_version": normalizer_version,
        }
    )
    return f"poc04:execution:v2:{digest(identity)}"


@dataclass(frozen=True)
class IntentPayload:
    source_id: UUID
    entry_point_id: UUID
    collection_run_id: UUID
    mode: str
    stable_item_key: str
    observation_id: UUID
    content_version_id: UUID
    observation_content_link_id: UUID
    stage_key: str
    processor_version: str
    normalizer_version: str
    normalized_text: str

    @property
    def logical_execution_key(self) -> str:
        return _scope_key(
            self.source_id,
            self.stable_item_key,
            self.content_version_id,
            self.stage_key,
            self.processor_version,
            self.normalizer_version,
        )

    @property
    def input_hash(self) -> str:
        return digest(self.normalized_text)

    @property
    def payload_json(self) -> str:
        return _json(
            {
                "content_version_id": str(self.content_version_id),
                "normalizer_version": self.normalizer_version,
                "normalized_text": self.normalized_text,
                "processor_version": self.processor_version,
                "stage_key": self.stage_key,
            }
        )


@dataclass(frozen=True)
class DeliveryEnvelope:
    outbox_id: UUID
    intent_id: UUID
    attempt_count: int
    idempotency_key: str
    logical_execution_key: str
    source_id: UUID
    entry_point_id: UUID
    collection_run_id: UUID
    mode: str
    stable_item_key: str
    observation_id: UUID
    content_version_id: UUID
    observation_content_link_id: UUID
    stage_key: str
    processor_version: str
    normalizer_version: str
    normalized_text: str
    input_hash: str


@dataclass(frozen=True)
class ConsumerResult:
    disposition: str
    receipt_id: UUID
    normalized_data_id: UUID


@dataclass(frozen=True)
class ReconciliationFinding:
    issue_kind: str
    entity_kind: str
    entity_key: str
    detail: str


def _validate_intent_association(conn: Connection, payload: IntentPayload) -> None:
    """Validate the observation-scoped provenance before creating/reusing an intent."""
    row = conn.execute(
        select(
            observation.c.source_id,
            observation.c.entry_point_id,
            observation.c.collection_run_id,
            observation.c.source_item_id,
            collection_run.c.run_mode,
            observation_content_link.c.id.label("link_id"),
            observation_content_link.c.observation_id.label("link_observation_id"),
            observation_content_link.c.content_version_id.label("link_content_version_id"),
            observation_content_link.c.source_item_id.label("link_source_item_id"),
            content_version.c.id.label("content_version_id"),
            content_version.c.source_item_id.label("content_source_item_id"),
        )
        .select_from(
            observation
            .join(collection_run, observation.c.collection_run_id == collection_run.c.id)
            .outerjoin(
                observation_content_link,
                and_(
                    observation_content_link.c.id == payload.observation_content_link_id,
                    observation_content_link.c.observation_id == observation.c.id,
                ),
            )
            .outerjoin(
                content_version,
                content_version.c.id == payload.content_version_id,
            )
        )
        .where(observation.c.id == payload.observation_id)
    ).mappings().first()
    if (
        row is None
        or row["source_id"] != payload.source_id
        or row["entry_point_id"] != payload.entry_point_id
        or row["collection_run_id"] != payload.collection_run_id
        or row["run_mode"] != payload.mode
        or row["link_id"] != payload.observation_content_link_id
        or row["link_observation_id"] != payload.observation_id
        or row["link_content_version_id"] != payload.content_version_id
        or row["content_version_id"] != payload.content_version_id
        or row["link_source_item_id"] != row["content_source_item_id"]
        or row["source_item_id"] != row["link_source_item_id"]
    ):
        raise IncompatiblePayloadError(
            "intent observation association is not durable and provenance-compatible"
        )


def create_processing_intent(conn: Connection, payload: IntentPayload) -> UUID:
    """Insert an immutable intent and its outbox row in the caller's transaction."""
    _validate_intent_association(conn, payload)
    intent_id = uuid4()
    timestamp = now_utc()
    values = {
        "id": intent_id,
        "logical_execution_key": payload.logical_execution_key,
        "idempotency_key": payload.logical_execution_key,
        "source_id": payload.source_id,
        "entry_point_id": payload.entry_point_id,
        "collection_run_id": payload.collection_run_id,
        "mode": payload.mode,
        "stable_item_key": payload.stable_item_key,
        "observation_id": payload.observation_id,
        "content_version_id": payload.content_version_id,
        "observation_content_link_id": payload.observation_content_link_id,
        "stage_key": payload.stage_key,
        "processor_version": payload.processor_version,
        "input_hash": payload.input_hash,
        "payload_json": payload.payload_json,
        "intent_state": "pending",
        "unresolved_gap": True,
        "failure_code": None,
        "failure_detail": None,
        "created_at": timestamp,
        "updated_at": timestamp,
        "completed_at": None,
    }
    conn.execute(
        pg_insert(processing_intent)
        .values(values)
        .on_conflict_do_nothing(index_elements=["logical_execution_key"])
    )
    row = conn.execute(
        select(processing_intent).where(
            processing_intent.c.logical_execution_key == payload.logical_execution_key
        )
    ).mappings().one()
    immutable = (
        row["source_id"] == payload.source_id
        and row["stable_item_key"] == payload.stable_item_key
        and row["content_version_id"] == payload.content_version_id
        and row["stage_key"] == payload.stage_key
        and row["processor_version"] == payload.processor_version
        and row["input_hash"] == payload.input_hash
        and row["payload_json"] == payload.payload_json
    )
    if not immutable:
        raise IncompatiblePayloadError(
            "logical execution key reused with incompatible immutable payload"
        )
    conn.execute(
        pg_insert(outbox_message)
        .values(
            id=uuid4(),
            intent_id=row["id"],
            message_key=payload.logical_execution_key,
            delivery_state="pending",
            attempt_count=0,
            last_error_code=None,
            last_error_detail=None,
            first_dispatched_at=None,
            last_dispatched_at=None,
            acknowledged_at=None,
            retry_eligible_at=timestamp,
            created_at=timestamp,
        )
        .on_conflict_do_nothing(index_elements=["intent_id"])
    )
    conn.execute(
        pg_insert(intent_observation)
        .values(
            id=uuid4(),
            intent_id=row["id"],
            source_id=payload.source_id,
            entry_point_id=payload.entry_point_id,
            collection_run_id=payload.collection_run_id,
            mode=payload.mode,
            stage_key=payload.stage_key,
            stable_item_key=payload.stable_item_key,
            observation_id=payload.observation_id,
            content_version_id=payload.content_version_id,
            observation_content_link_id=payload.observation_content_link_id,
            created_at=timestamp,
        )
        .on_conflict_do_nothing(index_elements=["intent_id", "observation_id"])
    )
    return row["id"]


def persist_observation_and_intent(
    conn: Connection,
    *,
    raw_artifact: RawArtifact,
    raw_payload: bytes,
    content_type: str,
    observation_input: ObservationInput,
    source_item_id: UUID,
    source_content_hash: str,
    stable_item_key: str,
    mode: str,
    stage_key: str,
    processor_version: str,
    normalizer_version: str,
    normalized_text: str,
) -> tuple[UUID, UUID, UUID, UUID, UUID]:
    """Persist POC-03 metadata plus POC-04 intent atomically.

    The raw artifact is intentionally supplied by the caller and must already
    be durable in the filesystem. There is no attempt to make filesystem and
    PostgreSQL a distributed transaction.
    """
    raw_id = conn.execute(
        select(raw_evidence.c.id).where(
            raw_evidence.c.source_id == observation_input.source_id,
            raw_evidence.c.storage_key == raw_artifact.storage_key,
            raw_evidence.c.raw_hash == raw_artifact.raw_hash,
        )
    ).scalar_one_or_none()
    if raw_id is None:
        raw_id = create_raw_evidence(
            conn,
            source_id=observation_input.source_id,
            payload=raw_payload,
            storage_key=raw_artifact.storage_key,
            content_type=content_type,
            availability_state="available",
        )
    existing_observation = conn.execute(
        select(observation.c.observed_at).where(
            observation.c.observation_key == observation_input.observation_key
        )
    ).mappings().first()
    if existing_observation is not None:
        # A replay of one logical observation keeps its original immutable
        # timestamp; a fresh fetch/run still has a new observation key.
        observation_input = observation_input.model_copy(
            update={"observed_at": existing_observation["observed_at"]}
        )
    observation_id = get_or_create_observation(
        conn,
        observation_input.model_copy(update={"raw_evidence_id": raw_id, "source_item_id": source_item_id}),
    )
    content_id = get_or_create_content_version(
        conn,
        source_item_id=source_item_id,
        source_content_hash=source_content_hash,
    )
    link_id = link_observation_content(
        conn,
        observation_id=observation_id,
        content_version_id=content_id,
        link_kind="observed",
    )
    intent = IntentPayload(
        source_id=observation_input.source_id,
        entry_point_id=observation_input.entry_point_id,
        collection_run_id=observation_input.collection_run_id,
        mode=mode,
        stable_item_key=stable_item_key,
        observation_id=observation_id,
        content_version_id=content_id,
        observation_content_link_id=link_id,
        stage_key=stage_key,
        processor_version=processor_version,
        normalizer_version=normalizer_version,
        normalized_text=normalized_text,
    )
    intent_id = create_processing_intent(conn, intent)
    return raw_id, observation_id, content_id, link_id, intent_id


def _envelope(row: dict, attempt_count: int) -> DeliveryEnvelope:
    payload = json.loads(row["payload_json"])
    return DeliveryEnvelope(
        outbox_id=row["outbox_id"],
        intent_id=row["intent_id"],
        attempt_count=attempt_count,
        idempotency_key=row["idempotency_key"],
        logical_execution_key=row["logical_execution_key"],
        source_id=row["source_id"],
        entry_point_id=row["entry_point_id"],
        collection_run_id=row["collection_run_id"],
        mode=row["mode"],
        stable_item_key=row["stable_item_key"],
        observation_id=row["observation_id"],
        content_version_id=row["content_version_id"],
        observation_content_link_id=row["observation_content_link_id"],
        stage_key=row["stage_key"],
        processor_version=row["processor_version"],
        normalizer_version=payload["normalizer_version"],
        normalized_text=payload["normalized_text"],
        input_hash=row["input_hash"],
    )


def _claim_next(engine: Engine) -> DeliveryEnvelope | None:
    with engine.begin() as conn:
        now = now_utc()
        row = conn.execute(
            select(
                outbox_message.c.id.label("outbox_id"),
                outbox_message.c.intent_id,
                outbox_message.c.attempt_count,
                processing_intent,
            )
            .select_from(outbox_message.join(processing_intent, outbox_message.c.intent_id == processing_intent.c.id))
            .where(
                or_(
                    outbox_message.c.delivery_state == "pending",
                    outbox_message.c.delivery_state == "dispatched",
                    (
                        (outbox_message.c.delivery_state == "failed")
                        & outbox_message.c.retry_eligible_at.is_not(None)
                        & (outbox_message.c.retry_eligible_at <= now)
                    ),
                ),
            )
            .order_by(
                case(
                    (outbox_message.c.delivery_state == "pending", 0),
                    (outbox_message.c.delivery_state == "dispatched", 1),
                    else_=2,
                ),
                outbox_message.c.last_dispatched_at.asc().nullsfirst(),
                outbox_message.c.created_at,
                outbox_message.c.id,
            )
            .limit(1)
        ).mappings().first()
        if row is None:
            return None
        attempt = row["attempt_count"] + 1
        timestamp = now_utc()
        conn.execute(
            update(outbox_message)
            .where(outbox_message.c.id == row["outbox_id"])
            .values(
                delivery_state="dispatched",
                attempt_count=attempt,
                first_dispatched_at=func.coalesce(outbox_message.c.first_dispatched_at, timestamp),
                last_dispatched_at=timestamp,
                last_error_code=None,
                last_error_detail=None,
            )
        )
        return _envelope(row, attempt)


def _record_failure(engine: Engine, envelope: DeliveryEnvelope, exc: Exception) -> None:
    timestamp = now_utc()
    code = type(exc).__name__
    detail = str(exc) or code
    retryable = not isinstance(exc, (IncompatiblePayloadError, ValueError))
    disposition = "open" if retryable else "needs_review"
    with engine.begin() as conn:
        conn.execute(
            update(outbox_message)
            .where(outbox_message.c.id == envelope.outbox_id)
            .values(
                delivery_state="failed",
                last_error_code=code,
                last_error_detail=detail,
                retry_eligible_at=timestamp if retryable else None,
            )
        )
        conn.execute(
            update(processing_intent)
            .where(processing_intent.c.id == envelope.intent_id)
            .values(
                intent_state="unresolved" if retryable else "failed",
                unresolved_gap=True,
                failure_code=code,
                failure_detail=detail,
                updated_at=timestamp,
            )
        )
        conn.execute(
            failure_record.insert().values(
                id=uuid4(),
                logical_execution_key=envelope.logical_execution_key,
                intent_id=envelope.intent_id,
                outbox_id=envelope.outbox_id,
                stage_key=envelope.stage_key,
                failure_code=code,
                failure_detail=detail,
                attempt_no=envelope.attempt_count,
                retryable=retryable,
                disposition=disposition,
                created_at=timestamp,
                resolved_at=None,
            )
        )


def _validate_envelope(conn: Connection, envelope: DeliveryEnvelope) -> dict:
    row = conn.execute(
        select(
            outbox_message.c.id.label("durable_outbox_id"),
            outbox_message.c.intent_id.label("durable_intent_id"),
            outbox_message.c.message_key,
            outbox_message.c.delivery_state,
            processing_intent,
        )
        .select_from(
            outbox_message.join(
                processing_intent,
                outbox_message.c.intent_id == processing_intent.c.id,
            )
        )
        .where(
            outbox_message.c.id == envelope.outbox_id,
            processing_intent.c.id == envelope.intent_id,
        )
    ).mappings().first()
    if row is None:
        raise IncompatiblePayloadError("envelope does not match a durable outbox/intent pair")
    if row["message_key"] != envelope.idempotency_key:
        raise IncompatiblePayloadError("envelope idempotency key does not match outbox message key")
    if envelope.idempotency_key != row["idempotency_key"]:
        raise IncompatiblePayloadError("envelope idempotency key does not match durable intent")
    if envelope.logical_execution_key != row["logical_execution_key"]:
        raise IncompatiblePayloadError("envelope logical execution key does not match durable intent")
    if row["delivery_state"] not in {"pending", "dispatched", "acked"}:
        raise IncompatiblePayloadError("envelope references a non-deliverable outbox state")

    expected_payload = json.loads(row["payload_json"])
    actual_hash = digest(envelope.normalized_text)
    if actual_hash != envelope.input_hash or actual_hash != row["input_hash"]:
        raise IncompatiblePayloadError("envelope input hash does not match actual immutable input")
    expected = {
        "source_id": row["source_id"],
        "entry_point_id": row["entry_point_id"],
        "collection_run_id": row["collection_run_id"],
        "mode": row["mode"],
        "stable_item_key": row["stable_item_key"],
        "observation_id": row["observation_id"],
        "content_version_id": row["content_version_id"],
        "observation_content_link_id": row["observation_content_link_id"],
        "stage_key": row["stage_key"],
        "processor_version": row["processor_version"],
    }
    for field, durable_value in expected.items():
        if getattr(envelope, field) != durable_value:
            raise IncompatiblePayloadError(f"envelope field {field} does not match durable intent")
    if (
        expected_payload.get("content_version_id") != str(envelope.content_version_id)
        or expected_payload.get("normalizer_version") != envelope.normalizer_version
        or expected_payload.get("normalized_text") != envelope.normalized_text
        or expected_payload.get("processor_version") != envelope.processor_version
        or expected_payload.get("stage_key") != envelope.stage_key
    ):
        raise IncompatiblePayloadError("envelope payload does not match durable immutable payload")

    obs = conn.execute(
        select(observation.c.source_id, observation.c.source_item_id)
        .where(observation.c.id == envelope.observation_id)
    ).mappings().first()
    link = conn.execute(
        select(
            observation_content_link.c.observation_id,
            observation_content_link.c.content_version_id,
            observation_content_link.c.source_item_id,
        ).where(observation_content_link.c.id == envelope.observation_content_link_id)
    ).mappings().first()
    version = conn.execute(
        select(content_version.c.source_item_id).where(
            content_version.c.id == envelope.content_version_id
        )
    ).mappings().first()
    if (
        obs is None
        or link is None
        or version is None
        or obs["source_id"] != envelope.source_id
        or obs["source_item_id"] is None
        or link["observation_id"] != envelope.observation_id
        or link["content_version_id"] != envelope.content_version_id
        or link["source_item_id"] != version["source_item_id"]
        or obs["source_item_id"] != version["source_item_id"]
    ):
        raise IncompatiblePayloadError("envelope provenance chain is not durable and compatible")
    association = conn.execute(
        select(
            intent_observation.c.source_id,
            intent_observation.c.entry_point_id,
            intent_observation.c.collection_run_id,
            intent_observation.c.mode,
            intent_observation.c.stage_key,
            intent_observation.c.stable_item_key,
            intent_observation.c.observation_id,
            intent_observation.c.content_version_id,
            intent_observation.c.observation_content_link_id,
            collection_run.c.run_mode,
        )
        .select_from(
            intent_observation.join(
                collection_run,
                intent_observation.c.collection_run_id == collection_run.c.id,
            )
        )
        .where(
            intent_observation.c.intent_id == envelope.intent_id,
            intent_observation.c.observation_id == envelope.observation_id,
            intent_observation.c.stage_key == envelope.stage_key,
        )
    ).mappings().first()
    if (
        association is None
        or association["source_id"] != envelope.source_id
        or association["entry_point_id"] != envelope.entry_point_id
        or association["collection_run_id"] != envelope.collection_run_id
        or association["mode"] != envelope.mode
        or association["run_mode"] != envelope.mode
        or association["stage_key"] != envelope.stage_key
        or association["stable_item_key"] != envelope.stable_item_key
        or association["observation_id"] != envelope.observation_id
        or association["content_version_id"] != envelope.content_version_id
        or association["observation_content_link_id"] != envelope.observation_content_link_id
    ):
        raise IncompatiblePayloadError("envelope intent observation association is incompatible")
    return row


def _validate_existing_receipt(
    conn: Connection,
    envelope: DeliveryEnvelope,
    durable_intent: dict,
    receipt_id: UUID,
) -> UUID:
    row = conn.execute(
        select(
            consumer_receipt.c.id.label("receipt_id"),
            consumer_receipt.c.intent_id.label("receipt_intent_id"),
            consumer_receipt.c.idempotency_key.label("receipt_idempotency_key"),
            consumer_receipt.c.input_hash.label("receipt_input_hash"),
            consumer_receipt.c.normalized_data_id,
            consumer_receipt.c.processing_state,
            normalized_data.c.id.label("mutation_id"),
            normalized_data.c.observation_id.label("mutation_observation_id"),
            normalized_data.c.content_version_id.label("mutation_content_version_id"),
            normalized_data.c.observation_content_link_id.label("mutation_link_id"),
            normalized_data.c.normalized_hash.label("mutation_hash"),
            normalized_data.c.normalized_text.label("mutation_text"),
            normalized_data.c.normalizer_version.label("mutation_normalizer_version"),
        )
        .select_from(
            consumer_receipt.outerjoin(
                normalized_data,
                consumer_receipt.c.normalized_data_id == normalized_data.c.id,
            )
        )
        .where(consumer_receipt.c.id == receipt_id)
    ).mappings().first()
    if row is None:
        raise IncompatiblePayloadError("consumer receipt disappeared during duplicate validation")
    payload = json.loads(durable_intent["payload_json"])
    compatible = (
        row["receipt_intent_id"] == envelope.intent_id
        and row["receipt_idempotency_key"] == envelope.idempotency_key
        and row["receipt_input_hash"] == envelope.input_hash == durable_intent["input_hash"]
        and row["processing_state"] == "succeeded"
        and durable_intent["intent_state"] == "succeeded"
        and row["normalized_data_id"] == row["mutation_id"]
        and row["mutation_observation_id"] == envelope.observation_id
        and row["mutation_content_version_id"] == envelope.content_version_id
        and row["mutation_link_id"] == envelope.observation_content_link_id
        and row["mutation_hash"] == durable_intent["input_hash"]
        and row["mutation_text"] == payload.get("normalized_text") == envelope.normalized_text
        and row["mutation_normalizer_version"] == payload.get("normalizer_version") == envelope.normalizer_version
    )
    if not compatible:
        raise IncompatiblePayloadError(
            "existing consumer receipt or protected mutation is incompatible"
        )
    return row["normalized_data_id"]


class IdempotentConsumer:
    def __init__(self, engine: Engine):
        self.engine = engine

    def process(self, envelope: DeliveryEnvelope, fault_hook: FaultHook | None = None) -> ConsumerResult:
        with self.engine.begin() as conn:
            durable_intent = _validate_envelope(conn, envelope)
            existing = conn.execute(
                select(consumer_receipt).where(
                    consumer_receipt.c.idempotency_key == envelope.idempotency_key
                )
            ).mappings().first()
            if existing is not None:
                _validate_existing_receipt(
                    conn,
                    envelope,
                    durable_intent=durable_intent,
                    receipt_id=existing["id"],
                )
                return ConsumerResult(
                    disposition="duplicate_noop",
                    receipt_id=existing["id"],
                    normalized_data_id=existing["normalized_data_id"],
                )
            intent = conn.execute(
                select(processing_intent).where(processing_intent.c.id == envelope.intent_id)
            ).mappings().one()
            if intent["input_hash"] != envelope.input_hash:
                raise IncompatiblePayloadError("outbox payload does not match durable intent")
            if fault_hook is not None:
                fault_hook("before_consumer_mutation")
            from poc03_persistence.service import create_normalized_data

            normalized_id = create_normalized_data(
                conn,
                observation_id=envelope.observation_id,
                normalized_text=envelope.normalized_text,
                normalizer_version=envelope.normalizer_version,
                content_version_id=envelope.content_version_id,
                observation_content_link_id=envelope.observation_content_link_id,
            )
            if fault_hook is not None:
                fault_hook("after_consumer_mutation_before_commit")
            receipt_id = uuid4()
            conn.execute(
                consumer_receipt.insert().values(
                    id=receipt_id,
                    idempotency_key=envelope.idempotency_key,
                    intent_id=envelope.intent_id,
                    input_hash=envelope.input_hash,
                    normalized_data_id=normalized_id,
                    processing_state="succeeded",
                    processed_at=now_utc(),
                )
            )
            completed_at = now_utc()
            conn.execute(
                update(processing_intent)
                .where(processing_intent.c.id == envelope.intent_id)
                .values(
                    intent_state="succeeded",
                    unresolved_gap=False,
                    failure_code=None,
                    failure_detail=None,
                    updated_at=now_utc(),
                    completed_at=completed_at,
                )
            )
            conn.execute(
                update(failure_record)
                .where(
                    failure_record.c.intent_id == envelope.intent_id,
                    failure_record.c.disposition == "open",
                    failure_record.c.resolved_at.is_(None),
                )
                .values(disposition="resolved", resolved_at=completed_at)
            )
            return ConsumerResult(
                disposition="processed",
                receipt_id=receipt_id,
                normalized_data_id=normalized_id,
            )


class Dispatcher:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.consumer = IdempotentConsumer(engine)
        self.duplicate_delivery_count = 0
        self.delivery_count = 0

    def dispatch_once(
        self,
        *,
        fault_hook: FaultHook | None = None,
        consumer_fault_hook: FaultHook | None = None,
        advance_checkpoint: bool = False,
    ) -> ConsumerResult | None:
        envelope = _claim_next(self.engine)
        if envelope is None:
            return None
        self.delivery_count += 1
        if envelope.attempt_count > 1:
            self.duplicate_delivery_count += 1
        if fault_hook is not None:
            fault_hook("after_dispatch_before_ack")
        try:
            result = self.consumer.process(envelope, fault_hook=consumer_fault_hook)
        except Exception as exc:
            _record_failure(self.engine, envelope, exc)
            return ConsumerResult(disposition="failed", receipt_id=UUID(int=0), normalized_data_id=UUID(int=0))
        if advance_checkpoint:
            if fault_hook is not None:
                fault_hook("before_checkpoint_update")
            advance_processing_watermark(self.engine, envelope.intent_id)
        if fault_hook is not None:
            fault_hook("after_consumer_commit_before_ack")
        with self.engine.begin() as conn:
            conn.execute(
                update(outbox_message)
                .where(outbox_message.c.id == envelope.outbox_id)
                .values(delivery_state="acked", acknowledged_at=now_utc())
            )
        return result


def _upsert_watermark(conn: Connection, *, payload: dict) -> None:
    values = {"id": uuid4(), **payload}
    conn.execute(
        pg_insert(processing_watermark)
        .values(values)
        .on_conflict_do_update(
            index_elements=["source_id", "entry_point_id", "mode", "stage_key"],
            set_={key: value for key, value in payload.items() if key != "source_id"},
        )
    )


def _scope_resolution(
    conn: Connection,
    *,
    source_id: UUID,
    entry_point_id: UUID,
    mode: str,
    stage_key: str,
) -> tuple[bool, dict | None]:
    """Resolve latest item disposition, including observations with no intent."""
    rows = conn.execute(
        select(
            observation.c.id.label("observation_id"),
            observation.c.source_id.label("observation_source_id"),
            observation.c.entry_point_id.label("observation_entry_point_id"),
            observation.c.collection_run_id.label("observation_collection_run_id"),
            observation.c.source_item_id,
            observation.c.observed_at.label("observation_observed_at"),
            collection_run.c.run_mode.label("observation_mode"),
            source_item.c.identity_key.label("item_identity"),
            intent_observation.c.id.label("intent_observation_id"),
            intent_observation.c.observation_id.label("association_observation_id"),
            intent_observation.c.source_id.label("association_source_id"),
            intent_observation.c.created_at.label("association_created_at"),
            intent_observation.c.entry_point_id.label("association_entry_point_id"),
            intent_observation.c.collection_run_id.label("association_collection_run_id"),
            intent_observation.c.mode.label("association_mode"),
            intent_observation.c.stage_key.label("association_stage_key"),
            intent_observation.c.stable_item_key.label("association_stable_item_key"),
            intent_observation.c.content_version_id.label("association_content_version_id"),
            intent_observation.c.observation_content_link_id.label("association_link_id"),
            observation_content_link.c.observation_id.label("link_observation_id"),
            observation_content_link.c.content_version_id.label("link_content_version_id"),
            observation_content_link.c.source_item_id.label("link_source_item_id"),
            content_version.c.source_item_id.label("content_source_item_id"),
            processing_intent,
            outbox_message.c.id.label("outbox_id"),
            outbox_message.c.delivery_state,
            consumer_receipt.c.id.label("receipt_id"),
            consumer_receipt.c.idempotency_key.label("receipt_idempotency_key"),
            consumer_receipt.c.input_hash.label("receipt_input_hash"),
            consumer_receipt.c.processing_state.label("receipt_processing_state"),
            consumer_receipt.c.normalized_data_id.label("receipt_normalized_data_id"),
            normalized_data.c.content_version_id.label("mutation_content_version_id"),
            normalized_data.c.normalized_hash.label("mutation_hash"),
            normalized_data.c.normalized_text.label("mutation_text"),
            normalized_data.c.normalizer_version.label("mutation_normalizer_version"),
        )
        .select_from(
            observation
            .join(collection_run, observation.c.collection_run_id == collection_run.c.id)
            .join(source_item, observation.c.source_item_id == source_item.c.id)
            .outerjoin(
                intent_observation,
                and_(
                    intent_observation.c.observation_id == observation.c.id,
                    intent_observation.c.stage_key == stage_key,
                ),
            )
            .outerjoin(
                processing_intent,
                and_(
                    processing_intent.c.id == intent_observation.c.intent_id,
                    processing_intent.c.stage_key == stage_key,
                ),
            )
            .outerjoin(
                observation_content_link,
                observation_content_link.c.id
                == intent_observation.c.observation_content_link_id,
            )
            .outerjoin(
                content_version,
                content_version.c.id == intent_observation.c.content_version_id,
            )
            .outerjoin(
                outbox_message,
                outbox_message.c.intent_id == processing_intent.c.id,
            )
            .outerjoin(
                consumer_receipt,
                consumer_receipt.c.intent_id == processing_intent.c.id,
            )
            .outerjoin(
                normalized_data,
                normalized_data.c.id == consumer_receipt.c.normalized_data_id,
            )
        )
        .where(
            observation.c.source_id == source_id,
            observation.c.entry_point_id == entry_point_id,
            collection_run.c.run_mode == mode,
            observation.c.observation_state == "succeeded",
        )
        .order_by(observation.c.observed_at, intent_observation.c.created_at, observation.c.id)
    ).mappings().all()
    latest: dict[str, dict] = {}
    missing_intent = False
    invalid_association = False
    for row in rows:
        item_identity = row["item_identity"]
        if row["id"] is None:
            missing_intent = True
            continue
        # The processing intent's original entry point/run may differ from a
        # replay association's scope.  Validate the association against its
        # own observation, while still requiring immutable content/stage
        # identity to match the intent.
        association_is_valid = (
            row["association_source_id"] == row["observation_source_id"]
            and row["association_entry_point_id"]
            == row["observation_entry_point_id"]
            and row["association_collection_run_id"]
            == row["observation_collection_run_id"]
            and row["association_mode"] == row["observation_mode"]
            and row["source_id"] == row["association_source_id"]
            and row["stage_key"] == row["association_stage_key"]
            and row["stable_item_key"] == row["association_stable_item_key"]
            and row["content_version_id"] == row["association_content_version_id"]
            and row["link_observation_id"] == row["association_observation_id"]
            and row["link_content_version_id"] == row["association_content_version_id"]
            and row["link_source_item_id"] == row["content_source_item_id"]
            and row["source_item_id"] == row["link_source_item_id"]
        )
        if not association_is_valid:
            invalid_association = True
        current_order = (
            row["observation_observed_at"],
            row["association_created_at"],
            str(row["observation_id"]),
        )
        previous = latest.get(item_identity)
        previous_order = (
            previous["observation_observed_at"],
            previous["association_created_at"],
            str(previous["observation_id"]),
        ) if previous else None
        if previous is None or current_order >= previous_order:
            latest[item_identity] = row
    unresolved = missing_intent or invalid_association
    latest_completed: dict | None = None
    for row in latest.values():
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, json.JSONDecodeError):
            payload = None
        complete = (
            payload is not None
            and row["intent_state"] == "succeeded"
            and row["unresolved_gap"] is False
            and row["outbox_id"] is not None
            and row["delivery_state"] in {"dispatched", "acked"}
            and row["receipt_id"] is not None
            and row["receipt_idempotency_key"] == row["idempotency_key"]
            and row["receipt_input_hash"] == row["input_hash"]
            and row["receipt_processing_state"] == "succeeded"
            and row["receipt_normalized_data_id"] is not None
            and row["mutation_content_version_id"] == row["content_version_id"]
            and row["mutation_hash"] == row["input_hash"]
            and row["mutation_text"] == payload.get("normalized_text")
            and row["mutation_normalizer_version"] == payload.get("normalizer_version")
            and payload.get("content_version_id") == str(row["content_version_id"])
            and payload.get("processor_version") == row["processor_version"]
            and payload.get("stage_key") == row["stage_key"]
        )
        if not complete:
            unresolved = True
        elif (
            latest_completed is None
            or (
                row["observation_observed_at"],
                row["association_created_at"],
                str(row["observation_id"]),
            )
            > (
                latest_completed["observation_observed_at"],
                latest_completed["association_created_at"],
                str(latest_completed["observation_id"]),
            )
        ):
            latest_completed = row
    return unresolved, latest_completed


def _watermark_association_is_valid(
    conn: Connection,
    *,
    intent: dict,
    association: dict,
) -> bool:
    """Verify a replay association before using it as a watermark scope.

    An intent may legitimately have associations from several entry points or
    collection runs.  Those fields therefore cannot be compared with the
    intent's original scope, but they must match the observation and its
    content link exactly.  This preflight prevents a corrupted association
    from creating an empty, covered watermark in a fabricated scope.
    """
    row = conn.execute(
        select(
            observation.c.source_id,
            observation.c.entry_point_id,
            observation.c.collection_run_id,
            observation.c.source_item_id,
            collection_run.c.run_mode,
            observation_content_link.c.observation_id.label("link_observation_id"),
            observation_content_link.c.content_version_id.label("link_content_version_id"),
            observation_content_link.c.source_item_id.label("link_source_item_id"),
            content_version.c.source_item_id.label("content_source_item_id"),
        )
        .select_from(
            observation
            .join(collection_run, observation.c.collection_run_id == collection_run.c.id)
            .join(
                observation_content_link,
                observation_content_link.c.id
                == association["observation_content_link_id"],
            )
            .join(
                content_version,
                content_version.c.id == association["content_version_id"],
            )
        )
        .where(observation.c.id == association["observation_id"])
    ).mappings().first()
    if row is None:
        return False
    return (
        association["source_id"] == row["source_id"] == intent["source_id"]
        and association["entry_point_id"] == row["entry_point_id"]
        and association["collection_run_id"] == row["collection_run_id"]
        and association["mode"] == row["run_mode"]
        and association["stage_key"] == intent["stage_key"]
        and association["stable_item_key"] == intent["stable_item_key"]
        and association["content_version_id"] == intent["content_version_id"]
        and row["link_observation_id"] == association["observation_id"]
        and row["link_content_version_id"] == association["content_version_id"]
        and row["link_source_item_id"] == row["content_source_item_id"]
        and row["source_item_id"] == row["link_source_item_id"]
    )


def _upsert_processing_watermark(
    conn: Connection,
    *,
    current: dict,
    unresolved: bool,
    latest_completed: dict | None,
) -> bool:
    previous = conn.execute(
        select(processing_watermark).where(
            processing_watermark.c.source_id == current["source_id"],
            processing_watermark.c.entry_point_id == current["entry_point_id"],
            processing_watermark.c.mode == current["mode"],
            processing_watermark.c.stage_key == current["stage_key"],
        )
    ).mappings().first()
    candidate_observation_at = (
        latest_completed["observation_observed_at"] if latest_completed else None
    )
    candidate_completion_at = latest_completed["completed_at"] if latest_completed else None
    previous_observation_at = previous["last_observation_at"] if previous else None
    previous_time = previous["last_completed_at"] if previous else None
    candidate_is_newer = candidate_observation_at is not None and (
        previous_observation_at is None
        or candidate_observation_at >= previous_observation_at
    )
    if previous and not candidate_is_newer:
        last_run_id = previous["last_collection_run_id"]
        last_item_key = previous["last_stable_item_key"]
        last_intent_id = previous["last_completed_intent_id"]
        last_observation_at = previous_observation_at
    else:
        last_run_id = (
            latest_completed["association_collection_run_id"]
            if latest_completed
            else (previous["last_collection_run_id"] if previous else None)
        )
        last_item_key = (
            latest_completed["association_stable_item_key"]
            if latest_completed
            else (previous["last_stable_item_key"] if previous else None)
        )
        last_intent_id = (
            latest_completed["id"]
            if latest_completed
            else (previous["last_completed_intent_id"] if previous else None)
        )
        last_observation_at = candidate_observation_at or previous_observation_at
    completion_candidates = [
        value for value in (previous_time, candidate_completion_at) if value is not None
    ]
    last_completed_at = max(completion_candidates) if completion_candidates else None
    _upsert_watermark(
        conn,
        payload={
            "source_id": current["source_id"],
            "entry_point_id": current["entry_point_id"],
            "mode": current["mode"],
            "stage_key": current["stage_key"],
            "last_collection_run_id": last_run_id,
            "last_stable_item_key": last_item_key,
            "last_completed_intent_id": last_intent_id,
            "last_observation_at": last_observation_at,
            "last_completed_at": last_completed_at,
            "coverage_state": "partial" if unresolved else "covered",
            "unresolved_gap": unresolved,
            "updated_at": now_utc(),
        },
    )
    return not unresolved


def advance_processing_watermark(engine: Engine, intent_id: UUID) -> bool:
    with engine.begin() as conn:
        current = conn.execute(
            select(processing_intent).where(processing_intent.c.id == intent_id)
        ).mappings().one()
        associations = conn.execute(
            select(intent_observation).where(intent_observation.c.intent_id == intent_id)
        ).mappings().all()
        results: list[bool] = []
        for association in associations:
            if not _watermark_association_is_valid(
                conn,
                intent=current,
                association=association,
            ):
                return False
            scoped_current = dict(current)
            scoped_current.update(
                {
                    "entry_point_id": association["entry_point_id"],
                    "collection_run_id": association["collection_run_id"],
                    "mode": association["mode"],
                    "stage_key": association["stage_key"],
                    "stable_item_key": association["stable_item_key"],
                }
            )
            unresolved, latest_completed = _scope_resolution(
                conn,
                source_id=current["source_id"],
                entry_point_id=association["entry_point_id"],
                mode=association["mode"],
                stage_key=association["stage_key"],
            )
            results.append(
                _upsert_processing_watermark(
                    conn,
                    current=scoped_current,
                    unresolved=unresolved,
                    latest_completed=latest_completed,
                )
            )
        return bool(results) and all(results)


def _issue(conn: Connection, finding: ReconciliationFinding) -> None:
    conn.execute(
        pg_insert(reconciliation_issue)
        .values(
            id=uuid4(),
            issue_kind=finding.issue_kind,
            entity_kind=finding.entity_kind,
            entity_key=finding.entity_key,
            detail=finding.detail,
            disposition="open",
            detected_at=now_utc(),
            resolved_at=None,
        )
        .on_conflict_do_nothing(
            index_elements=["issue_kind", "entity_kind", "entity_key", "disposition"]
        )
    )


def reconcile(engine: Engine, raw_store: LocalFilesystemRawEvidenceStore) -> tuple[ReconciliationFinding, ...]:
    findings: list[ReconciliationFinding] = []
    for item in raw_store.reconcile():
        kind = item["kind"]
        issue_kind = {
            "orphan_blob": "orphan_raw_blob",
            "missing_blob": "missing_raw_blob",
            "corrupt_blob": "corrupt_raw_blob",
            "corrupt_metadata": "corrupt_raw_metadata",
        }.get(kind, kind)
        key = item.get("storage_key") or item.get("path", "unknown")
        findings.append(ReconciliationFinding(issue_kind, "raw_filesystem", key, str(item)))
    filesystem_metadata: dict[str, str] = {}
    for metadata_path in raw_store.root.rglob("*.json"):
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if metadata.get("storage_key"):
                filesystem_metadata[metadata["storage_key"]] = str(metadata_path)
        except (OSError, json.JSONDecodeError, TypeError):
            continue
    with engine.begin() as conn:
        raw_rows = conn.execute(select(raw_evidence)).mappings().all()
        db_storage_keys = {row["storage_key"] for row in raw_rows}
        for storage_key, metadata_path in filesystem_metadata.items():
            if storage_key not in db_storage_keys:
                findings.append(
                    ReconciliationFinding(
                        "orphan_raw_metadata",
                        "raw_filesystem",
                        storage_key,
                        f"filesystem metadata has no RawEvidence row: {metadata_path}",
                    )
                )
        for row in raw_rows:
            if row["availability_state"] == "purged":
                # Purged is a durable, expected lifecycle state. It is not a
                # missing/corrupt blob and must not be silently restored.
                continue
            if row["availability_state"] != "available":
                findings.append(
                    ReconciliationFinding(
                        "raw_unavailable",
                        "raw_evidence",
                        str(row["id"]),
                        f"availability_state={row['availability_state']}",
                    )
                )
                continue
            try:
                payload = raw_store.read_storage_key(row["storage_key"])
                if len(payload) != row["size_bytes"] or digest(payload) != row["raw_hash"]:
                    findings.append(ReconciliationFinding("corrupt_raw_blob", "raw_evidence", str(row["id"]), "hash or size mismatch"))
            except ArtifactPurgedError as exc:
                # The filesystem has a durable purge marker.  This is a
                # lifecycle mismatch with a DB row still marked available,
                # not a missing/corrupt blob and must not be silently repaired.
                findings.append(
                    ReconciliationFinding(
                        "raw_purged_lifecycle_mismatch",
                        "raw_evidence",
                        str(row["id"]),
                        str(exc),
                    )
                )
            except RawStoreError as exc:
                findings.append(ReconciliationFinding("missing_raw_blob", "raw_evidence", str(row["id"]), str(exc)))
        association_rows = conn.execute(
            select(
                observation.c.id.label("observation_id"),
                observation.c.source_id.label("observation_source_id"),
                observation.c.entry_point_id.label("observation_entry_point_id"),
                observation.c.collection_run_id.label("observation_collection_run_id"),
                observation.c.source_item_id.label("observation_source_item_id"),
                collection_run.c.run_mode.label("observation_mode"),
                intent_observation.c.id.label("association_id"),
                intent_observation.c.source_id.label("association_source_id"),
                intent_observation.c.entry_point_id.label("association_entry_point_id"),
                intent_observation.c.collection_run_id.label("association_collection_run_id"),
                intent_observation.c.mode.label("association_mode"),
                intent_observation.c.stage_key.label("association_stage_key"),
                intent_observation.c.content_version_id.label("association_content_version_id"),
                intent_observation.c.observation_content_link_id.label("association_link_id"),
                processing_intent.c.id.label("intent_id"),
                processing_intent.c.source_id.label("intent_source_id"),
                processing_intent.c.content_version_id.label("intent_content_version_id"),
                processing_intent.c.stage_key.label("intent_stage_key"),
                observation_content_link.c.id.label("link_id"),
                observation_content_link.c.observation_id.label("link_observation_id"),
                observation_content_link.c.content_version_id.label("link_content_version_id"),
                observation_content_link.c.source_item_id.label("link_source_item_id"),
            )
            .select_from(
                observation
                .join(collection_run, observation.c.collection_run_id == collection_run.c.id)
                .outerjoin(
                    intent_observation,
                    intent_observation.c.observation_id == observation.c.id,
                )
                .outerjoin(
                    processing_intent,
                    processing_intent.c.id == intent_observation.c.intent_id,
                )
                .outerjoin(
                    observation_content_link,
                    observation_content_link.c.id == intent_observation.c.observation_content_link_id,
                )
            )
            .where(observation.c.observation_state == "succeeded")
        ).mappings().all()
        observations: dict[UUID, list[dict]] = {}
        for row in association_rows:
            observations.setdefault(row["observation_id"], []).append(row)
        for observation_id, rows in observations.items():
            valid_association = False
            invalid_associations: list[dict] = []
            for row in rows:
                if row["association_id"] is None:
                    continue
                valid = (
                    row["intent_id"] is not None
                    and row["association_source_id"] == row["observation_source_id"]
                    and row["association_entry_point_id"] == row["observation_entry_point_id"]
                    and row["association_collection_run_id"] == row["observation_collection_run_id"]
                    and row["association_mode"] == row["observation_mode"]
                    and row["intent_source_id"] == row["observation_source_id"]
                    and row["intent_content_version_id"] == row["association_content_version_id"]
                    and row["intent_stage_key"] == row["association_stage_key"]
                    and row["link_id"] == row["association_link_id"]
                    and row["link_observation_id"] == observation_id
                    and row["link_content_version_id"] == row["association_content_version_id"]
                    and row["link_source_item_id"] == row["observation_source_item_id"]
                )
                if valid:
                    valid_association = True
                else:
                    invalid_associations.append(row)
            if invalid_associations:
                for row in invalid_associations:
                    findings.append(
                        ReconciliationFinding(
                            "metadata_invalid_intent_association",
                            "intent_observation",
                            str(row["association_id"]),
                            "observation association has incompatible scope, stage or provenance",
                        )
                    )
            elif not valid_association:
                findings.append(
                    ReconciliationFinding(
                        "metadata_missing_intent",
                        "observation",
                        str(observation_id),
                        "succeeded observation has no durable execution association",
                    )
                )
        missing_outbox = conn.execute(
            select(processing_intent.c.id)
            .select_from(processing_intent.outerjoin(outbox_message, processing_intent.c.id == outbox_message.c.intent_id))
            .where(outbox_message.c.id.is_(None))
        ).scalars()
        for intent_id in missing_outbox:
            findings.append(ReconciliationFinding("missing_outbox", "processing_intent", str(intent_id), "durable intent has no outbox message"))
        pending = conn.execute(
            select(outbox_message.c.id, outbox_message.c.intent_id, outbox_message.c.delivery_state)
            .where(outbox_message.c.delivery_state.in_(["pending", "failed"]))
        ).mappings()
        for row in pending:
            findings.append(ReconciliationFinding("committed_intent_undispatched", "outbox", str(row["id"]), row["delivery_state"]))
        delivered_without_receipt = conn.execute(
            select(outbox_message.c.id, outbox_message.c.intent_id)
            .select_from(outbox_message.outerjoin(consumer_receipt, outbox_message.c.intent_id == consumer_receipt.c.intent_id))
            .where(outbox_message.c.delivery_state == "dispatched", consumer_receipt.c.id.is_(None))
        ).mappings()
        for row in delivered_without_receipt:
            findings.append(ReconciliationFinding("dispatched_without_receipt", "outbox", str(row["id"]), "delivery is durable but consumer receipt is absent"))
        ack_without_receipt = conn.execute(
            select(outbox_message.c.id)
            .select_from(outbox_message.outerjoin(consumer_receipt, outbox_message.c.intent_id == consumer_receipt.c.intent_id))
            .where(outbox_message.c.delivery_state == "acked", consumer_receipt.c.id.is_(None))
        ).scalars()
        for outbox_id in ack_without_receipt:
            findings.append(ReconciliationFinding("ack_without_receipt", "outbox", str(outbox_id), "ACK exists without durable consumer receipt"))
        succeeded_without_receipt = conn.execute(
            select(processing_intent.c.id)
            .select_from(processing_intent.outerjoin(consumer_receipt, processing_intent.c.id == consumer_receipt.c.intent_id))
            .where(processing_intent.c.intent_state == "succeeded", consumer_receipt.c.id.is_(None))
        ).scalars()
        for intent_id in succeeded_without_receipt:
            findings.append(ReconciliationFinding("succeeded_intent_without_receipt", "processing_intent", str(intent_id), "succeeded intent has no durable receipt"))
        receipt_rows = conn.execute(
            select(
                consumer_receipt.c.id.label("receipt_id"),
                consumer_receipt.c.idempotency_key,
                consumer_receipt.c.intent_id,
                consumer_receipt.c.input_hash,
                consumer_receipt.c.normalized_data_id,
                processing_intent.c.id.label("durable_intent_id"),
                processing_intent.c.idempotency_key.label("durable_idempotency_key"),
                processing_intent.c.input_hash.label("durable_input_hash"),
                processing_intent.c.observation_id.label("durable_observation_id"),
                processing_intent.c.content_version_id.label("durable_content_version_id"),
                processing_intent.c.observation_content_link_id.label("durable_link_id"),
                processing_intent.c.payload_json,
                normalized_data.c.id.label("mutation_id"),
                normalized_data.c.observation_id.label("mutation_observation_id"),
                normalized_data.c.content_version_id.label("mutation_content_version_id"),
                normalized_data.c.observation_content_link_id.label("mutation_link_id"),
                normalized_data.c.normalized_hash.label("mutation_hash"),
                normalized_data.c.normalized_text.label("mutation_text"),
                normalized_data.c.normalizer_version.label("mutation_normalizer_version"),
            )
            .select_from(
                consumer_receipt
                .outerjoin(processing_intent, consumer_receipt.c.intent_id == processing_intent.c.id)
                .outerjoin(normalized_data, consumer_receipt.c.normalized_data_id == normalized_data.c.id)
            )
        ).mappings()
        for row in receipt_rows:
            incompatible = (
                row["durable_intent_id"] is None
                or row["mutation_id"] is None
                or row["idempotency_key"] != row["durable_idempotency_key"]
                or row["input_hash"] != row["durable_input_hash"]
                or row["normalized_data_id"] != row["mutation_id"]
                or row["mutation_observation_id"] != row["durable_observation_id"]
                or row["mutation_content_version_id"] != row["durable_content_version_id"]
                or row["mutation_link_id"] != row["durable_link_id"]
            )
            if row["durable_intent_id"] is not None and row["mutation_id"] is not None:
                payload = json.loads(row["payload_json"])
                incompatible = incompatible or (
                    row["mutation_hash"] != row["durable_input_hash"]
                    or row["mutation_text"] != payload.get("normalized_text")
                    or row["mutation_normalizer_version"] != payload.get("normalizer_version")
                )
            if incompatible:
                findings.append(ReconciliationFinding("receipt_mutation_incompatibility", "consumer_receipt", str(row["receipt_id"]), "receipt, intent and protected mutation disagree"))
        unresolved_watermarks = conn.execute(
            select(processing_watermark.c.id)
            .where(processing_watermark.c.unresolved_gap.is_(True))
        ).scalars()
        for watermark_id in unresolved_watermarks:
            findings.append(ReconciliationFinding("unresolved_checkpoint_gap", "processing_watermark", str(watermark_id), "watermark is partial with unresolved work"))
        covered_watermarks = conn.execute(select(processing_watermark).where(processing_watermark.c.coverage_state == "covered")).mappings()
        for watermark in covered_watermarks:
            unresolved, _ = _scope_resolution(
                conn,
                source_id=watermark["source_id"],
                entry_point_id=watermark["entry_point_id"],
                mode=watermark["mode"],
                stage_key=watermark["stage_key"],
            )
            if unresolved:
                findings.append(ReconciliationFinding("stale_covered_watermark", "processing_watermark", str(watermark["id"]), "covered watermark has pending, failed, unresolved or missing-intent work"))
        acked_rows = conn.execute(
            select(
                processing_intent.c.id.label("intent_id"),
                processing_intent.c.completed_at,
                intent_observation.c.source_id,
                intent_observation.c.entry_point_id,
                intent_observation.c.mode,
                intent_observation.c.intent_id,
                intent_observation.c.stage_key,
                observation.c.observed_at.label("observation_observed_at"),
            )
            .select_from(
                processing_intent
                .join(consumer_receipt, processing_intent.c.id == consumer_receipt.c.intent_id)
                .join(outbox_message, processing_intent.c.id == outbox_message.c.intent_id)
                .join(intent_observation, processing_intent.c.id == intent_observation.c.intent_id)
                .join(observation, intent_observation.c.observation_id == observation.c.id)
            )
            .where(
                processing_intent.c.intent_state == "succeeded",
                outbox_message.c.delivery_state == "acked",
            )
        ).mappings()
        for row in acked_rows:
            watermark = conn.execute(
                select(processing_watermark).where(
                    processing_watermark.c.source_id == row["source_id"],
                    processing_watermark.c.entry_point_id == row["entry_point_id"],
                    processing_watermark.c.mode == row["mode"],
                    processing_watermark.c.stage_key == row["stage_key"],
                )
            ).mappings().first()
            if (
                watermark is None
                or watermark["last_observation_at"] is None
                or row["observation_observed_at"] > watermark["last_observation_at"]
            ):
                findings.append(ReconciliationFinding("ack_without_watermark", "processing_intent", str(row["intent_id"]), "ACK and receipt are durable but watermark is absent or stale"))
        for finding in findings:
            _issue(conn, finding)
    return tuple(findings)
