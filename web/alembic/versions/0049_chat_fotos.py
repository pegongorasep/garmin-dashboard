"""chat_mensajes: foto opcional (clave del objeto, ancho, alto) (docs/PLAN_FOTOS_CHAT.md)

Revision ID: 0049
Revises: 0048
"""
import sqlalchemy as sa
from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("chat_mensajes") as b:
        b.add_column(sa.Column("foto_clave", sa.String(60), nullable=True))
        b.add_column(sa.Column("foto_ancho", sa.Integer, nullable=True))
        b.add_column(sa.Column("foto_alto", sa.Integer, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("chat_mensajes") as b:
        b.drop_column("foto_alto")
        b.drop_column("foto_ancho")
        b.drop_column("foto_clave")
