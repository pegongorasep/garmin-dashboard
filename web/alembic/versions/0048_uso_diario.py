"""uso_diario: cuántas veces al día una persona abre la app, entra a cada pantalla o toca una notificación (docs/PLAN_USO.md)

Revision ID: 0048
Revises: 0047
"""
import sqlalchemy as sa
from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "uso_diario",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("dia", sa.Date, nullable=False, index=True),
        sa.Column("evento", sa.String(30), nullable=False),
        sa.Column("veces", sa.Integer, nullable=False, server_default="1"),
        sa.UniqueConstraint("usuario_id", "dia", "evento"),
    )


def downgrade() -> None:
    op.drop_table("uso_diario")
