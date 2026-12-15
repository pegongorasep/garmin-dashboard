"""vestuario_puesto: lo que cada persona eligió llevar puesto en cada ranura de una zona

Revision ID: 0047
Revises: 0046
"""
import sqlalchemy as sa
from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "vestuario_puesto",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("zona", sa.String(20), nullable=False),
        sa.Column("ranura", sa.String(20), nullable=False),
        sa.Column("cosa", sa.String(40), nullable=True),
        sa.Column("ultima", sa.String(40), nullable=True),
        sa.Column("creado", sa.DateTime, nullable=False),
        sa.Column("actualizado", sa.DateTime, nullable=False),
        sa.UniqueConstraint("usuario_id", "zona", "ranura"),
    )


def downgrade() -> None:
    op.drop_table("vestuario_puesto")
