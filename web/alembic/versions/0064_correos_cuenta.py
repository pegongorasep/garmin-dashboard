"""correos_cuenta: several emails per account

Revision ID: 0064
Revises: 0063
"""
import sqlalchemy as sa
from alembic import op

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "correos_cuenta",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("correo", sa.String(length=320), nullable=False, unique=True),
        sa.Column("verificado_en", sa.DateTime(), nullable=True),
        sa.Column("creado", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_correos_cuenta_usuario_id", "correos_cuenta", ["usuario_id"])


def downgrade() -> None:
    op.drop_index("ix_correos_cuenta_usuario_id", table_name="correos_cuenta")
    op.drop_table("correos_cuenta")
