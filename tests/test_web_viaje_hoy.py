"""Tu viaje V4: `ui.viaje` en Hoy (invitar, en camino, llegaste), cerrar, privacidad, prioridad y errores."""
import re

import sqlalchemy as sa

from dashboard import validar
from web import calculo, viaje_estado
from web.modelos import AvisoOculto, DatoGarmin, FotoPerfil, Sello
from ayudas import dar, listo


def garmin(ctx, uid, clave, dia, km, tipo="running"):
    with ctx.sesiones() as db:
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=clave,
                          contenido={"id": clave, "startTimeLocal": f"{dia}T07:00:00", "activityType": {"typeKey": tipo},
                                     "distance": km * 1000, "duration": 1800, "activityName": "secreto"}))
        db.commit()


def token(cl):
    return cl.get("/").text.split('data-csrf="')[1].split('"')[0]


def viaje(cl):
    d = cl.get("/data.json").json()
    assert validar.problemas(d) == []
    return d["ui"].get("viaje")


def empezar(cl, ruta="progreso"):
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan", "ruta": ruta}).status_code == 200


def test_sin_actividades_no_invita(web_ctx):
    uid, cl = listo(web_ctx)
    assert viaje(cl) is None   # Hoy en modo inicial: ni invitación


def test_invita_con_actividades_y_cerrar_no_vuelve(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert viaje(cl) == {"estado": "invitar", "ocultar": "/api/viaje/ocultar"}
    assert cl.post("/api/viaje/ocultar", data={"csrf": "malo"}).status_code == 403
    assert viaje(cl)["estado"] == "invitar"
    for _ in range(2):   # idempotente
        assert cl.post("/api/viaje/ocultar", data={"csrf": token(cl)}).json() == {"ok": True}
    assert viaje(cl) is None
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(AvisoOculto).where(AvisoOculto.aviso_id == viaje_estado.AVISO_HOY)) == 1
    assert cl.get("/api/viaje").json()["estado"] == "sin_empezar"   # el segmento sigue


def test_ocultar_exige_sesion(web_ctx):
    assert web_ctx.cliente().post("/api/viaje/ocultar", data={"csrf": "x"}).status_code in (401, 403)


def test_empezar_quita_la_invitacion_y_en_camino_y_llegaste(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    assert viaje(cl)["estado"] == "invitar"
    empezar(cl)   # Progreso, 30 km, desde hoy (25 nov)
    lugares = [{"nombre": "Mérida", "km": 0, "dibujo": "merida"}, {"nombre": "Dzibilchaltún", "km": 15, "dibujo": "templo"},
               {"nombre": "Progreso", "km": 30, "dibujo": "faro"}]
    fija = {"ruta_id": "progreso", "ruta": "Progreso", "sentido": "ida", "total": 30, "lugares": lugares, "foto": None, "reloj": False, "zona": "yucatan"}
    v0 = viaje(cl)
    mias = v0.pop("lugares")
    assert v0 == {"estado": "en_camino", **{k: x for k, x in fija.items() if k != "lugares"}, "km": 0.0, "pct": 0.0, "falta": {"lugar": "Dzibilchaltún", "km": 15.0, "dibujo": "templo"}, "desde_hoy": True}
    assert [(x["nombre"], x["km"], x["dibujo"]) for x in mias] == [(x["nombre"], x["km"], x["dibujo"]) for x in lugares]
    assert set(mias[0]) == {"nombre", "km", "dibujo"} and mias[1]["nota"] == "Llegas en 15 km" and mias[2]["nota"] == "Llegas en 30 km" and "dato" in mias[1]
    garmin(web_ctx, uid, "b", "2026-11-26", 10)
    v = viaje(cl)
    assert v["estado"] == "en_camino" and v["km"] == 10.0 and v["pct"] == 33.3 and not re.search(r"\d{4}-\d{2}", str(v))
    assert v["falta"] == {"lugar": "Dzibilchaltún", "km": 5.0, "dibujo": "templo"}
    garmin(web_ctx, uid, "c", "2026-11-27", 30)
    llego = {"estado": "llego", **{k: x for k, x in fija.items() if k != "lugares"}, "km": 30, "viste": ["jade", "lentes_sol"]}   # Dzibilchaltún y Progreso dan cosa (la salida no)
    final = viaje(cl)
    ganados = final.pop("lugares")
    assert final.pop("llegada")["id"] == "p-progreso-ida-1"   # docs/PLAN_LLEGADA.md (full shape in test_web_viaje_llegada.py)
    assert final == llego
    assert len([x.get("nota") for x in ganados]) == 3 and all(x["nota"].startswith("Aquí ganaste: ") for x in ganados[1:]) and "nota" not in ganados[0]
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 1
    otra = viaje(cl)
    otra.pop("lugares")
    otra.pop("llegada")
    assert otra == llego   # idempotente
    empezar(cl, "izamal")
    assert viaje(cl)["estado"] == "en_camino"


def test_km_antes_es_lo_de_antes_del_ultimo_dia_con_km(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl)
    assert "km_antes" not in viaje(cl)   # nada que repetir sin km
    garmin(web_ctx, uid, "b", "2026-11-26", 10)
    garmin(web_ctx, uid, "c", "2026-11-27", 3)
    garmin(web_ctx, uid, "d", "2026-11-27", 1)
    v = viaje(cl)
    assert (v["km"], v["km_antes"]) == (14.0, 10.0)   # el último día suma 4 km


def test_casi_en_la_meta_no_se_redondea_a_llegado_y_la_foto_es_la_propia(web_ctx):
    uid, cl = listo(web_ctx)
    empezar(cl)
    with web_ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=uid, contenido=b"x"))
        db.commit()
    garmin(web_ctx, uid, "b", "2026-11-26", 29.97)
    v = viaje(cl)
    assert (v["estado"], v["km"], v["falta"]) == ("en_camino", 29.9, {"lugar": "Progreso", "km": 0.1, "dibujo": "faro"})
    assert v["foto"] == f"/perfil/foto/{uid}"


