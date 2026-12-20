"""usuarios.buscable_por_nombre: people may switch off being found by name (only an exact @username finds them)

Revision ID: 0070
Revises: 0069
"""
import sqlalchemy as sa
from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("usuarios", sa.Column("buscable_por_nombre", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("buscable_por_nombre")
