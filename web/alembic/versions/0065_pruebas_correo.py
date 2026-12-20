"""prueba_correo: proofs that a person owns an email (add an email or merge accounts)

Revision ID: 0065
Revises: 0064
"""
import sqlalchemy as sa
from alembic import op

revision = "0065"
down_revision = "0064"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pruebas_correo",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("correo", sa.String(length=320), nullable=False),
        sa.Column("codigo_hash", sa.String(length=64), nullable=False),
        sa.Column("sesion_hash", sa.String(length=64), nullable=True),
        sa.Column("creado", sa.DateTime(), nullable=False),
        sa.Column("expira", sa.DateTime(), nullable=False),
        sa.Column("intentos", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("verificado_en", sa.DateTime(), nullable=True),
        sa.Column("usada_en", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_pruebas_correo_usuario_id", "pruebas_correo", ["usuario_id"])
    op.create_index("ix_pruebas_correo_correo", "pruebas_correo", ["correo"])


def downgrade() -> None:
    op.drop_index("ix_pruebas_correo_correo", table_name="pruebas_correo")
    op.drop_index("ix_pruebas_correo_usuario_id", table_name="pruebas_correo")
    op.drop_table("pruebas_correo")
