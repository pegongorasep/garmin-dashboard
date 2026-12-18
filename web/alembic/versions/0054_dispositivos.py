"""Dispositivos de la app nativa (tokens FCM)

Revision ID: 0054
Revises: 0053
"""
import sqlalchemy as sa
from alembic import op

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dispositivos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False, index=True),
        sa.Column("sesion_id", sa.String(64), nullable=False, index=True),
        sa.Column("token", sa.String(500), nullable=False, unique=True),
        sa.Column("plataforma", sa.String(10), nullable=False),
        sa.Column("creado", sa.DateTime(), nullable=False),
        sa.Column("ultimo_uso", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("dispositivos")
