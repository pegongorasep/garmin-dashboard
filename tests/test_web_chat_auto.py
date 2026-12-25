"""F5 del chat: avisos automáticos (corrida, caminata, ciudad, llegada, celebraciones). Idempotentes y nunca tumban el guardado."""
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

from test_web_avisos_grupo import camina
from test_web_viaje_grupo import DIA, Mundo, viajes_redondos  # noqa: F401 - autouse fixture: round trips
from web import avisos, calculo, chat
from web.modelos import ChatMensaje, MiembroGrupo, Usuario


@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def textos(m, quien="Beto", idioma="es"):
    cl = m.cl[quien]
    if idioma:
        cl.cookies.set("idioma", idioma)
    r = cl.get(f"/api/grupos/{m.gid}/chat")
    assert r.status_code == 200
    return [x["texto"] for x in r.json()["mensajes"] if x["tipo"] == "auto"]


def filas(m):
    with m.ctx.sesiones() as db:
        return list(db.scalars(sa.select(ChatMensaje).order_by(ChatMensaje.id)))


def pausa(m, quien, valor=True):
    with m.ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids[quien]).values(pausado=valor))
        db.commit()


def test_caminata_de_hoy_y_de_ayer_crean_el_aviso_con_url_del_perfil(m):
    camina(m, "Ana", 3.2)
    camina(m, "Ana", 2, dia="ayer")
    assert textos(m) == ["Ana caminó 3.2 km", "Ana caminó ayer 2.0 km"]   # yesterday's walk says so: the day header says «Hoy»
    f = filas(m)
    assert f[0].dato == {"tipo": "caminata", "km": 3.2, "url": f"/#juntos/persona/{m.ids['Ana']}"} and f[0].autor_id == m.ids["Ana"]
    assert "garmin" not in str(f[0].dato).lower()


def test_no_duplica_al_repetir(m):
    with m.ctx.sesiones() as db:
        u = db.get(Usuario, m.ids["Ana"])
        acts = [{"clave": "m1", "fecha": m.ctx.app.state.reloj().date(), "clase": "caminar", "km": 3.0}]
        hoy = acts[0]["fecha"]
        assert avisos.chat_actividades(db, u, acts, hoy) == 1
        assert avisos.chat_actividades(db, u, acts, hoy) == 0
    assert len(filas(m)) == 1


def test_actividad_vieja_no_crea(m):
    with m.ctx.sesiones() as db:
        from datetime import date, timedelta
        hoy = date(2026, 11, 20)
        u = db.get(Usuario, m.ids["Ana"])
        assert avisos.chat_actividades(db, u, [{"clave": "x", "fecha": hoy - timedelta(days=2), "clase": "correr", "km": 5}], hoy) == 0
    assert filas(m) == []


def test_pausa_y_no_compartir(m):
    with m.ctx.sesiones() as db:
        from web.modelos import Grupo
        g2 = Grupo(nombre="Otro")
        db.add(g2)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g2.id, usuario_id=m.ids["Ana"], pausado=True))
        db.commit()
        g2id = g2.id
    camina(m, "Ana", 3)
    assert [f.grupo_id for f in filas(m)] == [m.gid]   # en el grupo pausado no
    assert g2id not in {f.grupo_id for f in filas(m)}
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Ana"]).compartir_actividades = False
        db.commit()
    camina(m, "Ana", 3, dia="ayer")
    assert len(filas(m)) == 1


def test_corrida_de_garmin_y_su_importacion(m):
    req = SimpleNamespace(app=m.ctx.app)
    run = lambda i, dia: {"id": i, "startTimeLocal": f"2026-11-{dia}T07:00:00", "activityType": {"typeKey": "running"}, "distance": 5000, "duration": 1800}   # noqa: E731
    with m.ctx.sesiones() as db:
        u = db.get(Usuario, m.ids["Ana"])
        avisos.corrida_llegada(db, req, u, [run(1, 20), run(2, 3), run(3, 1)], set(), True)
        avisos.corrida_llegada(db, req, u, [run(1, 20)], set(), True)
    assert textos(m) == ["Ana corrió 5.0 km"]   # lo viejo (importar historial) no llena el chat; repetir no duplica
    assert "garmin" not in filas(m)[0].clave and len(filas(m)) == 1


