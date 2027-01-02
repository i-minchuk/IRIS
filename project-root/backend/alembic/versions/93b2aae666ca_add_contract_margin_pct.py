"""add_contract_margin_pct

Revision ID: 93b2aae666ca
Revises: ffe7d2ef422e
Create Date: 2026-11-19 09:33:17.654448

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
revision: str = '93b2aae666ca'
down_revision: Union[str, None] = 'ffe7d2ef422e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    add_column_if_missing(
        'srm_contracts',
        sa.Column('margin_pct', sa.Numeric(precision=5, scale=2), nullable=True),
    )

def downgrade() -> None:
    op.drop_column('srm_contracts', 'margin_pct')
