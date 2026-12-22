"""Company-scoped review events and delegated work retrieval."""

from alembic import op
import sqlalchemy as sa

revision = "0019"
down_revision = "0018"


def upgrade():
    op.create_table(
        "review_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reference", sa.String(180), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("note", sa.String(400), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_review_scope", "review_events", ["tenant_id", "reference", "created_at"])
    op.create_index("ix_assist_owner", "assist_plans", ["tenant_id", "user_id", "expires"])


def downgrade():
    op.drop_index("ix_assist_owner", table_name="assist_plans")
    op.drop_table("review_events")
