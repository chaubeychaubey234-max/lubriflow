"""Preserve up to six decimal places for document unit prices."""

from alembic import op
import sqlalchemy as sa


revision = '0014'
down_revision = '0013'


def upgrade():
    op.alter_column('document_lines', 'unit_price', type_=sa.Numeric(20, 6), existing_type=sa.Numeric(20, 2))


def downgrade():
    raise RuntimeError('Restore a verified backup before reducing currency precision.')
