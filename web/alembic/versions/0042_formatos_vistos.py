"""Formatos de báscula no reconocidos (G5): solo encabezados o modelo, nunca valores

Revision ID: 0042
Revises: 0041
"""
import sqlalchemy as sa
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "formatos_vistos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("firma", sa.String(32), nullable=False),
        sa.Column("tipo", sa.String(8), nullable=False),
        sa.Column("modelo_leido", sa.String(80), nullable=True),
        sa.Column("encabezados", sa.JSON, nullable=True),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("veces", sa.Integer, nullable=False, server_default="1"),
        sa.Column("primera", sa.DateTime, nullable=False),
        sa.Column("ultima", sa.DateTime, nullable=False),
        sa.UniqueConstraint("firma", "usuario_id", name="uq_formatos_vistos_firma_usuario"),
    )


def downgrade() -> None:
    op.drop_table("formatos_vistos")
