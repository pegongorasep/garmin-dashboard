"""registros_pendientes: sign-ins that would create an account, parked until «¿Es tu primera vez?» is answered

Revision ID: 0068
Revises: 0067
"""
import sqlalchemy as sa
from alembic import op

revision = "0068"
down_revision = "0067"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "registros_pendientes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("token_hash", sa.String(length=64), nullable=True, unique=True),
        sa.Column("metodo", sa.String(length=10), nullable=False),
        sa.Column("correo", sa.String(length=320), nullable=False),
        sa.Column("sub", sa.String(length=255), nullable=True),
        sa.Column("invitacion_hash", sa.String(length=64), nullable=True),
        sa.Column("reglas", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("desde_app", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("codigo_hash", sa.String(length=64), nullable=True),
        sa.Column("intentos", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("verificado_en", sa.DateTime(), nullable=True),
        sa.Column("tiene_cuenta_en", sa.DateTime(), nullable=True),
        sa.Column("creado", sa.DateTime(), nullable=False),
        sa.Column("expira", sa.DateTime(), nullable=False),
        sa.Column("usado_en", sa.DateTime(), nullable=True),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
    )
    op.create_index("ix_registros_pendientes_correo", "registros_pendientes", ["correo"])


def downgrade() -> None:
    op.drop_index("ix_registros_pendientes_correo", table_name="registros_pendientes")
    op.drop_table("registros_pendientes")
