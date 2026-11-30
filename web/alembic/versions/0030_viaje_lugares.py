"""Tu viaje V8: fechas de paso por cada lugar

Revision ID: 0030
Revises: 0029
"""
import sqlalchemy as sa
from alembic import op


revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("viaje_tramos") as b:
        b.add_column(sa.Column("lugares_km", sa.Float()))
    op.create_table(
        "pasos_lugar",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False, index=True),
        sa.Column("pais", sa.String(20), nullable=False),
        sa.Column("ruta", sa.String(30), nullable=False),
        sa.Column("clave", sa.String(20), nullable=False),
        sa.Column("lugar", sa.String(30), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.UniqueConstraint("usuario_id", "ruta", "clave", "lugar"),
    )


def downgrade() -> None:
    op.drop_table("pasos_lugar")
    with op.batch_alter_table("viaje_tramos") as b:
        b.drop_column("lugares_km")
