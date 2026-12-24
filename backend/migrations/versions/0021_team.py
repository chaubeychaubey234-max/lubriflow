"""Company directory, work queues and worker liveness."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0021"
down_revision = "0020"


def upgrade():
    op.create_table(
        "team_entries",
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), primary_key=True),
        sa.Column("kind", sa.String(24), primary_key=True),
        sa.Column("ref", sa.String(100), primary_key=True),
        sa.Column("data", JSONB, nullable=False),
        sa.Column("updated", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "worker_pulses",
        sa.Column("name", sa.String(32), primary_key=True),
        sa.Column("seen", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("worker_pulses")
    op.drop_table("team_entries")
