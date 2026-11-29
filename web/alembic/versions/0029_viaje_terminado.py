"""Tu viaje V5a: tramos terminados (vueltas completas de una ruta de grupo)

Revision ID: 0029
Revises: 0028
"""
import sqlalchemy as sa
from alembic import op


revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("viaje_tramos") as b:
        b.add_column(sa.Column("terminado", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("viaje_tramos") as b:
        b.drop_column("terminado")
