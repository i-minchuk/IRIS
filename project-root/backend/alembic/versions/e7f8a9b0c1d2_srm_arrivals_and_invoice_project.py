"""srm arrivals table + project link on invoices and warehouse items

Revision ID: e7f8a9b0c1d2
Revises: d6e7f8a9b0c1
Create Date: 2026-12-04 20:10:00.000000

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
revision: str = 'e7f8a9b0c1d2'
down_revision: Union[str, None] = 'd6e7f8a9b0c1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Проект (из выигранных тендеров) у счёта
    add_column_if_missing('srm_invoices', sa.Column('project_id', sa.Integer(), nullable=True))
    add_column_if_missing('srm_invoices', sa.Column('project_name', sa.String(length=255), nullable=True))

    # Проект у складской позиции (при приходе по счёту с проектом)
    add_column_if_missing('srm_warehouse_items', sa.Column('project_id', sa.Integer(), nullable=True))
    add_column_if_missing('srm_warehouse_items', sa.Column('project_name', sa.String(length=255), nullable=True))

    # Приход по оплаченным счетам
    create_table_if_missing(
        'srm_stock_arrivals',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('invoice_id', sa.Integer(), nullable=False),
        sa.Column('invoice_number', sa.String(length=100), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('item_name', sa.String(length=500), nullable=False),
        sa.Column('article', sa.String(length=100), nullable=True),
        sa.Column('quantity', sa.Numeric(precision=15, scale=3), nullable=False),
        sa.Column('unit', sa.String(length=20), nullable=False, server_default='шт.'),
        sa.Column('project_id', sa.Integer(), nullable=True),
        sa.Column('project_name', sa.String(length=255), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='expected'),
        sa.Column('received_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['invoice_id'], ['srm_invoices.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    create_index_if_missing(
        'ix_srm_stock_arrivals_invoice_id', 'srm_stock_arrivals', ['invoice_id']
    )
    create_index_if_missing(
        'ix_srm_stock_arrivals_status', 'srm_stock_arrivals', ['status']
    )

def downgrade() -> None:
    op.drop_index('ix_srm_stock_arrivals_status', table_name='srm_stock_arrivals')
    op.drop_index('ix_srm_stock_arrivals_invoice_id', table_name='srm_stock_arrivals')
    op.drop_table('srm_stock_arrivals')
    op.drop_column('srm_warehouse_items', 'project_name')
    op.drop_column('srm_warehouse_items', 'project_id')
    op.drop_column('srm_invoices', 'project_name')
    op.drop_column('srm_invoices', 'project_id')
