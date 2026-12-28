"""Add association cardinality and deterministic POC-04 bridge mapping.

This revision is deliberately additive/immutable.  It does not modify the
POC-04 migration history or its live-metadata compatibility debt.
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_association_and_coverage"
down_revision = "0001_poc05_job_queue"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = sa.Uuid(as_uuid=True)
    ts = sa.DateTime(timezone=True)
    op.create_table(
        "poc05_job_association",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("job_id", uuid, sa.ForeignKey("poc05_logical_job.id", ondelete="CASCADE"), nullable=False),
        sa.Column("association_key", sa.String(128), nullable=False),
        sa.Column("source_key", sa.Text(), nullable=False),
        sa.Column("entry_point_key", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(30), nullable=False),
        sa.Column("stage_key", sa.String(80), nullable=False),
        sa.Column("stable_item_key", sa.Text(), nullable=False),
        sa.Column("disposition_rank", sa.BigInteger(), nullable=False),
        sa.Column("provenance_json", sa.Text(), nullable=False),
        sa.Column("association_state", sa.String(30), nullable=False),
        sa.Column("created_at", ts, nullable=False),
        sa.UniqueConstraint("job_id", "association_key", name="uq_poc05_job_association"),
        sa.CheckConstraint("association_state IN ('pending', 'succeeded', 'failed', 'cancelled')", name="job_association_state"),
        sa.CheckConstraint("disposition_rank >= 0", name="association_rank_nonnegative"),
    )
    op.add_column("poc05_logical_job", sa.Column("primary_association_id", uuid, nullable=True))
    op.add_column("poc05_intent_bridge", sa.Column("association_id", uuid, nullable=True))
    op.add_column("poc05_intent_bridge", sa.Column("poc04_logical_execution_key", sa.String(500), nullable=True))
    op.add_column("poc05_intent_bridge", sa.Column("mapping_key", sa.String(128), nullable=True))
    op.drop_constraint("uq_poc05_bridge_job", "poc05_intent_bridge", type_="unique")

    # Existing experimental rows get a deterministic legacy association.  The
    # current dedicated database is synthetic, but the backfill keeps upgrade
    # semantics explicit instead of relying on live metadata.
    op.execute(
        sa.text(
            """
            INSERT INTO poc05_job_association
                (id, job_id, association_key, source_key, entry_point_key, mode,
                 stage_key, stable_item_key, disposition_rank, provenance_json,
                 association_state, created_at)
            SELECT gen_random_uuid(), j.id, 'poc05:legacy:' || j.id::text,
                   j.source_key, j.entry_point_key, j.mode, j.stage_key,
                   j.stable_item_key, j.disposition_rank,
                   json_build_object('legacy', true)::text,
                   CASE WHEN j.state = 'succeeded' THEN 'succeeded' ELSE 'pending' END,
                   j.created_at
            FROM poc05_logical_job AS j
            WHERE NOT EXISTS (
                SELECT 1 FROM poc05_job_association AS a WHERE a.job_id = j.id
            )
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE poc05_logical_job AS j
            SET primary_association_id = a.id
            FROM poc05_job_association AS a
            WHERE a.job_id = j.id AND j.primary_association_id IS NULL
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE poc05_intent_bridge AS b
            SET association_id = j.primary_association_id,
                mapping_key = 'poc05:poc04-map:legacy:' || md5(b.job_id::text || ':' || b.poc04_intent_id::text)
            FROM poc05_logical_job AS j
            WHERE b.job_id = j.id AND b.association_id IS NULL
            """
        )
    )
    op.alter_column("poc05_intent_bridge", "association_id", existing_type=uuid, nullable=False)
    op.alter_column("poc05_intent_bridge", "mapping_key", existing_type=sa.String(length=128), nullable=False)
    op.create_foreign_key(
        "fk_poc05_bridge_association",
        "poc05_intent_bridge",
        "poc05_job_association",
        ["association_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint("uq_poc05_bridge_association", "poc05_intent_bridge", ["association_id"])


def downgrade() -> None:
    bind = op.get_bind()
    count = bind.execute(sa.text("SELECT count(*) FROM poc05_job_association")).scalar_one()
    if count:
        raise RuntimeError(
            "refusing to drop populated poc05_job_association during experimental downgrade: "
            f"{count} rows remain"
        )
    op.drop_constraint("uq_poc05_bridge_association", "poc05_intent_bridge", type_="unique")
    op.drop_constraint("fk_poc05_bridge_association", "poc05_intent_bridge", type_="foreignkey")
    op.drop_column("poc05_intent_bridge", "mapping_key")
    op.drop_column("poc05_intent_bridge", "poc04_logical_execution_key")
    op.drop_column("poc05_intent_bridge", "association_id")
    op.create_unique_constraint("uq_poc05_bridge_job", "poc05_intent_bridge", ["job_id"])
    op.drop_column("poc05_logical_job", "primary_association_id")
    op.drop_table("poc05_job_association")
