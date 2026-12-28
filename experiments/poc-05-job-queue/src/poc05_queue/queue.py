from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable
from uuid import UUID, uuid4

from sqlalchemy import and_, case, exists, func, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection, Engine

from .schema import (
    checkpoint_item,
    checkpoint_scope,
    consumer_receipt,
    execution,
    execution_lease,
    failure_record,
    intent_bridge,
    job_association,
    lease_scope,
    logical_job,
    protected_mutation,
    protected_state,
    reconciliation_issue,
)


class QueueError(RuntimeError):
    pass


class IncompatiblePayloadError(QueueError):
    pass


class StaleLeaseError(QueueError):
    pass


class InvalidEnvelopeError(QueueError):
    pass


class CancellationError(QueueError):
    pass


class MissingReceiptError(QueueError):
    pass


class InvalidLeaseDurationError(QueueError):
    pass


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _hash(value: str | bytes) -> str:
    raw = value if isinstance(value, bytes) else value.encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _bounded_key(namespace: str, value: Any) -> str:
    return f"{namespace}:{_hash(_canonical(value))}"


@dataclass(frozen=True)
class CheckpointScope:
    source_key: str
    entry_point_key: str
    mode: str
    stage_key: str


@dataclass(frozen=True)
class JobSpec:
    job_type: str
    source_key: str
    entry_point_key: str
    mode: str
    stable_item_key: str
    content_hash: str
    stage_key: str
    processor_version: str
    normalizer_version: str
    resource_scope_key: str
    immutable_input: str
    provenance: dict[str, Any]
    disposition_rank: int = 0
    priority: int = 0

    @property
    def input_hash(self) -> str:
        return _hash(self.immutable_input)

    @property
    def logical_key(self) -> str:
        # Entry point and mode are association provenance, not content identity.
        # The digest keeps arbitrarily long stable item keys bounded.
        return _bounded_key(
            "poc05:logical-execution:v1",
            {
                "source_key": self.source_key,
                "stable_item_key": self.stable_item_key,
                "content_hash": self.content_hash,
                "stage_key": self.stage_key,
                "processor_version": self.processor_version,
                "normalizer_version": self.normalizer_version,
            },
        )

    @property
    def association_key(self) -> str:
        return _bounded_key(
            "poc05:association:v2",
            {"provenance": self.provenance, "resource_scope_key": self.resource_scope_key},
        )

    @property
    def payload_json(self) -> str:
        return _canonical(
            {
                "content_hash": self.content_hash,
                "immutable_input": self.immutable_input,
                "job_type": self.job_type,
                "normalizer_version": self.normalizer_version,
                "processor_version": self.processor_version,
                "stage_key": self.stage_key,
            }
        )

    @property
    def checkpoint_scope(self) -> CheckpointScope:
        return CheckpointScope(self.source_key, self.entry_point_key, self.mode, self.stage_key)


@dataclass(frozen=True)
class Claim:
    job_id: UUID
    association_id: UUID
    execution_id: UUID
    lease_id: UUID
    logical_key: str
    attempt_no: int
    owner_id: str
    resource_scope_key: str
    fencing_token: int
    input_hash: str
    processor_version: str
    normalizer_version: str
    provenance_json: str
    checkpoint_scope: CheckpointScope


@dataclass(frozen=True)
class ConsumerEnvelope:
    logical_key: str
    actual_immutable_input: str
    protected_value: dict[str, Any]
    processor_version: str
    normalizer_version: str
    provenance: dict[str, Any]


@dataclass(frozen=True)
class ConsumeResult:
    disposition: str
    receipt_id: UUID
    mutation_id: UUID
    acknowledged_outbox: bool


@dataclass(frozen=True)
class ReconciliationFinding:
    issue_kind: str
    entity_key: str
    detail: str


FaultHook = Callable[[str], None]


def _db_now(conn: Connection) -> datetime:
    # PostgreSQL ``now()`` is transaction-start time.  Lease ownership must
    # use a fresh wall-clock value after row locks have been acquired, so a
    # transaction waiting on a lock cannot resurrect an expired owner.
    return conn.execute(select(func.clock_timestamp())).scalar_one()


def _scope_values(scope: CheckpointScope) -> dict[str, Any]:
    return {
        "source_key": scope.source_key,
        "entry_point_key": scope.entry_point_key,
        "mode": scope.mode,
        "stage_key": scope.stage_key,
    }


def _durable_provenance(row: Any) -> dict[str, Any]:
    return {
        "source_key": row["source_key"],
        "entry_point_key": row["entry_point_key"],
        "mode": row["mode"],
        "stable_item_key": row["stable_item_key"],
        "stage_key": row["stage_key"],
        "content_hash": row["content_hash"],
    }


def _validate_lease_duration(seconds: int) -> None:
    if seconds <= 0:
        raise InvalidLeaseDurationError("lease duration must be positive")


def _ensure_checkpoint_scope(conn: Connection, scope: CheckpointScope, timestamp: datetime) -> UUID:
    conn.execute(
        pg_insert(checkpoint_scope)
        .values(
            id=uuid4(),
            **_scope_values(scope),
            collection_checkpoint=None,
            collection_checkpoint_rank=None,
            processing_watermark=None,
            processing_watermark_rank=None,
            coverage_state="unknown",
            unresolved_gap=True,
            record_version=0,
            updated_at=timestamp,
        )
        .on_conflict_do_nothing(
            index_elements=["source_key", "entry_point_key", "mode", "stage_key"]
        )
    )
    return conn.execute(
        select(checkpoint_scope.c.id).where(
            checkpoint_scope.c.source_key == scope.source_key,
            checkpoint_scope.c.entry_point_key == scope.entry_point_key,
            checkpoint_scope.c.mode == scope.mode,
            checkpoint_scope.c.stage_key == scope.stage_key,
        )
    ).scalar_one()


def _job_matches(row: Any, spec: JobSpec) -> bool:
    return all(
        [
            row["job_type"] == spec.job_type,
            row["stable_item_key"] == spec.stable_item_key,
            row["content_hash"] == spec.content_hash,
            row["stage_key"] == spec.stage_key,
            row["processor_version"] == spec.processor_version,
            row["normalizer_version"] == spec.normalizer_version,
            row["source_key"] == spec.source_key,
            row["input_hash"] == spec.input_hash,
        ]
    )


def _ensure_association(
    conn: Connection,
    row: Any,
    spec: JobSpec,
    timestamp: datetime,
    *,
    terminal_receipt_available: bool = False,
) -> Any:
    association_values = {
        "id": uuid4(),
        "job_id": row["id"],
        "association_key": spec.association_key,
        "source_key": spec.source_key,
        "entry_point_key": spec.entry_point_key,
        "mode": spec.mode,
        "stage_key": spec.stage_key,
        "stable_item_key": spec.stable_item_key,
        "resource_scope_key": spec.resource_scope_key,
        "disposition_rank": spec.disposition_rank,
        "provenance_json": _canonical(spec.provenance),
        "association_state": (
            "succeeded"
            if row["state"] in {"succeeded", "watermark_pending"}
            and terminal_receipt_available
            else "pending"
        ),
        "created_at": timestamp,
    }
    conn.execute(
        pg_insert(job_association)
        .values(association_values)
        .on_conflict_do_nothing(index_elements=["job_id", "association_key"])
    )
    association = conn.execute(
        select(job_association)
        .where(
            job_association.c.job_id == row["id"],
            job_association.c.association_key == spec.association_key,
        )
        .with_for_update()
    ).mappings().one()
    if (
        association["source_key"] != spec.source_key
        or association["entry_point_key"] != spec.entry_point_key
        or association["mode"] != spec.mode
        or association["stage_key"] != spec.stage_key
        or association["stable_item_key"] != spec.stable_item_key
        or association["resource_scope_key"] != spec.resource_scope_key
        or association["provenance_json"] != _canonical(spec.provenance)
    ):
        raise IncompatiblePayloadError("association key reused with incompatible provenance")
    if spec.disposition_rank > association["disposition_rank"]:
        conn.execute(
            update(job_association)
            .where(job_association.c.id == association["id"])
            .values(disposition_rank=spec.disposition_rank)
        )
        association = dict(association)
        association["disposition_rank"] = spec.disposition_rank
    if (
        row["state"] in {"succeeded", "watermark_pending"}
        and terminal_receipt_available
        and association["association_state"] == "pending"
    ):
        conn.execute(
            update(job_association)
            .where(job_association.c.id == association["id"])
            .values(association_state="succeeded")
        )
        association = dict(association)
        association["association_state"] = "succeeded"
    return association


