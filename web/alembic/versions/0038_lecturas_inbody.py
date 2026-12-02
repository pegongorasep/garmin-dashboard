"""Lecturas de la hoja de InBody con Haiku (tope mensual)

Revision ID: 0038
Revises: 0037
"""
import sqlalchemy as sa
from alembic import op


revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lecturas_inbody",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("creada", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_lecturas_inbody_usuario_creada", "lecturas_inbody", ["usuario_id", "creada"])


def downgrade() -> None:
    op.drop_index("ix_lecturas_inbody_usuario_creada", table_name="lecturas_inbody")
    op.drop_table("lecturas_inbody")
