"""viajes_en_orden: per-person and per-group switch for the new trips in order (docs/PLAN_VIAJES_EN_ORDEN.md, O2). Off (NULL) for everyone.

Revision ID: 0085
Revises: 0084
"""
import sqlalchemy as sa
from alembic import op

revision = "0085"
down_revision = "0084"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("viajes_en_orden", sa.Boolean()))
    with op.batch_alter_table("grupos") as b:
        b.add_column(sa.Column("viajes_en_orden", sa.Boolean()))


def downgrade() -> None:
    with op.batch_alter_table("grupos") as b:
        b.drop_column("viajes_en_orden")
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("viajes_en_orden")
