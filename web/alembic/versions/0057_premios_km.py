"""premios_km: receipts of the km per zone each tramo gave a person (dance prizes)

Revision ID: 0057
Revises: 0056
"""
import sqlalchemy as sa
from alembic import op

revision = "0057"
down_revision = "0056"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "premios_km",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tramo_id", sa.Integer(), nullable=False),
        sa.Column("zona", sa.String(20), nullable=False),
        sa.Column("grupo_id", sa.Integer(), nullable=True),
        sa.Column("km", sa.Float(), nullable=False),
        sa.Column("actualizado", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("usuario_id", "tramo_id"),
    )
    op.create_index("ix_premios_km_usuario_id", "premios_km", ["usuario_id"])


def downgrade() -> None:
    op.drop_index("ix_premios_km_usuario_id", table_name="premios_km")
    op.drop_table("premios_km")
