"""issue request: project link and accepted status

Revision ID: b62c83e04e12
Revises: a51b72c93d01
Create Date: 2026-12-04 16:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'b62c83e04e12'
down_revision: Union[str, None] = 'a51b72c93d01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'srm_issue_requests',
        sa.Column('project_id', sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        None, 'srm_issue_requests', 'projects', ['project_id'], ['id']
    )
    op.add_column(
        'srm_issue_requests',
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('srm_issue_requests', 'accepted_at')
    op.drop_column('srm_issue_requests', 'project_id')
