"""usuarios.usuario: the unique @handle of every account, backfilled for all live accounts

Deleted and merged accounts keep NULL. The handles come from the app's own generator (web/usuario_nombre.py).

Revision ID: 0069
Revises: 0068
"""
import sqlalchemy as sa
from alembic import op

revision = "0069"
down_revision = "0068"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("usuarios", sa.Column("usuario", sa.String(length=20), nullable=True))
    from web import usuario_nombre
    conn = op.get_bind()
    filas = conn.execute(sa.text(
        "SELECT id, nombre, apellido, correo FROM usuarios WHERE borrado IS NULL AND fusionada_en IS NULL ORDER BY id")).all()
    usados: set[str] = set()
    for uid, nombre, apellido, correo in filas:
        h = usuario_nombre.generar(nombre, apellido, correo, usados.__contains__)
        usados.add(h)
        conn.execute(sa.text("UPDATE usuarios SET usuario = :h WHERE id = :i"), {"h": h, "i": uid})
    op.create_index("ix_usuarios_usuario", "usuarios", ["usuario"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_usuarios_usuario", table_name="usuarios")
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("usuario")
