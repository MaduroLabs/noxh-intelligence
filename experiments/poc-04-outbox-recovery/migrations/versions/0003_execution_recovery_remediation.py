"""Harden execution provenance, retry eligibility and watermark recovery.

This migration is compatibility-aware because the first POC-04 report was
already run against a dedicated experimental volume.
"""

import sqlalchemy as sa
from alembic import op

from poc04_outbox.schema import intent_observation


revision = "0003_exec_recovery_fix"
down_revision = "0002_poc04_outbox"
branch_labels = None
depends_on = None


def _columns(table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    bind = op.get_bind()
    tables = _tables()
    if "poc04_intent_observation" not in tables:
        intent_observation.create(bind=bind)
    else:
        association_columns = _columns("poc04_intent_observation")
        if "stage_key" not in association_columns:
            op.add_column(
                "poc04_intent_observation",
                sa.Column("stage_key", sa.String(length=80), nullable=True),
            )
            op.execute(
                sa.text(
                    """
                    UPDATE poc04_intent_observation AS association
                    SET stage_key = intent.stage_key
                    FROM poc04_processing_intent AS intent
                    WHERE association.intent_id = intent.id
                      AND association.stage_key IS NULL
                    """
                )
            )
            op.alter_column(
                "poc04_intent_observation",
                "stage_key",
                existing_type=sa.String(length=80),
                nullable=False,
            )

    outbox_columns = _columns("poc04_outbox_message")
    if "retry_eligible_at" not in outbox_columns:
        op.add_column(
            "poc04_outbox_message",
            sa.Column("retry_eligible_at", sa.DateTime(timezone=True), nullable=True),
        )

    watermark_columns = _columns("poc04_processing_watermark")
    if "last_completed_at" not in watermark_columns:
        op.add_column(
            "poc04_processing_watermark",
            sa.Column("last_completed_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "last_observation_at" not in watermark_columns:
        op.add_column(
            "poc04_processing_watermark",
            sa.Column("last_observation_at", sa.DateTime(timezone=True), nullable=True),
        )

    for table_name in ("poc04_processing_intent", "poc04_processing_watermark"):
        column = next(
            column
            for column in sa.inspect(bind).get_columns(table_name)
            if column["name"] in {"stable_item_key", "last_stable_item_key"}
        )
        if not isinstance(column["type"], sa.Text):
            op.alter_column(
                table_name,
                column["name"],
                existing_type=column["type"],
                type_=sa.Text(),
                postgresql_using=f"{column['name']}::text",
            )


def downgrade() -> None:
    # The base POC-04 migration now creates these compatibility-safe columns.
    # Keeping them on downgrade-to-0002 preserves old dedicated test data and
    # avoids destructive truncation outside the explicit test database guard.
    return None
