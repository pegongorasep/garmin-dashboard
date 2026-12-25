"""S4: avisos push al grupo (actividad del día y ciudades del viaje). Sin red: `ctx.push_enviados`."""
import re
import os
from datetime import timedelta

import pytest
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec

from ayudas import csrf_de
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture: round trips
from web import avisos, push
from web.modelos import MiembroGrupo, NotificacionApagada, NotificacionEnviada, Sesion, SuscripcionPush, Usuario, ahora


@pytest.fixture
def m(web_ctx, monkeypatch):
    mu = Mundo(web_ctx)
    mu.textos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (mu.textos.append((t, c, u, g)), real(t, c, u, g))[1])
    for i, n in enumerate(mu.ids):
        suscribir(web_ctx, mu.ids[n], "abc"[i])
    return mu


def suscribir(ctx, uid, sid):
    k = ec.generate_private_key(ec.SECP256R1())
    with ctx.sesiones() as db:
        db.get(Usuario, uid).notificaciones = True
        db.add(Sesion(id=sid * 64, usuario_id=uid, expira=ahora() + timedelta(days=5)))
        db.add(SuscripcionPush(usuario_id=uid, sesion_id=sid * 64, endpoint=f"https://fcm.googleapis.com/fcm/send/{sid}",
                               p256dh=push.b64(push._punto(k.public_key())), auth=push.b64(os.urandom(16))))
        db.commit()


def camina(m, quien, km, dia="hoy"):
    cl = m.cl[quien]
    r = cl.get("/caminata/nueva")
    datos = {"csrf": csrf_de(r.text), "dia": dia, "km": str(km), "h": str(int(km * 12) // 60), "min": str(int(km * 12) % 60 or 40)}   # a believable pace: no «¿Seguro?»
    r = cl.post("/caminata/nueva", data=datos)
    if r.status_code == 200 and 'name="confirmar"' in r.text:   # far more than usual: «¿Seguro?», confirmed
        datos["confirmar"] = re.search(r'name="confirmar" value="([^"]+)"', r.text).group(1)
        r = cl.post("/caminata/nueva", data=datos)
    if r.status_code == 200 and 'name="confirmar_igual"' in r.text:   # the same walk again: «¿Guardar otra?», confirmed
        r = cl.post("/caminata/nueva", data={**datos, "confirmar_igual": re.search(r'name="confirmar_igual" value="([^"]+)"', r.text).group(1)})
    assert r.status_code == 303


def a_quienes(m):
    """Cuántos envíos salieron por endpoint (a, b, c = Ana, Beto, Carla)."""
    return sorted(e.endpoint[-1] for e in m.ctx.push_enviados)


def test_uno_camino_avisa_a_los_demas_no_al_autor(m):
    camina(m, "Ana", 3.2)
    assert a_quienes(m) == ["b", "c"]
    t = m.textos[-1]
    assert t[0] == "Los Fieras" and t[1] == "Ana caminó 3.2 km" and t[2] == "/#juntos/%d" % m.gid and t[3] == f"grupo-{m.gid}-2026-11-20"


def cuerpos(m):
    return [c for _, c, _, _ in m.textos]


def test_dos_juntas_y_tres_en_total(m):
    camina(m, "Ana", 3.2)
    camina(m, "Beto", 3.8)
    # Carla ve a las dos juntas; Ana, solo lo de Beto (lo suyo ya lo sabe)
    assert set(cuerpos(m)[-2:]) == {"Ana y Beto caminaron hoy 7.0 km en total", "Beto caminó 3.8 km"}
    with m.ctx.sesiones() as db:
        x = Usuario(correo="d@x.com", nombre="Dani", apellido="P")
        db.add(x)
        db.flush()
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=x.id))
        db.commit()
        uid = x.id
    suscribir(m.ctx, uid, "d")
    m.textos.clear()
    camina(m, "Carla", 2)
    assert "Ana, Beto y 1 más caminaron hoy 9.0 km en total" in cuerpos(m)   # a Dani, que no hizo nada


def test_mezcla_en_ingles_y_con_correr(m):
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Carla"]).idioma = "en"
        db.commit()
    camina(m, "Ana", 2)
    assert "Ana walked 2.0 km" in cuerpos(m)
    m.textos.clear()
    m.corre("Beto", 20, 5)   # llegó de Garmin: cuenta en el texto del día de lo que sigue
    camina(m, "Ana", 1)
    assert "Ana and Beto did 8.0 km today in total" in cuerpos(m)   # a Carla (en)


def test_no_a_quien_pausa_ni_si_no_comparte_ni_con_interruptor_apagado(m):
    with m.ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"]).values(pausado=True))
        db.add(NotificacionApagada(usuario_id=m.ids["Carla"], tipo="grupo"))
        db.commit()
    camina(m, "Ana", 3)
    assert a_quienes(m) == []
    with m.ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"]).values(pausado=False))
        db.get(Usuario, m.ids["Ana"]).compartir_actividades = False
        db.commit()
    camina(m, "Ana", 3)
    assert a_quienes(m) == []
    with m.ctx.sesiones() as db:   # quien pausa su grupo tampoco avisa
        db.get(Usuario, m.ids["Ana"]).compartir_actividades = True
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Ana"]).values(pausado=True))
        db.commit()
    camina(m, "Ana", 3)
    assert a_quienes(m) == []


