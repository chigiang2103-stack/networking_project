"""remember whether the newest device token pair reached the device

Revision ID: 0004
Revises: 0003
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("device") as b:
        b.add_column(sa.Column("pending_jti", sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("device") as b:
        b.drop_column("pending_jti")