def test_costo_en_consultas(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    empezar(cl)
    cuenta = []

    def contar(conn, cursor, statement, *a):
        cuenta.append(statement)
    with web_ctx.sesiones() as db:
        usuario = db.get(__import__("web.modelos", fromlist=["Usuario"]).Usuario, uid)
        sa.event.listen(db.get_bind(), "before_cursor_execute", contar)
        try:
            from datetime import date
            assert viaje_estado.para_hoy(db, usuario, date(2026, 11, 25), set(), True)["estado"] == "en_camino"
        finally:
            sa.event.remove(db.get_bind(), "before_cursor_execute", contar)
    assert len(cuenta) <= 9, cuenta   # viaje, tramos, km de Garmin y a mano, foto, reloj, lo que lleva puesto, su mascota y los premios nuevos


def test_privacidad_coach_y_grupo_no_lo_ven(web_ctx):
    uid, cl = listo(web_ctx, "atleta@x.com")
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    empezar(cl)
    uid_c, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    dar(cl, "coach@x.com")
    d = coach.get(f"/a/{uid}/data.json").json()
    assert "viaje" not in d["ui"]   # sin la clave
    assert viaje(cl)["estado"] == "en_camino"
    with web_ctx.sesiones() as db:   # el cálculo sin `viaje=True` (MCP, avisos, coach en general) nunca lo trae
        u = db.get(__import__("web.modelos", fromlist=["Usuario"]).Usuario, uid)
        assert "viaje" not in calculo.calcular(db, u)["ui"]
        assert "viaje" not in calculo.calcular_base(db, u)["ui"]


def test_un_error_del_viaje_no_tumba_hoy(web_ctx, monkeypatch):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    empezar(cl)

    def truena(*a, **k):
        raise RuntimeError("falló")
    monkeypatch.setattr("web.viaje_estado.viaje_km.de_persona", truena)
    r = cl.get("/data.json")
    assert r.status_code == 200 and "viaje" not in r.json()["ui"] and r.json()["hoy"]


def test_la_cache_no_mezcla_personas(web_ctx):
    a, cla = listo(web_ctx, "a@x.com")
    b, clb = listo(web_ctx, "b@x.com")
    garmin(web_ctx, a, "a", "2026-11-20", 5)
    garmin(web_ctx, b, "b", "2026-11-20", 5)
    empezar(cla, "izamal")
    assert viaje(cla)["ruta"] == "Izamal"
    assert viaje(clb)["estado"] == "invitar"
    assert viaje(cla)["ruta"] == "Izamal"


def test_validar_exige_la_forma_exacta():
    bien = {"estado": "llego", "ruta_id": "x", "ruta": "X", "sentido": "ida", "km": 1, "total": 1, "foto": None,
            "lugares": [{"nombre": "A", "km": 0, "dibujo": "faro"}]}
    revisa = lambda v: any("ui.viaje" in p for p in validar.problemas({"ui": {"viaje": v}}))   # noqa: E731
    assert not revisa(bien) and not revisa({**bien, "foto": "/perfil/foto/3"})
    assert not revisa({**bien, "sentido": "regreso"}) and revisa({**bien, "sentido": "vuelta"})
    assert revisa({**bien, "desde": "2026-11-25"}) and revisa({**bien, "foto": "/otra/3"})
    assert revisa({**bien, "lugares": [{"nombre": "A", "km": 0, "dibujo": "faro", "lat": 1}]})


def test_reloj_solo_con_una_subida_ok(web_ctx):
    from web import tubo
    from web.modelos import Subida
    uid, cl = listo(web_ctx)
    otro, _ = listo(web_ctx, "otro@x.com")
    garmin(web_ctx, uid, "a", "2026-11-20", 5)
    empezar(cl)
    assert viaje(cl)["reloj"] is False and cl.get("/api/viaje").json()["reloj"] is False
    with web_ctx.sesiones() as db:
        db.add(Subida(usuario_id=uid, ok=False))
        db.add(Subida(usuario_id=otro, ok=True))
        db.commit()
        assert tubo.con_reloj(db, [uid, otro]) == {otro} and tubo.con_reloj(db, []) == set()
        db.add(Subida(usuario_id=uid, ok=True))
        db.commit()
    assert viaje(cl)["reloj"] is True and cl.get("/api/viaje").json()["reloj"] is True


def test_tu_semana_trae_los_km_del_viaje(web_ctx):
    """El domingo `hoy.tu_semana.viaje` = km avanzados en el viaje esa semana y a dónde va; sin km o sin viaje, la clave no sale."""
    from datetime import datetime, timezone
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "a", "2026-11-24", 4)   # antes de empezar el viaje (el día 25): no cuenta
    empezar(cl)
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 29, 20, 0, tzinfo=timezone.utc)   # domingo
    d = cl.get("/data.json").json()
    assert d["hoy"]["tu_semana"]["inicio"] == "2026-11-23" and "viaje" not in d["hoy"]["tu_semana"]   # sin km nuevos
    garmin(web_ctx, uid, "b", "2026-11-26", 5)
    garmin(web_ctx, uid, "c", "2026-11-28", 3.2, "walking")
    garmin(web_ctx, uid, "d", "2026-11-22", 9)   # semana anterior: no cuenta
    d = cl.get("/data.json").json()
    assert validar.problemas(d) == []
    assert d["hoy"]["tu_semana"]["viaje"] == {"km": 8.2, "lugar": d["ui"]["viaje"]["ruta"]}
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 27, 20, 0, tzinfo=timezone.utc)   # viernes: no hay tarjeta
    assert "tu_semana" not in cl.get("/data.json").json()["hoy"]


