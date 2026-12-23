"""noches: sleep and HRV per night from phone sources

Revision ID: 0075
Revises: 0074
"""
import sqlalchemy as sa
from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "noches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("dormido_s", sa.Integer()),
        sa.Column("profundo_s", sa.Integer()),
        sa.Column("ligero_s", sa.Integer()),
        sa.Column("rem_s", sa.Integer()),
        sa.Column("despierto_s", sa.Integer()),
        sa.Column("vfc_ms", sa.Float()),
        sa.Column("vfc_tipo", sa.String(5)),
        sa.Column("fuente", sa.String(10), nullable=False),
        sa.Column("app", sa.String(80)),
        sa.Column("actualizado", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("usuario_id", "fecha"),
    )
    op.create_index("ix_noches_usuario_id", "noches", ["usuario_id"])


def downgrade() -> None:
    op.drop_index("ix_noches_usuario_id", table_name="noches")
    op.drop_table("noches")
