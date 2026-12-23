"""km_por_defecto: accounts that got miles from the phone's region go back to km

The selector was hidden until now, so nobody had chosen miles: every «mi» was automatic.

Revision ID: 0074
Revises: 0073
"""
from alembic import op

revision = "0074"
down_revision = "0073"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE usuarios SET unidades = NULL WHERE unidades = 'mi'")


def downgrade() -> None:
    pass   # the automatic value is not worth restoring
