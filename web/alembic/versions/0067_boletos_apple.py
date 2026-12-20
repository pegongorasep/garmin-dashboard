"""boletos_apple: one-use tickets for Sign in with Apple on the web (form_post continuation)

Revision ID: 0067
Revises: 0066
"""
import sqlalchemy as sa
from alembic import op

revision = "0067"
down_revision = "0066"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "boletos_apple",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("estado_hash", sa.String(length=64), nullable=False),
        sa.Column("claims", sa.JSON(), nullable=False),
        sa.Column("ligar", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expira", sa.DateTime(), nullable=False),
        sa.Column("usada_en", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("boletos_apple")
