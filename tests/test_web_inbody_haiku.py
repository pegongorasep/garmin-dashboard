import json
from datetime import timedelta

import httpx

from dashboard import basculas
from web import inbody_haiku as h
from web.config import Settings
from web.modelos import LecturaInbody, Usuario, ahora


def _cliente(texto, estado=200, vistas=None, modelo="InBody 120"):
    """Responde `texto` (con `modelo` impreso metido en el JSON, si es un objeto)."""
    def f(req):
        if vistas is not None:
            vistas.append(req)
        t = texto
        if modelo and texto.startswith("{") and texto != "{}":
            t = json.dumps({"modelo": modelo, **json.loads(texto)})
        return httpx.Response(estado, json={"content": [{"type": "text", "text": t}]})
    return httpx.Client(transport=httpx.MockTransport(f))


def _s(llave="k"):
    return Settings(anthropic_api_key=llave)


def test_respuesta_buena_valida_rangos():
    vistas = []
    t = json.dumps({"modelo": "InBody120", "peso_kg": 80.5, "pgc": 500, "mme_kg": None, "grasa_visceral": 7.0, "fecha": "2026-11-30", "hora": "8:05"})
    out = h.leer_imagen(_s(), b"x", "png", _cliente("```json\n" + t + "\n```", vistas=vistas))
    assert out == {"peso_kg": 80.5, "grasa_visceral": 7, "fecha": "2026-11-30", "hora": "08:05", "bascula": "InBody 120"}
    r = vistas[0]
    assert r.headers["x-api-key"] == "k" and r.headers["anthropic-version"] == "2023-06-01"
    assert json.loads(r.content)["messages"][0]["content"][0]["type"] == "image"


def test_una_sola_llamada_con_instrucciones_del_catalogo():
    vistas = []
    h.leer_imagen(_s(), b"x", "png", _cliente("{}", vistas=vistas))
    assert len(vistas) == 1
    p = json.loads(vistas[0].content)
    texto = p["messages"][0]["content"][1]["text"]
    assert p["max_tokens"] == h.MAX_TOKENS and vistas[0].extensions["timeout"]["read"] == h.ESPERA_S
    assert "InBody" in texto and "Músculo-grasa" in texto and "- masa_grasa_kg (kg) [en: Body Fat Mass; es: Masa grasa corporal]" in texto
    for clave, d in basculas.catalogo()["claves"].items():
        assert f"- {clave} ({d['unidad'] or 'sin unidad'}) [en: " in texto, clave
    assert all(x in texto for x in ("rangos", "historial", "escalas", "desconocidos", "modelo", "altura_ft"))


def test_la_etiqueta_sale_del_modelo_impreso():
    for dicho, etiqueta in (("Es la InBody570.", "InBody 570"), ("270", "InBody 270"), ("InBody770", "InBody 770"),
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


def test_modelo_no_visible():
    for dicho in (None, "no_visible", "La hoja no deja ver ningún modelo de báscula con claridad suficiente."):
        assert h.leer_imagen(_s(), b"x", "png", _cliente('{"peso_kg": 70}', modelo=dicho)) == {"peso_kg": 70}, dicho
    assert h.leer_imagen(_s(), b"x", "png", _cliente('{"unidad": "kg"}', modelo="InBody 120")) == {}   # solo el modelo: nada


def test_pdf_usa_bloque_document():
    vistas = []
    h.leer_imagen(_s(), b"x", "pdf", _cliente("{}", vistas=vistas))
    assert json.loads(vistas[0].content)["messages"][0]["content"][0]["type"] == "document"


def test_respuesta_rota_o_error_da_vacio():
    assert h.leer_imagen(_s(), b"x", "jpeg", _cliente("no es json")) == {}
    assert h.leer_imagen(_s(), b"x", "jpeg", _cliente("[1,2]")) == {}
    assert h.leer_imagen(_s(), b"x", "jpeg", _cliente("{}", estado=500)) == {"_fallo": True}
    assert h.leer_imagen(_s(), b"x", "jpeg", _cliente("{}", estado=400)) == {}   # the file was refused

    def boom(req):
        raise httpx.ConnectError("x")
    assert h.leer_imagen(_s(), b"x", "jpeg", httpx.Client(transport=httpx.MockTransport(boom))) == {"_fallo": True}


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


def test_sin_pensamiento_y_registro_sin_contenido(capsys):
    vistas = []
    h.leer_imagen(_s(), b"x", "png", _cliente('{"peso_kg": 81.7}', vistas=vistas))
    assert json.loads(vistas[0].content)["thinking"] == {"type": "disabled"}
    h.leer_imagen(_s(), b"x", "png", _cliente("secreto", estado=400))
    sale = capsys.readouterr().out
    assert [json.loads(r)["inbody"]["status"] for r in sale.splitlines()] == [200, 400]
    assert "81.7" not in sale and "secreto" not in sale
