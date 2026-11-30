"""Viaje de grupo en Hoy: la fecha de la última llegada del grupo (nulo = sin llegada guardada)

Revision ID: 0035
Revises: 0034
"""
import sqlalchemy as sa
from alembic import op


revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("viajes") as b:
        b.add_column(sa.Column("llegada", sa.Date, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("viajes") as b:
        b.drop_column("llegada")
