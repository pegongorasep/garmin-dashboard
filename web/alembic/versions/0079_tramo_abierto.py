"""viaje_tramos: the local day each tramo was opened (nullable; older rows fall back to their creation instant)

Revision ID: 0079
Revises: 0078
"""
import sqlalchemy as sa
from alembic import op

revision = "0079"
down_revision = "0078"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("viaje_tramos", sa.Column("abierto", sa.Date()))


def downgrade() -> None:
    op.drop_column("viaje_tramos", "abierto")
