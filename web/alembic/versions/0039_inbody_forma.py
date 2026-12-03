"""Mediciones InBody en la forma nueva (planos + rangos + pct + bascula)

Convierte cada fila de `inbody` (y el `inbody` guardado en el historial de cambios, para que deshacer y la regla de orden
sigan igual) con `dashboard.basculas.forma.convertir`. Sin cambio de estructura: `valores` ya es JSON.

Revision ID: 0039
Revises: 0038
"""
import sqlalchemy as sa
from alembic import op

from dashboard.basculas.forma import convertir

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None

inbody = sa.table("inbody", sa.column("id", sa.Integer), sa.column("valores", sa.JSON))
cambios = sa.table("cambios", sa.column("id", sa.Integer), sa.column("antes", sa.JSON), sa.column("despues", sa.JSON))


def _lista(x):
    """El `inbody` de un cambio ({"inbody": [mediciones]}) convertido; None si no hay nada que cambiar."""
    if isinstance(x, dict) and isinstance(x.get("inbody"), list):
        nuevo = [convertir(m) if isinstance(m, dict) else m for m in x["inbody"]]
        if nuevo != x["inbody"]:
            return {**x, "inbody": nuevo}
    return None


def upgrade() -> None:
    con = op.get_bind()
    for id_, valores in con.execute(sa.select(inbody.c.id, inbody.c.valores)).all():
        if isinstance(valores, dict):
            nuevo = convertir(valores)
            if nuevo != valores:
                con.execute(inbody.update().where(inbody.c.id == id_).values(valores=nuevo))
    for id_, antes, despues in con.execute(sa.select(cambios.c.id, cambios.c.antes, cambios.c.despues)).all():
        cambio = {}
        for nombre, valor in (("antes", antes), ("despues", despues)):
            nuevo = _lista(valor)
            if nuevo is not None:
                cambio[nombre] = nuevo
        if cambio:
            con.execute(cambios.update().where(cambios.c.id == id_).values(**cambio))


def downgrade() -> None:
    """No hace nada: la forma nueva conserva todos los números, pero la vuelta a los bloques viejos no se reconstruye.
    Para volver atrás, el respaldo diario (respaldo.yml)."""
