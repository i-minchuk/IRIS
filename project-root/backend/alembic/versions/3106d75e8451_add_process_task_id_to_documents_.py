"""add process_task_id to documents operations remarks (guarded)

Revision ID: 3106d75e8451
Revises: e6f7a8b9c0d1
Create Date: 2026-09-30 14:00:40.780402

Колонки process_task_id могли уже появиться на чистой БД через
d1f2a3b4c5d6_sync_schema_with_models (сводит схему с моделями) —
поэтому добавление защищено проверками существования.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision: str = '3106d75e8451'
down_revision: Union[str, None] = 'e6f7a8b9c0d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    for table_name in ('documents', 'operations', 'remarks'):
        if not insp.has_table(table_name):
            continue
        cols = {c['name'] for c in insp.get_columns(table_name)}
        if 'process_task_id' not in cols:
            op.add_column(
                table_name,
                sa.Column('process_task_id', sa.String(length=50), nullable=True),
            )

    if insp.has_table('documents'):
        indexes = {ix['name'] for ix in inspect(bind).get_indexes('documents')}
        if 'ix_documents_process_task' not in indexes:
            op.create_index(
                'ix_documents_process_task',
                'documents',
                ['process_task_id'],
                unique=False,
            )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    for table_name in ('remarks', 'operations'):
        if insp.has_table(table_name):
            cols = {c['name'] for c in insp.get_columns(table_name)}
            if 'process_task_id' in cols:
                op.drop_column(table_name, 'process_task_id')
    if insp.has_table('documents'):
        indexes = {ix['name'] for ix in insp.get_indexes('documents')}
        if 'ix_documents_process_task' in indexes:
            op.drop_index('ix_documents_process_task', table_name='documents')
        cols = {c['name'] for c in insp.get_columns('documents')}
        if 'process_task_id' in cols:
            op.drop_column('documents', 'process_task_id')
