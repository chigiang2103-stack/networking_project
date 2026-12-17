"""daily usage per group

Revision ID: 0003
Revises: 0002
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("daily_usage") as b:
        b.add_column(sa.Column("groups_json", sa.String(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("daily_usage") as b:
        b.drop_column("groups_json")
