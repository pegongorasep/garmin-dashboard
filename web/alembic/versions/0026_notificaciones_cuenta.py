"""Notificaciones por cuenta (R5): el interruptor vive en la persona

Revision ID: 0026
Revises: 0025
"""
import sqlalchemy as sa
from alembic import op


revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("usuarios", sa.Column("notificaciones", sa.Boolean(), nullable=True))   # None = nunca elegido
    usuarios = sa.table("usuarios", sa.column("id", sa.Integer()), sa.column("notificaciones", sa.Boolean()))
    suscripciones = sa.table("suscripciones_push", sa.column("usuario_id", sa.Integer()))
    # quien hoy tiene un dispositivo suscrito ya había dicho que sí: queda encendida
    op.execute(usuarios.update().where(usuarios.c.id.in_(sa.select(suscripciones.c.usuario_id))).values(notificaciones=True))


def downgrade() -> None:
    op.drop_column("usuarios", "notificaciones")
