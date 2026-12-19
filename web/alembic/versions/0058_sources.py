"""sources: phone-source activities (source_id, fc_max), heart-rate samples, resting heart rate, diagnostics

Revision ID: 0058
Revises: 0057
"""
import sqlalchemy as sa
from alembic import op

revision = "0058"
down_revision = "0057"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("actividades_manuales") as b:
        b.add_column(sa.Column("fc_max", sa.Integer(), nullable=True))
        b.add_column(sa.Column("source_id", sa.String(128), nullable=True))
        b.create_unique_constraint("uq_actividad_fuente", ["usuario_id", "origen", "source_id"])
    op.create_table(
        "activity_heart_rate",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actividad_id", sa.Integer(), sa.ForeignKey("actividades_manuales.id"), nullable=False, unique=True),
        sa.Column("samples", sa.JSON(), nullable=False),
    )
    op.create_table(
        "resting_heart_rate",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("bpm", sa.Integer(), nullable=False),
        sa.Column("fuente", sa.String(10), nullable=False),
        sa.UniqueConstraint("usuario_id", "fecha"),
    )
    op.create_index("ix_resting_heart_rate_usuario_id", "resting_heart_rate", ["usuario_id"])
    op.create_table(
        "source_diagnostics",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fuente", sa.String(10), nullable=False),
        sa.Column("datos", sa.JSON(), nullable=False),
        sa.Column("creado", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_source_diagnostics_usuario_id", "source_diagnostics", ["usuario_id"])


def downgrade() -> None:
    op.drop_index("ix_source_diagnostics_usuario_id", table_name="source_diagnostics")
    op.drop_table("source_diagnostics")
    op.drop_index("ix_resting_heart_rate_usuario_id", table_name="resting_heart_rate")
    op.drop_table("resting_heart_rate")
    op.drop_table("activity_heart_rate")
    with op.batch_alter_table("actividades_manuales") as b:
        b.drop_constraint("uq_actividad_fuente", type_="unique")
        b.drop_column("source_id")
        b.drop_column("fc_max")
