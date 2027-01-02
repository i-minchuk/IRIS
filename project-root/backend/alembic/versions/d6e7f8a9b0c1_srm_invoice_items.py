"""srm invoice items

Revision ID: d6e7f8a9b0c1
Revises: e95fb617b145
Create Date: 2026-12-04 18:55:00.000000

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
revision: str = 'd6e7f8a9b0c1'
down_revision: Union[str, None] = 'e95fb617b145'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    create_table_if_missing(
        'srm_invoice_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('invoice_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('article', sa.String(length=100), nullable=True),
        sa.Column('quantity', sa.Float(), nullable=False, server_default='1'),
        sa.Column('unit', sa.String(length=20), nullable=False, server_default='шт'),
        sa.Column('price', sa.Numeric(precision=15, scale=2), nullable=True),
        sa.ForeignKeyConstraint(['invoice_id'], ['srm_invoices.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    create_index_if_missing(
        'ix_srm_invoice_items_invoice_id', 'srm_invoice_items', ['invoice_id']
    )

def downgrade() -> None:
    op.drop_index('ix_srm_invoice_items_invoice_id', table_name='srm_invoice_items')
    op.drop_table('srm_invoice_items')
