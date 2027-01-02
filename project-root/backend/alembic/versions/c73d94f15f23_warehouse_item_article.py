"""warehouse item article

Revision ID: c73d94f15f23
Revises: b62c83e04e12
Create Date: 2026-12-04 16:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from migration_helpers import (
    add_column_if_missing,
    create_foreign_key_if_missing,
    create_index_if_missing,
    create_table_if_missing,
)

# revision identifiers, used by Alembic.
revision: str = 'c73d94f15f23'
down_revision: Union[str, None] = 'b62c83e04e12'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    add_column_if_missing(
        'srm_warehouse_items',
        sa.Column('article', sa.String(length=100), nullable=True),
    )

def downgrade() -> None:
    op.drop_column('srm_warehouse_items', 'article')
