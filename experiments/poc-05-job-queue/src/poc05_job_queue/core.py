from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Mapping
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection, Engine

from poc03_persistence.service import digest

from .schema import (
    checkpoint,
    checkpoint_item,
    checkpoint_item_disposition,
    execution,
    execution_lease,
    lease_event,
    lease_scope,
    logical_job,
    protected_mutation,
)


class JobQueueError(RuntimeError):
    pass


class InvariantViolation(JobQueueError):
    pass


class StaleExecutionError(JobQueueError):
    pass


class InvalidJobState(JobQueueError):
    pass


FaultHook = Callable[[str], None]


@dataclass(frozen=True)
class JobClaim:
    job_id: UUID
    checkpoint_id: UUID
    stable_item_key: str
    execution_id: UUID
    lease_scope_id: UUID
    execution_key: str
    owner_id: str
    fencing_token: int
    attempt_no: int
    payload_json: str


@dataclass(frozen=True)
class CompletionResult:
    disposition: str
    mutation_id: UUID
    execution_id: UUID
    fencing_token: int


@dataclass(frozen=True)
class FailureResult:
    disposition: str
    retry_scheduled: bool
    execution_id: UUID
    fencing_token: int


def _json(payload: Mapping[str, object]) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _db_now(conn: Connection) -> datetime:
    return conn.execute(select(func.clock_timestamp())).scalar_one()


def _append_lease_event(
    conn: Connection,
    *,
    scope_id: UUID,
    execution_id: UUID,
    owner_id: str,
    fencing_token: int,
    event_type: str,
    detail: str | None = None,
    created_at: datetime,
) -> None:
    conn.execute(
        lease_event.insert().values(
            id=uuid4(),
            lease_scope_id=scope_id,
            execution_id=execution_id,
            owner_id=owner_id,
            fencing_token=fencing_token,
            event_type=event_type,
            detail=detail,
            created_at=created_at,
        )
    )


def _append_disposition(
    conn: Connection,
    *,
    item: Mapping[str, object],
    job_id: UUID,
    execution_id: UUID | None,
    attempt_no: int,
    disposition: str,
    unresolved_gap: bool,
    detail: str | None,
    created_at: datetime,
) -> None:
    conn.execute(
        checkpoint_item_disposition.insert().values(
            id=uuid4(),
            checkpoint_item_id=item["id"],
            checkpoint_id=item["checkpoint_id"],
            stable_item_key=item["stable_item_key"],
            job_id=job_id,
            execution_id=execution_id,
            attempt_no=attempt_no,
            disposition=disposition,
            unresolved_gap=unresolved_gap,
            detail=detail,
            created_at=created_at,
        )
    )


def create_checkpoint(
    conn: Connection,
    *,
    scope_key: str,
    source_id: UUID,
    entry_point_id: UUID,
    mode: str,
    stage_key: str,
) -> UUID:
    """Create or validate one stable checkpoint and its lease scope."""
    now = _db_now(conn)
    checkpoint_id = uuid4()
    conn.execute(
        pg_insert(checkpoint)
        .values(
            id=checkpoint_id,
            scope_key=scope_key,
            source_id=source_id,
            entry_point_id=entry_point_id,
            mode=mode,
            stage_key=stage_key,
            last_stable_item_key=None,
            last_completed_job_id=None,
            last_completed_at=None,
            coverage_state="unknown",
            unresolved_gap=False,
            updated_at=now,
        )
        .on_conflict_do_nothing(index_elements=["scope_key"])
    )
    row = conn.execute(select(checkpoint).where(checkpoint.c.scope_key == scope_key)).mappings().one()
    expected = {
        "source_id": source_id,
        "entry_point_id": entry_point_id,
        "mode": mode,
        "stage_key": stage_key,
    }
    if any(row[key] != value for key, value in expected.items()):
        raise InvariantViolation("checkpoint scope key reused with incompatible scope")

    conn.execute(
        pg_insert(lease_scope)
        .values(
            id=uuid4(),
            scope_key=scope_key,
            fencing_token=0,
            current_execution_id=None,
            current_owner_id=None,
            lease_expires_at=None,
            last_heartbeat_at=None,
            record_version=0,
            created_at=now,
            updated_at=now,
        )
        .on_conflict_do_nothing(index_elements=["scope_key"])
    )
    return row["id"]


