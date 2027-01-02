"""warehouse stock tables

Revision ID: a51b72c93d01
Revises: f462061a57cc
Create Date: 2026-12-04 15:10:00.000000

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
revision: str = 'a51b72c93d01'
down_revision: Union[str, None] = 'f462061a57cc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    create_table_if_missing(
        'srm_warehouse_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=500), nullable=False),
        sa.Column('unit', sa.String(length=20), nullable=False),
        sa.Column('quantity', sa.Numeric(precision=15, scale=3), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', 'unit', name='uq_warehouse_item'),
    )
    create_table_if_missing(
        'srm_stock_moves',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('item_id', sa.Integer(), nullable=False),
        sa.Column('change', sa.Numeric(precision=15, scale=3), nullable=False),
        sa.Column('balance_after', sa.Numeric(precision=15, scale=3), nullable=False),
        sa.Column('reason', sa.String(length=50), nullable=False),
        sa.Column('request_id', sa.Integer(), nullable=True),
        sa.Column('request_number', sa.String(length=50), nullable=True),
        sa.Column('comment', sa.Text(), nullable=True),
        sa.Column('created_by', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ['item_id'], ['srm_warehouse_items.id'], ondelete='CASCADE'
        ),
        sa.ForeignKeyConstraint(
            ['request_id'], ['srm_issue_requests.id'], ondelete='SET NULL'
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    create_index_if_missing(
        'ix_srm_stock_moves_item_id', 'srm_stock_moves', ['item_id']
    )

def downgrade() -> None:
    op.drop_index('ix_srm_stock_moves_item_id', table_name='srm_stock_moves')
    op.drop_table('srm_stock_moves')
    op.drop_table('srm_warehouse_items')
