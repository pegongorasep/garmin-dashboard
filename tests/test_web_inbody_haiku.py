import json
from datetime import timedelta

import httpx

from web import inbody_haiku as h
from web.config import Settings
from web.modelos import LecturaInbody, Usuario, ahora


def _cliente(texto, estado=200, vistas=None):
    def f(req):
        if vistas is not None:
            vistas.append(req)
        return httpx.Response(estado, json={"content": [{"type": "text", "text": texto}]})
    return httpx.Client(transport=httpx.MockTransport(f))


def _s(llave="k"):
    return Settings(anthropic_api_key=llave)


def test_respuesta_buena_valida_rangos():
    vistas = []
    t = json.dumps({"peso_kg": 80.5, "pgc": 500, "mme_kg": None, "grasa_visceral": 7.0, "fecha": "2026-11-30", "hora": "8:05"})
    out = h.leer_imagen(_s(), b"x", "png", _cliente("```json\n" + t + "\n```", vistas=vistas))
    assert out == {"peso_kg": 80.5, "grasa_visceral": 7, "fecha": "2026-11-30", "hora": "08:05"}
    r = vistas[0]
    assert r.headers["x-api-key"] == "k" and r.headers["anthropic-version"] == "2023-06-01"
    assert json.loads(r.content)["messages"][0]["content"][0]["type"] == "image"


def test_pdf_usa_bloque_document():
    vistas = []
    h.leer_imagen(_s(), b"x", "pdf", _cliente("{}", vistas=vistas))
    assert json.loads(vistas[0].content)["messages"][0]["content"][0]["type"] == "document"


def test_respuesta_rota_o_error_da_vacio():
    assert h.leer_imagen(_s(), b"x", "jpeg", _cliente("no es json")) == {}
    assert h.leer_imagen(_s(), b"x", "jpeg", _cliente("[1,2]")) == {}
    assert h.leer_imagen(_s(), b"x", "jpeg", _cliente("{}", estado=500)) == {}

    def boom(req):
        raise httpx.ConnectError("x")
    assert h.leer_imagen(_s(), b"x", "jpeg", httpx.Client(transport=httpx.MockTransport(boom))) == {}


def test_sin_llave_no_llama():
    vistas = []
    assert h.leer_imagen(_s(""), b"x", "png", _cliente('{"peso_kg": 80}', vistas=vistas)) == {}
    assert vistas == []


def test_tope_mensual(web_ctx):
    db = web_ctx.sesiones()
    u = Usuario(correo="a@x.com")
    db.add(u)
    db.commit()
    assert h.lecturas_del_mes(db, u.id) == 0
    for _ in range(h.LECTURAS_HAIKU_MES):
        h.registrar_lectura(db, u.id)
    db.add(LecturaInbody(usuario_id=u.id, creada=ahora() - timedelta(days=62)))
    db.commit()
    assert h.lecturas_del_mes(db, u.id) == h.LECTURAS_HAIKU_MES
