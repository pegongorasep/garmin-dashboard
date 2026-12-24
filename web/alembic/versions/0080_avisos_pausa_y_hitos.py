"""usuarios.notificaciones_pausa_hasta (pause every notice until then) and the «grupo_hitos» notice type split from «grupo»

Whoever had «grupo» switched off keeps their choice for the new «grupo_hitos» (group milestones) too.

Revision ID: 0080
Revises: 0079
"""
import sqlalchemy as sa
from alembic import op

revision = "0080"
down_revision = "0079"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("usuarios", sa.Column("notificaciones_pausa_hasta", sa.DateTime(), nullable=True))
    op.execute("INSERT INTO notificaciones_apagadas (usuario_id, tipo) "
               "SELECT usuario_id, 'grupo_hitos' FROM notificaciones_apagadas WHERE tipo = 'grupo'")


def downgrade() -> None:
    op.execute("DELETE FROM notificaciones_apagadas WHERE tipo = 'grupo_hitos'")
    op.drop_column("usuarios", "notificaciones_pausa_hasta")
