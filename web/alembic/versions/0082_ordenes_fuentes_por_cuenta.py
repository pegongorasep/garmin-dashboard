"""usuarios: per-account sync orders (fuentes_releer_n, fuentes_dias, fuentes_diag_n); 0 = only the global order

Revision ID: 0082
Revises: 0081
"""
import sqlalchemy as sa
from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("usuarios", sa.Column("fuentes_releer_n", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("usuarios", sa.Column("fuentes_dias", sa.Integer()))
    op.add_column("usuarios", sa.Column("fuentes_diag_n", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("usuarios", "fuentes_diag_n")
    op.drop_column("usuarios", "fuentes_dias")
    op.drop_column("usuarios", "fuentes_releer_n")
