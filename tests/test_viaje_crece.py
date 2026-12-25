"""A group trip grows with whoever joins until the group reaches its first stop; after that it is fixed; it never shrinks
(docs/PLAN_NIVELES_RUTAS.md, T2)."""
from datetime import date

import sqlalchemy as sa

from web import viaje_grupo, viaje_largo
from web.modelos import ChatMensaje, MiembroGrupo, ViajeTramo
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401

D = date


def largos(m):
    with m.ctx.sesiones() as db:
        return sorted({t.km_ruta for t in db.scalars(sa.select(ViajeTramo))}, key=lambda x: (x is None, x))


def lineas(m):
    with m.ctx.sesiones() as db:
        return [x.dato for x in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.dato["tipo"].as_string().in_(("crece", "fijo"))).order_by(ChatMensaje.id))]


def entra(m, nombre):
    with m.ctx.sesiones() as db:
        m.nuevo(db, nombre)
        from web import chat
        chat.linea_de_membresia(db, m.gid, m.ids[nombre], "entro")   # a real join writes this line and then the trip line
        viaje_grupo.entra(db, m.gid, m.ids[nombre], D(2026, 11, 21), nuevo=True)
        db.commit()


def primera(km_ruta):
    return viaje_grupo.primera_parada_km("yucatan", viaje_largo.ruta_en("yucatan", "cancun", km_ruta, True), "ida")


def test_el_viaje_crece_si_entra_alguien_antes_de_la_primera_parada(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.elegir("cancun")   # 2 x 80
    assert largos(m) == [160.0]
    assert "crece" in m.ver().json()["textos"]["arranca"]   # said at the start: «160 km. Si entra alguien antes de llegar a …»
    entra(m, "Carla")
    assert largos(m) == [240.0]
    d = m.ver().json()
    assert d["ruta"]["km"] == 240
    assert lineas(m) == [{"tipo": "crece", "km": 240.0, "pp": 80.0}]
    chat = str(m.cl["Ana"].get(f"/api/grupos/{m.gid}/chat").json())
    assert "Carla entró: el viaje ahora mide 240 km (80 km por persona)" in chat
    assert "Carla entró al grupo" not in chat   # ONE line per join: the plain one hides beside the trip line


def test_despues_de_la_primera_parada_ya_no_cambia_y_el_chat_lo_dice(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.elegir("cancun")
    m.corre("Ana", 21, primera(160.0) + 1)
    entra(m, "Carla")
    assert largos(m) == [160.0] and lineas(m) == [{"tipo": "fijo"}]
    chat = str(m.cl["Ana"].get(f"/api/grupos/{m.gid}/chat").json())
    assert "Carla entró. Lo que haga cuenta para este viaje; el largo ya no cambia" in chat and "Carla entró al grupo" not in chat
    assert "arranca" not in m.ver().json()["textos"] or "crece" not in m.ver().json()["textos"]["arranca"]


def test_salir_nunca_lo_achica(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla"))
    m.elegir("cancun")   # 240
    with m.ctx.sesiones() as db:
        viaje_grupo.cierra(db, m.gid, m.ids["Carla"])
        db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Carla"]))
        db.commit()
    assert largos(m) == [240.0]
    entra(m, "Dora")   # back to 3 people: 240 again, nothing to grow
    assert largos(m) == [240.0] and lineas(m) == []


def test_un_viaje_de_antes_de_los_niveles_nunca_crece(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.elegir("cancun")
    with m.ctx.sesiones() as db:
        db.execute(sa.update(ViajeTramo).values(km_ruta=None))
        db.commit()
    entra(m, "Carla")
    assert largos(m) == [None] and lineas(m) == []


def test_volver_de_una_pausa_no_hace_crecer_el_viaje(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.elegir("cancun")
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Carla")
        db.commit()   # she is in the group but never got a tramo (like back from a pause): entra without `nuevo`
        viaje_grupo.entra(db, m.gid, m.ids["Carla"], D(2026, 11, 21))
        db.commit()
    assert largos(m) == [160.0] and lineas(m) == []
