"""stop storing the login IP of a session: nothing used it (data minimisation)

Revision ID: 0006
Revises: 0005
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("session") as b:
        b.drop_column("ip")


def downgrade() -> None:
    with op.batch_alter_table("session") as b:
        b.add_column(sa.Column("ip", sa.String(), nullable=True))