def _sync_checkpoint_item_for_association(
    conn: Connection,
    association: Any,
    job_row: Any,
    timestamp: datetime,
    *,
    terminal_receipt_available: bool | None = None,
) -> None:
    scope = CheckpointScope(
        association["source_key"],
        association["entry_point_key"],
        association["mode"],
        association["stage_key"],
    )
    scope_id = _ensure_checkpoint_scope(conn, scope, timestamp)
    scope_row = conn.execute(
        select(checkpoint_scope).where(checkpoint_scope.c.id == scope_id).with_for_update()
    ).mappings().one()
    existing = conn.execute(
        select(checkpoint_item)
        .where(
            checkpoint_item.c.checkpoint_scope_id == scope_id,
            checkpoint_item.c.stable_item_key == association["stable_item_key"],
        )
        .with_for_update()
    ).mappings().first()
    terminal_success = association["association_state"] == "succeeded" or (
        job_row["state"] == "succeeded"
        and (
            terminal_receipt_available
            if terminal_receipt_available is not None
            else True
        )
    )
    if existing is None:
        conn.execute(
            checkpoint_item.insert().values(
                id=uuid4(),
                checkpoint_scope_id=scope_id,
                stable_item_key=association["stable_item_key"],
                disposition="succeeded" if terminal_success else "pending",
                unresolved_gap=not terminal_success,
                disposition_rank=association["disposition_rank"],
                latest_job_id=job_row["id"],
                latest_execution_id=None,
                updated_at=timestamp,
            )
        )
        if not terminal_success:
            conn.execute(
                update(checkpoint_scope)
                .where(checkpoint_scope.c.id == scope_row["id"])
                .values(coverage_state="partial", unresolved_gap=True, updated_at=timestamp)
            )
    elif association["disposition_rank"] > existing["disposition_rank"]:
        conn.execute(
            update(checkpoint_item)
            .where(checkpoint_item.c.id == existing["id"])
            .values(
                disposition="succeeded" if terminal_success else "pending",
                unresolved_gap=not terminal_success,
                disposition_rank=association["disposition_rank"],
                latest_job_id=job_row["id"],
                latest_execution_id=None,
                updated_at=timestamp,
            )
        )
        if not terminal_success:
            conn.execute(
                update(checkpoint_scope)
                .where(checkpoint_scope.c.id == scope_row["id"])
                .values(coverage_state="partial", unresolved_gap=True, updated_at=timestamp)
            )
    elif (
        association["disposition_rank"] == existing["disposition_rank"]
        and existing["disposition"] != "succeeded"
        and not terminal_success
    ):
        # Same-rank replay is not allowed to manufacture a new pending gap;
        # it remains the existing latest disposition.
        return
    elif (
        association["disposition_rank"] == existing["disposition_rank"]
        and existing["disposition"] != "succeeded"
        and terminal_success
    ):
        # A receipt-backed terminal job may close the same-rank pending item;
        # this is the only direction in which an equal-rank replay changes
        # coverage.
        conn.execute(
            update(checkpoint_item)
            .where(checkpoint_item.c.id == existing["id"])
            .values(
                disposition="succeeded",
                unresolved_gap=False,
                latest_job_id=job_row["id"],
                latest_execution_id=None,
                updated_at=timestamp,
            )
        )
    if terminal_success and existing is not None and existing["disposition"] == "succeeded":
        conn.execute(
            update(checkpoint_scope)
            .where(checkpoint_scope.c.id == scope_row["id"])
            .values(updated_at=timestamp)
        )


def _poc04_logical_key(conn: Connection, intent_id: UUID) -> str | None:
    if not conn.dialect.has_table(conn, "poc04_processing_intent"):
        return None
    return conn.execute(
        text("SELECT logical_execution_key FROM poc04_processing_intent WHERE id = :id"),
        {"id": intent_id},
    ).scalar_one_or_none()


def _enqueue(
    conn: Connection,
    spec: JobSpec,
    *,
    poc04_intent_id: UUID | None = None,
    poc04_outbox_id: UUID | None = None,
) -> tuple[UUID, bool]:
    timestamp = _db_now(conn)
    values = {
        "id": uuid4(),
        "logical_key": spec.logical_key,
        "job_type": spec.job_type,
        "stable_item_key": spec.stable_item_key,
        "content_hash": spec.content_hash,
        "stage_key": spec.stage_key,
        "processor_version": spec.processor_version,
        "normalizer_version": spec.normalizer_version,
        "source_key": spec.source_key,
        "entry_point_key": spec.entry_point_key,
        "mode": spec.mode,
        "resource_scope_key": spec.resource_scope_key,
        "payload_json": spec.payload_json,
        "input_hash": spec.input_hash,
        "disposition_rank": spec.disposition_rank,
        "state": "queued",
        "priority": spec.priority,
        "attempt_count": 0,
        "next_attempt_at": timestamp,
        "cancellation_requested": False,
        "unresolved_gap": True,
        "last_error_code": None,
        "last_error_detail": None,
        "created_at": timestamp,
        "updated_at": timestamp,
        "completed_at": None,
    }
    result = conn.execute(
        pg_insert(logical_job)
        .values(values)
        .on_conflict_do_nothing(index_elements=["logical_key"])
        .returning(logical_job.c.id)
    )
    inserted_id = result.scalar_one_or_none()
    row = conn.execute(
        select(logical_job).where(logical_job.c.logical_key == spec.logical_key).with_for_update()
    ).mappings().one()
    if not _job_matches(row, spec):
        raise IncompatiblePayloadError("logical key reused with incompatible immutable job payload")
    terminal_receipt_available = False
    if row["state"] in {"succeeded", "watermark_pending"}:
        terminal_receipt_available = _compatible_receipt(conn, row["id"], row) is not None
    association = _ensure_association(
        conn,
        row,
        spec,
        timestamp,
        terminal_receipt_available=terminal_receipt_available,
    )
    if row["primary_association_id"] is None:
        conn.execute(
            update(logical_job)
            .where(logical_job.c.id == row["id"])
            .values(primary_association_id=association["id"])
        )
    conn.execute(
        pg_insert(lease_scope)
        .values(
            id=uuid4(),
            resource_scope_key=spec.resource_scope_key,
            current_execution_id=None,
            current_owner_id=None,
            fencing_token=0,
            lease_expires_at=None,
            record_version=0,
            updated_at=timestamp,
        )
        .on_conflict_do_nothing(index_elements=["resource_scope_key"])
    )
    _sync_checkpoint_item_for_association(
        conn,
        association,
        row,
        timestamp,
        terminal_receipt_available=terminal_receipt_available,
    )
    if poc04_intent_id is not None:
        poc04_key = _poc04_logical_key(conn, poc04_intent_id)
        mapping_key = _bounded_key(
            "poc05:poc04-map:v1",
            {
                "poc05_logical_key": spec.logical_key,
                "poc05_association_key": spec.association_key,
                "poc04_intent_id": str(poc04_intent_id),
                "poc04_logical_execution_key": poc04_key,
            },
        )
        conn.execute(
            pg_insert(intent_bridge)
            .values(
                id=uuid4(),
                job_id=row["id"],
                association_id=association["id"],
                poc04_intent_id=poc04_intent_id,
                poc04_outbox_id=poc04_outbox_id,
                poc04_logical_execution_key=poc04_key,
                mapping_key=mapping_key,
                association_provenance_json=_canonical(spec.provenance),
                bridge_state="linked",
                created_at=timestamp,
            )
            .on_conflict_do_nothing(index_elements=["association_id"])
        )
        bridge = conn.execute(
            select(intent_bridge).where(intent_bridge.c.association_id == association["id"])
        ).mappings().one()
        if bridge["poc04_intent_id"] != poc04_intent_id or bridge["mapping_key"] != mapping_key:
            raise IncompatiblePayloadError("job bridge reused with an incompatible POC-04 intent")
    if terminal_receipt_available:
        _resolve_terminal_association(conn, row, association, timestamp)
    return row["id"], inserted_id is not None


