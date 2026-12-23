"""Separate the assigned employee from the author of a review event."""

from alembic import op
import sqlalchemy as sa

revision = "0020"
down_revision = "0019"


def upgrade():
    op.add_column(
        "review_events", sa.Column("assignee_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True)
    )


def downgrade():
    op.drop_column("review_events", "assignee_id")
