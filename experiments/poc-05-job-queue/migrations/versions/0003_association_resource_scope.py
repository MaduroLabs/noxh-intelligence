"""Keep protected resource scope on each logical-job association.

The logical execution key is content/stage scoped; protected resource scope is
association metadata and must not make a compatible cross-entry replay a new
logical job.  This is an immutable additive revision for the experimental
schema only.
"""

from alembic import op
import sqlalchemy as sa


revision = "0003_association_resource_scope"
down_revision = "0002_association_and_coverage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("poc05_job_association", sa.Column("resource_scope_key", sa.Text(), nullable=True))
    op.execute(
        sa.text(
            """
            UPDATE poc05_job_association AS a
            SET resource_scope_key = j.resource_scope_key
            FROM poc05_logical_job AS j
            WHERE a.job_id = j.id AND a.resource_scope_key IS NULL
            """
        )
    )
    op.alter_column(
        "poc05_job_association",
        "resource_scope_key",
        existing_type=sa.Text(),
        nullable=False,
    )


def downgrade() -> None:
    bind = op.get_bind()
    count = bind.execute(
        sa.text(
            "SELECT count(*) FROM poc05_job_association "
            "WHERE resource_scope_key IS NOT NULL"
        )
    ).scalar_one()
    if count:
        raise RuntimeError(
            "refusing to drop populated association resource_scope_key during "
            f"experimental downgrade: {count} rows remain"
        )
    op.drop_column("poc05_job_association", "resource_scope_key")
