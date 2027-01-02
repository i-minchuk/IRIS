"""return_requests: kind (брак/излишек) + project

Revision ID: c9d8e7f6a5b4
Revises: e7f8a9b0c1d2
Create Date: 2026-12-07 10:00:00.000000

"""

from typing import Union

import sqlalchemy as sa
from alembic import op

from migration_helpers import (
    add_column_if_missing,
    create_foreign_key_if_missing,
    create_index_if_missing,
    create_table_if_missing,
)

# revision identifiers, used by Alembic.
revision: str = "c9d8e7f6a5b4"
down_revision: Union[str, None] = "e7f8a9b0c1d2"
branch_labels: Union[str, None] = None
depends_on: Union[str, None] = None


def upgrade() -> None:
    add_column_if_missing(
        "srm_return_requests",
        sa.Column("kind", sa.String(length=20), nullable=False, server_default="excess"),
    )
    add_column_if_missing(
        "srm_return_requests", sa.Column("project_id", sa.Integer(), nullable=True)
    )
    add_column_if_missing(
        "srm_return_requests",
        sa.Column("project_name", sa.String(length=255), nullable=True),
    )

def downgrade() -> None:
    op.drop_column("srm_return_requests", "project_name")
    op.drop_column("srm_return_requests", "project_id")
    op.drop_column("srm_return_requests", "kind")
