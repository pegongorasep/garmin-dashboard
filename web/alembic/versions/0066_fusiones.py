"""fusiones: merging two accounts (usuarios.fusionada_en, table fusiones, pruebas_correo.tipo)

Revision ID: 0066
Revises: 0065
"""
import sqlalchemy as sa
from alembic import op

revision = "0066"
down_revision = "0065"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("fusionada_en", sa.Integer(), nullable=True))
        b.create_foreign_key("fk_usuarios_fusionada_en", "usuarios", ["fusionada_en"], ["id"])
    with op.batch_alter_table("pruebas_correo") as b:
        b.add_column(sa.Column("tipo", sa.String(length=10), nullable=False, server_default="correo"))
    op.create_table(
        "fusiones",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("queda_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("absorbida_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("creado", sa.DateTime(), nullable=False),
        sa.Column("metodo", sa.String(length=10), nullable=False),
        sa.Column("movido", sa.JSON(), nullable=False),
        sa.Column("deshecha_en", sa.DateTime(), nullable=True),
        sa.Column("deshacer_token_hash", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_fusiones_queda_id", "fusiones", ["queda_id"])
    op.create_index("ix_fusiones_absorbida_id", "fusiones", ["absorbida_id"])
    op.create_index("ix_fusiones_deshacer_token_hash", "fusiones", ["deshacer_token_hash"])


def downgrade() -> None:
    op.drop_index("ix_fusiones_deshacer_token_hash", table_name="fusiones")
    op.drop_index("ix_fusiones_absorbida_id", table_name="fusiones")
    op.drop_index("ix_fusiones_queda_id", table_name="fusiones")
    op.drop_table("fusiones")
    with op.batch_alter_table("pruebas_correo") as b:
        b.drop_column("tipo")
    with op.batch_alter_table("usuarios") as b:
        b.drop_constraint("fk_usuarios_fusionada_en", type_="foreignkey")
        b.drop_column("fusionada_en")
