"""Permiso para ver el sistema de diseño (/diseno), lo da el admin

Revision ID: 0033
Revises: 0032
"""
import sqlalchemy as sa
from alembic import op


revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("ve_diseno", sa.Boolean()))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("ve_diseno")
