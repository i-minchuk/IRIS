"""chat messages table

Revision ID: e95fb617b145
Revises: d84ea506a034
Create Date: 2026-12-04 18:05:00.000000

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
revision: str = 'e95fb617b145'
down_revision: Union[str, None] = 'd84ea506a034'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    create_table_if_missing(
        'chat_messages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sender_id', sa.Integer(), nullable=False),
        sa.Column('recipient_id', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('is_read', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['recipient_id'], ['users.id']),
        sa.ForeignKeyConstraint(['sender_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    create_index_if_missing(
        'ix_chat_messages_pair',
        'chat_messages',
        ['sender_id', 'recipient_id', 'created_at'],
    )

def downgrade() -> None:
    op.drop_index('ix_chat_messages_pair', table_name='chat_messages')
    op.drop_table('chat_messages')
