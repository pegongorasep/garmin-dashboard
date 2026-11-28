"""Logros (semanas completas y planes terminados) por persona (Celebraciones C4)

Revision ID: 0024
Revises: 0023
"""
import sqlalchemy as sa
from alembic import op


revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("logros",
                    sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
                    sa.Column("tipo", sa.String(length=20), nullable=False),
                    sa.Column("clave", sa.String(length=40), nullable=False),
                    sa.Column("fecha", sa.Date(), nullable=False),
                    sa.Column("detalle", sa.JSON(), nullable=False),
                    sa.Column("creado", sa.DateTime(), nullable=False),
                    sa.UniqueConstraint("usuario_id", "tipo", "clave", name="uq_logros_usuario_tipo_clave"))
    op.create_index("ix_logros_usuario_id", "logros", ["usuario_id"])


def downgrade() -> None:
    op.drop_index("ix_logros_usuario_id", table_name="logros")
    op.drop_table("logros")
