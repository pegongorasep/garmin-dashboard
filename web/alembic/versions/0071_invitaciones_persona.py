"""invitaciones_persona: invitations to a group sent to a person found by search

Revision ID: 0071
Revises: 0070
"""
import sqlalchemy as sa
from alembic import op

revision = "0071"
down_revision = "0070"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "invitaciones_persona",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("grupo_id", sa.Integer(), sa.ForeignKey("grupos.id"), nullable=False),
        sa.Column("de_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("para_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("estado", sa.String(12), nullable=False, server_default="pendiente"),
        sa.Column("creada", sa.DateTime(), nullable=False),
        sa.Column("respondida", sa.DateTime(), nullable=True),
        sa.Column("vence", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_invitaciones_persona_grupo_id", "invitaciones_persona", ["grupo_id"])
    op.create_index("ix_invitaciones_persona_de_id", "invitaciones_persona", ["de_id"])
    op.create_index("ix_invitaciones_persona_para_id", "invitaciones_persona", ["para_id"])
    op.create_index("uq_invpersona_pendiente", "invitaciones_persona", ["grupo_id", "para_id"], unique=True,
                    sqlite_where=sa.text("estado = 'pendiente'"), postgresql_where=sa.text("estado = 'pendiente'"))


def downgrade() -> None:
    op.drop_table("invitaciones_persona")
