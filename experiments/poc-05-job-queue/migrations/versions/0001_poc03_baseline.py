"""Reuse the accepted POC-03 persistence schema as the queue foundation."""

from alembic import op

from poc03_persistence.schema import metadata


revision = "0001_poc03_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    metadata.drop_all(bind=op.get_bind())
