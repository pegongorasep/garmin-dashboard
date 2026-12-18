"""Quitar usuarios.uso (el modo sencillo ya no existe; docs/historial/PLAN_VIAJES.md V8)

Revision ID: 0050
Revises: 0049
"""
import sqlalchemy as sa
from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("uso")


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("uso", sa.String(10), nullable=True))
