"""sello de una ruta al pasar por su destino: viaje_tramos.pasos_sello y sellos.de_paso

Revision ID: 0046
Revises: 0045
"""
import sqlalchemy as sa
from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("viaje_tramos") as b:
        b.add_column(sa.Column("pasos_sello", sa.Boolean, nullable=True))
    with op.batch_alter_table("sellos") as b:
        b.add_column(sa.Column("de_paso", sa.Boolean, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("sellos") as b:
        b.drop_column("de_paso")
    with op.batch_alter_table("viaje_tramos") as b:
        b.drop_column("pasos_sello")
