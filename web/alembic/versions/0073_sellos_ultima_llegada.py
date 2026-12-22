"""sellos_ultima_llegada: date and direction of the latest real arrival of each stamp (the arrival celebration)

Revision ID: 0073
Revises: 0072
"""
import sqlalchemy as sa
from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sellos", sa.Column("ultima", sa.Date(), nullable=True))
    op.add_column("sellos", sa.Column("ultimo_sentido", sa.String(8), nullable=True))


def downgrade() -> None:
    op.drop_column("sellos", "ultimo_sentido")
    op.drop_column("sellos", "ultima")
