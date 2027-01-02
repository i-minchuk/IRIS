"""issue requests: srm_issue_requests, srm_issue_items

Revision ID: f462061a57cc
Revises: 93b2aae666ca
Create Date: 2026-12-04 13:34:15.604670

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
revision: str = 'f462061a57cc'
down_revision: Union[str, None] = '93b2aae666ca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    create_table_if_missing(
        'srm_issue_requests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('number', sa.String(length=50), nullable=False),
        sa.Column('project_name', sa.String(length=255), nullable=True),
        sa.Column('assignee_id', sa.Integer(), nullable=True),
        sa.Column('assignee_name', sa.String(length=255), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('comment', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=False),
        sa.Column('created_by_name', sa.String(length=255), nullable=False),
        sa.Column('issued_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('shipped_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('written_off_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['assignee_id'], ['users.id']),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    create_index_if_missing(
        'ix_srm_issue_requests_status', 'srm_issue_requests', ['status']
    )
    create_table_if_missing(
        'srm_issue_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('request_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=500), nullable=False),
        sa.Column('quantity', sa.Numeric(precision=15, scale=3), nullable=False),
        sa.Column('unit', sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ['request_id'], ['srm_issue_requests.id'], ondelete='CASCADE'
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    create_index_if_missing(
        'ix_srm_issue_items_request_id', 'srm_issue_items', ['request_id']
    )

def downgrade() -> None:
    op.drop_index('ix_srm_issue_items_request_id', table_name='srm_issue_items')
    op.drop_table('srm_issue_items')
    op.drop_index('ix_srm_issue_requests_status', table_name='srm_issue_requests')
    op.drop_table('srm_issue_requests')
