"""InBody: el rango normal del % de grasa es de la persona (`rangos["pgc:normal"]` -> `rangos["pgc"]`)

Vuelve a pasar cada fila de `inbody` (y el `inbody` del historial de cambios) por `dashboard.basculas.forma.convertir`, que ahora
mueve `pgc:normal` a `pgc`. Idempotente: lo que ya está bien no se toca. Sin cambio de estructura.

Revision ID: 0040
Revises: 0039
"""
import sqlalchemy as sa
from alembic import op

from dashboard.basculas.forma import convertir

revision = "0040"
down_revision = "0039"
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
    """No hace nada: `rangos["pgc"]` se lee igual con el código anterior de la hoja; para volver atrás, el respaldo diario."""