def enqueue_job(
    engine: Engine | Connection,
    spec: JobSpec,
    *,
    poc04_intent_id: UUID | None = None,
    poc04_outbox_id: UUID | None = None,
) -> tuple[UUID, bool]:
    """Idempotently enqueue a job.

    Passing a Connection keeps the enqueue in the caller-owned transaction;
    passing an Engine opens and commits the small transaction here.
    """
    if isinstance(engine, Connection):
        return _enqueue(
            engine,
            spec,
            poc04_intent_id=poc04_intent_id,
            poc04_outbox_id=poc04_outbox_id,
        )
    with engine.begin() as conn:
        return _enqueue(
            conn,
            spec,
            poc04_intent_id=poc04_intent_id,
            poc04_outbox_id=poc04_outbox_id,
        )


def _expire_leases(conn: Connection) -> int:
    """Reclaim in canonical order: job -> scope -> execution -> lease."""
    candidates = conn.execute(
        select(execution_lease.c.id.label("lease_id"), execution_lease.c.execution_id)
        .select_from(execution_lease.join(execution, execution_lease.c.execution_id == execution.c.id))
        .where(execution_lease.c.lease_state == "active")
        .order_by(execution.c.job_id, execution_lease.c.id)
    ).mappings().all()
    reclaimed = 0
    for candidate in candidates:
        execution_row = conn.execute(
            select(execution).where(execution.c.id == candidate["execution_id"])
        ).mappings().first()
        if execution_row is None:
            continue
        job = conn.execute(
            select(logical_job).where(logical_job.c.id == execution_row["job_id"]).with_for_update()
        ).mappings().one()
        scope = conn.execute(
            select(lease_scope)
            .where(lease_scope.c.resource_scope_key == execution_row["resource_scope_key"])
            .with_for_update()
        ).mappings().one()
        exe = conn.execute(
            select(execution).where(execution.c.id == execution_row["id"]).with_for_update()
        ).mappings().one()
        lease = conn.execute(
            select(execution_lease)
            .where(
                execution_lease.c.id == candidate["lease_id"],
                execution_lease.c.execution_id == exe["id"],
                execution_lease.c.lease_state == "active",
            )
            .with_for_update()
        ).mappings().first()
        now = _db_now(conn)
        if lease is None or lease["expires_at"] > now or scope["lease_expires_at"] is None or scope["lease_expires_at"] > now:
            continue
        conn.execute(
            update(execution_lease)
            .where(execution_lease.c.id == lease["id"])
            .values(lease_state="expired", released_at=now)
        )
        conn.execute(
            update(execution)
            .where(execution.c.id == exe["id"], execution.c.state.in_(["leased", "running"]))
            .values(state="stale", finished_at=now, last_error_code="LeaseExpired")
        )
        if job["state"] in {"running", "watermark_pending"}:
            conn.execute(
                update(logical_job)
                .where(logical_job.c.id == job["id"])
                .values(
                    state="cancelled" if job["cancellation_requested"] else "retry_waiting",
                    next_attempt_at=now,
                    updated_at=now,
                )
            )
        if scope["current_execution_id"] == exe["id"] and scope["fencing_token"] == lease["fencing_token"]:
            conn.execute(
                update(lease_scope)
                .where(lease_scope.c.id == scope["id"])
                .values(
                    current_execution_id=None,
                    current_owner_id=None,
                    lease_expires_at=None,
                    record_version=scope["record_version"] + 1,
                    updated_at=now,
                )
            )
        reclaimed += 1
    return reclaimed


def recover_expired(engine: Engine) -> int:
    with engine.begin() as conn:
        return _expire_leases(conn)


def _claim_row(conn: Connection, row: Any, owner_id: str, lease_seconds: int) -> Claim:
    scope = conn.execute(
        select(lease_scope).where(lease_scope.c.resource_scope_key == row["resource_scope_key"]).with_for_update()
    ).mappings().one()
    timestamp = _db_now(conn)
    if scope["current_execution_id"] is not None and scope["lease_expires_at"] is not None and scope["lease_expires_at"] > timestamp:
        raise QueueError("protected resource is currently leased")
    token = int(scope["fencing_token"]) + 1
    attempt_no = int(row["attempt_count"]) + 1
    execution_id = uuid4()
    lease_id = uuid4()
    expires = timestamp + timedelta(seconds=lease_seconds)
    conn.execute(
        execution.insert().values(
            id=execution_id,
            job_id=row["id"],
            execution_key=row["logical_key"],
            attempt_no=attempt_no,
            owner_id=owner_id,
            resource_scope_key=row["resource_scope_key"],
            fencing_token=token,
            state="leased",
            created_at=timestamp,
            started_at=timestamp,
            finished_at=None,
            last_error_code=None,
            last_error_detail=None,
        )
    )
    conn.execute(
        execution_lease.insert().values(
            id=lease_id,
            execution_id=execution_id,
            lease_scope_id=scope["id"],
            owner_id=owner_id,
            fencing_token=token,
            lease_state="active",
            acquired_at=timestamp,
            expires_at=expires,
            last_heartbeat_at=timestamp,
            released_at=None,
        )
    )
    conn.execute(
        update(lease_scope)
        .where(lease_scope.c.id == scope["id"])
        .values(
            current_execution_id=execution_id,
            current_owner_id=owner_id,
            fencing_token=token,
            lease_expires_at=expires,
            record_version=lease_scope.c.record_version + 1,
            updated_at=timestamp,
        )
    )
    conn.execute(
        update(logical_job)
        .where(logical_job.c.id == row["id"])
        .values(
            state="running",
            attempt_count=attempt_no,
            updated_at=timestamp,
            unresolved_gap=True,
        )
    )
    association = conn.execute(
        select(job_association).where(job_association.c.id == row["primary_association_id"])
    ).mappings().one()
    scope_row = conn.execute(
        select(checkpoint_scope).where(
            checkpoint_scope.c.source_key == row["source_key"],
            checkpoint_scope.c.entry_point_key == row["entry_point_key"],
            checkpoint_scope.c.mode == row["mode"],
            checkpoint_scope.c.stage_key == row["stage_key"],
        ).with_for_update()
    ).mappings().one()
    item = conn.execute(
        select(checkpoint_item)
        .where(
            checkpoint_item.c.checkpoint_scope_id == scope_row["id"],
            checkpoint_item.c.stable_item_key == row["stable_item_key"],
        )
        .with_for_update()
    ).mappings().first()
    if item is not None and item["disposition_rank"] <= row["disposition_rank"]:
        conn.execute(
            update(checkpoint_item)
            .where(checkpoint_item.c.id == item["id"])
            .values(latest_execution_id=execution_id, updated_at=timestamp)
        )
    return Claim(
        job_id=row["id"],
        association_id=row["primary_association_id"],
        execution_id=execution_id,
        lease_id=lease_id,
        logical_key=row["logical_key"],
        attempt_no=attempt_no,
        owner_id=owner_id,
        resource_scope_key=row["resource_scope_key"],
        fencing_token=token,
        input_hash=row["input_hash"],
        processor_version=row["processor_version"],
        normalizer_version=row["normalizer_version"],
        provenance_json=association["provenance_json"],
        checkpoint_scope=CheckpointScope(
            association["source_key"],
            association["entry_point_key"],
            association["mode"],
            association["stage_key"],
        ),
    )


def claim_one(engine: Engine, owner_id: str, *, lease_seconds: int = 30) -> Claim | None:
    _validate_lease_duration(lease_seconds)
    with engine.begin() as conn:
        _expire_leases(conn)
        timestamp = _db_now(conn)
        candidates = conn.execute(
            select(logical_job.c.id)
            .where(
                logical_job.c.state.in_(["queued", "retry_waiting", "watermark_pending"]),
                logical_job.c.next_attempt_at <= timestamp,
                logical_job.c.cancellation_requested.is_(False),
            )
            .order_by(
                case(
                    (logical_job.c.state == "queued", 0),
                    (logical_job.c.state == "retry_waiting", 1),
                    else_=2,
                ),
                logical_job.c.priority.desc(),
                logical_job.c.created_at,
                logical_job.c.id,
            )
            .limit(100)
        ).scalars().all()
        for job_id in candidates:
            # Canonical order starts with logical_job, then lease_scope.
            row = conn.execute(
                select(logical_job).where(logical_job.c.id == job_id).with_for_update(skip_locked=True)
            ).mappings().first()
            if row is None or row["state"] not in {"queued", "retry_waiting", "watermark_pending"}:
                continue
            timestamp = _db_now(conn)
            if row["cancellation_requested"] or row["next_attempt_at"] > timestamp:
                continue
            scope = conn.execute(
                select(lease_scope)
                .where(lease_scope.c.resource_scope_key == row["resource_scope_key"])
                .with_for_update()
            ).mappings().one()
            timestamp = _db_now(conn)
            if scope["current_execution_id"] is not None and scope["lease_expires_at"] is not None and scope["lease_expires_at"] > timestamp:
                continue
            return _claim_row(conn, row, owner_id, lease_seconds)
        return None


