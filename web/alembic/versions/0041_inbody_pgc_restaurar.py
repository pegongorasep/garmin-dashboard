"""InBody: restaura el rango normal del % de grasa que la conversión 0039 no guardó

El template viejo de la InBody120 traía fijo [10, 20]; si el rango de la persona era ese, 0039 no lo guardó y 0040 solo pasó
`pgc:normal`. A cada medición `inbody120` con hoja completa, con `pgc` y sin `rangos["pgc"]`, se le pone [10, 20] (tabla `inbody`
y el `inbody` del historial de cambios). Idempotente. Sin cambio de estructura.

Revision ID: 0041
Revises: 0040
"""
import sqlalchemy as sa
from alembic import op

from dashboard.basculas.forma import restaurar_pgc_normal

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None

inbody = sa.table("inbody", sa.column("id", sa.Integer), sa.column("valores", sa.JSON))
cambios = sa.table("cambios", sa.column("id", sa.Integer), sa.column("antes", sa.JSON), sa.column("despues", sa.JSON))


def _lista(x):
    """El `inbody` de un cambio ({"inbody": [mediciones]}) convertido; None si no hay nada que cambiar."""
    if isinstance(x, dict) and isinstance(x.get("inbody"), list):
        nuevo = [restaurar_pgc_normal(m) if isinstance(m, dict) else m for m in x["inbody"]]
        if nuevo != x["inbody"]:
            return {**x, "inbody": nuevo}
    return None


def upgrade() -> None:
    con = op.get_bind()
    for id_, valores in con.execute(sa.select(inbody.c.id, inbody.c.valores)).all():
        if isinstance(valores, dict):
            nuevo = restaurar_pgc_normal(valores)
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
    """No hace nada: el rango se lee igual con el código anterior; para volver atrás, el respaldo diario."""
