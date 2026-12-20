"""usuarios.apple_sub (Sign in with Apple, iOS app)

Revision ID: 0063
Revises: 0062
"""
import sqlalchemy as sa
from alembic import op

revision = "0063"
down_revision = "0062"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("apple_sub", sa.String(length=64), nullable=True))
        b.create_unique_constraint("uq_usuarios_apple_sub", ["apple_sub"])


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_constraint("uq_usuarios_apple_sub", type_="unique")
        b.drop_column("apple_sub")
