"""add graph_state

Revision ID: c3f1b7d2e840
Revises: a5c58e909a35
Create Date: 2026-12-28 22:00:00

"""
from typing import Sequence, Union
from uuid import uuid4

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3f1b7d2e840'
down_revision: Union[str, Sequence[str], None] = 'a5c58e909a35'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    table = op.create_table(
        'graph_state',
        sa.Column('id', sa.Integer(), autoincrement=False, nullable=False),
        sa.Column('version', sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.bulk_insert(table, [{'id': 1, 'version': uuid4().hex}])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('graph_state')
