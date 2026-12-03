"""InBody: `bascula` deja de ser el id de un template y pasa a ser una etiqueta de texto

`inbody120` -> «InBody 120», `570` -> «InBody 570», `generica` y `no_reconocida` -> sin etiqueta (tabla `inbody` y el `inbody`
del historial de cambios). Valores, rangos, % y escalas no cambian. Idempotente. Sin cambio de estructura.

Revision ID: 0043
Revises: 0042
"""
import sqlalchemy as sa
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None

ETIQUETAS = {"inbody120": "InBody 120", "570": "InBody 570", "generica": None, "no_reconocida": None}
IDS = {"InBody 120": "inbody120", "InBody 570": "570"}
inbody = sa.table("inbody", sa.column("id", sa.Integer), sa.column("valores", sa.JSON))
cambios = sa.table("cambios", sa.column("id", sa.Integer), sa.column("antes", sa.JSON), sa.column("despues", sa.JSON))


def _a_etiqueta(m):
    if not isinstance(m, dict) or "bascula" not in m or str(m["bascula"]) not in ETIQUETAS:
        return m
    nueva = ETIQUETAS[str(m["bascula"])]
    return {**m, "bascula": nueva} if nueva else {k: v for k, v in m.items() if k != "bascula"}


def _a_id(m):
    """El inverso: una medición sin etiqueta vuelve a ser `generica`; una etiqueta sin id se queda (el código viejo la lee
    como genérica)."""
    if not isinstance(m, dict):
        return m
    if not m.get("bascula"):
        return {**m, "bascula": "generica"}
    return {**m, "bascula": IDS.get(m["bascula"], m["bascula"])}


def _pasar(f) -> None:
    con = op.get_bind()
    for id_, valores in con.execute(sa.select(inbody.c.id, inbody.c.valores)).all():
        nuevo = f(valores)
        if nuevo != valores:
            con.execute(inbody.update().where(inbody.c.id == id_).values(valores=nuevo))
    for id_, antes, despues in con.execute(sa.select(cambios.c.id, cambios.c.antes, cambios.c.despues)).all():
        cambio = {}
        for nombre, valor in (("antes", antes), ("despues", despues)):
            if isinstance(valor, dict) and isinstance(valor.get("inbody"), list):
                nuevo = [f(m) for m in valor["inbody"]]
                if nuevo != valor["inbody"]:
                    cambio[nombre] = {**valor, "inbody": nuevo}
        if cambio:
            con.execute(cambios.update().where(cambios.c.id == id_).values(**cambio))


def upgrade() -> None:
    _pasar(_a_etiqueta)


def downgrade() -> None:
    _pasar(_a_id)
