"""viaje_tramos: auto-started flag (`auto_inicio`) and leftover km carried in when the tramo was opened (`traido_km`) and the part kept saved for the next route (`retenido_km`)

Revision ID: 0081
Revises: 0080
"""
import sqlalchemy as sa
from alembic import op

revision = "0081"
down_revision = "0080"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("viaje_tramos", sa.Column("auto_inicio", sa.Boolean()))
    op.add_column("viaje_tramos", sa.Column("traido_km", sa.Float()))
    op.add_column("viaje_tramos", sa.Column("retenido_km", sa.Float()))


def downgrade() -> None:
    op.drop_column("viaje_tramos", "retenido_km")
    op.drop_column("viaje_tramos", "traido_km")
    op.drop_column("viaje_tramos", "auto_inicio")
