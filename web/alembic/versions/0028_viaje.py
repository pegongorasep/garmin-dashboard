"""Tu viaje V1: viajes, tramos y sellos

Revision ID: 0028
Revises: 0027
"""
import sqlalchemy as sa
from alembic import op


revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "viajes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), unique=True),
        sa.Column("grupo_id", sa.Integer(), sa.ForeignKey("grupos.id"), unique=True),
        sa.Column("pais", sa.String(20), nullable=False),
        sa.Column("ruta", sa.String(30)),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("creado", sa.DateTime(), nullable=False),
        sa.CheckConstraint("(usuario_id IS NULL) <> (grupo_id IS NULL)", name="ck_viajes_uno"),
    )
    op.create_table(
        "viaje_tramos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("viaje_id", sa.Integer(), sa.ForeignKey("viajes.id"), nullable=False, index=True),
        sa.Column("ruta", sa.String(30), nullable=False),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), index=True),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("descuento_km", sa.Float(), nullable=False, server_default="0"),
        sa.Column("km_fijo", sa.Float()),
        sa.Column("cerrado", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("creado", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "sellos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False, index=True),
        sa.Column("pais", sa.String(20), nullable=False),
        sa.Column("ruta", sa.String(30), nullable=False),
        sa.Column("clave", sa.String(20), nullable=False),
        sa.Column("grupo_nombre", sa.String(60)),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.UniqueConstraint("usuario_id", "ruta", "clave"),
    )


def downgrade() -> None:
    op.drop_table("sellos")
    op.drop_table("viaje_tramos")
    op.drop_table("viajes")
