"""Salidas con GPS de la app: columnas nuevas en actividades_manuales y tabla rutas_salida

Revision ID: 0053
Revises: 0052
"""
import sqlalchemy as sa
from alembic import op

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("actividades_manuales") as b:
        b.add_column(sa.Column("origen", sa.String(10), nullable=False, server_default="mano"))
        b.add_column(sa.Column("salida_id", sa.String(36), nullable=True))
        b.add_column(sa.Column("inicio", sa.DateTime(), nullable=True))
        b.add_column(sa.Column("fin", sa.DateTime(), nullable=True))
        b.add_column(sa.Column("oculta", sa.Boolean(), nullable=False, server_default=sa.false()))
        b.create_unique_constraint("uq_actividades_manuales_salida_id", ["salida_id"])
    op.create_table(
        "rutas_salida",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actividad_id", sa.Integer(), sa.ForeignKey("actividades_manuales.id"), nullable=False, unique=True),
        sa.Column("puntos", sa.JSON(), nullable=False),
        sa.Column("resumen", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("rutas_salida")
    with op.batch_alter_table("actividades_manuales") as b:
        b.drop_constraint("uq_actividades_manuales_salida_id", type_="unique")
        for c in ("oculta", "fin", "inicio", "salida_id", "origen"):
            b.drop_column(c)
