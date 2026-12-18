"""usuarios.verificado: primera vez que la persona entró de verdad; las cuentas que ya existen quedan verificadas

Revision ID: 0052
Revises: 0051
"""
import sqlalchemy as sa
from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("verificado", sa.DateTime(), nullable=True))
    op.execute("UPDATE usuarios SET verificado = creado")


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("verificado")