def test_tu_semana_sin_ruta_activa_no_dice_rumbo_a(web_ctx):
    """Trip already arrived: the week's km are not «closer to X» (there is no active route)."""
    from datetime import datetime, timezone
    uid, cl = listo(web_ctx)
    empezar(cl)
    garmin(web_ctx, uid, "a", "2026-11-26", 36)   # crosses the 35 km route
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 29, 20, 0, tzinfo=timezone.utc)   # Sunday
    d = cl.get("/data.json").json()
    assert d["ui"]["viaje"]["estado"] == "llego"
    assert d["hoy"]["tu_semana"]["km"] == 36.0 and "viaje" not in d["hoy"]["tu_semana"]


def test_first_card_of_a_new_trip_says_it_counts_from_today(web_ctx):
    """AB: a new personal trip starts at 0 and ignores earlier km; the first card says so (`desde_hoy`), and only until km are added."""
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "antes", "2026-11-20", 6.2)   # earlier run: not counted
    empezar(cl)
    v = viaje(cl)
    assert v["km"] == 0.0 and v["desde_hoy"] is True
    garmin(web_ctx, uid, "b", "2026-11-26", 3)
    assert "desde_hoy" not in viaje(cl)


def test_tu_semana_viaje_counts_only_km_on_the_current_trip(web_ctx):
    """Sim6 B2 #1: the previous trip ended mid-week; «más rumbo a X» counts only what went on the CURRENT trip that week."""
    from datetime import datetime, timezone
    uid, cl = listo(web_ctx)
    empezar(cl)   # progreso (30 km), starts on the 25th
    garmin(web_ctx, uid, "a", "2026-11-26", 36)   # arrives (30) with 6 km left over
    empezar(cl, "izamal")
    garmin(web_ctx, uid, "b", "2026-11-28", 10)
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 29, 20, 0, tzinfo=timezone.utc)   # Sunday
    d = cl.get("/data.json").json()
    assert d["hoy"]["tu_semana"]["km"] == 46.0
    assert d["hoy"]["tu_semana"]["viaje"]["km"] == 16.0   # not 46: 30 of them closed the first trip
