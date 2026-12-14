"""chat del grupo: mensajes, reacciones, leído y miembros_grupo.chat_silenciado

Revision ID: 0045
Revises: 0044
"""
import sqlalchemy as sa
from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chat_mensajes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("grupo_id", sa.Integer, sa.ForeignKey("grupos.id"), nullable=False),
        sa.Column("autor_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=True),
        sa.Column("tipo", sa.String(10), nullable=False),
        sa.Column("texto", sa.String(500), nullable=True),
        sa.Column("dato", sa.JSON, nullable=True),
        sa.Column("clave", sa.String(120), nullable=True),
        sa.Column("borrado", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("creado", sa.DateTime, nullable=False),
        sa.UniqueConstraint("grupo_id", "clave", name="uq_chat_grupo_clave"),
    )
    op.create_index("ix_chat_mensajes_grupo_id", "chat_mensajes", ["grupo_id"])
    op.create_index("ix_chat_grupo_id_id", "chat_mensajes", ["grupo_id", "id"])
    op.create_table(
        "chat_reacciones",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("mensaje_id", sa.Integer, sa.ForeignKey("chat_mensajes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("emoji", sa.String(8), nullable=False),
        sa.Column("creada", sa.DateTime, nullable=False),
        sa.UniqueConstraint("mensaje_id", "usuario_id", "emoji"),
    )
    op.create_index("ix_chat_reacciones_mensaje_id", "chat_reacciones", ["mensaje_id"])
    op.create_index("ix_chat_reacciones_usuario_id", "chat_reacciones", ["usuario_id"])
    op.create_table(
        "chat_leido",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("grupo_id", sa.Integer, sa.ForeignKey("grupos.id"), nullable=False),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("ultimo_id", sa.Integer, nullable=False, server_default="0"),
        sa.Column("visto", sa.DateTime, nullable=True),
        sa.UniqueConstraint("grupo_id", "usuario_id"),
    )
    op.create_index("ix_chat_leido_grupo_id", "chat_leido", ["grupo_id"])
    op.create_index("ix_chat_leido_usuario_id", "chat_leido", ["usuario_id"])
    with op.batch_alter_table("miembros_grupo") as t:
        t.add_column(sa.Column("chat_silenciado", sa.Boolean, nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("miembros_grupo") as t:
        t.drop_column("chat_silenciado")
    op.drop_table("chat_leido")
    op.drop_table("chat_reacciones")
    op.drop_table("chat_mensajes")
