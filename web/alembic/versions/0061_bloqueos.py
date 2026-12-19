"""bloqueos (moderation: one person blocks another)

Revision ID: 0061
Revises: 0060
"""
import sqlalchemy as sa
from alembic import op

revision = "0061"
down_revision = "0060"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bloqueos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("bloqueador_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("bloqueado_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("creado", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("bloqueador_id", "bloqueado_id", name="uq_bloqueo_par"),
    )
    op.create_index("ix_bloqueos_bloqueador_id", "bloqueos", ["bloqueador_id"])
    op.create_index("ix_bloqueos_bloqueado_id", "bloqueos", ["bloqueado_id"])


def downgrade() -> None:
    op.drop_table("bloqueos")
