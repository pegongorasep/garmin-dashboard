"""Tu viaje V8c: abandonar la ruta (viaje sin ruta) y lo del primer día que no cuenta

Revision ID: 0031
Revises: 0030
"""
import sqlalchemy as sa
from alembic import op


revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("viajes") as b:
        b.add_column(sa.Column("abandonado", sa.Boolean()))
    with op.batch_alter_table("viaje_tramos") as b:
        b.add_column(sa.Column("previo_km", sa.Float()))


def downgrade() -> None:
    with op.batch_alter_table("viaje_tramos") as b:
        b.drop_column("previo_km")
    with op.batch_alter_table("viajes") as b:
        b.drop_column("abandonado")
