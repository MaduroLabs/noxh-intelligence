"""Create minimal transactional outbox and recovery tables."""

from alembic import op

from poc04_outbox.schema import TABLES, metadata


revision = "0002_poc04_outbox"
down_revision = "0001_poc03_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    metadata.create_all(bind=op.get_bind(), tables=TABLES)


def downgrade() -> None:
    metadata.drop_all(bind=op.get_bind(), tables=reversed(TABLES))
