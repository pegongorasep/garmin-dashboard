"""actividades_manuales: raw platform type, pause list and extras from the phone sources (docs/PLAN_APP_OBEDECE.md)

Revision ID: 0078
Revises: 0077
"""
import sqlalchemy as sa
from alembic import op

revision = "0078"
down_revision = "0077"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("actividades_manuales", sa.Column("tipo_origen", sa.Integer()))
    op.add_column("actividades_manuales", sa.Column("pausas", sa.JSON()))
    op.add_column("actividades_manuales", sa.Column("extras", sa.JSON()))


def downgrade() -> None:
    for name in ("extras", "pausas", "tipo_origen"):
        op.drop_column("actividades_manuales", name)
