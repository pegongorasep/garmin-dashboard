"""actividades_manuales: pause seconds reported by the phone sources (docs/PLAN_PAUSAS.md)

Revision ID: 0077
Revises: 0076
"""
import sqlalchemy as sa
from alembic import op

revision = "0077"
down_revision = "0076"
branch_labels = None
depends_on = None

COLUMNS = ("pausa_manual_s", "pausa_auto_s", "pausa_s")


def upgrade() -> None:
    for name in COLUMNS:
        op.add_column("actividades_manuales", sa.Column(name, sa.Integer()))


def downgrade() -> None:
    for name in COLUMNS:
        op.drop_column("actividades_manuales", name)