def _guard(conn: Connection, claim: Claim, *, allow_watermark_pending: bool = True) -> tuple[Any, Any, Any]:
    # Canonical order: logical_job -> lease_scope -> execution -> lease.
    job = conn.execute(
        select(logical_job).where(logical_job.c.id == claim.job_id).with_for_update()
    ).mappings().first()
    if job is None:
        raise StaleLeaseError("durable job is missing")
    if (
        job["logical_key"] != claim.logical_key
        or job["resource_scope_key"] != claim.resource_scope_key
        or job["input_hash"] != claim.input_hash
        or job["processor_version"] != claim.processor_version
        or job["normalizer_version"] != claim.normalizer_version
    ):
        raise StaleLeaseError("claim does not match durable logical job")
    association = conn.execute(
        select(job_association)
        .where(job_association.c.id == claim.association_id, job_association.c.job_id == claim.job_id)
        .with_for_update()
    ).mappings().first()
    if association is None or association["provenance_json"] != claim.provenance_json:
        raise StaleLeaseError("claim association provenance does not match durable association")
    if (
        claim.checkpoint_scope
        != CheckpointScope(
            association["source_key"],
            association["entry_point_key"],
            association["mode"],
            association["stage_key"],
        )
    ):
        raise StaleLeaseError("claim checkpoint scope does not match durable association")
    scope = conn.execute(
        select(lease_scope).where(lease_scope.c.resource_scope_key == job["resource_scope_key"]).with_for_update()
    ).mappings().first()
    exe = conn.execute(
        select(execution).where(execution.c.id == claim.execution_id).with_for_update()
    ).mappings().first()
    lease = conn.execute(
        select(execution_lease).where(execution_lease.c.id == claim.lease_id).with_for_update()
    ).mappings().first()
    now = _db_now(conn)
    if lease is None or scope is None or exe is None:
        raise StaleLeaseError("durable execution/lease is missing")
    expected_provenance = association["provenance_json"]
    if claim.provenance_json != expected_provenance:
        raise StaleLeaseError("claim provenance is not a durable representation")
    if (
        association["source_key"] != job["source_key"]
        or association["stable_item_key"] != job["stable_item_key"]
        or association["stage_key"] != job["stage_key"]
        or association["resource_scope_key"] != job["resource_scope_key"]
    ):
        raise StaleLeaseError("association provenance is incompatible with durable job identity")
    if (
        scope["current_execution_id"] != claim.execution_id
        or scope["current_owner_id"] != claim.owner_id
        or scope["fencing_token"] != claim.fencing_token
        or exe["job_id"] != job["id"]
        or exe["execution_key"] != job["logical_key"]
        or exe["attempt_no"] != claim.attempt_no
        or exe["owner_id"] != claim.owner_id
        or exe["resource_scope_key"] != job["resource_scope_key"]
        or exe["fencing_token"] != claim.fencing_token
        or lease["execution_id"] != exe["id"]
        or lease["lease_scope_id"] != scope["id"]
        or lease["owner_id"] != claim.owner_id
        or lease["fencing_token"] != claim.fencing_token
        or lease["lease_state"] != "active"
    ):
        raise StaleLeaseError("job/execution/lease/scope ownership relation is inconsistent")
    if (
        scope["lease_expires_at"] is None
        or lease["expires_at"] <= now
        or scope["lease_expires_at"] <= now
    ):
        raise StaleLeaseError("lease or scope has expired according to PostgreSQL time")
    if job["cancellation_requested"] or job["state"] == "cancelled":
        raise CancellationError("job cancellation was requested")
    allowed = {"leased", "running"}
    if allow_watermark_pending:
        allowed.add("watermark_pending")
    if exe["state"] not in allowed:
        raise StaleLeaseError(f"execution is not mutable in state {exe['state']}")
    return scope, job, exe


def heartbeat(engine: Engine, claim: Claim, *, lease_seconds: int = 30) -> datetime:
    _validate_lease_duration(lease_seconds)
    with engine.begin() as conn:
        _guard(conn, claim, allow_watermark_pending=False)
        timestamp = _db_now(conn)
        expires = timestamp + timedelta(seconds=lease_seconds)
        conn.execute(
            update(execution_lease)
            .where(execution_lease.c.id == claim.lease_id)
            .values(last_heartbeat_at=timestamp, expires_at=expires)
        )
        conn.execute(
            update(lease_scope)
            .where(lease_scope.c.resource_scope_key == claim.resource_scope_key)
            .values(lease_expires_at=expires, record_version=lease_scope.c.record_version + 1, updated_at=timestamp)
        )
        conn.execute(
            update(execution)
            .where(execution.c.id == claim.execution_id, execution.c.state == "leased")
            .values(state="running")
        )
        return expires


def _release(conn: Connection, claim: Claim, timestamp: datetime, state: str) -> None:
    conn.execute(
        update(execution_lease)
        .where(execution_lease.c.id == claim.lease_id, execution_lease.c.lease_state == "active")
        .values(lease_state="released", released_at=timestamp)
    )
    conn.execute(
        update(lease_scope)
        .where(
            lease_scope.c.resource_scope_key == claim.resource_scope_key,
            lease_scope.c.current_execution_id == claim.execution_id,
            lease_scope.c.fencing_token == claim.fencing_token,
        )
        .values(
            current_execution_id=None,
            current_owner_id=None,
            lease_expires_at=None,
            record_version=lease_scope.c.record_version + 1,
            updated_at=timestamp,
        )
    )
    conn.execute(
        update(execution)
        .where(execution.c.id == claim.execution_id)
        .values(state=state, finished_at=timestamp)
    )


