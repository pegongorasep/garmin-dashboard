"""Aprende A1: lecturas marcadas como leídas

Revision ID: 0027
Revises: 0026
"""
import sqlalchemy as sa
from alembic import op


revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lecturas",
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), primary_key=True),
        sa.Column("articulo", sa.String(60), primary_key=True),
        sa.Column("leida", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("fecha", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("lecturas")
