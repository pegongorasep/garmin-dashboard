"""reportes (moderation) and usuarios.suspendido

Revision ID: 0060
Revises: 0059
"""
import sqlalchemy as sa
from alembic import op

revision = "0060"
down_revision = "0059"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("suspendido", sa.DateTime(), nullable=True))
    op.create_table(
        "reportes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reportante_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("tipo", sa.String(16), nullable=False),
        sa.Column("objetivo_id", sa.Integer(), nullable=False),
        sa.Column("reportado_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True),
        sa.Column("grupo_id", sa.Integer(), nullable=True),
        sa.Column("motivo", sa.String(10), nullable=False),
        sa.Column("nota", sa.String(500), nullable=True),
        sa.Column("creado", sa.DateTime(), nullable=False),
        sa.Column("estado", sa.String(10), nullable=False),
        sa.Column("resuelto_por", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True),
        sa.Column("resuelto_en", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("reportante_id", "tipo", "objetivo_id", name="uq_reporte_unico"),
    )
    op.create_index("ix_reportes_reportante_id", "reportes", ["reportante_id"])
    op.create_index("ix_reportes_reportado_id", "reportes", ["reportado_id"])
    op.create_index("ix_reportes_creado", "reportes", ["creado"])
    op.create_index("ix_reportes_estado", "reportes", ["estado"])


def downgrade() -> None:
    op.drop_table("reportes")
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("suspendido")
