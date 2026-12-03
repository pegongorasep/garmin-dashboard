import json
from datetime import timedelta

import httpx

from web import inbody_haiku as h
from web.config import Settings
from web.modelos import LecturaInbody, Usuario, ahora


def _cliente(texto, estado=200, vistas=None, modelo="InBody 120"):
    """Responde `modelo` a la primera pasada (max_tokens 100) y `texto` a la segunda."""
    def f(req):
        if vistas is not None:
            vistas.append(req)
        t = modelo if json.loads(req.content)["max_tokens"] == 100 else texto
        return httpx.Response(estado, json={"content": [{"type": "text", "text": t}]})
    return httpx.Client(transport=httpx.MockTransport(f))


def _s(llave="k"):
    return Settings(anthropic_api_key=llave)


def test_respuesta_buena_valida_rangos():
    vistas = []
    t = json.dumps({"peso_kg": 80.5, "pgc": 500, "mme_kg": None, "grasa_visceral": 7.0, "fecha": "2026-11-30", "hora": "8:05"})
    out = h.leer_imagen(_s(), b"x", "png", _cliente("```json\n" + t + "\n```", vistas=vistas))
    assert out == {"peso_kg": 80.5, "grasa_visceral": 7, "fecha": "2026-11-30", "hora": "08:05", "bascula": "InBody 120"}
    r = vistas[0]
    assert r.headers["x-api-key"] == "k" and r.headers["anthropic-version"] == "2023-06-01"
    assert json.loads(r.content)["messages"][0]["content"][0]["type"] == "image"


def test_dos_pasadas_con_el_contexto_unico():
    vistas = []
    h.leer_imagen(_s(), b"x", "png", _cliente("{}", vistas=vistas))
    assert len(vistas) == 2
    p1, p2 = (json.loads(v.content) for v in vistas)
    assert p1["max_tokens"] == 100 and p2["max_tokens"] == 3000
    assert "no_visible" in p1["messages"][0]["content"][1]["text"]
    texto2 = p2["messages"][0]["content"][1]["text"]
    assert "InBody" in texto2 and "Músculo-grasa" in texto2 and "masa_grasa_kg (kg)" in texto2 and "rangos" in texto2
    assert "kcal_recomendadas (kcal)" in texto2 and "historial" in texto2 and "escalas" in texto2
    assert vistas[1].extensions["timeout"]["read"] > vistas[0].extensions["timeout"]["read"]


def test_la_etiqueta_sale_del_modelo_impreso():
    for dicho, etiqueta in (("Es la InBody570.", "InBody 570"), ("270", "InBody 270"), ("InBody 770", "InBody 770"),
                            ("Tanita BC-418", "Tanita BC-418")):
        assert h.leer_imagen(_s(), b"x", "png", _cliente('{"peso_kg": 70}', modelo=dicho))["bascula"] == etiqueta, dicho


def test_rangos_pct_estimados_validados_y_basura_fuera():
    t = json.dumps({"peso_kg": 93.8, "agua_l": 47.1, "mme_kg": 39.1,
                    "rangos": {"peso_kg": [59.9, 81.1], "agua_l": [43, 40], "pgc": [10, "20"], "tmb_kcal": [100, 200],
                               "inventada": [1, 2], "imc": [18.5]},
                    "pct": {"mme_kg": 117, "magra_tronco_kg": 0, "grasa_tronco_kg": "284,2", "x": 5, "imc": -3},
                    "estimados": ["mme_kg", "peso_kg", "inventada", 7], "hora": "25:00", "fecha": "ayer"})
    out = h.leer_imagen(_s(), b"x", "png", _cliente(t))
    assert out == {"peso_kg": 93.8, "agua_l": 47.1, "mme_kg": 39.1, "rangos": {"peso_kg": [59.9, 81.1], "pgc": [10, 20]},
                   "pct": {"mme_kg": 117, "grasa_tronco_kg": 284.2, "peso_kg": 133}, "estimados": ["mme_kg"], "bascula": "InBody 120"}


def test_modelo_no_visible_y_falla_de_la_primera():
    for dicho in ("no_visible", "La hoja no deja ver ningún modelo de báscula con claridad suficiente."):
        assert h.leer_imagen(_s(), b"x", "png", _cliente('{"peso_kg": 70}', modelo=dicho)) == {"peso_kg": 70}, dicho
    vistas = []

    def f(req):
        vistas.append(req)
        if json.loads(req.content)["max_tokens"] == 100:
            raise httpx.ConnectError("x")
        return httpx.Response(200, json={"content": [{"type": "text", "text": '{"peso_kg": 70}'}]})
    out = h.leer_imagen(_s(), b"x", "png", httpx.Client(transport=httpx.MockTransport(f)))
    assert out == {"peso_kg": 70} and len(vistas) == 2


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