def _validate_bridges(
    conn: Connection,
    claim: Claim | None,
    job: Any,
    *,
    association_id: UUID | None = None,
) -> list[Any]:
    job_id = claim.job_id if claim is not None else job["id"]
    bridges = conn.execute(
        select(
            intent_bridge,
            job_association.c.association_key.label("association_key"),
            job_association.c.provenance_json.label("provenance_json"),
            job_association.c.stage_key.label("association_stage_key"),
        )
        .select_from(intent_bridge.join(job_association, intent_bridge.c.association_id == job_association.c.id))
        .where(intent_bridge.c.job_id == job_id)
        .where(
            intent_bridge.c.association_id == association_id
            if association_id is not None
            else text("TRUE")
        )
        .order_by(intent_bridge.c.association_id)
        .with_for_update()
    ).mappings().all()
    if not bridges:
        return []
    if (
        not conn.dialect.has_table(conn, "poc04_processing_intent")
        or not conn.dialect.has_table(conn, "poc04_outbox_message")
    ):
        raise InvalidEnvelopeError("POC-04 durable intent/outbox tables are unavailable")
    for bridge in bridges:
        if bridge["bridge_state"] == "inconsistent" or bridge["poc04_outbox_id"] is None:
            raise InvalidEnvelopeError("POC-04 bridge has an invalid durable state")
        intent = conn.execute(
            text(
                "SELECT id, logical_execution_key, input_hash, stage_key, source_id, "
                "entry_point_id, mode, stable_item_key, processor_version "
                "FROM poc04_processing_intent WHERE id = :id FOR UPDATE"
            ),
            {"id": bridge["poc04_intent_id"]},
        ).mappings().first()
        outbox = conn.execute(
            text("SELECT id, intent_id, delivery_state FROM poc04_outbox_message WHERE id = :id FOR UPDATE"),
            {"id": bridge["poc04_outbox_id"]},
        ).mappings().first()
        if intent is None or outbox is None or outbox["intent_id"] != intent["id"]:
            raise InvalidEnvelopeError("POC-04 intent/outbox bridge identity is inconsistent")
        association_provenance = json.loads(bridge["provenance_json"])
        if (
            intent["input_hash"] != job["input_hash"]
            or intent["stage_key"] != bridge["association_stage_key"]
            or intent["processor_version"] != job["processor_version"]
            or bridge["poc04_logical_execution_key"] != intent["logical_execution_key"]
            or bridge["association_provenance_json"] != bridge["provenance_json"]
            or association_provenance.get("source_key") != str(intent["source_id"])
            or association_provenance.get("stable_item_key") != intent["stable_item_key"]
            or association_provenance.get("stage_key") != intent["stage_key"]
        ):
            raise InvalidEnvelopeError("POC-04 bridge logical identity or provenance is incompatible")
        collection_run_id = association_provenance.get("collection_run_id")
        if collection_run_id is not None and conn.dialect.has_table(conn, "poc04_intent_observation"):
            observation_association = conn.execute(
                text(
                    "SELECT 1 FROM poc04_intent_observation "
                    "WHERE intent_id = :intent_id "
                    "AND source_id = :source_id "
                    "AND entry_point_id = :entry_point_id "
                    "AND collection_run_id = :collection_run_id "
                    "AND mode = :mode "
                    "AND stage_key = :stage_key "
                    "AND stable_item_key = :stable_item_key "
                    "LIMIT 1"
                ),
                {
                    "intent_id": intent["id"],
                    "source_id": association_provenance["source_key"],
                    "entry_point_id": association_provenance["entry_point_key"],
                    "collection_run_id": collection_run_id,
                    "mode": association_provenance["mode"],
                    "stage_key": intent["stage_key"],
                    "stable_item_key": intent["stable_item_key"],
                },
            ).scalar_one_or_none()
            if observation_association is None:
                raise InvalidEnvelopeError("POC-04 bridge has no matching durable observation association")
        elif (
            association_provenance.get("entry_point_key") != str(intent["entry_point_id"])
            or association_provenance.get("mode") != intent["mode"]
        ):
            raise InvalidEnvelopeError("POC-04 bridge lacks durable association provenance")
        expected_mapping = _bounded_key(
            "poc05:poc04-map:v1",
            {
                "poc05_logical_key": job["logical_key"],
                "poc05_association_key": bridge["association_key"],
                "poc04_intent_id": str(intent["id"]),
                "poc04_logical_execution_key": intent["logical_execution_key"],
            },
        )
        if bridge["mapping_key"] != expected_mapping:
            raise InvalidEnvelopeError("POC-04 bridge mapping key is incompatible")
    return bridges


def _lock_checkpoint_for_claim(conn: Connection, claim: Claim, job: Any) -> tuple[Any, Any]:
    scope = conn.execute(
        select(checkpoint_scope)
        .where(
            checkpoint_scope.c.source_key == claim.checkpoint_scope.source_key,
            checkpoint_scope.c.entry_point_key == claim.checkpoint_scope.entry_point_key,
            checkpoint_scope.c.mode == claim.checkpoint_scope.mode,
            checkpoint_scope.c.stage_key == claim.checkpoint_scope.stage_key,
        )
        .with_for_update()
    ).mappings().first()
    if scope is None:
        raise QueueError("checkpoint scope is missing for durable association")
    item = conn.execute(
        select(checkpoint_item)
        .where(
            checkpoint_item.c.checkpoint_scope_id == scope["id"],
            checkpoint_item.c.stable_item_key == job["stable_item_key"],
        )
        .with_for_update()
    ).mappings().first()
    if item is None:
        raise QueueError("checkpoint item is missing for durable association")
    return scope, item


def _mark_all_associations_succeeded(conn: Connection, claim: Claim, job: Any, timestamp: datetime) -> None:
    associations = conn.execute(
        select(job_association)
        .where(job_association.c.job_id == claim.job_id)
        .order_by(job_association.c.id)
        .with_for_update()
    ).mappings().all()
    for association in associations:
        # Keep the in-memory row in step with the durable update.  The
        # checkpoint synchronizer intentionally uses the association state as
        # its terminal-disposition input; passing the pre-update row here would
        # resurrect a pending checkpoint item on the same transaction.
        synced_association = dict(association)
        if association["association_state"] != "succeeded":
            conn.execute(
                update(job_association)
                .where(job_association.c.id == association["id"])
                .values(association_state="succeeded")
            )
            synced_association["association_state"] = "succeeded"
        _sync_checkpoint_item_for_association(conn, synced_association, job, timestamp)


def consume(
    engine: Engine,
    claim: Claim,
    envelope: ConsumerEnvelope,
    *,
    fault_hook: FaultHook | None = None,
) -> ConsumeResult:
    """Validate the durable envelope, then atomically mutate, receipt and queue state."""
    with engine.begin() as conn:
        _scope, job, _exe = _guard(conn, claim)
        _lock_checkpoint_for_claim(conn, claim, job)
        timestamp = _db_now(conn)
        if envelope.logical_key != job["logical_key"] or envelope.logical_key != claim.logical_key:
            raise InvalidEnvelopeError("envelope logical execution key does not match durable job")
        if _hash(envelope.actual_immutable_input) != claim.input_hash or _hash(envelope.actual_immutable_input) != job["input_hash"]:
            raise InvalidEnvelopeError("envelope input hash does not match actual immutable input")
        if envelope.processor_version != claim.processor_version or envelope.normalizer_version != claim.normalizer_version:
            raise InvalidEnvelopeError("processor/normalizer version is incompatible")
        expected_provenance = json.loads(claim.provenance_json)
        if envelope.provenance != expected_provenance:
            raise InvalidEnvelopeError("envelope provenance is incompatible with the durable job")
        bridges = _validate_bridges(conn, claim, job)

        # Lock protected state before receipt/mutation so every consumer path
        # uses the same suffix of the canonical lock ordering.
        state = conn.execute(
            select(protected_state)
            .where(protected_state.c.resource_scope_key == claim.resource_scope_key)
            .with_for_update()
        ).mappings().first()

        existing = conn.execute(
            select(consumer_receipt).where(consumer_receipt.c.logical_key == claim.logical_key).with_for_update()
        ).mappings().first()
        if existing is not None:
            receipt_execution = conn.execute(
                select(execution).where(execution.c.id == existing["execution_id"])
            ).mappings().first()
            mutation = conn.execute(
                select(protected_mutation).where(protected_mutation.c.id == existing["protected_mutation_id"])
            ).mappings().first()
            receipt_provenance_is_durable = conn.execute(
                select(job_association.c.id)
                .where(
                    job_association.c.job_id == claim.job_id,
                    job_association.c.provenance_json == existing["provenance_json"],
                )
            ).scalar_one_or_none()
            if (
                existing["job_id"] != claim.job_id
                or existing["logical_key"] != job["logical_key"]
                or existing["processing_state"] != "succeeded"
                or receipt_execution is None
                or receipt_execution["job_id"] != claim.job_id
                or receipt_execution["execution_key"] != job["logical_key"]
                or receipt_provenance_is_durable is None
                or mutation is None
                or existing["input_hash"] != job["input_hash"]
                or existing["processor_version"] != job["processor_version"]
                or existing["normalizer_version"] != job["normalizer_version"]
                or mutation["input_hash"] != job["input_hash"]
                or mutation["job_id"] != claim.job_id
                or mutation["logical_key"] != job["logical_key"]
                or mutation["execution_id"] != existing["execution_id"]
                or mutation["resource_scope_key"] != job["resource_scope_key"]
                or _hash(_canonical(envelope.protected_value)) != mutation["value_hash"]
            ):
                raise InvalidEnvelopeError("duplicate receipt or protected mutation is incompatible")
            conn.execute(
                update(logical_job).where(logical_job.c.id == claim.job_id).values(state="watermark_pending", updated_at=timestamp)
            )
            _mark_all_associations_succeeded(conn, claim, job, timestamp)
            return ConsumeResult("duplicate_noop", existing["id"], mutation["id"], _ack_bridges(conn, bridges, timestamp))

        value_json = _canonical(envelope.protected_value)
        value_hash = _hash(value_json)
        mutation_id = uuid4()
        if state is None:
            conn.execute(
                protected_state.insert().values(
                    id=uuid4(),
                    resource_scope_key=claim.resource_scope_key,
                    value_json=value_json,
                    fencing_token=claim.fencing_token,
                    execution_id=claim.execution_id,
                    owner_id=claim.owner_id,
                    mutation_count=1,
                    updated_at=timestamp,
                )
            )
        else:
            if state["fencing_token"] >= claim.fencing_token:
                raise StaleLeaseError("protected state has an equal or newer fencing token")
            conn.execute(
                update(protected_state)
                .where(protected_state.c.id == state["id"])
                .values(
                    value_json=value_json,
                    fencing_token=claim.fencing_token,
                    execution_id=claim.execution_id,
                    owner_id=claim.owner_id,
                    mutation_count=state["mutation_count"] + 1,
                    updated_at=timestamp,
                )
            )
        conn.execute(
            protected_mutation.insert().values(
                id=mutation_id,
                logical_key=claim.logical_key,
                job_id=claim.job_id,
                execution_id=claim.execution_id,
                resource_scope_key=claim.resource_scope_key,
                fencing_token=claim.fencing_token,
                input_hash=job["input_hash"],
                value_hash=value_hash,
                created_at=timestamp,
            )
        )
        if fault_hook is not None:
            fault_hook("after_protected_mutation_before_receipt")
        receipt_id = uuid4()
        conn.execute(
            consumer_receipt.insert().values(
                id=receipt_id,
                job_id=claim.job_id,
                execution_id=claim.execution_id,
                logical_key=claim.logical_key,
                input_hash=job["input_hash"],
                processor_version=job["processor_version"],
                normalizer_version=job["normalizer_version"],
                provenance_json=claim.provenance_json,
                processing_state="succeeded",
                protected_mutation_id=mutation_id,
                processed_at=timestamp,
            )
        )
        conn.execute(
            update(logical_job)
            .where(logical_job.c.id == claim.job_id)
            .values(state="watermark_pending", unresolved_gap=True, updated_at=timestamp)
        )
        _mark_all_associations_succeeded(conn, claim, job, timestamp)
        return ConsumeResult("processed", receipt_id, mutation_id, _ack_bridges(conn, bridges, timestamp))


