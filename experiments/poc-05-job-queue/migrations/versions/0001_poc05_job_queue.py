"""Immutable DDL for the POC-05 queue, leases, fencing and checkpoint slice.

The POC-04 schema is a prerequisite database layer and is intentionally not
re-created here.  This revision owns only the prefixed POC-05 tables.
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_poc05_job_queue"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = sa.Uuid(as_uuid=True)
    ts = sa.DateTime(timezone=True)
    op.create_table(
        "poc05_logical_job",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("logical_key", sa.String(128), nullable=False),
        sa.Column("job_type", sa.String(120), nullable=False),
        sa.Column("stable_item_key", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("stage_key", sa.String(80), nullable=False),
        sa.Column("processor_version", sa.String(100), nullable=False),
        sa.Column("normalizer_version", sa.String(100), nullable=False),
        sa.Column("source_key", sa.Text(), nullable=False),
        sa.Column("entry_point_key", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(30), nullable=False),
        sa.Column("resource_scope_key", sa.Text(), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("disposition_rank", sa.BigInteger(), nullable=False),
        sa.Column("state", sa.String(40), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", ts, nullable=False),
        sa.Column("cancellation_requested", sa.Boolean(), nullable=False),
        sa.Column("unresolved_gap", sa.Boolean(), nullable=False),
        sa.Column("last_error_code", sa.String(120)),
        sa.Column("last_error_detail", sa.Text()),
        sa.Column("created_at", ts, nullable=False),
        sa.Column("updated_at", ts, nullable=False),
        sa.Column("completed_at", ts),
        sa.UniqueConstraint("logical_key", name="uq_poc05_job_logical_key"),
        sa.CheckConstraint("length(logical_key) <= 128", name="logical_key_bounded"),
        sa.CheckConstraint("attempt_count >= 0", name="attempt_count_nonnegative"),
        sa.CheckConstraint("disposition_rank >= 0", name="disposition_rank_nonnegative"),
        sa.CheckConstraint("state IN ('queued', 'running', 'retry_waiting', 'watermark_pending', 'succeeded', 'dead_letter', 'cancelled')", name="job_state"),
    )
    op.create_index("ix_poc05_job_claim", "poc05_logical_job", ["state", "next_attempt_at", "priority", "created_at"])

    op.create_table(
        "poc05_lease_scope",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("resource_scope_key", sa.Text(), nullable=False),
        sa.Column("current_execution_id", uuid),
        sa.Column("current_owner_id", sa.String(200)),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("lease_expires_at", ts),
        sa.Column("record_version", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", ts, nullable=False),
        sa.UniqueConstraint("resource_scope_key", name="uq_poc05_lease_scope_key"),
        sa.CheckConstraint("fencing_token >= 0", name="fencing_token_nonnegative"),
        sa.CheckConstraint("record_version >= 0", name="lease_record_version_nonnegative"),
    )

    op.create_table(
        "poc05_execution",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("job_id", uuid, sa.ForeignKey("poc05_logical_job.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_key", sa.String(128), nullable=False),
        sa.Column("attempt_no", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.String(200), nullable=False),
        sa.Column("resource_scope_key", sa.Text(), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("state", sa.String(40), nullable=False),
        sa.Column("created_at", ts, nullable=False),
        sa.Column("started_at", ts, nullable=False),
        sa.Column("finished_at", ts),
        sa.Column("last_error_code", sa.String(120)),
        sa.Column("last_error_detail", sa.Text()),
        sa.UniqueConstraint("job_id", "attempt_no", name="uq_poc05_execution_attempt"),
        sa.UniqueConstraint("execution_key", "attempt_no", name="uq_poc05_execution_key_attempt"),
        sa.CheckConstraint("attempt_no >= 1", name="execution_attempt_positive"),
        sa.CheckConstraint("state IN ('leased', 'running', 'succeeded', 'failed', 'stale', 'cancelled', 'expired')", name="execution_state"),
    )
    op.create_table(
        "poc05_execution_lease",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("execution_id", uuid, sa.ForeignKey("poc05_execution.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lease_scope_id", uuid, sa.ForeignKey("poc05_lease_scope.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("owner_id", sa.String(200), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("lease_state", sa.String(30), nullable=False),
        sa.Column("acquired_at", ts, nullable=False),
        sa.Column("expires_at", ts, nullable=False),
        sa.Column("last_heartbeat_at", ts, nullable=False),
        sa.Column("released_at", ts),
        sa.UniqueConstraint("execution_id", "fencing_token", name="uq_poc05_execution_lease_token"),
        sa.CheckConstraint("lease_state IN ('active', 'expired', 'released', 'revoked', 'stale')", name="lease_state"),
    )
    op.create_index("ix_poc05_active_lease", "poc05_execution_lease", ["lease_scope_id", "lease_state", "expires_at"])

    op.create_table(
        "poc05_protected_state",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("resource_scope_key", sa.Text(), nullable=False),
        sa.Column("value_json", sa.Text(), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("execution_id", uuid, nullable=False),
        sa.Column("owner_id", sa.String(200), nullable=False),
        sa.Column("mutation_count", sa.Integer(), nullable=False),
        sa.Column("updated_at", ts, nullable=False),
        sa.UniqueConstraint("resource_scope_key", name="uq_poc05_protected_scope"),
        sa.CheckConstraint("mutation_count >= 1", name="mutation_count_positive"),
    )
    op.create_table(
        "poc05_protected_mutation",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("logical_key", sa.String(128), nullable=False),
        sa.Column("job_id", uuid, sa.ForeignKey("poc05_logical_job.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_id", uuid, sa.ForeignKey("poc05_execution.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("resource_scope_key", sa.Text(), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("value_hash", sa.String(64), nullable=False),
        sa.Column("created_at", ts, nullable=False),
        sa.UniqueConstraint("logical_key", "input_hash", name="uq_poc05_protected_mutation_identity"),
    )
    op.create_table(
        "poc05_consumer_receipt",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("job_id", uuid, sa.ForeignKey("poc05_logical_job.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("execution_id", uuid, sa.ForeignKey("poc05_execution.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("logical_key", sa.String(128), nullable=False),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("processor_version", sa.String(100), nullable=False),
        sa.Column("normalizer_version", sa.String(100), nullable=False),
        sa.Column("provenance_json", sa.Text(), nullable=False),
        sa.Column("processing_state", sa.String(30), nullable=False),
        sa.Column("protected_mutation_id", uuid, sa.ForeignKey("poc05_protected_mutation.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("processed_at", ts, nullable=False),
        sa.UniqueConstraint("logical_key", name="uq_poc05_receipt_logical_key"),
        sa.CheckConstraint("processing_state = 'succeeded'", name="poc05_receipt_success_only"),
    )
    op.create_table(
        "poc05_failure_record",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("job_id", uuid, sa.ForeignKey("poc05_logical_job.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_id", uuid, sa.ForeignKey("poc05_execution.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("failure_code", sa.String(120), nullable=False),
        sa.Column("failure_detail", sa.Text(), nullable=False),
        sa.Column("retryable", sa.Boolean(), nullable=False),
        sa.Column("disposition", sa.String(30), nullable=False),
        sa.Column("attempt_no", sa.Integer(), nullable=False),
        sa.Column("created_at", ts, nullable=False),
        sa.Column("resolved_at", ts),
        sa.CheckConstraint("disposition IN ('open', 'resolved', 'needs_review')", name="poc05_failure_disposition"),
        sa.CheckConstraint("attempt_no >= 1", name="poc05_failure_attempt_positive"),
    )

    op.create_table(
        "poc05_checkpoint_scope",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("source_key", sa.Text(), nullable=False),
        sa.Column("entry_point_key", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(30), nullable=False),
        sa.Column("stage_key", sa.String(80), nullable=False),
        sa.Column("collection_checkpoint", sa.Text()),
        sa.Column("collection_checkpoint_rank", sa.BigInteger()),
        sa.Column("processing_watermark", sa.Text()),
        sa.Column("processing_watermark_rank", sa.BigInteger()),
        sa.Column("coverage_state", sa.String(30), nullable=False),
        sa.Column("unresolved_gap", sa.Boolean(), nullable=False),
        sa.Column("record_version", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", ts, nullable=False),
        sa.UniqueConstraint("source_key", "entry_point_key", "mode", "stage_key", name="uq_poc05_checkpoint_scope"),
        sa.CheckConstraint("coverage_state IN ('covered', 'partial', 'unknown')", name="checkpoint_coverage_state"),
    )
    op.create_table(
        "poc05_checkpoint_item",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("checkpoint_scope_id", uuid, sa.ForeignKey("poc05_checkpoint_scope.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stable_item_key", sa.Text(), nullable=False),
        sa.Column("disposition", sa.String(30), nullable=False),
        sa.Column("unresolved_gap", sa.Boolean(), nullable=False),
        sa.Column("disposition_rank", sa.BigInteger(), nullable=False),
        sa.Column("latest_job_id", uuid, sa.ForeignKey("poc05_logical_job.id", ondelete="SET NULL")),
        sa.Column("latest_execution_id", uuid, sa.ForeignKey("poc05_execution.id", ondelete="SET NULL")),
        sa.Column("updated_at", ts, nullable=False),
        sa.UniqueConstraint("checkpoint_scope_id", "stable_item_key", name="uq_poc05_checkpoint_item"),
        sa.CheckConstraint("disposition IN ('pending', 'succeeded', 'failed', 'retry_waiting', 'cancelled', 'dead_letter')", name="checkpoint_item_disposition"),
    )
    op.create_table(
        "poc05_intent_bridge",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("job_id", uuid, sa.ForeignKey("poc05_logical_job.id", ondelete="CASCADE"), nullable=False),
        sa.Column("poc04_intent_id", uuid, nullable=False),
        sa.Column("poc04_outbox_id", uuid),
        sa.Column("association_provenance_json", sa.Text(), nullable=False),
        sa.Column("bridge_state", sa.String(30), nullable=False),
        sa.Column("created_at", ts, nullable=False),
        sa.UniqueConstraint("job_id", name="uq_poc05_bridge_job"),
        sa.UniqueConstraint("poc04_intent_id", name="uq_poc05_bridge_intent"),
        sa.CheckConstraint("bridge_state IN ('linked', 'acked', 'inconsistent')", name="bridge_state"),
    )
    op.create_table(
        "poc05_reconciliation_issue",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("issue_kind", sa.String(100), nullable=False),
        sa.Column("entity_key", sa.String(1000), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("disposition", sa.String(30), nullable=False),
        sa.Column("detected_at", ts, nullable=False),
        sa.UniqueConstraint("issue_kind", "entity_key", "disposition", name="uq_poc05_reconciliation_issue"),
        sa.CheckConstraint("disposition IN ('open', 'resolved')", name="poc05_reconciliation_disposition"),
    )


def downgrade() -> None:
    bind = op.get_bind()
    tables = (
        "poc05_reconciliation_issue",
        "poc05_intent_bridge",
        "poc05_checkpoint_item",
        "poc05_checkpoint_scope",
        "poc05_failure_record",
        "poc05_consumer_receipt",
        "poc05_protected_mutation",
        "poc05_protected_state",
        "poc05_execution_lease",
        "poc05_execution",
        "poc05_lease_scope",
        "poc05_logical_job",
    )
    populated = []
    for table in tables:
        count = bind.execute(sa.text(f"SELECT count(*) FROM {table}")).scalar_one()
        if count:
            populated.append(f"{table}={count}")
    if populated:
        raise RuntimeError(
            "refusing destructive POC-05 downgrade with populated tables: "
            + ", ".join(populated)
        )
    op.drop_table("poc05_reconciliation_issue")
    op.drop_table("poc05_intent_bridge")
    op.drop_table("poc05_checkpoint_item")
    op.drop_table("poc05_checkpoint_scope")
    op.drop_table("poc05_failure_record")
    op.drop_table("poc05_consumer_receipt")
    op.drop_table("poc05_protected_mutation")
    op.drop_table("poc05_protected_state")
    op.drop_index("ix_poc05_active_lease", table_name="poc05_execution_lease")
    op.drop_table("poc05_execution_lease")
    op.drop_table("poc05_execution")
    op.drop_table("poc05_lease_scope")
    op.drop_index("ix_poc05_job_claim", table_name="poc05_logical_job")
    op.drop_table("poc05_logical_job")
