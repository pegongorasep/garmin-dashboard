"""usuarios.unidades: distance unit of the account (None = km | km | mi)

Revision ID: 0055
Revises: 0054
"""
import sqlalchemy as sa
from alembic import op

revision = "0055"
down_revision = "0054"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as t:
        t.add_column(sa.Column("unidades", sa.String(2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as t:
        t.drop_column("unidades")
