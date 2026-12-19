"""premios: prizes won per zone (dances, pet, gold stamp)

Revision ID: 0056
Revises: 0055
"""
import sqlalchemy as sa
from alembic import op

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "premios",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("zona", sa.String(20), nullable=False),
        sa.Column("clave", sa.String(10), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("eleccion", sa.String(20), nullable=True),
        sa.Column("avisado", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("creado", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("usuario_id", "zona", "clave"),
    )
    op.create_index("ix_premios_usuario_id", "premios", ["usuario_id"])


def downgrade() -> None:
    op.drop_index("ix_premios_usuario_id", table_name="premios")
    op.drop_table("premios")