def enqueue_job(
    conn: Connection,
    *,
    checkpoint_id: UUID,
    stable_item_key: str,
    payload: Mapping[str, object],
    idempotency_key: str,
    execution_key: str | None = None,
    max_attempts: int = 3,
    available_at: datetime | None = None,
) -> UUID:
    """Insert one logical job and one checkpoint item idempotently."""
    if not stable_item_key or not idempotency_key:
        raise ValueError("stable_item_key and idempotency_key are required")
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")
    payload_json = _json(payload)
    payload_hash = digest(payload_json)
    execution_key = execution_key or f"poc05:execution:v1:{digest(idempotency_key)}"
    now = _db_now(conn)
    available_at = available_at or now

    cp = conn.execute(select(checkpoint).where(checkpoint.c.id == checkpoint_id)).mappings().one()
    item_id = uuid4()
    conn.execute(
        pg_insert(checkpoint_item)
        .values(
            id=item_id,
            checkpoint_id=checkpoint_id,
            stable_item_key=stable_item_key,
            current_disposition="queued",
            unresolved_gap=True,
            last_execution_id=None,
            last_fencing_token=None,
            updated_at=now,
        )
        .on_conflict_do_nothing(index_elements=["checkpoint_id", "stable_item_key"])
    )
    item = conn.execute(
        select(checkpoint_item).where(
            checkpoint_item.c.checkpoint_id == checkpoint_id,
            checkpoint_item.c.stable_item_key == stable_item_key,
        )
    ).mappings().one()

    job_id = uuid4()
    conn.execute(
        pg_insert(logical_job)
        .values(
            id=job_id,
            checkpoint_id=checkpoint_id,
            stable_item_key=stable_item_key,
            idempotency_key=idempotency_key,
            execution_key=execution_key,
            payload_hash=payload_hash,
            payload_json=payload_json,
            job_state="queued",
            attempt_count=0,
            max_attempts=max_attempts,
            available_at=available_at,
            created_at=now,
            updated_at=now,
        )
        .on_conflict_do_nothing(index_elements=["idempotency_key"])
    )
    job = conn.execute(
        select(logical_job).where(logical_job.c.idempotency_key == idempotency_key)
    ).mappings().one()
    immutable = (
        job["checkpoint_id"] == checkpoint_id
        and job["stable_item_key"] == stable_item_key
        and job["execution_key"] == execution_key
        and job["payload_hash"] == payload_hash
        and job["payload_json"] == payload_json
    )
    if not immutable:
        raise InvariantViolation("idempotency key reused with incompatible job payload")
    if item["id"] != item_id and job["id"] != conn.execute(
        select(logical_job.c.id).where(
            logical_job.c.checkpoint_id == checkpoint_id,
            logical_job.c.stable_item_key == stable_item_key,
        )
    ).scalar_one():
        raise InvariantViolation("checkpoint item already belongs to another logical job")

    # Some PostgreSQL/driver combinations report an unreliable rowcount for
    # INSERT .. ON CONFLICT DO NOTHING.  The generated UUID is the reliable
    # signal that this call created the checkpoint item.
    if item["id"] == item_id:
        _append_disposition(
            conn,
            item=item,
            job_id=job["id"],
            execution_id=None,
            attempt_no=0,
            disposition="queued",
            unresolved_gap=True,
            detail="logical job enqueued",
            created_at=now,
        )
        conn.execute(
            update(checkpoint)
            .where(checkpoint.c.id == checkpoint_id)
            .values(coverage_state="partial", unresolved_gap=True, updated_at=now)
        )
    return job["id"]


def _release_scope(
    conn: Connection,
    *,
    scope: Mapping[str, object],
    lease: Mapping[str, object],
    now: datetime,
    lease_state: str,
) -> None:
    conn.execute(
        update(execution_lease)
        .where(execution_lease.c.id == lease["id"])
        .values(lease_state=lease_state, released_at=now)
    )
    conn.execute(
        update(lease_scope)
        .where(lease_scope.c.id == scope["id"])
        .values(
            current_execution_id=None,
            current_owner_id=None,
            lease_expires_at=None,
            record_version=lease_scope.c.record_version + 1,
            updated_at=now,
        )
    )


