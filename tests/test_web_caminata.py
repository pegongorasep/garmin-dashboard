"""S3: anotar caminata (`/caminata/nueva`)."""
from datetime import date, timedelta

import pytest

from ayudas import csrf_de, listo
from web import manual, viaje_km
from web.modelos import Grupo, MiembroGrupo

HOY = date(2026, 11, 25)   # el reloj de `listo`


def enviar(cl, **campos):
    r = cl.get("/caminata/nueva")
    return cl.post("/caminata/nueva", data={"csrf": csrf_de(r.text), **campos}, follow_redirects=False)


def filas(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return [(f.tipo, f.fecha, f.distancia_m, f.duracion_s) for f in manual.de_persona(db, uid)]


def test_get_con_y_sin_sesion(web_ctx):
    uid, cl = listo(web_ctx)
    r = cl.get("/caminata/nueva")
    assert r.status_code == 200 and "Registrar caminata" in r.text and 'max="2026-11-25"' in r.text and "data-un-envio" in r.text
    assert "Tu monito avanza en el mapa" in r.text and "Tu grupo verá" not in r.text
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="G", creado_por=uid)
        db.add(g)
        db.commit()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid))
        db.commit()
    assert "Tu grupo verá" in cl.get("/caminata/nueva").text
    from fastapi.testclient import TestClient
    anon = TestClient(web_ctx.app)
    r = anon.get("/caminata/nueva", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/entrar"


@pytest.mark.parametrize("campos,fecha", [({"dia": "hoy"}, HOY), ({"dia": "ayer"}, HOY - timedelta(days=1)),
                                          ({"dia": "otro", "fecha": "2026-11-10"}, date(2026, 11, 10))])
def test_guarda_y_cuenta_para_el_viaje(web_ctx, campos, fecha):
    uid, cl = listo(web_ctx)
    r = enviar(cl, km="3,2", h="1", min="5", **campos)
    assert r.status_code == 303 and r.headers["location"] == "/#viaje"
    assert filas(web_ctx, uid) == [("caminar", fecha, 3200, 3900)]
    with web_ctx.sesiones() as db:
        assert viaje_km.de_persona(db, uid, date(2026, 11, 1)) == [(fecha, 3.2)]


def test_punto_decimal_y_solo_minutos(web_ctx):
    uid, cl = listo(web_ctx)
    assert enviar(cl, dia="hoy", km="2.5", h="", min="40").status_code == 303
    assert filas(web_ctx, uid)[0][2:] == (2500, 2400)


@pytest.mark.parametrize("campos,clave,donde", [
    ({"km": ""}, "Escribe la distancia", "km"), ({"km": "0"}, "La distancia no es válida", "km"),
    ({"km": "101"}, "máximo 100", "km"), ({"min": "0", "h": "0"}, "mayor a cero", "tiempo"),
    ({"min": "", "h": ""}, "Escribe el tiempo", "tiempo"), ({"h": "25"}, "24 horas", "tiempo"),
    ({"dia": "otro", "fecha": "2026-11-26"}, "no puede ser futura", "fecha"),
    ({"dia": "otro", "fecha": "ayer"}, "fecha válida", "fecha")])
def test_errores_regresan_el_formulario(web_ctx, campos, clave, donde):
    uid, cl = listo(web_ctx)
    base = {"dia": "hoy", "km": "3", "h": "0", "min": "30", "fecha": ""}
    r = enviar(cl, **{**base, **campos})
    assert r.status_code == 400 and clave in r.text and filas(web_ctx, uid) == []
    if "km" not in campos:
        assert 'value="3"' in r.text   # lo escrito se conserva


def test_csrf_falla(web_ctx):
    uid, cl = listo(web_ctx)
    cl.get("/caminata/nueva")
    r = cl.post("/caminata/nueva", data={"csrf": "mal", "dia": "hoy", "km": "3", "min": "30"}, follow_redirects=False)
    assert r.status_code == 403 and filas(web_ctx, uid) == []
