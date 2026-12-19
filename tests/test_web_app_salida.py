"""N4: /api/app/salida (guardar, idempotente, PATCH, DELETE), duplicado con Garmin y privacidad de la ruta."""
import io
import json
import uuid
import zipfile

import pytest
from sqlalchemy import select

from ayudas import listo
from web import cuenta, manual, salidas, viaje_km
from web.sources import dedupe
from web.modelos import ActividadManual, DatoGarmin, RutaSalida, Usuario

LAT0, LON0, M_LAT = 19.4, -99.1, 111_195


def cuerpo(segundos=1800, v=3.0, inicio="2026-11-25T13:00:00Z", **extra):
    """Salida de `segundos` a `v` m/s al norte; el reloj de las pruebas es 2026-11-25 18:00 UTC."""
    puntos = [[t * 1000, LAT0 + t * v / M_LAT, LON0, 5.0, None] for t in range(segundos + 1)]
    h, m = int(inicio[11:13]), int(inicio[14:16])
    fin_s = h * 3600 + m * 60 + segundos
    fin = f"{inicio[:11]}{fin_s // 3600:02d}:{fin_s % 3600 // 60:02d}:{fin_s % 60:02d}Z"
    return {"id": str(uuid.uuid4()), "inicio": inicio, "fin": fin, "zona": "America/Mexico_City", "pausas": [],
            "puntos": puntos, "celular": {"distancia_m": 5400, "duracion_s": segundos}, **extra}


def enviar(cl, d):
    return cl.post("/api/app/salida", content=json.dumps(d))


def test_guarda_corrida_y_responde(web_ctx):
    uid, cl = listo(web_ctx)
    d = cuerpo()
    r = enviar(cl, d)
    assert r.status_code == 200
    j = r.json()
    assert j["tipo"] == "correr" and abs(j["distancia_m"] - 5400) < 40 and j["movimiento_s"] == j["duracion_s"] == 1800
    assert 330 < j["ritmo_s_km"] < 336
    with web_ctx.sesiones() as db:
        f = db.get(ActividadManual, j["actividad_id"])
        assert (f.usuario_id, f.origen, f.salida_id, f.oculta, f.tipo) == (uid, "app", d["id"], False, "correr")
        assert f.fecha.isoformat() == "2026-11-25" and f.duracion_s == 1800 and f.fin > f.inicio
        assert len(db.scalar(select(RutaSalida.puntos).where(RutaSalida.actividad_id == f.id))) == 1801
        # cuenta como una manual: Tu viaje
        assert manual.de_persona(db, uid)[0].id == f.id
        assert viaje_km.de_persona(db, uid, f.fecha)[0][1] == pytest.approx(5.4, abs=0.05)


def test_la_fecha_es_la_local(web_ctx):
    uid, cl = listo(web_ctx)
    d = cuerpo(inicio="2026-11-25T03:00:00Z")   # 21:00 del día 24 en CDMX
    j = enviar(cl, d).json()
    with web_ctx.sesiones() as db:
        assert db.get(ActividadManual, j["actividad_id"]).fecha.isoformat() == "2026-11-24"


def test_idempotente(web_ctx):
    uid, cl = listo(web_ctx)
    d = cuerpo()
    a, b = enviar(cl, d).json(), enviar(cl, d).json()
    assert a == b
    with web_ctx.sesiones() as db:
        assert len(manual.de_persona(db, uid)) == 1 and db.scalar(select(RutaSalida.id)) is not None


def test_patch_tipo_y_delete(web_ctx):
    uid, cl = listo(web_ctx)
    d = cuerpo()
    j = enviar(cl, d).json()
    assert cl.patch(f"/api/app/salida/{d['id']}", content='{"tipo": "ciclismo"}').status_code == 400
    r = cl.patch(f"/api/app/salida/{d['id']}", content='{"tipo": "caminar"}')
    assert r.status_code == 200 and r.json()["tipo"] == "caminar" and r.json()["actividad_id"] == j["actividad_id"]
    assert enviar(cl, d).json()["tipo"] == "caminar"   # repetir devuelve lo guardado, ya cambiado
    assert cl.delete(f"/api/app/salida/{d['id']}").status_code == 200
    with web_ctx.sesiones() as db:
        assert manual.de_persona(db, uid) == [] and db.scalar(select(RutaSalida.id)) is None
    assert cl.delete(f"/api/app/salida/{d['id']}").status_code == 404


def test_sin_sesion_401_json(web_ctx):
    anon = web_ctx.cliente()
    i = str(uuid.uuid4())
    for r in (enviar(anon, cuerpo()), anon.patch(f"/api/app/salida/{i}", content='{"tipo": "correr"}'), anon.delete(f"/api/app/salida/{i}")):
        assert r.status_code == 401 and r.json() == {"error": "sesion"}


