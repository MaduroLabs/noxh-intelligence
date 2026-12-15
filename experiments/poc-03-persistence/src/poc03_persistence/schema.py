from __future__ import annotations

from sqlalchemy import (
    BigInteger,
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


def uuid_column(name: str, **kwargs):
    return Column(name, Uuid(as_uuid=True), **kwargs)


source = Table(
    "source",
    metadata,
    uuid_column("id", primary_key=True),
    Column("business_key", String(200), nullable=False),
    Column("name", String(500), nullable=False),
    Column("publisher_type", String(80), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("business_key", name="uq_source_business_key"),
)

source_entry_point = Table(
    "source_entry_point",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column("source_id", ForeignKey("source.id", ondelete="CASCADE"), nullable=False),
    Column("entry_point_kind", String(40), nullable=False),
    Column("locator", Text, nullable=False),
    Column("canonical_url", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("source_id", "locator", name="uq_entry_point_source_locator"),
    Index("ix_entry_point_source_kind", "source_id", "entry_point_kind"),
)

raw_evidence = Table(
    "raw_evidence",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column("source_id", ForeignKey("source.id", ondelete="RESTRICT"), nullable=False),
    Column("storage_key", String(1000), nullable=False),
    Column("raw_hash", String(64), nullable=False),
    Column("content_type", String(255), nullable=True),
    Column("size_bytes", BigInteger, nullable=True),
    Column("availability_state", String(30), nullable=False),
    Column("purged_at", DateTime(timezone=True), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("storage_key", name="uq_raw_evidence_storage_key"),
    CheckConstraint(
        "availability_state IN ('available', 'unavailable', 'purged', 'missing')",
        name="raw_availability_state",
    ),
)

source_item = Table(
    "source_item",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column("source_id", ForeignKey("source.id", ondelete="CASCADE"), nullable=False),
    Column("identity_key", String(1200), nullable=False),
    Column("native_id", String(500), nullable=True),
    Column("canonical_url", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("source_id", "identity_key", name="uq_source_item_identity"),
    Index("ix_source_item_source_native", "source_id", "native_id"),
)

content_version = Table(
    "content_version",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column(
        "source_item_id",
        ForeignKey("source_item.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("source_content_hash", String(64), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "source_item_id",
        "source_content_hash",
        name="uq_content_version_source_hash",
    ),
    Index("ix_content_version_source_item", "source_item_id", "created_at"),
)

collection_run = Table(
    "collection_run",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column("source_id", ForeignKey("source.id", ondelete="RESTRICT"), nullable=False),
    uuid_column(
        "entry_point_id",
        ForeignKey("source_entry_point.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("run_mode", String(20), nullable=False),
    Column("run_state", String(30), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("ended_at", DateTime(timezone=True), nullable=True),
    CheckConstraint("run_mode IN ('backfill', 'incremental', 'manual')", name="run_mode"),
    CheckConstraint(
        "run_state IN ('created', 'running', 'completed', 'failed', 'cancelled')",
        name="run_state",
    ),
)

observation = Table(
    "observation",
    metadata,
    uuid_column("id", primary_key=True),
    Column("observation_key", String(500), nullable=False),
    uuid_column("source_id", ForeignKey("source.id", ondelete="RESTRICT"), nullable=False),
    uuid_column(
        "entry_point_id",
        ForeignKey("source_entry_point.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    uuid_column(
        "collection_run_id",
        ForeignKey("collection_run.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    uuid_column(
        "source_item_id",
        ForeignKey("source_item.id", ondelete="SET NULL"),
        nullable=True,
    ),
    uuid_column(
        "raw_evidence_id",
        ForeignKey("raw_evidence.id", ondelete="SET NULL"),
        nullable=True,
    ),
    Column("locator", Text, nullable=False),
    Column("observation_state", String(30), nullable=False),
    Column("observed_at", DateTime(timezone=True), nullable=False),
    Column("failure_reason", Text, nullable=True),
    UniqueConstraint("observation_key", name="uq_observation_key"),
    Index("ix_observation_source_time", "source_id", "observed_at"),
    Index("ix_observation_source_item", "source_item_id", "observed_at"),
    CheckConstraint(
        "observation_state IN ('succeeded', 'failed', 'partial', 'access_limited')",
        name="observation_state",
    ),
)

observation_content_link = Table(
    "observation_content_link",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column(
        "observation_id",
        ForeignKey("observation.id", ondelete="CASCADE"),
        nullable=False,
    ),
    uuid_column(
        "content_version_id",
        ForeignKey("content_version.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("link_kind", String(30), nullable=False),
    Column("linked_at", DateTime(timezone=True), nullable=False),
    Column("link_reason", Text, nullable=True),
    UniqueConstraint(
        "observation_id",
        "content_version_id",
        "link_kind",
        name="uq_observation_content_link",
    ),
    CheckConstraint("link_kind IN ('observed', 'derived', 'relinked')", name="link_kind"),
)

normalized_data = Table(
    "normalized_data",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column(
        "observation_id",
        ForeignKey("observation.id", ondelete="CASCADE"),
        nullable=False,
    ),
    uuid_column(
        "content_version_id",
        ForeignKey("content_version.id", ondelete="RESTRICT"),
        nullable=True,
    ),
    Column("normalizer_version", String(100), nullable=False),
    Column("normalized_hash", String(64), nullable=False),
    Column("normalized_text", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "observation_id",
        "normalizer_version",
        name="uq_normalized_observation_normalizer",
    ),
    Index("ix_normalized_hash", "normalized_hash"),
)

execution = Table(
    "execution",
    metadata,
    uuid_column("id", primary_key=True),
    Column("logical_execution_key", String(500), nullable=False),
    Column("attempt", Integer, nullable=False),
    Column("protected_scope", String(500), nullable=False),
    Column("fencing_token", BigInteger, nullable=False),
    Column("execution_state", String(30), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("logical_execution_key", name="uq_execution_logical_key"),
    CheckConstraint("attempt >= 1", name="attempt_positive"),
    CheckConstraint("fencing_token >= 1", name="fencing_token_positive"),
    CheckConstraint(
        "execution_state IN ('leased', 'running', 'completed', 'failed', 'stale')",
        name="execution_state",
    ),
)

processing_run = Table(
    "processing_run",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column(
        "execution_id",
        ForeignKey("execution.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    uuid_column(
        "observation_id",
        ForeignKey("observation.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("stage_key", String(80), nullable=False),
    Column("processor_version", String(100), nullable=False),
    Column("stage_state", String(30), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("execution_id", "stage_key", name="uq_processing_execution_stage"),
    CheckConstraint(
        "stage_state IN ('pending', 'running', 'completed', 'failed', 'stale')",
        name="stage_state",
    ),
)

evidence_anchor = Table(
    "evidence_anchor",
    metadata,
    uuid_column("id", primary_key=True),
    uuid_column(
        "observation_id",
        ForeignKey("observation.id", ondelete="CASCADE"),
        nullable=False,
    ),
    uuid_column(
        "raw_evidence_id",
        ForeignKey("raw_evidence.id", ondelete="SET NULL"),
        nullable=True,
    ),
    uuid_column(
        "content_version_id",
        ForeignKey("content_version.id", ondelete="SET NULL"),
        nullable=True,
    ),
    uuid_column(
        "normalized_data_id",
        ForeignKey("normalized_data.id", ondelete="SET NULL"),
        nullable=True,
    ),
    Column("evidence_kind", String(30), nullable=False),
    Column("locator", Text, nullable=False),
    Column("page_number", Integer, nullable=True),
    Column("char_start", Integer, nullable=True),
    Column("char_end", Integer, nullable=True),
    Column("quote_hash", String(64), nullable=True),
    CheckConstraint(
        "raw_evidence_id IS NOT NULL OR content_version_id IS NOT NULL OR normalized_data_id IS NOT NULL",
        name="anchor_has_artifact",
    ),
    CheckConstraint("char_start IS NULL OR char_start >= 0", name="char_start_nonnegative"),
    CheckConstraint("char_end IS NULL OR char_end >= 0", name="char_end_nonnegative"),
)

audit_log = Table(
    "audit_log",
    metadata,
    uuid_column("id", primary_key=True),
    Column("aggregate_type", String(100), nullable=False),
    Column("aggregate_id", String(100), nullable=False),
    Column("operation", String(100), nullable=False),
    Column("before_ref", Text, nullable=True),
    Column("after_ref", Text, nullable=True),
    Column("reason", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)


TABLES = (
    source,
    source_entry_point,
    raw_evidence,
    source_item,
    content_version,
    collection_run,
    observation,
    observation_content_link,
    normalized_data,
    execution,
    processing_run,
    evidence_anchor,
    audit_log,
)
