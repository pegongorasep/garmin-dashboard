"""usuarios.letra: tamaño de letra del modo sencillo (None = normal | grande | muy_grande)

Revision ID: 0044
Revises: 0043
"""
import sqlalchemy as sa
from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as t:
        t.add_column(sa.Column("letra", sa.String(12), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as t:
        t.drop_column("letra")
