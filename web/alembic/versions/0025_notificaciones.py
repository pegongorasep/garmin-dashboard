"""Notificaciones push (N1): suscripciones, tipos apagados y avisos ya enviados

Revision ID: 0025
Revises: 0024
"""
import sqlalchemy as sa
from alembic import op


revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("suscripciones_push",
                    sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
                    sa.Column("sesion_id", sa.String(length=64), nullable=False),
                    sa.Column("endpoint", sa.String(length=1000), nullable=False, unique=True),
                    sa.Column("p256dh", sa.String(length=100), nullable=False),
                    sa.Column("auth", sa.String(length=40), nullable=False),
                    sa.Column("creada", sa.DateTime(), nullable=False))
    op.create_index("ix_suscripciones_push_usuario_id", "suscripciones_push", ["usuario_id"])
    op.create_index("ix_suscripciones_push_sesion_id", "suscripciones_push", ["sesion_id"])
    op.create_table("notificaciones_apagadas",
                    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), primary_key=True),
                    sa.Column("tipo", sa.String(length=20), primary_key=True))
    op.create_table("notificaciones_enviadas",
                    sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
                    sa.Column("clave", sa.String(length=120), nullable=False),
                    sa.Column("fecha", sa.DateTime(), nullable=False),
                    sa.UniqueConstraint("usuario_id", "clave", name="uq_notificaciones_enviadas_usuario_clave"))
    op.create_index("ix_notificaciones_enviadas_usuario_id", "notificaciones_enviadas", ["usuario_id"])


def downgrade() -> None:
    op.drop_index("ix_notificaciones_enviadas_usuario_id", table_name="notificaciones_enviadas")
    op.drop_table("notificaciones_enviadas")
    op.drop_table("notificaciones_apagadas")
    op.drop_index("ix_suscripciones_push_sesion_id", table_name="suscripciones_push")
    op.drop_index("ix_suscripciones_push_usuario_id", table_name="suscripciones_push")
    op.drop_table("suscripciones_push")
