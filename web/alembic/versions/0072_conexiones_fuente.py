"""conexiones_fuente: keys of Health connections on phones (hash only), checked on every upload

Revision ID: 0072
Revises: 0071
"""
import sqlalchemy as sa
from alembic import op

revision = "0072"
down_revision = "0071"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conexiones_fuente",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_conexiones_fuente_usuario_id", "conexiones_fuente", ["usuario_id"])


def downgrade() -> None:
    op.drop_table("conexiones_fuente")
