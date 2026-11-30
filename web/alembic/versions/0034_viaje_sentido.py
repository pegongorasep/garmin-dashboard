"""Tu viaje V14a: el sentido (ida o regreso) del viaje y de cada tramo; nulo = ida

Revision ID: 0034
Revises: 0033
"""
import sqlalchemy as sa
from alembic import op


revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for tabla in ("viajes", "viaje_tramos"):
        with op.batch_alter_table(tabla) as b:
            b.add_column(sa.Column("sentido", sa.String(10), nullable=True))


def downgrade() -> None:
    for tabla in ("viaje_tramos", "viajes"):
        with op.batch_alter_table(tabla) as b:
            b.drop_column("sentido")
