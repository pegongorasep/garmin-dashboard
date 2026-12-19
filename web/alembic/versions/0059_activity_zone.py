"""actividades_manuales.zona: IANA zone of phone-source activities (for the one dedupe rule)

Revision ID: 0059
Revises: 0058
"""
import sqlalchemy as sa
from alembic import op

revision = "0059"
down_revision = "0058"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("actividades_manuales") as b:
        b.add_column(sa.Column("zona", sa.String(64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("actividades_manuales") as b:
        b.drop_column("zona")
