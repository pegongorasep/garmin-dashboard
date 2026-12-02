"""La sesión del plan que la persona eligió para una corrida a mano

Revision ID: 0037
Revises: 0036
"""
import sqlalchemy as sa
from alembic import op


revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("actividades_manuales") as b:
        b.add_column(sa.Column("sesion", sa.String(40), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("actividades_manuales") as b:
        b.drop_column("sesion")
