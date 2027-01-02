"""return requests tables

Revision ID: d84ea506a034
Revises: c73d94f15f23
Create Date: 2026-12-04 17:05:00.000000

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
revision: str = 'd84ea506a034'
down_revision: Union[str, None] = 'c73d94f15f23'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    create_table_if_missing(
        'srm_return_requests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('number', sa.String(length=50), nullable=False),
        sa.Column('installer_id', sa.Integer(), nullable=False),
        sa.Column('installer_name', sa.String(length=255), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('accepted_by_name', sa.String(length=255), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['installer_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    create_index_if_missing(
        'ix_srm_return_requests_status', 'srm_return_requests', ['status']
    )
    create_table_if_missing(
        'srm_return_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('return_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=500), nullable=False),
        sa.Column('quantity', sa.Numeric(precision=15, scale=3), nullable=False),
        sa.Column('unit', sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ['return_id'], ['srm_return_requests.id'], ondelete='CASCADE'
        ),
        sa.PrimaryKeyConstraint('id'),
    )

def downgrade() -> None:
    op.drop_table('srm_return_items')
    op.drop_index('ix_srm_return_requests_status', table_name='srm_return_requests')
    op.drop_table('srm_return_requests')
