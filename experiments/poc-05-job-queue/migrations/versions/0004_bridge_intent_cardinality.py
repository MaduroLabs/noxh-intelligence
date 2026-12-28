"""Allow one POC-04 logical intent to have multiple POC-05 associations."""

from alembic import op
import sqlalchemy as sa


revision = "0004_bridge_intent_cardinality"
down_revision = "0003_association_resource_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_poc05_bridge_intent", "poc05_intent_bridge", type_="unique")


def downgrade() -> None:
    duplicates = op.get_bind().execute(
        sa.text(
            "SELECT poc04_intent_id, count(*) "
            "FROM poc05_intent_bridge "
            "GROUP BY poc04_intent_id HAVING count(*) > 1"
        )
    ).all()
    if duplicates:
        raise RuntimeError(
            "refusing to restore unique POC-04 intent cardinality with multiple "
            f"associations: {duplicates}"
        )
    op.create_unique_constraint(
        "uq_poc05_bridge_intent",
        "poc05_intent_bridge",
        ["poc04_intent_id"],
    )
