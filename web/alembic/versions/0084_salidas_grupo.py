"""salidas_grupo: a person who left or was removed from a group is told so when they come back (docs/PLAN_NIVELES_RUTAS.md, T4)

Revision ID: 0084
Revises: 0083
"""
import sqlalchemy as sa
from alembic import op

revision = "0084"
down_revision = "0083"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "salidas_grupo",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False, index=True),
        sa.Column("grupo_nombre", sa.String(60), nullable=False),
        sa.Column("motivo", sa.String(10), nullable=False),
        sa.Column("creado", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("salidas_grupo")
