"""usuarios.reglas_aceptadas / reglas_version (terms of use acceptance)

Revision ID: 0062
Revises: 0061
"""
import sqlalchemy as sa
from alembic import op

revision = "0062"
down_revision = "0061"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("reglas_aceptadas", sa.DateTime(), nullable=True))
        b.add_column(sa.Column("reglas_version", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("reglas_version")
        b.drop_column("reglas_aceptadas")
