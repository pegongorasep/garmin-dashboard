"""Historial por bloques de un mes: el siguiente bloque de cada persona y el bloque de cada corrida

Revision ID: 0036
Revises: 0035
"""
import sqlalchemy as sa
from alembic import op


revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("historial_hasta", sa.String(10), nullable=True))
    with op.batch_alter_table("sincronizaciones") as b:
        b.add_column(sa.Column("hasta", sa.String(10), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("sincronizaciones") as b:
        b.drop_column("hasta")
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("historial_hasta")