def _ack_bridges(conn: Connection, bridges: list[Any], timestamp: datetime) -> bool:
    if not bridges:
        return False
    for bridge in bridges:
        conn.execute(
            update(intent_bridge).where(intent_bridge.c.id == bridge["id"]).values(bridge_state="acked")
        )
        conn.execute(
            text("UPDATE poc04_outbox_message SET delivery_state = 'acked', acknowledged_at = :ts WHERE id = :id"),
            {"ts": timestamp, "id": bridge["poc04_outbox_id"]},
        )
        conn.execute(
            text("UPDATE poc04_processing_intent SET intent_state = 'succeeded', unresolved_gap = false, completed_at = :ts, updated_at = :ts WHERE id = :id"),
            {"ts": timestamp, "id": bridge["poc04_intent_id"]},
        )
    return True


def _mark_item(conn: Connection, claim: Claim, disposition: str, timestamp: datetime) -> None:
    job = conn.execute(select(logical_job).where(logical_job.c.id == claim.job_id)).mappings().one()
    scope, _item = _lock_checkpoint_for_claim(conn, claim, job)
    unresolved = disposition != "succeeded"
    conn.execute(
        update(checkpoint_item)
        .where(checkpoint_item.c.id == _item["id"], checkpoint_item.c.disposition_rank <= job["disposition_rank"])
        .values(
            disposition=disposition,
            unresolved_gap=unresolved,
            disposition_rank=job["disposition_rank"],
            latest_job_id=claim.job_id,
            latest_execution_id=claim.execution_id,
            updated_at=timestamp,
        )
    )
    conn.execute(
        update(job_association)
        .where(job_association.c.id == claim.association_id)
        .values(
            association_state=(
                "succeeded"
                if not unresolved
                else "cancelled" if disposition == "cancelled" else "failed"
            )
        )
    )
    if unresolved:
        conn.execute(
            update(checkpoint_scope)
            .where(checkpoint_scope.c.id == scope["id"])
            .values(coverage_state="partial", unresolved_gap=True, updated_at=timestamp)
        )


def _mark_failure_history(conn: Connection, claim: Claim, code: str, detail: str, retryable: bool, timestamp: datetime) -> None:
    conn.execute(
        failure_record.insert().values(
            id=uuid4(),
            job_id=claim.job_id,
            execution_id=claim.execution_id,
            failure_code=code,
            failure_detail=detail,
            retryable=retryable,
            disposition="open" if retryable else "needs_review",
            attempt_no=claim.attempt_no,
            created_at=timestamp,
            resolved_at=None,
        )
    )


def fail_claim(engine: Engine, claim: Claim, exc: Exception, *, retryable: bool, backoff_seconds: int = 0) -> None:
    with engine.begin() as conn:
        _scope, job, _exe = _guard(conn, claim, allow_watermark_pending=False)
        # Refresh PostgreSQL wall-clock after the guard's lock acquisition;
        # failure disposition must not use a stale transaction-start value.
        timestamp = _db_now(conn)
        code = type(exc).__name__
        detail = str(exc) or code
        _mark_failure_history(conn, claim, code, detail, retryable, timestamp)
        if retryable and not job["cancellation_requested"]:
            state = "retry_waiting"
            next_attempt = timestamp + timedelta(seconds=backoff_seconds)
            disposition = "retry_waiting"
        elif job["cancellation_requested"]:
            state = "cancelled"
            next_attempt = timestamp
            disposition = "cancelled"
        else:
            state = "dead_letter"
            next_attempt = timestamp
            disposition = "dead_letter"
        conn.execute(
            update(logical_job)
            .where(logical_job.c.id == claim.job_id)
            .values(
                state=state,
                next_attempt_at=next_attempt,
                unresolved_gap=True,
                last_error_code=code,
                last_error_detail=detail,
                updated_at=timestamp,
            )
        )
        _mark_item(conn, claim, disposition, timestamp)
        _release(conn, claim, timestamp, "failed" if state != "cancelled" else "cancelled")


def request_cancel(engine: Engine, job_id: UUID) -> None:
    with engine.begin() as conn:
        timestamp = _db_now(conn)
        row = conn.execute(select(logical_job).where(logical_job.c.id == job_id).with_for_update()).mappings().one()
        if row["state"] in {"running", "watermark_pending"}:
            conn.execute(
                select(lease_scope)
                .where(lease_scope.c.resource_scope_key == row["resource_scope_key"])
                .with_for_update()
            ).mappings().first()
        state = "cancelled" if row["state"] in {"queued", "retry_waiting", "watermark_pending"} else row["state"]
        conn.execute(
            update(logical_job).where(logical_job.c.id == job_id).values(cancellation_requested=True, state=state, updated_at=timestamp)
        )


cancel_job = request_cancel


def _coverage_basis(scope: Any, items: list[Any]) -> tuple[str, int]:
    basis = [
        {
            "stable_item_key": item["stable_item_key"],
            "disposition": item["disposition"],
            "unresolved_gap": item["unresolved_gap"],
            "disposition_rank": item["disposition_rank"],
            "latest_job_id": str(item["latest_job_id"]) if item["latest_job_id"] else None,
        }
        for item in sorted(items, key=lambda value: value["stable_item_key"])
    ]
    return (
        _bounded_key(
            "poc05:processing-coverage:v1",
            {
                "source_key": scope["source_key"],
                "entry_point_key": scope["entry_point_key"],
                "mode": scope["mode"],
                "stage_key": scope["stage_key"],
                "items": basis,
            },
        ),
        max((item["disposition_rank"] for item in items), default=0),
    )


def durable_coverage_basis(engine: Engine, scope: CheckpointScope) -> tuple[str, int]:
    """Return the marker/rank derived from durable checkpoint rows."""
    with engine.connect() as conn:
        row = conn.execute(
            select(checkpoint_scope).where(
                checkpoint_scope.c.source_key == scope.source_key,
                checkpoint_scope.c.entry_point_key == scope.entry_point_key,
                checkpoint_scope.c.mode == scope.mode,
                checkpoint_scope.c.stage_key == scope.stage_key,
            )
        ).mappings().first()
        if row is None:
            raise QueueError("checkpoint scope is missing")
        items = conn.execute(
            select(checkpoint_item).where(checkpoint_item.c.checkpoint_scope_id == row["id"])
        ).mappings().all()
        return _coverage_basis(row, items)


