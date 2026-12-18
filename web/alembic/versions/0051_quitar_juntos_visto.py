"""Quitar usuarios.juntos_visto (la lista de Juntos y su punto de «nuevo» ya no existen; docs/historial/PLAN_VIAJES.md V8)

Revision ID: 0051
Revises: 0050
"""
import sqlalchemy as sa
from alembic import op

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("juntos_visto")


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("juntos_visto", sa.DateTime(), nullable=True))