def test_ciudad_y_llegada_solo_en_su_grupo(m):
    assert m.elegir("cancun").status_code in (200, 303)
    camina(m, "Ana", 90)   # Chichén is at 93 of 240
    assert not [x for x in textos(m) if "Pasaron" in x]
    camina(m, "Beto", 5)
    assert [x for x in textos(m) if "Pasaron" in x] == ["¡Pasaron por Chichén Itzá!"]
    assert [x for x in textos(m, idioma="en") if "passed" in x] == ["They passed through Chichén Itzá!"]
    f = filas(m)
    ciudad = [x for x in f if x.dato["tipo"] == "ciudad"][0]
    assert ciudad.autor_id is None and ciudad.dato["url"] == f"/#juntos/{m.gid}/viaje" and ciudad.dato["lugar"] == "Chichén Itzá"
    pausa(m, "Ana")   # pausar al autor no oculta el aviso del grupo (no lleva autor)
    assert "¡Pasaron por Chichén Itzá!" in textos(m)
    pausa(m, "Ana", False)
    camina(m, "Carla", 99)
    camina(m, "Carla", 99)
    camina(m, "Carla", 1)
    assert "¡Llegaron a Cancún!" in textos(m)
    assert [x.dato["tipo"] for x in filas(m) if x.autor_id is None] == ["ciudad", "ciudad", "llegada"]   # una vez por lugar


def test_celebraciones(m, monkeypatch):
    hoy, ayer, viejo = "2026-11-20", "2026-11-19", "2026-11-10"
    cel = [{"id": "semana:2026-11-16", "tipo": "semana", "fecha": hoy}, {"id": "record:5000:" + ayer, "tipo": "record", "fecha": ayer, "nombre": "5 km"},
           {"id": "carrera:" + hoy + ":0", "tipo": "carrera", "fecha": hoy, "km": 10.0, "tiempo_s": 3480}, {"id": "plan:2026-09-01", "tipo": "plan", "fecha": viejo},
           {"id": "sesion:x", "tipo": "sesion", "fecha": hoy}]
    monkeypatch.setattr(calculo, "calcular_base", lambda db, u, ahora=None, idioma=None: {"celebraciones": {"hoy": cel}})
    req = SimpleNamespace(app=m.ctx.app)
    from datetime import date
    with m.ctx.sesiones() as db:
        for quien in ("Ana", "Beto"):   # la misma celebración de dos personas no choca por clave
            assert avisos.chat_celebraciones(db, req, db.get(Usuario, m.ids[quien]), date(2026, 11, 20)) == 3
        assert avisos.chat_celebraciones(db, req, db.get(Usuario, m.ids["Ana"]), date(2026, 11, 20)) == 0
    t = textos(m, "Carla")
    assert t.count("Ana completó su semana del plan") == 1 and "Beto rompió un récord" in t and "Ana corrió su carrera: 10 km en 58:00" in t and not any("carrera de 10.0" in x for x in t)
    assert not any("terminó su plan" in x for x in t)


def test_un_error_interno_no_tumba(m, monkeypatch):
    def truena(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(chat, "ChatMensaje", truena)
    camina(m, "Ana", 3)   # el guardado sigue (303 dentro de camina)
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(sa.text("actividades_manuales"))) == 1
    monkeypatch.setattr(calculo, "calcular_base", truena)
    with m.ctx.sesiones() as db:
        assert avisos.chat_celebraciones(db, SimpleNamespace(app=m.ctx.app), db.get(Usuario, m.ids["Ana"]), __import__("datetime").date(2026, 11, 20)) == 0


def test_carrera_without_a_standard_distance_keeps_the_km_text():
    from web import chat
    assert chat.texto_auto({"tipo": "carrera", "km": 7.3}, "es", "Ana") == "Ana corrió una carrera de 7.3 km"
    assert chat.texto_auto({"tipo": "carrera", "km": 10.0, "marca": "10k", "tiempo_s": 3480}, "en", "Ana") == "Ana ran their race: 10 km in 58:00"
    assert chat.texto_auto({"tipo": "carrera", "km": 10.02, "tiempo_s": 3660}, "es", "Daniela") == "Daniela corrió su carrera: 10 km en 1:01:00"