def _compatible_receipt(conn: Connection, job_id: UUID, job: Any) -> tuple[Any, Any] | None:
    receipt = conn.execute(
        select(consumer_receipt)
        .where(consumer_receipt.c.job_id == job_id, consumer_receipt.c.logical_key == job["logical_key"])
        .with_for_update()
    ).mappings().first()
    if receipt is None:
        return None
    receipt_provenance = conn.execute(
        select(job_association.c.id)
        .where(
            job_association.c.job_id == job_id,
            job_association.c.provenance_json == receipt["provenance_json"],
        )
        .limit(1)
    ).scalar_one_or_none()
    mutation = conn.execute(
        select(protected_mutation)
        .where(protected_mutation.c.id == receipt["protected_mutation_id"])
        .with_for_update()
    ).mappings().first()
    if (
        mutation is None
        or receipt["job_id"] != job_id
        or receipt["logical_key"] != job["logical_key"]
        or receipt["processing_state"] != "succeeded"
        or receipt_provenance is None
        or receipt["input_hash"] != job["input_hash"]
        or receipt["processor_version"] != job["processor_version"]
        or receipt["normalizer_version"] != job["normalizer_version"]
        or mutation["job_id"] != job_id
        or mutation["input_hash"] != job["input_hash"]
        or mutation["logical_key"] != job["logical_key"]
        or mutation["resource_scope_key"] != job["resource_scope_key"]
        or mutation["execution_id"] != receipt["execution_id"]
    ):
        raise InvalidEnvelopeError("durable receipt/protected mutation is incompatible")
    return receipt, mutation


def _finalize_association_scope(
    conn: Connection,
    association: Any,
    job: Any,
    timestamp: datetime,
) -> bool:
    """Finalize a new association scope from existing durable receipt proof."""
    scope_key = CheckpointScope(
        association["source_key"],
        association["entry_point_key"],
        association["mode"],
        association["stage_key"],
    )
    scope_id = _ensure_checkpoint_scope(conn, scope_key, timestamp)
    scope = conn.execute(
        select(checkpoint_scope).where(checkpoint_scope.c.id == scope_id).with_for_update()
    ).mappings().one()
    items = conn.execute(
        select(checkpoint_item)
        .where(checkpoint_item.c.checkpoint_scope_id == scope_id)
        .with_for_update()
    ).mappings().all()
    covered = bool(items)
    for item in items:
        if item["disposition"] != "succeeded" or item["unresolved_gap"] or item["latest_job_id"] is None:
            covered = False
            break
        latest_job = conn.execute(
            select(logical_job).where(logical_job.c.id == item["latest_job_id"])
        ).mappings().one()
        if _compatible_receipt(conn, latest_job["id"], latest_job) is None:
            covered = False
            break
    if not covered:
        conn.execute(
            update(checkpoint_scope)
            .where(checkpoint_scope.c.id == scope["id"])
            .values(coverage_state="partial", unresolved_gap=True, updated_at=timestamp)
        )
        return False
    marker, rank = _coverage_basis(scope, items)
    current_rank = scope["processing_watermark_rank"]
    if current_rank is None or rank >= current_rank:
        conn.execute(
            update(checkpoint_scope)
            .where(checkpoint_scope.c.id == scope["id"])
            .values(
                processing_watermark=marker,
                processing_watermark_rank=rank,
                coverage_state="covered",
                unresolved_gap=False,
                record_version=scope["record_version"] + 1,
                updated_at=timestamp,
            )
        )
    else:
        conn.execute(
            update(checkpoint_scope)
            .where(checkpoint_scope.c.id == scope["id"])
            .values(coverage_state="covered", unresolved_gap=False, updated_at=timestamp)
        )
    return True


def _resolve_terminal_association(
    conn: Connection,
    job: Any,
    association: Any,
    timestamp: datetime,
) -> bool:
    """Reuse a compatible receipt for a late association without mutation."""
    if _compatible_receipt(conn, job["id"], job) is None:
        return False
    conn.execute(
        update(job_association)
        .where(job_association.c.id == association["id"])
        .values(association_state="succeeded")
    )
    resolved_association = dict(association)
    resolved_association["association_state"] = "succeeded"
    _sync_checkpoint_item_for_association(
        conn,
        resolved_association,
        job,
        timestamp,
        terminal_receipt_available=True,
    )
    bridges = _validate_bridges(conn, None, job, association_id=association["id"])
    if bridges:
        _ack_bridges(conn, bridges, timestamp)
    return _finalize_association_scope(conn, resolved_association, job, timestamp)


def recover_terminal_association(engine: Engine, job_id: UUID, association_id: UUID) -> bool:
    """Durably recover a pending association once receipt proof is available."""
    with engine.begin() as conn:
        job = conn.execute(
            select(logical_job).where(logical_job.c.id == job_id).with_for_update()
        ).mappings().one()
        association = conn.execute(
            select(job_association)
            .where(job_association.c.id == association_id, job_association.c.job_id == job_id)
            .with_for_update()
        ).mappings().one()
        if job["state"] not in {"succeeded", "watermark_pending"}:
            return False
        return _resolve_terminal_association(conn, job, association, _db_now(conn))


def advance_processing_watermark(engine: Engine, claim: Claim, marker: str, marker_rank: int) -> bool:
    """Finalize only after receipt proof and advance only from durable coverage basis."""
    with engine.begin() as conn:
        _scope, job, _exe = _guard(conn, claim)
        scope, _current_item = _lock_checkpoint_for_claim(conn, claim, job)
        timestamp = _db_now(conn)
        current_receipt = _compatible_receipt(conn, claim.job_id, job)
        if current_receipt is None:
            raise MissingReceiptError("cannot finalize execution without a compatible durable receipt")
        items = conn.execute(
            select(checkpoint_item)
            .where(checkpoint_item.c.checkpoint_scope_id == scope["id"])
            .with_for_update()
        ).mappings().all()
        durable_marker, durable_rank = _coverage_basis(scope, items)
        if marker != durable_marker or marker_rank != durable_rank:
            raise InvalidEnvelopeError("watermark marker/rank is not the durable checkpoint coverage basis")
        covered = bool(items)
        for item in items:
            if item["disposition"] != "succeeded" or item["unresolved_gap"] or item["latest_job_id"] is None:
                covered = False
                break
            latest_job = conn.execute(
                select(logical_job).where(logical_job.c.id == item["latest_job_id"])
            ).mappings().one()
            if _compatible_receipt(conn, latest_job["id"], latest_job) is None:
                covered = False
                break
        current_rank = scope["processing_watermark_rank"]
        watermark_changed = covered and (
            scope["processing_watermark"] != marker
            or current_rank is None
            or marker_rank > current_rank
        )
        if covered and (current_rank is None or marker_rank >= current_rank):
            conn.execute(
                update(checkpoint_scope)
                .where(checkpoint_scope.c.id == scope["id"])
                .values(
                    processing_watermark=marker,
                    processing_watermark_rank=marker_rank,
                    coverage_state="covered",
                    unresolved_gap=False,
                    record_version=scope["record_version"] + 1,
                    updated_at=timestamp,
                )
            )
        elif not covered:
            conn.execute(
                update(checkpoint_scope)
                .where(checkpoint_scope.c.id == scope["id"])
                .values(coverage_state="partial", unresolved_gap=True, updated_at=timestamp)
            )
        else:
            conn.execute(
                update(checkpoint_scope)
                .where(checkpoint_scope.c.id == scope["id"])
                .values(coverage_state="covered", unresolved_gap=False, updated_at=timestamp)
            )
        conn.execute(
            update(logical_job)
            .where(logical_job.c.id == claim.job_id)
            .values(
                # Receipt proof is necessary but not sufficient for a
                # succeeded job: an unresolved checkpoint scope remains a
                # durable watermark-pending state and must be recoverable.
                state="succeeded" if covered else "watermark_pending",
                unresolved_gap=not covered,
                completed_at=timestamp if covered else None,
                updated_at=timestamp,
            )
        )
        _release(conn, claim, timestamp, "succeeded")
        # The boolean reports a durable watermark movement, not merely that
        # this job had a receipt.  Historical replays can therefore be
        # processed successfully while returning False without regressing the
        # already-covered marker.
        return bool(watermark_changed and (current_rank is None or marker_rank >= current_rank))


