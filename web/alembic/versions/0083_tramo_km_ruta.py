"""viaje_tramos.km_ruta: the length of the trip a tramo belongs to, fixed when the trip starts (docs/PLAN_NIVELES_RUTAS.md); null = started
before the levels (it keeps measuring the route as it was then)

Revision ID: 0083
Revises: 0082
"""
import sqlalchemy as sa
from alembic import op

revision = "0083"
down_revision = "0082"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("viaje_tramos", sa.Column("km_ruta", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("viaje_tramos", "km_ruta")
