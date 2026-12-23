"""usuarios: the GitHub copy disconnected because the phone already delivers the data

Revision ID: 0076
Revises: 0075
"""
import sqlalchemy as sa
from alembic import op

revision = "0076"
down_revision = "0075"
branch_labels = None
depends_on = None

COLUMNS = (("former_repo", sa.String(200)), ("former_repo_id", sa.BigInteger()), ("tube_released_at", sa.DateTime()),
           ("tube_retry_at", sa.DateTime()), ("tube_reminder_hidden_until", sa.DateTime()))


def upgrade() -> None:
    for name, kind in COLUMNS:
        op.add_column("usuarios", sa.Column(name, kind))
    op.create_index("ix_usuarios_former_repo_id", "usuarios", ["former_repo_id"])


def downgrade() -> None:
    op.drop_index("ix_usuarios_former_repo_id", table_name="usuarios")
    for name, _ in COLUMNS:
        op.drop_column("usuarios", name)
