"""Permiso para ver el sistema de diseño (/diseno), lo da el admin

Revision ID: 0032
Revises: 0031
"""
import sqlalchemy as sa
from alembic import op


revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("ve_diseno", sa.Boolean()))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("ve_diseno")