def _expire_scope_owner(
    conn: Connection,
    *,
    scope: Mapping[str, object],
    now: datetime,
    reason: str,
) -> bool:
    execution_id = scope["current_execution_id"]
    if execution_id is None:
        return False
    current_execution = conn.execute(
        select(execution).where(execution.c.id == execution_id).with_for_update()
    ).mappings().first()
    current_lease = conn.execute(
        select(execution_lease).where(execution_lease.c.execution_id == execution_id).with_for_update()
    ).mappings().first()
    if current_execution is None or current_lease is None:
        raise InvariantViolation(
            f"lease scope {scope['id']} points to an incomplete execution/lease record"
        )
    if current_lease["lease_state"] != "active" or current_lease["lease_expires_at"] > now:
        return False

    job = conn.execute(
        select(logical_job).where(logical_job.c.id == current_execution["logical_job_id"]).with_for_update()
    ).mappings().one()
    item = conn.execute(
        select(checkpoint_item).where(
            checkpoint_item.c.checkpoint_id == job["checkpoint_id"],
            checkpoint_item.c.stable_item_key == job["stable_item_key"],
        ).with_for_update()
    ).mappings().one()
    terminal = job["attempt_count"] >= job["max_attempts"]
    next_job_state = "dead_letter" if terminal else "retry_waiting"
    next_disposition = "needs_review" if terminal else "failed_retryable"
    conn.execute(
        update(execution)
        .where(execution.c.id == current_execution["id"])
        .values(execution_state="stale", failure_code="LEASE_EXPIRED", failure_detail=reason)
    )
    conn.execute(
        update(logical_job)
        .where(logical_job.c.id == job["id"])
        .values(job_state=next_job_state, available_at=now, updated_at=now)
    )
    conn.execute(
        update(checkpoint_item)
        .where(checkpoint_item.c.id == item["id"])
        .values(
            current_disposition=next_disposition,
            unresolved_gap=True,
            last_execution_id=current_execution["id"],
            last_fencing_token=current_execution["fencing_token"],
            updated_at=now,
        )
    )
    _append_disposition(
        conn,
        item=item,
        job_id=job["id"],
        execution_id=current_execution["id"],
        attempt_no=current_execution["attempt_no"],
        disposition="stale_execution",
        unresolved_gap=True,
        detail=reason,
        created_at=now,
    )
    _append_lease_event(
        conn,
        scope_id=scope["id"],
        execution_id=current_execution["id"],
        owner_id=current_execution["owner_id"],
        fencing_token=current_execution["fencing_token"],
        event_type="expired",
        detail=reason,
        created_at=now,
    )
    _release_scope(conn, scope=scope, lease=current_lease, now=now, lease_state="expired")
    return True


def _load_owned_rows(
    conn: Connection,
    claim: JobClaim,
    *,
    now: datetime,
) -> tuple[dict, dict, dict, dict]:
    scope = conn.execute(
        select(lease_scope).where(lease_scope.c.id == claim.lease_scope_id).with_for_update()
    ).mappings().one()
    current_execution = conn.execute(
        select(execution).where(execution.c.id == claim.execution_id).with_for_update()
    ).mappings().one()
    lease = conn.execute(
        select(execution_lease).where(execution_lease.c.execution_id == claim.execution_id).with_for_update()
    ).mappings().one()
    job = conn.execute(
        select(logical_job).where(logical_job.c.id == claim.job_id).with_for_update()
    ).mappings().one()
    job_scope_key = conn.execute(
        select(checkpoint.c.scope_key).where(checkpoint.c.id == job["checkpoint_id"])
    ).scalar_one()
    valid = (
        scope["current_execution_id"] == claim.execution_id
        and scope["current_owner_id"] == claim.owner_id
        and scope["fencing_token"] == claim.fencing_token
        and claim.checkpoint_id == job["checkpoint_id"]
        and current_execution["logical_job_id"] == claim.job_id
        and current_execution["lease_scope_id"] == claim.lease_scope_id
        and current_execution["owner_id"] == claim.owner_id
        and current_execution["fencing_token"] == claim.fencing_token
        and current_execution["execution_state"] == "running"
        and lease["lease_scope_id"] == claim.lease_scope_id
        and lease["lease_state"] == "active"
        and lease["owner_id"] == claim.owner_id
        and lease["fencing_token"] == claim.fencing_token
        and lease["lease_expires_at"] > now
        and job["job_state"] == "running"
        and job_scope_key == scope["scope_key"]
    )
    if not valid:
        raise StaleExecutionError(
            f"execution {claim.execution_id} is stale or no longer owns fencing token {claim.fencing_token}"
        )
    return dict(scope), dict(current_execution), dict(lease), dict(job)


