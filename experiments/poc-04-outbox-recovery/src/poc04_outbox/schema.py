from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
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

# These are references only. The POC-03 Alembic baseline owns their DDL.
source = Table("source", metadata, Column("id", Uuid(as_uuid=True), primary_key=True))
source_entry_point = Table(
    "source_entry_point", metadata, Column("id", Uuid(as_uuid=True), primary_key=True)
)
collection_run = Table(
    "collection_run", metadata, Column("id", Uuid(as_uuid=True), primary_key=True)
)
observation = Table(
    "observation", metadata, Column("id", Uuid(as_uuid=True), primary_key=True)
)
observation_content_link = Table(
    "observation_content_link", metadata, Column("id", Uuid(as_uuid=True), primary_key=True)
)
content_version = Table(
    "content_version", metadata, Column("id", Uuid(as_uuid=True), primary_key=True)
)
normalized_data = Table(
    "normalized_data", metadata, Column("id", Uuid(as_uuid=True), primary_key=True)
)

processing_intent = Table(
    "poc04_processing_intent",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("logical_execution_key", String(500), nullable=False),
    Column("idempotency_key", String(500), nullable=False),
    Column("source_id", Uuid(as_uuid=True), ForeignKey(source.c.id, ondelete="RESTRICT"), nullable=False),
    Column("entry_point_id", Uuid(as_uuid=True), ForeignKey(source_entry_point.c.id, ondelete="RESTRICT"), nullable=False),
    Column("collection_run_id", Uuid(as_uuid=True), ForeignKey(collection_run.c.id, ondelete="RESTRICT"), nullable=False),
    Column("mode", String(20), nullable=False),
    Column("stable_item_key", Text, nullable=False),
    Column("observation_id", Uuid(as_uuid=True), ForeignKey(observation.c.id, ondelete="RESTRICT"), nullable=False),
    Column("content_version_id", Uuid(as_uuid=True), ForeignKey(content_version.c.id, ondelete="RESTRICT"), nullable=False),
    Column("observation_content_link_id", Uuid(as_uuid=True), nullable=False),
    Column("stage_key", String(80), nullable=False),
    Column("processor_version", String(100), nullable=False),
    Column("input_hash", String(64), nullable=False),
    Column("payload_json", Text, nullable=False),
    Column("intent_state", String(30), nullable=False),
    Column("unresolved_gap", Boolean, nullable=False),
    Column("failure_code", String(100), nullable=True),
    Column("failure_detail", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("completed_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint("logical_execution_key", name="uq_poc04_intent_logical_key"),
    UniqueConstraint("idempotency_key", name="uq_poc04_intent_idempotency_key"),
    CheckConstraint(
        "intent_state IN ('pending', 'processing', 'succeeded', 'failed', 'unresolved')",
        name="intent_state",
    ),
    Index("ix_poc04_intent_scope", "source_id", "entry_point_id", "stage_key", "stable_item_key"),
)

intent_observation = Table(
    "poc04_intent_observation",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("intent_id", Uuid(as_uuid=True), ForeignKey(processing_intent.c.id, ondelete="CASCADE"), nullable=False),
    Column("source_id", Uuid(as_uuid=True), ForeignKey(source.c.id, ondelete="RESTRICT"), nullable=False),
    Column("entry_point_id", Uuid(as_uuid=True), ForeignKey(source_entry_point.c.id, ondelete="RESTRICT"), nullable=False),
    Column("collection_run_id", Uuid(as_uuid=True), ForeignKey(collection_run.c.id, ondelete="RESTRICT"), nullable=False),
    Column("mode", String(20), nullable=False),
    Column("stage_key", String(80), nullable=False),
    Column("stable_item_key", Text, nullable=False),
    Column("observation_id", Uuid(as_uuid=True), ForeignKey(observation.c.id, ondelete="RESTRICT"), nullable=False),
    Column("content_version_id", Uuid(as_uuid=True), ForeignKey(content_version.c.id, ondelete="RESTRICT"), nullable=False),
    Column("observation_content_link_id", Uuid(as_uuid=True), ForeignKey(observation_content_link.c.id, ondelete="RESTRICT"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("intent_id", "observation_id", name="uq_poc04_intent_observation"),
    Index("ix_poc04_intent_observation_scope", "source_id", "entry_point_id", "mode", "stable_item_key"),
)

outbox_message = Table(
    "poc04_outbox_message",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("intent_id", Uuid(as_uuid=True), ForeignKey(processing_intent.c.id, ondelete="CASCADE"), nullable=False),
    Column("message_key", String(500), nullable=False),
    Column("delivery_state", String(30), nullable=False),
    Column("attempt_count", Integer, nullable=False),
    Column("last_error_code", String(100), nullable=True),
    Column("last_error_detail", Text, nullable=True),
    Column("first_dispatched_at", DateTime(timezone=True), nullable=True),
    Column("last_dispatched_at", DateTime(timezone=True), nullable=True),
    Column("acknowledged_at", DateTime(timezone=True), nullable=True),
    Column("retry_eligible_at", DateTime(timezone=True), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("intent_id", name="uq_poc04_outbox_intent"),
    UniqueConstraint("message_key", name="uq_poc04_outbox_message_key"),
    CheckConstraint(
        "delivery_state IN ('pending', 'dispatched', 'acked', 'failed')",
        name="delivery_state",
    ),
    CheckConstraint("attempt_count >= 0", name="attempt_count_nonnegative"),
    Index("ix_poc04_outbox_dispatch", "delivery_state", "created_at"),
)

consumer_receipt = Table(
    "poc04_consumer_receipt",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("idempotency_key", String(500), nullable=False),
    Column("intent_id", Uuid(as_uuid=True), ForeignKey(processing_intent.c.id, ondelete="RESTRICT"), nullable=False),
    Column("input_hash", String(64), nullable=False),
    Column("normalized_data_id", Uuid(as_uuid=True), ForeignKey(normalized_data.c.id, ondelete="RESTRICT"), nullable=False),
    Column("processing_state", String(30), nullable=False),
    Column("processed_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("idempotency_key", name="uq_poc04_receipt_idempotency_key"),
    UniqueConstraint("intent_id", name="uq_poc04_receipt_intent"),
    CheckConstraint("processing_state = 'succeeded'", name="receipt_success_only"),
)

failure_record = Table(
    "poc04_failure_record",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("logical_execution_key", String(500), nullable=False),
    Column("intent_id", Uuid(as_uuid=True), ForeignKey(processing_intent.c.id, ondelete="SET NULL"), nullable=True),
    Column("outbox_id", Uuid(as_uuid=True), ForeignKey(outbox_message.c.id, ondelete="SET NULL"), nullable=True),
    Column("stage_key", String(80), nullable=False),
    Column("failure_code", String(100), nullable=False),
    Column("failure_detail", Text, nullable=False),
    Column("attempt_no", Integer, nullable=False),
    Column("retryable", Boolean, nullable=False),
    Column("disposition", String(30), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("resolved_at", DateTime(timezone=True), nullable=True),
    CheckConstraint("attempt_no >= 1", name="failure_attempt_positive"),
    CheckConstraint("disposition IN ('open', 'resolved', 'needs_review')", name="failure_disposition"),
    Index("ix_poc04_failure_logical", "logical_execution_key", "created_at"),
)

reconciliation_issue = Table(
    "poc04_reconciliation_issue",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("issue_kind", String(80), nullable=False),
    Column("entity_kind", String(80), nullable=False),
    Column("entity_key", String(1200), nullable=False),
    Column("detail", Text, nullable=False),
    Column("disposition", String(30), nullable=False),
    Column("detected_at", DateTime(timezone=True), nullable=False),
    Column("resolved_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint("issue_kind", "entity_kind", "entity_key", "disposition", name="uq_poc04_reconciliation_issue"),
    CheckConstraint("disposition IN ('open', 'resolved')", name="reconciliation_disposition"),
)

processing_watermark = Table(
    "poc04_processing_watermark",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("source_id", Uuid(as_uuid=True), ForeignKey(source.c.id, ondelete="RESTRICT"), nullable=False),
    Column("entry_point_id", Uuid(as_uuid=True), ForeignKey(source_entry_point.c.id, ondelete="RESTRICT"), nullable=False),
    Column("mode", String(20), nullable=False),
    Column("stage_key", String(80), nullable=False),
    Column("last_collection_run_id", Uuid(as_uuid=True), ForeignKey(collection_run.c.id, ondelete="RESTRICT"), nullable=True),
    Column("last_stable_item_key", Text, nullable=True),
    Column("last_completed_intent_id", Uuid(as_uuid=True), ForeignKey(processing_intent.c.id, ondelete="RESTRICT"), nullable=True),
    Column("last_observation_at", DateTime(timezone=True), nullable=True),
    Column("last_completed_at", DateTime(timezone=True), nullable=True),
    Column("coverage_state", String(30), nullable=False),
    Column("unresolved_gap", Boolean, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("source_id", "entry_point_id", "mode", "stage_key", name="uq_poc04_watermark_scope"),
    CheckConstraint("coverage_state IN ('covered', 'partial', 'unknown')", name="watermark_coverage_state"),
)

TABLES = (
    processing_intent,
    intent_observation,
    outbox_message,
    consumer_receipt,
    failure_record,
    reconciliation_issue,
    processing_watermark,
)
