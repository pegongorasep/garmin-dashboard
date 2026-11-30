"""Tu viaje V13a: cuántas idas y cuántos regresos lleva cada sello (las idas de los sellos que ya hay se cuentan de sus tramos)

Revision ID: 0032
Revises: 0031
"""
import sqlalchemy as sa
from alembic import op

import viaje as datos_viaje
from dashboard import viaje as v


revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sellos") as b:
        b.add_column(sa.Column("idas", sa.Integer(), nullable=False, server_default="1"))
        b.add_column(sa.Column("regresos", sa.Integer(), nullable=False, server_default="0"))
    _contar_idas(op.get_bind())


def _contar_idas(con) -> None:
    """Idas = vueltas terminadas de esa ruta en sus tramos (las de grupo, solo en las que la persona aportó 1 km o más, que es cuando se
    da el sello). Si no se puede saber (ruta o grupo que ya no están), se queda en 1."""
    for s in con.execute(sa.text("SELECT id, usuario_id, pais, ruta, clave FROM sellos")).all():
        if s.pais not in datos_viaje.PAISES:
            continue
        propio = s.clave == "p"
        ruta = None if propio else datos_viaje.ruta_de(s.pais, s.ruta, grupo=True)
        ruta = ruta or datos_viaje.ruta_de(s.pais, s.ruta)
        dueno = s.usuario_id if propio else int(s.clave[1:]) if s.clave[1:].isdigit() else None
        if ruta is None or dueno is None:
            continue
        columna = "usuario_id" if propio else "grupo_id"
        tramos = con.execute(sa.text(
            "SELECT t.usuario_id, t.km_fijo, t.cerrado, t.terminado FROM viaje_tramos t JOIN viajes v ON v.id = t.viaje_id "
            f"WHERE v.{columna} = :dueno AND t.ruta = :ruta ORDER BY t.id"), {"dueno": dueno, "ruta": s.ruta}).all()
        if not propio:
            tramos = [t for t in tramos if t.terminado]
        idas = 0
        for vuelta in v.vueltas(tramos, ruta["km"]):
            completa = sum(t.km_fijo or 0.0 for t in vuelta if t.cerrado) >= ruta["km"] - 0.01
            aporto = propio or sum(t.km_fijo or 0.0 for t in vuelta if t.usuario_id == s.usuario_id) >= 1.0
            idas += bool(completa and aporto)
        if idas > 1:
            con.execute(sa.text("UPDATE sellos SET idas = :idas WHERE id = :id"), {"idas": idas, "id": s.id})


def downgrade() -> None:
    with op.batch_alter_table("sellos") as b:
        b.drop_column("regresos")
        b.drop_column("idas")