def test_otra_persona_404(web_ctx):
    uid, cl = listo(web_ctx)
    d = cuerpo()
    enviar(cl, d)
    _, otro = listo(web_ctx, correo="b@x.com")
    assert otro.patch(f"/api/app/salida/{d['id']}", content='{"tipo": "caminar"}').status_code == 404
    assert otro.delete(f"/api/app/salida/{d['id']}").status_code == 404
    assert enviar(otro, d).status_code == 409   # el id ya es de otra persona
    with web_ctx.sesiones() as db:
        assert db.scalar(select(ActividadManual.tipo)) == "correr"


@pytest.mark.parametrize("cambia", [
    {"id": "no-es-uuid"}, {"zona": "Marte/Olimpo"}, {"inicio": "mañana"}, {"puntos": []}, {"puntos": "x"},
    {"fin": "2026-11-25T12:00:00Z"},                      # antes del inicio
    {"inicio": "2026-12-20T13:00:00Z", "fin": "2026-12-20T13:30:00Z"},   # futuro
    {"pausas": [["x", "y"]]},
])
def test_valida(web_ctx, cambia):
    uid, cl = listo(web_ctx)
    assert enviar(cl, {**cuerpo(), **cambia}).status_code == 422
    with web_ctx.sesiones() as db:
        assert manual.de_persona(db, uid) == []


def test_tamanos_maximos_y_sin_movimiento(web_ctx, monkeypatch):
    uid, cl = listo(web_ctx)
    assert enviar(cl, cuerpo(60) | {"puntos": [[t * 1000, LAT0, LON0, 5, None] for t in range(61)]}).status_code == 422   # quieta
    assert cl.post("/api/app/salida", content="no es json").status_code == 400
    monkeypatch.setattr(salidas, "MAX_PUNTOS", 100)
    assert enviar(cl, cuerpo(300)).status_code == 422
    monkeypatch.setattr(salidas, "MAX_BYTES", 1000)
    assert enviar(cl, cuerpo(300)).status_code == 413


def garmin(web_ctx, uid, inicio_local, duracion_s):
    with web_ctx.sesiones() as db:
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave="g1", contenido={
            "id": 1, "startTimeLocal": inicio_local, "duration": duracion_s, "distance": 5000, "activityType": {"typeKey": "running"}}))
        db.commit()


def test_duplicado_con_garmin_se_oculta(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "2026-11-25T07:00:00", 2400)   # 13:00Z = 07:00 en CDMX: se encima toda la salida
    j = enviar(cl, cuerpo()).json()
    with web_ctx.sesiones() as db:
        assert db.get(ActividadManual, j["actividad_id"]).oculta is True
        assert manual.de_persona(db, uid) == [] and viaje_km.de_persona(db, uid, db.get(ActividadManual, j["actividad_id"]).fecha) == [
            (db.get(ActividadManual, j["actividad_id"]).fecha, 5.0)]   # solo cuenta la de Garmin


def test_garmin_que_no_se_encima_no_oculta_y_llegar_despues_si(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, "2026-11-25T12:00:00", 1800)   # otro rato del día
    j = enviar(cl, cuerpo()).json()
    with web_ctx.sesiones() as db:
        assert db.get(ActividadManual, j["actividad_id"]).oculta is False
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave="g2", contenido={
            "id": 2, "startTimeLocal": "2026-11-25T07:05:00", "duration": 1500, "activityType": {"typeKey": "running"}}))
        db.commit()
        dedupe.hide_duplicates(db, uid)   # lo que corre el tubo al llegar datos de Garmin
        assert db.get(ActividadManual, j["actividad_id"]).oculta is True
        assert manual.de_persona(db, uid) == []


def test_la_ruta_nunca_sale(web_ctx):
    uid, cl = listo(web_ctx)
    j = enviar(cl, cuerpo()).json()
    lat_texto = f"{LAT0 + 100 * 3.0 / M_LAT}"[:9]
    for url in ("/data.json", "/"):
        t = cl.get(url).text
        assert lat_texto not in t and '"puntos"' not in t and "rutas_salida" not in t
    assert j["actividad_id"]
    with web_ctx.sesiones() as db:   # al borrar la cuenta la ruta se va
        cuenta.borrar_cuenta(db, db.get(Usuario, uid), registrar=False)
        assert db.scalar(select(RutaSalida.id)) is None and db.scalar(select(ActividadManual.id)) is None


def test_descarga_incluye_la_ruta(web_ctx):
    uid, cl = listo(web_ctx)
    d = cuerpo(60)
    enviar(cl, d)
    z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(*_con_usuario(web_ctx, uid))))
    assert len(json.loads(z.read("rutas_salida.json"))[0]["puntos"]) == 61


def _con_usuario(web_ctx, uid):
    db = web_ctx.sesiones()
    return db, db.get(Usuario, uid)