def _record_stale_rejection(engine: Engine, claim: JobClaim, detail: str) -> None:
    try:
        with engine.begin() as conn:
            conn.execute(
                lease_event.insert().values(
                    id=uuid4(),
                    lease_scope_id=claim.lease_scope_id,
                    execution_id=claim.execution_id,
                    owner_id=claim.owner_id,
                    fencing_token=claim.fencing_token,
                    event_type="stale_rejected",
                    detail=detail,
                    created_at=_db_now(conn),
                )
            )
    except Exception:
        # The protected write is already rejected. Observability must not turn
        # a safe stale rejection into an unsafe retry or mutation.
        return


class JobQueue:
    def __init__(self, engine: Engine):
        self.engine = engine

    def enqueue(
        self,
        *,
        checkpoint_id: UUID,
        stable_item_key: str,
        payload: Mapping[str, object],
        idempotency_key: str,
        execution_key: str | None = None,
        max_attempts: int = 3,
        available_at: datetime | None = None,
    ) -> UUID:
        with self.engine.begin() as conn:
            return enqueue_job(
                conn,
                checkpoint_id=checkpoint_id,
                stable_item_key=stable_item_key,
                payload=payload,
                idempotency_key=idempotency_key,
                execution_key=execution_key,
                max_attempts=max_attempts,
                available_at=available_at,
            )

    def reap_expired(self) -> int:
        expired_count = 0
        with self.engine.begin() as conn:
            now = _db_now(conn)
            # Lock order is scope -> execution -> lease.  Claim and completion
            # use the same order; selecting the lease rows without a lock first
            # avoids a lease/scope deadlock between concurrent reapers.
            lease_candidates = conn.execute(
                select(execution_lease)
                .where(
                    execution_lease.c.lease_state == "active",
                    execution_lease.c.lease_expires_at <= now,
                )
                .order_by(execution_lease.c.lease_expires_at, execution_lease.c.id)
            ).mappings().all()
            for lease_candidate in lease_candidates:
                scope = conn.execute(
                    select(lease_scope)
                    .where(lease_scope.c.id == lease_candidate["lease_scope_id"])
                    .with_for_update(skip_locked=True)
                ).mappings().first()
                if scope is None:
                    continue
                lease = conn.execute(
                    select(execution_lease)
                    .where(execution_lease.c.id == lease_candidate["id"])
                    .with_for_update()
                ).mappings().first()
                if lease is None:
                    continue
                if scope["current_execution_id"] != lease["execution_id"]:
                    continue
                if lease["lease_state"] != "active" or lease["lease_expires_at"] > now:
                    continue
                expired_count += int(
                    _expire_scope_owner(
                        conn,
                        scope=scope,
                        now=now,
                        reason="lease expired during recovery sweep",
                    )
                )
        return expired_count

    def claim_next(
        self,
        *,
        owner_id: str,
        lease_seconds: float = 30.0,
        fault_hook: FaultHook | None = None,
    ) -> JobClaim | None:
        if not owner_id:
            raise ValueError("owner_id is required")
        if lease_seconds <= 0:
            raise ValueError("lease_seconds must be positive")
        self.reap_expired()
        with self.engine.begin() as conn:
            now = _db_now(conn)
            candidate = conn.execute(
                select(
                    logical_job.c.id.label("job_id"),
                    logical_job.c.checkpoint_id.label("checkpoint_id"),
                    logical_job.c.stable_item_key.label("stable_item_key"),
                    lease_scope.c.id.label("lease_scope_id"),
                )
                .select_from(
                    logical_job
                    .join(checkpoint, logical_job.c.checkpoint_id == checkpoint.c.id)
                    .join(lease_scope, lease_scope.c.scope_key == checkpoint.c.scope_key)
                )
                .where(
                    logical_job.c.job_state.in_(["queued", "retry_waiting"]),
                    logical_job.c.available_at <= now,
                    or_(
                        lease_scope.c.current_execution_id.is_(None),
                        lease_scope.c.lease_expires_at <= now,
                    ),
                )
                .order_by(logical_job.c.available_at, logical_job.c.created_at, logical_job.c.id)
                .limit(1)
                # The scope is the ownership serialization point.  Lock it
                # before the job so two jobs in one checkpoint cannot both be
                # claimed while their scope still appears free.
                .with_for_update(of=lease_scope, skip_locked=True)
            ).mappings().first()
            if candidate is None:
                return None

            scope = conn.execute(
                select(lease_scope)
                .where(lease_scope.c.id == candidate["lease_scope_id"])
                .with_for_update()
            ).mappings().one()
            if scope["current_execution_id"] is not None:
                _expire_scope_owner(
                    conn,
                    scope=scope,
                    now=now,
                    reason="claim reclaimed an expired scope",
                )
                scope = conn.execute(
                    select(lease_scope).where(lease_scope.c.id == scope["id"]).with_for_update()
                ).mappings().one()
                if scope["current_execution_id"] is not None:
                    return None

            job = conn.execute(
                select(logical_job).where(logical_job.c.id == candidate["job_id"]).with_for_update()
            ).mappings().one()
            if job["job_state"] not in {"queued", "retry_waiting"} or job["available_at"] > now:
                return None

            attempt_no = job["attempt_count"] + 1
            token = scope["fencing_token"] + 1
            execution_id = uuid4()
            expires_at = now + timedelta(seconds=lease_seconds)
            conn.execute(
                execution.insert().values(
                    id=execution_id,
                    logical_job_id=job["id"],
                    lease_scope_id=scope["id"],
                    execution_key=job["execution_key"],
                    attempt_no=attempt_no,
                    owner_id=owner_id,
                    fencing_token=token,
                    execution_state="running",
                    started_at=now,
                    completed_at=None,
                    failure_code=None,
                    failure_detail=None,
                )
            )
            conn.execute(
                execution_lease.insert().values(
                    id=uuid4(),
                    execution_id=execution_id,
                    lease_scope_id=scope["id"],
                    owner_id=owner_id,
                    fencing_token=token,
                    lease_expires_at=expires_at,
                    last_heartbeat_at=now,
                    lease_state="active",
                    created_at=now,
                    released_at=None,
                )
            )
            if conn.execute(
                update(lease_scope)
                .where(
                    lease_scope.c.id == scope["id"],
                    lease_scope.c.current_execution_id.is_(None),
                    lease_scope.c.fencing_token == scope["fencing_token"],
                )
                .values(
                    fencing_token=token,
                    current_execution_id=execution_id,
                    current_owner_id=owner_id,
                    lease_expires_at=expires_at,
                    last_heartbeat_at=now,
                    record_version=lease_scope.c.record_version + 1,
                    updated_at=now,
                )
            ).rowcount != 1:
                raise InvariantViolation("lease scope ownership changed while claiming")
            if conn.execute(
                update(logical_job)
                .where(logical_job.c.id == job["id"], logical_job.c.job_state.in_(["queued", "retry_waiting"]))
                .values(job_state="running", attempt_count=attempt_no, updated_at=now)
            ).rowcount != 1:
                raise InvariantViolation("logical job changed while claiming")
            item = conn.execute(
                select(checkpoint_item)
                .where(
                    checkpoint_item.c.checkpoint_id == job["checkpoint_id"],
                    checkpoint_item.c.stable_item_key == job["stable_item_key"],
                )
                .with_for_update()
            ).mappings().one()
            conn.execute(
                update(checkpoint_item)
                .where(checkpoint_item.c.id == item["id"])
                .values(
                    current_disposition="running",
                    unresolved_gap=True,
                    last_execution_id=execution_id,
                    last_fencing_token=token,
                    updated_at=now,
                )
            )
            _append_disposition(
                conn,
                item=item,
                job_id=job["id"],
                execution_id=execution_id,
                attempt_no=attempt_no,
                disposition="claimed",
                unresolved_gap=True,
                detail=f"owner={owner_id}",
                created_at=now,
            )
            _append_lease_event(
                conn,
                scope_id=scope["id"],
                execution_id=execution_id,
                owner_id=owner_id,
                fencing_token=token,
                event_type="claimed",
                detail=f"attempt={attempt_no}",
                created_at=now,
            )
            if fault_hook is not None:
                fault_hook("after_claim_before_commit")
            return JobClaim(
                job_id=job["id"],
                checkpoint_id=job["checkpoint_id"],
                stable_item_key=job["stable_item_key"],
                execution_id=execution_id,
                lease_scope_id=scope["id"],
                execution_key=job["execution_key"],
                owner_id=owner_id,
                fencing_token=token,
                attempt_no=attempt_no,
                payload_json=job["payload_json"],
            )

    def heartbeat(self, claim: JobClaim, *, lease_seconds: float = 30.0) -> datetime:
        if lease_seconds <= 0:
            raise ValueError("lease_seconds must be positive")
        try:
            with self.engine.begin() as conn:
                now = _db_now(conn)
                scope, current_execution, lease, _ = _load_owned_rows(conn, claim, now=now)
                expires_at = now + timedelta(seconds=lease_seconds)
                conn.execute(
                    update(execution_lease)
                    .where(
                        execution_lease.c.execution_id == claim.execution_id,
                        execution_lease.c.owner_id == claim.owner_id,
                        execution_lease.c.fencing_token == claim.fencing_token,
                        execution_lease.c.lease_state == "active",
                    )
                    .values(lease_expires_at=expires_at, last_heartbeat_at=now)
                )
                conn.execute(
                    update(lease_scope)
                    .where(
                        lease_scope.c.id == claim.lease_scope_id,
                        lease_scope.c.current_execution_id == claim.execution_id,
                        lease_scope.c.current_owner_id == claim.owner_id,
                        lease_scope.c.fencing_token == claim.fencing_token,
                    )
                    .values(lease_expires_at=expires_at, last_heartbeat_at=now, record_version=lease_scope.c.record_version + 1, updated_at=now)
                )
                _append_lease_event(
                    conn,
                    scope_id=scope["id"],
                    execution_id=current_execution["id"],
                    owner_id=claim.owner_id,
                    fencing_token=claim.fencing_token,
                    event_type="heartbeat",
                    created_at=now,
                )
                return expires_at
        except StaleExecutionError as exc:
            _record_stale_rejection(self.engine, claim, str(exc))
            raise

    def complete(self, claim: JobClaim, *, result_text: str, fault_hook: FaultHook | None = None) -> CompletionResult:
        try:
            with self.engine.begin() as conn:
                now = _db_now(conn)
                scope, current_execution, lease, job = _load_owned_rows(conn, claim, now=now)
                item = conn.execute(
                    select(checkpoint_item)
                    .where(
                        checkpoint_item.c.checkpoint_id == job["checkpoint_id"],
                        checkpoint_item.c.stable_item_key == job["stable_item_key"],
                    )
                    .with_for_update()
                ).mappings().one()
                mutation_id = uuid4()
                conn.execute(
                    protected_mutation.insert().values(
                        id=mutation_id,
                        logical_job_id=job["id"],
                        checkpoint_id=job["checkpoint_id"],
                        stable_item_key=job["stable_item_key"],
                        execution_id=current_execution["id"],
                        fencing_token=claim.fencing_token,
                        value_hash=digest(result_text),
                        value_text=result_text,
                        applied_at=now,
                    )
                )
                if fault_hook is not None:
                    fault_hook("after_protected_mutation_before_commit")
                conn.execute(
                    update(execution)
                    .where(execution.c.id == current_execution["id"])
                    .values(execution_state="completed", completed_at=now)
                )
                conn.execute(
                    update(logical_job)
                    .where(logical_job.c.id == job["id"])
                    .values(job_state="completed", updated_at=now)
                )
                conn.execute(
                    update(checkpoint_item)
                    .where(checkpoint_item.c.id == item["id"])
                    .values(current_disposition="completed", unresolved_gap=False, updated_at=now)
                )
                _append_disposition(
                    conn,
                    item=item,
                    job_id=job["id"],
                    execution_id=current_execution["id"],
                    attempt_no=current_execution["attempt_no"],
                    disposition="completed",
                    unresolved_gap=False,
                    detail="protected mutation committed",
                    created_at=now,
                )
                self._update_checkpoint_coverage(
                    conn,
                    checkpoint_id=job["checkpoint_id"],
                    completed_job_id=job["id"],
                    completed_item_key=job["stable_item_key"],
                    completed_at=now,
                )
                _append_lease_event(
                    conn,
                    scope_id=scope["id"],
                    execution_id=current_execution["id"],
                    owner_id=claim.owner_id,
                    fencing_token=claim.fencing_token,
                    event_type="released",
                    detail="completed",
                    created_at=now,
                )
                _release_scope(conn, scope=scope, lease=lease, now=now, lease_state="released")
                return CompletionResult("processed", mutation_id, claim.execution_id, claim.fencing_token)
        except StaleExecutionError as exc:
            _record_stale_rejection(self.engine, claim, str(exc))
            raise

    def fail(
        self,
        claim: JobClaim,
        *,
        failure_code: str,
        detail: str,
        retryable: bool = True,
        backoff_seconds: float = 0.0,
    ) -> FailureResult:
        if backoff_seconds < 0:
            raise ValueError("backoff_seconds cannot be negative")
        try:
            with self.engine.begin() as conn:
                now = _db_now(conn)
                scope, current_execution, lease, job = _load_owned_rows(conn, claim, now=now)
                item = conn.execute(
                    select(checkpoint_item)
                    .where(
                        checkpoint_item.c.checkpoint_id == job["checkpoint_id"],
                        checkpoint_item.c.stable_item_key == job["stable_item_key"],
                    )
                    .with_for_update()
                ).mappings().one()
                will_retry = retryable and job["attempt_count"] < job["max_attempts"]
                next_job_state = "retry_waiting" if will_retry else "dead_letter"
                next_disposition = "failed_retryable" if will_retry else "needs_review"
                conn.execute(
                    update(execution)
                    .where(execution.c.id == current_execution["id"])
                    .values(execution_state="failed", failure_code=failure_code, failure_detail=detail, completed_at=now)
                )
                conn.execute(
                    update(logical_job)
                    .where(logical_job.c.id == job["id"])
                    .values(
                        job_state=next_job_state,
                        available_at=now + timedelta(seconds=backoff_seconds),
                        updated_at=now,
                    )
                )
                conn.execute(
                    update(checkpoint_item)
                    .where(checkpoint_item.c.id == item["id"])
                    .values(current_disposition=next_disposition, unresolved_gap=True, updated_at=now)
                )
                _append_disposition(
                    conn,
                    item=item,
                    job_id=job["id"],
                    execution_id=current_execution["id"],
                    attempt_no=current_execution["attempt_no"],
                    disposition=next_disposition,
                    unresolved_gap=True,
                    detail=f"{failure_code}: {detail}",
                    created_at=now,
                )
                _append_lease_event(
                    conn,
                    scope_id=scope["id"],
                    execution_id=current_execution["id"],
                    owner_id=claim.owner_id,
                    fencing_token=claim.fencing_token,
                    event_type="released",
                    detail=failure_code,
                    created_at=now,
                )
                _release_scope(conn, scope=scope, lease=lease, now=now, lease_state="released")
                return FailureResult(next_disposition, will_retry, claim.execution_id, claim.fencing_token)
        except StaleExecutionError as exc:
            _record_stale_rejection(self.engine, claim, str(exc))
            raise

    def cancel(self, claim: JobClaim, *, reason: str) -> None:
        try:
            with self.engine.begin() as conn:
                now = _db_now(conn)
                scope, current_execution, lease, job = _load_owned_rows(conn, claim, now=now)
                item = conn.execute(
                    select(checkpoint_item)
                    .where(
                        checkpoint_item.c.checkpoint_id == job["checkpoint_id"],
                        checkpoint_item.c.stable_item_key == job["stable_item_key"],
                    )
                    .with_for_update()
                ).mappings().one()
                conn.execute(
                    update(execution)
                    .where(execution.c.id == current_execution["id"])
                    .values(execution_state="cancelled", completed_at=now, failure_code="CANCELLED", failure_detail=reason)
                )
                conn.execute(update(logical_job).where(logical_job.c.id == job["id"]).values(job_state="cancelled", updated_at=now))
                conn.execute(
                    update(checkpoint_item)
                    .where(checkpoint_item.c.id == item["id"])
                    .values(current_disposition="cancelled", unresolved_gap=True, updated_at=now)
                )
                _append_disposition(
                    conn,
                    item=item,
                    job_id=job["id"],
                    execution_id=current_execution["id"],
                    attempt_no=current_execution["attempt_no"],
                    disposition="cancelled",
                    unresolved_gap=True,
                    detail=reason,
                    created_at=now,
                )
                _append_lease_event(
                    conn,
                    scope_id=scope["id"],
                    execution_id=current_execution["id"],
                    owner_id=claim.owner_id,
                    fencing_token=claim.fencing_token,
                    event_type="cancelled",
                    detail=reason,
                    created_at=now,
                )
                _release_scope(conn, scope=scope, lease=lease, now=now, lease_state="revoked")
        except StaleExecutionError as exc:
            _record_stale_rejection(self.engine, claim, str(exc))
            raise

    def _update_checkpoint_coverage(
        self,
        conn: Connection,
        *,
        checkpoint_id: UUID,
        completed_job_id: UUID,
        completed_item_key: str,
        completed_at: datetime,
    ) -> None:
        cp = conn.execute(select(checkpoint).where(checkpoint.c.id == checkpoint_id).with_for_update()).mappings().one()
        items = conn.execute(
            select(checkpoint_item)
            .where(checkpoint_item.c.checkpoint_id == checkpoint_id)
            .order_by(checkpoint_item.c.stable_item_key)
        ).mappings().all()
        covered = bool(items) and all(item["current_disposition"] == "completed" for item in items)
        jobs = conn.execute(
            select(logical_job.c.id, logical_job.c.stable_item_key)
            .where(logical_job.c.checkpoint_id == checkpoint_id)
        ).mappings().all()
        jobs_by_key = {row["stable_item_key"]: row["id"] for row in jobs}

        previous_key = cp["last_stable_item_key"]
        if previous_key is not None and previous_key not in jobs_by_key:
            raise InvariantViolation("checkpoint watermark references a missing logical job")

        # The watermark is a contiguous lexicographic prefix, never merely the
        # most recently completed item.  This prevents item B from advancing
        # past an unresolved item A and making a later resume skip A.
        watermark_key = previous_key
        watermark_job_id = cp["last_completed_job_id"]
        watermark_advanced = False
        for item in items:
            if previous_key is not None and item["stable_item_key"] <= previous_key:
                if item["current_disposition"] != "completed":
                    raise InvariantViolation("checkpoint contains an unresolved item before its watermark")
                continue
            if item["current_disposition"] != "completed":
                break
            watermark_key = item["stable_item_key"]
            watermark_job_id = jobs_by_key[item["stable_item_key"]]
            watermark_advanced = True

        last_completed_at = completed_at if watermark_advanced else cp["last_completed_at"]
        last_job_id = watermark_job_id
        last_item_key = watermark_key
        conn.execute(
            update(checkpoint)
            .where(checkpoint.c.id == checkpoint_id)
            .values(
                last_stable_item_key=last_item_key,
                last_completed_job_id=last_job_id,
                last_completed_at=last_completed_at,
                coverage_state="covered" if covered else "partial",
                unresolved_gap=not covered,
                updated_at=completed_at,
            )
        )

    def checkpoint(self, scope_key: str) -> dict:
        with self.engine.connect() as conn:
            row = conn.execute(select(checkpoint).where(checkpoint.c.scope_key == scope_key)).mappings().first()
            if row is None:
                raise KeyError(scope_key)
            return dict(row)

    def job(self, job_id: UUID) -> dict:
        with self.engine.connect() as conn:
            row = conn.execute(select(logical_job).where(logical_job.c.id == job_id)).mappings().one()
            return dict(row)
