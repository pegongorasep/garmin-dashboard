"""C5-53: a trip that finished keeps showing the length it had, whoever leaves or is removed afterwards (docs/PLAN_NIVELES_RUTAS.md, T4)."""
import sqlalchemy as sa

from web import viaje_grupo
from web.modelos import MiembroGrupo
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401


def test_un_viaje_terminado_dice_lo_mismo_en_todas_partes_aunque_quiten_a_alguien(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla", "Dora", "Eva"))
    m.elegir("chichen")   # 5 x 50 = 250
    for i, nombre in enumerate(m.ids):
        m.corre(nombre, 21, 50.0)
    antes = m.ver().json()
    assert antes["estado"] == "llego" and antes["ruta"]["km"] == 250
    with m.ctx.sesiones() as db:   # Eva is removed
        viaje_grupo.cierra(db, m.gid, m.ids["Eva"])
        db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Eva"]))
        db.commit()
    d = m.ver().json()
    fila = next(r for r in d["rutas"] if r["id"] == "chichen")
    assert d["ruta"]["km"] == 250 and d["textos"]["resumen"].endswith("250 km")
    assert fila["km"] == 250, "the row of the finished route measures it with today's people (4 x 50) instead of the stored 250"
    assert fila["vista"]["resumen"].endswith("250 km") and "250" in fila["detalle"]
