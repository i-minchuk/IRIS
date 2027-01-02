"""calendar_events: end_date (второй период события)

Revision ID: d1e2f3a4b5c6
Revises: c9d8e7f6a5b4
Create Date: 2026-12-07 11:50:00.000000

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
revision: str = "d1e2f3a4b5c6"
down_revision: Union[str, None] = "c9d8e7f6a5b4"
branch_labels: Union[str, None] = None
depends_on: Union[str, None] = None


def upgrade() -> None:
    add_column_if_missing(
        "calendar_events",
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=True),
    )

def downgrade() -> None:
    op.drop_column("calendar_events", "end_date")