def test_no_avisa_de_un_dia_anterior(m):
    camina(m, "Ana", 3, dia="ayer")
    assert a_quienes(m) == []
    camina(m, "Ana", 3)
    urls = {u for _, _, u, _ in m.textos}
    assert urls == {f"/#juntos/{m.gid}"}


def test_ciudad_una_sola_vez_y_llegada(m):
    assert m.elegir("cancun").status_code in (200, 303)
    camina(m, "Ana", 90)   # aún no llega a Chichén (3 x 31 = 93)
    assert not any("Pasaron" in c for _, c, _, _ in m.textos)
    m.textos.clear()
    m.ctx.push_enviados.clear()
    camina(m, "Beto", 5)   # 95 km: cruza Chichén Itzá
    ciudad = [(t, c, u, g) for t, c, u, g in m.textos if "Pasaron" in c]
    assert [c for _, c, _, _ in ciudad] == ["¡Pasaron por Chichén Itzá! Les faltan 28 km para Valladolid."] * 3
    assert {g for _, _, _, g in ciudad} == {f"grupo-{m.gid}-lugar"}
    assert sum(1 for e in m.ctx.push_enviados) >= 3   # también al autor
    m.textos.clear()
    camina(m, "Beto", 1)   # no cruza nada: nada nuevo de ciudad
    assert not any("Pasaron" in c for _, c, _, _ in m.textos)
    with m.ctx.sesiones() as db:
        claves = [c for c in db.scalars(sa.select(NotificacionEnviada.clave)) if c.startswith("grupo:")]
    assert claves and all(c.count(":") == 5 for c in claves)
    m.textos.clear()
    camina(m, "Carla", 99)   # 194 -> cruza Valladolid (123)
    assert any("¡Pasaron por Valladolid!" in c for _, c, _, _ in m.textos)
    m.textos.clear()
    camina(m, "Carla", 99)   # 293: llegan a Cancún (3 x 80 = 240)
    llegada = [c for _, c, _, _ in m.textos if "Llegaron" in c]
    assert llegada == ["¡Llegaron a Cancún! Ya tienen su sello. Cualquiera del grupo puede elegir la siguiente ruta."] * 3
    assert len([s for s in m.sellos() if s[1] == "cancun"]) == 3   # y el de Chichén, de paso (no es de esta llegada)


def test_guardar_no_falla_si_el_push_truena(m, monkeypatch):
    def truena(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(push, "notificar_varios", truena)
    monkeypatch.setattr(push, "_preparar", truena)
    camina(m, "Ana", 3)
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(sa.text("actividades_manuales"))) == 1


def test_actividad_a_mano_de_correr_avisa_y_la_de_gimnasio_no(m):
    cl = m.cl["Ana"]

    def guardar(**campos):
        r = cl.get("/actividad/nueva")
        return cl.post("/actividad/nueva", data={"csrf": csrf_de(r.text), "fecha": "2026-11-20", **campos})
    assert guardar(tipo="gimnasio", tiempo="0:40:00").status_code == 303
    assert a_quienes(m) == []
    assert guardar(tipo="correr", distancia="5", tiempo="0:30:00").status_code == 303
    assert cuerpos(m)[-1] == "Ana corrió 5.0 km" and a_quienes(m) == ["b", "c"]


def test_garmin_solo_actividades_nuevas_de_correr_o_caminar():
    act = lambda i, t, d: {"id": i, "startTimeLocal": "2026-11-20T07:00:00", "activityType": {"typeKey": t}, "distance": d}   # noqa: E731
    r = avisos.actividades_de_garmin([act(1, "running", 5000), act(2, "walking", 2000), act(3, "cycling", 9000), act(4, "running", 4000),
                                      act(1, "running", 5000), act(5, "running", 0)], {"4"})
    assert [(a["clase"], a["km"]) for a in r] == [("correr", 5.0), ("caminar", 2.0)]
    assert all(len(a["clave"]) == 17 for a in r)


def test_second_lap_of_a_route_says_its_cities_again(m):
    assert m.elegir("cancun").status_code in (200, 303)
    camina(m, "Ana", 99), camina(m, "Beto", 99), camina(m, "Carla", 99)   # 297 km: the group arrives at Cancún (240)
    assert any("Llegaron" in c for _, c, _, _ in m.textos)
    assert m.elegir("cancun").status_code in (200, 303)                   # the same route once more
    m.textos.clear()
    camina(m, "Ana", 98)   # with what was left over from the arrival, the new lap is past Valladolid (123) again
    assert any("¡Pasaron por Valladolid!" in c for _, c, _, _ in m.textos), [c for _, c, _, _ in m.textos]
