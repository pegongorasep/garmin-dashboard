"""viaje_tramos.repite: a tramo of an ordered trip opened on a stage that was already done (a repeat or another lap). Nullable; null = no
(docs/PLAN_VIAJES_EN_ORDEN.md, B2). It tells «this stage became done from outside» (the group finished it) from «the person is repeating it».

Revision ID: 0086
Revises: 0085
"""
import sqlalchemy as sa
from alembic import op

revision = "0086"
down_revision = "0085"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("viaje_tramos") as b:
        b.add_column(sa.Column("repite", sa.Boolean()))


def downgrade() -> None:
    with op.batch_alter_table("viaje_tramos") as b:
        b.drop_column("repite")
