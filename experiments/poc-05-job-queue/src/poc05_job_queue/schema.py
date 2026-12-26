from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
)


metadata = MetaData(
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
)

# POC-03 tables are owned by the POC-03 baseline migration. These references
# let POC-05 keep the queue/checkpoint scope tied to the existing source model.
source = Table("source", metadata, Column("id", Uuid(as_uuid=True), primary_key=True))
source_entry_point = Table(
    "source_entry_point",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("source_id", Uuid(as_uuid=True), nullable=False),
    UniqueConstraint("id", "source_id", name="uq_poc05_ref_entry_point_source"),
)

checkpoint = Table(
    "poc05_checkpoint",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("scope_key", String(500), nullable=False),
    Column("source_id", Uuid(as_uuid=True), ForeignKey(source.c.id, ondelete="RESTRICT"), nullable=False),
    Column("entry_point_id", Uuid(as_uuid=True), nullable=False),
    Column("mode", String(20), nullable=False),
    Column("stage_key", String(80), nullable=False),
    Column("last_stable_item_key", Text, nullable=True),
    Column("last_completed_job_id", Uuid(as_uuid=True), nullable=True),
    Column("last_completed_at", DateTime(timezone=True), nullable=True),
    Column("coverage_state", String(30), nullable=False),
    Column("unresolved_gap", Boolean, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    ForeignKeyConstraint(
        ["entry_point_id", "source_id"],
        ["source_entry_point.id", "source_entry_point.source_id"],
        ondelete="RESTRICT",
        name="fk_poc05_checkpoint_entry_point_source",
    ),
    UniqueConstraint("scope_key", name="uq_poc05_checkpoint_scope_key"),
    CheckConstraint(
        "coverage_state IN ('unknown', 'partial', 'covered')",
        name="coverage_state",
    ),
    Index("ix_poc05_checkpoint_scope", "source_id", "entry_point_id", "mode", "stage_key"),
)

lease_scope = Table(
    "poc05_lease_scope",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("scope_key", String(500), nullable=False),
    Column("fencing_token", BigInteger, nullable=False),
    Column("current_execution_id", Uuid(as_uuid=True), nullable=True),
    Column("current_owner_id", String(200), nullable=True),
    Column("lease_expires_at", DateTime(timezone=True), nullable=True),
    Column("last_heartbeat_at", DateTime(timezone=True), nullable=True),
    Column("record_version", BigInteger, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("scope_key", name="uq_poc05_lease_scope_key"),
    CheckConstraint("fencing_token >= 0", name="fencing_token_nonnegative"),
    CheckConstraint("record_version >= 0", name="record_version_nonnegative"),
)

logical_job = Table(
    "poc05_logical_job",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("checkpoint_id", Uuid(as_uuid=True), ForeignKey(checkpoint.c.id, ondelete="RESTRICT"), nullable=False),
    Column("stable_item_key", Text, nullable=False),
    Column("idempotency_key", String(500), nullable=False),
    Column("execution_key", String(500), nullable=False),
    Column("payload_hash", String(64), nullable=False),
    Column("payload_json", Text, nullable=False),
    Column("job_state", String(30), nullable=False),
    Column("attempt_count", Integer, nullable=False),
    Column("max_attempts", Integer, nullable=False),
    Column("available_at", DateTime(timezone=True), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("idempotency_key", name="uq_poc05_job_idempotency_key"),
    UniqueConstraint("checkpoint_id", "stable_item_key", name="uq_poc05_job_checkpoint_item"),
    CheckConstraint(
        "job_state IN ('queued', 'running', 'retry_waiting', 'completed', 'cancelled', 'dead_letter')",
        name="job_state",
    ),
    CheckConstraint("attempt_count >= 0", name="attempt_count_nonnegative"),
    CheckConstraint("max_attempts >= 1", name="max_attempts_positive"),
    Index("ix_poc05_job_claim", "job_state", "available_at", "created_at"),
)

checkpoint_item = Table(
    "poc05_checkpoint_item",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("checkpoint_id", Uuid(as_uuid=True), ForeignKey(checkpoint.c.id, ondelete="CASCADE"), nullable=False),
    Column("stable_item_key", Text, nullable=False),
    Column("current_disposition", String(30), nullable=False),
    Column("unresolved_gap", Boolean, nullable=False),
    Column("last_execution_id", Uuid(as_uuid=True), nullable=True),
    Column("last_fencing_token", BigInteger, nullable=True),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("checkpoint_id", "stable_item_key", name="uq_poc05_checkpoint_item_key"),
    CheckConstraint(
        "current_disposition IN ('queued', 'running', 'completed', 'failed_retryable', 'needs_review', 'cancelled')",
        name="current_disposition",
    ),
    Index("ix_poc05_checkpoint_item_state", "checkpoint_id", "current_disposition"),
)

execution = Table(
    "poc05_execution",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("logical_job_id", Uuid(as_uuid=True), ForeignKey(logical_job.c.id, ondelete="RESTRICT"), nullable=False),
    Column("lease_scope_id", Uuid(as_uuid=True), ForeignKey(lease_scope.c.id, ondelete="RESTRICT"), nullable=False),
    Column("execution_key", String(500), nullable=False),
    Column("attempt_no", Integer, nullable=False),
    Column("owner_id", String(200), nullable=False),
    Column("fencing_token", BigInteger, nullable=False),
    Column("execution_state", String(30), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("completed_at", DateTime(timezone=True), nullable=True),
    Column("failure_code", String(100), nullable=True),
    Column("failure_detail", Text, nullable=True),
    UniqueConstraint("logical_job_id", "attempt_no", name="uq_poc05_execution_attempt"),
    CheckConstraint("attempt_no >= 1", name="attempt_no_positive"),
    CheckConstraint("fencing_token >= 1", name="fencing_token_positive"),
    CheckConstraint(
        "execution_state IN ('running', 'completed', 'failed', 'expired', 'stale', 'cancelled')",
        name="execution_state",
    ),
    Index("ix_poc05_execution_key", "execution_key", "logical_job_id"),
)

execution_lease = Table(
    "poc05_execution_lease",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("execution_id", Uuid(as_uuid=True), ForeignKey(execution.c.id, ondelete="RESTRICT"), nullable=False),
    Column("lease_scope_id", Uuid(as_uuid=True), ForeignKey(lease_scope.c.id, ondelete="RESTRICT"), nullable=False),
    Column("owner_id", String(200), nullable=False),
    Column("fencing_token", BigInteger, nullable=False),
    Column("lease_expires_at", DateTime(timezone=True), nullable=False),
    Column("last_heartbeat_at", DateTime(timezone=True), nullable=False),
    Column("lease_state", String(30), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("released_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint("execution_id", name="uq_poc05_execution_lease_execution"),
    CheckConstraint(
        "lease_state IN ('active', 'expired', 'released', 'revoked', 'stale')",
        name="lease_state",
    ),
    Index("ix_poc05_lease_expiry", "lease_state", "lease_expires_at"),
)

checkpoint_item_disposition = Table(
    "poc05_checkpoint_item_disposition",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("checkpoint_item_id", Uuid(as_uuid=True), ForeignKey(checkpoint_item.c.id, ondelete="CASCADE"), nullable=False),
    Column("checkpoint_id", Uuid(as_uuid=True), ForeignKey(checkpoint.c.id, ondelete="CASCADE"), nullable=False),
    Column("stable_item_key", Text, nullable=False),
    Column("job_id", Uuid(as_uuid=True), ForeignKey(logical_job.c.id, ondelete="RESTRICT"), nullable=False),
    Column("execution_id", Uuid(as_uuid=True), ForeignKey(execution.c.id, ondelete="RESTRICT"), nullable=True),
    Column("attempt_no", Integer, nullable=False),
    Column("disposition", String(30), nullable=False),
    Column("unresolved_gap", Boolean, nullable=False),
    Column("detail", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("attempt_no >= 0", name="disposition_attempt_nonnegative"),
    CheckConstraint(
        "disposition IN ('queued', 'claimed', 'running', 'completed', 'failed_retryable', 'needs_review', 'cancelled', 'stale_execution')",
        name="disposition",
    ),
    Index("ix_poc05_disposition_item_time", "checkpoint_item_id", "created_at"),
)

protected_mutation = Table(
    "poc05_protected_mutation",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("logical_job_id", Uuid(as_uuid=True), ForeignKey(logical_job.c.id, ondelete="RESTRICT"), nullable=False),
    Column("checkpoint_id", Uuid(as_uuid=True), ForeignKey(checkpoint.c.id, ondelete="RESTRICT"), nullable=False),
    Column("stable_item_key", Text, nullable=False),
    Column("execution_id", Uuid(as_uuid=True), ForeignKey(execution.c.id, ondelete="RESTRICT"), nullable=False),
    Column("fencing_token", BigInteger, nullable=False),
    Column("value_hash", String(64), nullable=False),
    Column("value_text", Text, nullable=False),
    Column("applied_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("logical_job_id", name="uq_poc05_mutation_job"),
    CheckConstraint("fencing_token >= 1", name="mutation_fencing_positive"),
)

lease_event = Table(
    "poc05_lease_event",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("lease_scope_id", Uuid(as_uuid=True), ForeignKey(lease_scope.c.id, ondelete="RESTRICT"), nullable=False),
    Column("execution_id", Uuid(as_uuid=True), ForeignKey(execution.c.id, ondelete="RESTRICT"), nullable=False),
    Column("owner_id", String(200), nullable=False),
    Column("fencing_token", BigInteger, nullable=False),
    Column("event_type", String(40), nullable=False),
    Column("detail", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "event_type IN ('claimed', 'heartbeat', 'released', 'expired', 'stale_rejected', 'cancelled')",
        name="event_type",
    ),
    Index("ix_poc05_lease_event_scope_time", "lease_scope_id", "created_at"),
)


TABLES = (
    checkpoint,
    lease_scope,
    logical_job,
    checkpoint_item,
    execution,
    execution_lease,
    checkpoint_item_disposition,
    protected_mutation,
    lease_event,
)