def record_collection_checkpoint(engine: Engine, scope: CheckpointScope, marker: str, marker_rank: int) -> bool:
    with engine.begin() as conn:
        timestamp = _db_now(conn)
        scope_id = _ensure_checkpoint_scope(conn, scope, timestamp)
        row = conn.execute(select(checkpoint_scope).where(checkpoint_scope.c.id == scope_id).with_for_update()).mappings().one()
        current_rank = row["collection_checkpoint_rank"]
        if current_rank is not None and marker_rank < current_rank:
            return False
        conn.execute(
            update(checkpoint_scope)
            .where(checkpoint_scope.c.id == scope_id)
            .values(
                collection_checkpoint=marker,
                collection_checkpoint_rank=marker_rank,
                record_version=row["record_version"] + 1,
                updated_at=timestamp,
            )
        )
        return True


def reconcile(engine: Engine, raw_store: Any | None = None) -> tuple[ReconciliationFinding, ...]:
    findings: list[ReconciliationFinding] = []
    with engine.begin() as conn:
        receipts = conn.execute(
            select(
                consumer_receipt.c.id.label("receipt_id"),
                consumer_receipt.c.input_hash.label("receipt_hash"),
                consumer_receipt.c.job_id.label("receipt_job_id"),
                protected_mutation.c.id.label("mutation_id"),
                protected_mutation.c.input_hash.label("mutation_hash"),
                protected_mutation.c.job_id.label("mutation_job_id"),
            )
            .select_from(consumer_receipt.outerjoin(protected_mutation, consumer_receipt.c.protected_mutation_id == protected_mutation.c.id))
        ).mappings().all()
        for row in receipts:
            if row["mutation_id"] is None or row["receipt_hash"] != row["mutation_hash"] or row["receipt_job_id"] != row["mutation_job_id"]:
                findings.append(ReconciliationFinding("receipt_mutation_incompatibility", str(row["receipt_id"]), "receipt does not match protected mutation"))
        jobs = conn.execute(
            select(
                logical_job.c.id.label("job_id"),
                logical_job.c.primary_association_id,
                job_association.c.id.label("association_id"),
            )
            .select_from(logical_job.outerjoin(job_association, logical_job.c.primary_association_id == job_association.c.id))
        ).mappings().all()
        for row in jobs:
            if row["association_id"] is None or row["primary_association_id"] is None:
                findings.append(
                    ReconciliationFinding(
                        "missing_job_association",
                        str(row["job_id"]),
                        "logical job has no durable primary association",
                    )
                )
        late_associations = conn.execute(
            select(job_association.c.id, logical_job.c.id.label("job_id"))
            .select_from(job_association.join(logical_job, job_association.c.job_id == logical_job.c.id))
            .where(
                logical_job.c.state == "succeeded",
                job_association.c.association_state != "succeeded",
            )
        ).mappings().all()
        for row in late_associations:
            findings.append(
                ReconciliationFinding(
                    "late_association_unresolved",
                    str(row["id"]),
                    "terminal logical job has an association without a receipt-backed resolution",
                )
            )
        scopes = conn.execute(select(checkpoint_scope)).mappings().all()
        for scope in scopes:
            items = conn.execute(select(checkpoint_item).where(checkpoint_item.c.checkpoint_scope_id == scope["id"])).mappings().all()
            for item in items:
                if item["latest_job_id"] is None:
                    findings.append(
                        ReconciliationFinding(
                            "missing_checkpoint_association",
                            str(item["id"]),
                            "checkpoint item has no latest logical job association",
                        )
                    )
                    continue
                association_exists = conn.execute(
                    select(
                        exists().where(
                            job_association.c.job_id == item["latest_job_id"],
                            job_association.c.source_key == scope["source_key"],
                            job_association.c.entry_point_key == scope["entry_point_key"],
                            job_association.c.mode == scope["mode"],
                            job_association.c.stage_key == scope["stage_key"],
                            job_association.c.stable_item_key == item["stable_item_key"],
                        )
                    )
                ).scalar_one_or_none()
                if not association_exists:
                    findings.append(
                        ReconciliationFinding(
                            "missing_checkpoint_association",
                            str(item["id"]),
                            "checkpoint item is not backed by a scope/stage-compatible job association",
                        )
                    )
            if scope["coverage_state"] == "covered" and (not items or any(item["disposition"] != "succeeded" or item["unresolved_gap"] for item in items)):
                findings.append(ReconciliationFinding("stale_covered_watermark", str(scope["id"]), "covered marker has an unresolved or missing item"))
        bridges = conn.execute(select(intent_bridge)).mappings().all()
        has_poc04 = conn.dialect.has_table(conn, "poc04_outbox_message") and conn.dialect.has_table(conn, "poc04_processing_intent")
        for bridge in bridges:
            association = conn.execute(
                select(job_association).where(
                    job_association.c.id == bridge["association_id"],
                    job_association.c.job_id == bridge["job_id"],
                )
            ).mappings().first()
            if association is None:
                findings.append(
                    ReconciliationFinding(
                        "bridge_association_incompatibility",
                        str(bridge["id"]),
                        "intent bridge is not attached to its durable logical-job association",
                    )
                )
                continue
            if not has_poc04:
                findings.append(ReconciliationFinding("missing_outbox", str(bridge["poc04_intent_id"]), "POC-04 prerequisite tables are absent"))
                continue
            outbox = conn.execute(text("SELECT id, delivery_state FROM poc04_outbox_message WHERE id = :id"), {"id": bridge["poc04_outbox_id"]}).mappings().first()
            intent = conn.execute(text("SELECT id, intent_state, logical_execution_key FROM poc04_processing_intent WHERE id = :id"), {"id": bridge["poc04_intent_id"]}).mappings().first()
            receipt = conn.execute(select(consumer_receipt.c.id).where(consumer_receipt.c.job_id == bridge["job_id"])).scalar_one_or_none()
            if outbox is None:
                findings.append(ReconciliationFinding("missing_outbox", str(bridge["poc04_intent_id"]), "bridge points to a missing POC-04 outbox"))
            elif outbox["delivery_state"] == "acked" and receipt is None:
                findings.append(ReconciliationFinding("ack_without_receipt", str(bridge["job_id"]), "outbox ACK has no POC-05 receipt"))
            if intent is not None and intent["intent_state"] == "succeeded" and receipt is None:
                findings.append(ReconciliationFinding("succeeded_intent_without_receipt", str(bridge["job_id"]), "succeeded POC-04 intent has no receipt"))
            if intent is not None and bridge["mapping_key"] != _bounded_key(
                "poc05:poc04-map:v1",
                {
                    "poc05_logical_key": conn.execute(
                        select(logical_job.c.logical_key).where(logical_job.c.id == bridge["job_id"])
                    ).scalar_one(),
                    "poc05_association_key": association["association_key"],
                    "poc04_intent_id": str(intent["id"]),
                    "poc04_logical_execution_key": intent["logical_execution_key"],
                },
            ):
                findings.append(
                    ReconciliationFinding(
                        "bridge_association_incompatibility",
                        str(bridge["id"]),
                        "intent bridge mapping key does not match durable logical and association identity",
                    )
                )
        for finding in findings:
            conn.execute(
                pg_insert(reconciliation_issue)
                .values(
                    id=uuid4(), issue_kind=finding.issue_kind, entity_key=finding.entity_key,
                    detail=finding.detail, disposition="open", detected_at=_db_now(conn),
                )
                .on_conflict_do_nothing(index_elements=["issue_kind", "entity_key", "disposition"])
            )
    if raw_store is not None:
        for item in raw_store.reconcile():
            issue_kind = item.get("kind", "raw_reconciliation")
            key = item.get("storage_key") or item.get("stable_key") or _canonical(item)
            findings.append(ReconciliationFinding(issue_kind, key, _canonical(item)))
    return tuple(findings)