def test_race_day_replaces_the_plain_run_line_of_that_run(m, monkeypatch):
    """Simulation 2: the race day showed «corrió 10 km» AND the race line; only the race line stays."""
    from datetime import date
    camina(m, "Ana", 3)
    with m.ctx.sesiones() as db:
        ana = m.ids["Ana"]
        for g in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.autor_id == ana)).all():
            g.dato = {**g.dato, "tipo": "corrida", "km": 10.0}
        db.commit()
    cel = [{"id": "carrera:2026-11-20:0", "tipo": "carrera", "fecha": "2026-11-20", "km": 10.0, "tiempo_s": 3660}]
    monkeypatch.setattr(calculo, "calcular_base", lambda db, u, ahora=None, idioma=None: {"celebraciones": {"hoy": cel}})
    with m.ctx.sesiones() as db:
        avisos.chat_celebraciones(db, SimpleNamespace(app=m.ctx.app), db.get(Usuario, m.ids["Ana"]), date(2026, 11, 20))
    t = textos(m, "Carla")
    assert "Ana corrió su carrera: 10 km en 1:01:00" in t and not any("corrió 10" in x and "carrera" not in x for x in t)


def test_marking_a_run_as_race_changes_its_chat_line_and_unmarking_brings_it_back(m):
    """Simulation 6: after «Marcar como carrera» the chat still said «corrió 21.1 km»; the line now follows the mark."""
    camina(m, "Ana", 3)
    ana = m.ids["Ana"]
    with m.ctx.sesiones() as db:
        for g in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.autor_id == ana)).all():
            g.dato = {**g.dato, "tipo": "corrida", "km": 21.1}
        db.commit()
    assert any("Ana corrió 21.1" in x for x in textos(m, "Carla"))
    with m.ctx.sesiones() as db:
        avisos.carrera_en_el_chat(db, db.get(Usuario, ana), 21.1, 5880, True)
    assert "Ana corrió su carrera: 21.1 km en 1:38:00" in textos(m, "Carla")
    with m.ctx.sesiones() as db:
        avisos.carrera_en_el_chat(db, db.get(Usuario, ana), 21.1, 5880, False)
    t = textos(m, "Carla")
    assert any("Ana corrió 21.1" in x for x in t) and not any("su carrera" in x for x in t)


def test_marking_an_imported_run_as_race_through_the_route_rewrites_its_chat_line(m):
    """Simulation 6: Hugo marked his imported 21.1 km run as a race and the chats still said «corrió 21.1 km»."""
    import json
    from test_web_sources import act, body
    import copy
    from ayudas import CONFIG, csrf_de
    from web.modelos import Ajustes
    cl = m.cl["Ana"]
    with m.ctx.sesiones() as db:
        db.add(Ajustes(usuario_id=m.ids["Ana"], config=copy.deepcopy(CONFIG)))
        db.commit()
    key = cl.post("/api/app/conexion").json()["conexion"]
    corrida = act("w1", inicio="2026-11-20T07:00:00-06:00", fin="2026-11-20T08:38:00-06:00", distancia_m=21100, duracion_s=5880)
    assert cl.post("/api/app/actividades", content=json.dumps(body(corrida)), headers={"X-Ahi-Conexion": key}).status_code == 200
    assert any("Ana corrió 21.1" in x for x in textos(m, "Carla"))
    with m.ctx.sesiones() as db:
        d = calculo.calcular(db, db.get(Usuario, m.ids["Ana"]), ahora_utc=DIA(20))
    ref = next(a["ref"] for s in d["semanas_hoy"] for dia in s["dias"] for a in dia["actividades"] if a.get("ref"))
    r = cl.post("/actividad/carrera", data={"csrf": csrf_de(cl.get("/ajustes").text), "ref": ref, "valor": "si"})
    assert r.status_code == 204
    assert "Ana corrió su carrera: 21.1 km en 1:38:00" in textos(m, "Carla")
