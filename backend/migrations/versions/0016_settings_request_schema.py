"""Repair settings approval storage to match the shared business record schema."""

from alembic import op
import sqlalchemy as sa

revision = "0016"
down_revision = "0015"


def upgrade():
    table = "business_settingschangerequests"
    op.add_column(table, sa.Column("supplier", sa.String(100), nullable=True))
    op.execute(sa.text("UPDATE business_settingschangerequests SET supplier = payload->>'supplier'"))
    op.create_index("ix_" + table + "_supplier", table, ["supplier"])


def downgrade():
    raise RuntimeError("Restore a verified backup; do not discard settings approval history.")
