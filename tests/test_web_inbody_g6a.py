"""G6a InBody: template 570 completo (lb, escala del % de grasa, segmental, historial), % de barras explícito,
vista previa con el historial de la hoja y detalles del formulario."""
import json
import re
from types import SimpleNamespace

import httpx

from ayudas import csrf_de, nuevo
from dashboard import basculas, i18n
from dashboard.basculas.forma import pct_de_barras
from web import ajustes_web, inbody_haiku as h
from web.config import Settings
from web.modelos import Cambio, InBody

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50
LB = 0.45359237
REGLA = [8, 13, 18, 23, 28, 33, 38, 43, 48, 53, 58]
HOJA_570 = {
    "peso_kg": 154.0, "mme_kg": 70.5, "masa_grasa_kg": 33.2, "pgc": 21.5, "altura_cm": 68, "imc": 23.4, "agua_l": 90.7,
    "agua_intra_l": 56.0, "agua_extra_l": 34.7, "masa_magra_seca_kg": 38.1, "masa_magra_total_kg": 120.8, "razon_ecw": 0.376,
    "control_grasa_kg": -5.2, "control_magra_kg": 2.1, "tmb_kcal": 1640, "grasa_visceral": 6,
    "magra_brazo_izq_kg": 7.1, "magra_tronco_kg": 55.0, "grasa_tronco_kg": 15.2,
    "pct": {"peso_kg": 110, "mme_kg": 104, "masa_grasa_kg": 120, "magra_brazo_izq_kg": 101.5, "magra_tronco_kg": 98, "grasa_tronco_kg": 130},
    "estimados": ["peso_kg", "mme_kg", "masa_grasa_kg"], "escalas": {"pgc": REGLA}, "fecha": "2026-11-20", "hora": "08:30",
    "historial": [{"fecha": "2026-11-13", "hora": "09:00", "peso_kg": 156.0, "mme_kg": 70.0, "pgc": 22.4, "razon_ecw": 0.378},
                  {"fecha": "2026-11-06", "hora": "09:10", "peso_kg": 158.0, "mme_kg": 69.8, "pgc": 23.0},
                  {"fecha": "2026-10-30", "peso_kg": 159.0},
                  {"fecha": "no", "peso_kg": 150.0, "mme_kg": 60, "pgc": 20}],
}


def _cliente(hoja, vistas=None, modelo="InBody 570"):
    def f(req):
        if vistas is not None:
            vistas.append(req)
        t = modelo if json.loads(req.content)["max_tokens"] == 100 else json.dumps(hoja)
        return httpx.Response(200, json={"content": [{"type": "text", "text": t}]})
    return httpx.Client(transport=httpx.MockTransport(f))


def _leer(hoja=HOJA_570, **kw):
    return h.leer_imagen(Settings(anthropic_api_key="k"), b"x", "png", _cliente(hoja, **kw))


def test_haiku_570_lb_a_kg_escala_pgc_estimados_segmental_e_historial():
    vistas = []
    out = _leer(vistas=vistas)
    assert out["bascula"] == "570" and out["peso_kg"] == round(154 * LB, 2) and out["mme_kg"] == round(70.5 * LB, 2)
    assert out["altura_cm"] == 173 and out["agua_l"] == round(90.7 * LB, 2) and out["razon_ecw"] == 0.376
    assert out["magra_brazo_izq_kg"] == round(7.1 * LB, 2) and out["pct"]["magra_brazo_izq_kg"] == 101.5 and out["pgc"] == 21.5
    assert out["control_grasa_kg"] == round(-5.2 * LB, 2) and out["tmb_kcal"] == 1640 and out["grasa_visceral"] == 6
    assert out["escalas"] == {"pgc": REGLA} and out["rangos"] == {"pgc": [18, 28]}   # franja normal = del 3.º al 5.º número
    assert out["estimados"] == ["peso_kg", "mme_kg", "masa_grasa_kg"] and out["pct"]["mme_kg"] == 104
    hist = out["historial"]   # 3 filas con fecha válida, ya en kg
    assert [f["fecha"] for f in hist] == ["2026-11-13", "2026-11-06", "2026-10-30"]
    assert hist[0] == {"fecha": "2026-11-13", "hora": "09:00", "peso_kg": round(156 * LB, 2), "mme_kg": round(70 * LB, 2), "pgc": 22.4, "razon_ecw": 0.378}
    texto2 = json.loads(vistas[1].content)["messages"][0]["content"][1]["text"]
    assert "historial" in texto2 and "escalas" in texto2 and "estima el de cada barra" in texto2
    assert json.loads(vistas[1].content)["max_tokens"] == 3000


def test_haiku_570_regla_rara_y_hoja_en_kg():
    out = _leer({**HOJA_570, "escalas": {"pgc": [8, 13, 18]}})
    assert "escalas" not in out and "pgc" not in out.get("rangos", {})
    out = _leer({**HOJA_570, "unidad": "kg", "peso_kg": 70, "altura_cm": 172})
    assert out["peso_kg"] == 70 and out["altura_cm"] == 172


def test_prompt_pide_estimar_solo_con_estimar_o_sin_rango():
    assert "estima el de cada barra" in h._prompt(basculas.template("570"))
    p120 = h._prompt(basculas.template("inbody120"))
    assert "solo de mme_kg" in p120 and "historial" not in p120 and "escalas" not in p120
    assert "estima" not in h._prompt(basculas.template("generica")).split("No inventes")[0].split("`fecha`")[1]


def test_pct_barras_explicito():
    med = {"peso_kg": 90, "rangos": {"peso_kg": [60, 81]}}
    t120, t570 = basculas.template("inbody120"), basculas.template("570")
    assert t120["pct_barras"] == "calcular_de_rangos" and t570["pct_barras"] == "estimar" and "pct_barras" not in basculas.template("generica")
    assert pct_de_barras(med, t120) == {"peso_kg": 127}
    assert pct_de_barras(med, t570) == {} and pct_de_barras(med, basculas.template("generica")) == {} and pct_de_barras(med, None) == {}


def _foto(monkeypatch, web_ctx, hoja):
    web_ctx.app.state.settings.anthropic_api_key = "k"
    monkeypatch.setattr(h, "leer_imagen", lambda s, d, t, cliente=None: {**hoja, "bascula": "570"})


def _subir(cl, url="/cuerpo/subir", **extra):
    return cl.post(url, data={"csrf": csrf_de(cl.get("/cuerpo").text), **extra}, files={"archivo": ("f.png", PNG)})


def _guardadas(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return {m.fecha: m.valores for m in db.query(InBody).filter_by(usuario_id=uid)}


def _ocultos(r):
    import html
    return {k: html.unescape(v) for k, v in re.findall(r'name="(payload|firma)" value="([^"]*)"', r.text)}


def test_vista_previa_con_historial_estados_y_un_solo_cambio(web_ctx, monkeypatch):
    uid, cl = nuevo(web_ctx)
    leido = h._validar(HOJA_570, basculas.template("570"))
    _foto(monkeypatch, web_ctx, leido)
    with web_ctx.sesiones() as db:   # 13 nov: guardada a mano (se reemplaza); 6 nov: de CSV (mejor origen, se omite)
        db.add(InBody(usuario_id=uid, fecha="2026-11-13", valores={"fecha": "2026-11-13", "peso_kg": 90, "pgc": 30, "mme_kg": 30, "tmb_kcal": 1700, "origen": "manual"}))
        db.add(InBody(usuario_id=uid, fecha="2026-11-06", valores={"fecha": "2026-11-06", "peso_kg": 91, "pgc": 30, "mme_kg": 30, "origen": "csv"}))
        db.commit()
    antes = _guardadas(web_ctx, uid)
    r = _subir(cl)
    assert r.status_code == 200 and "Importar" in r.text and "2026-11-13" in r.text and "2026-11-20" in r.text
    assert "ya hay una guardada con mejor origen" in r.text and "1 nuevas, 1 se reemplazan" in r.text
    assert "faltan peso, grasa o músculo" in r.text   # 30 oct solo trae peso
    assert _guardadas(web_ctx, uid) == antes   # nada se guarda hasta confirmar
    with web_ctx.sesiones() as db:
        n0 = db.query(Cambio).count()
    c = cl.post("/cuerpo/importar", data={"csrf": csrf_de(cl.get("/cuerpo").text), **_ocultos(r)})
    assert c.status_code == 303
    g = _guardadas(web_ctx, uid)
    assert set(g) == {"2026-11-20", "2026-11-13", "2026-11-06"} and g["2026-11-06"]["peso_kg"] == 91
    nueva = g["2026-11-20"]
    assert nueva["bascula"] == "570" and nueva["origen"] == "foto" and nueva["escalas"] == {"pgc": REGLA} and nueva["rangos"]["pgc"] == [18, 28]
    assert nueva["estimados"] == ["peso_kg", "mme_kg", "masa_grasa_kg"] and nueva["pct"]["mme_kg"] == 104
    rep = g["2026-11-13"]   # reemplaza: pisa esos campos y conserva lo que ya tenía
    assert rep["peso_kg"] == round(156 * LB, 2) and rep["razon_ecw"] == 0.378 and rep["tmb_kcal"] == 1700 and rep["origen"] == "foto"
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).count() == n0 + 1


def test_hoja_con_historial_sin_filas_validas_sigue_el_formulario(web_ctx, monkeypatch):
    uid, cl = nuevo(web_ctx)
    _foto(monkeypatch, web_ctx, h._validar({**HOJA_570, "historial": [{"fecha": "2026-11-13", "peso_kg": 150}]}, basculas.template("570")))
    r = _subir(cl)
    assert 'name="peso_kg"' in r.text and "Revisa los números" in r.text and 'name="escala_pgc" value="8,13,18' in r.text


def test_formulario_con_escala_guarda_escala_y_rango(web_ctx, monkeypatch):
    uid, cl = nuevo(web_ctx)
    _foto(monkeypatch, web_ctx, h._validar({**HOJA_570, "historial": []}, basculas.template("570")))
    r = _subir(cl)
    assert 'name="pgc_min" value="18"' in r.text
    d = {k: v for k, v in re.findall(r'name="([a-z_0-9]+)" value="([^"]*)"', r.text)}
    d["csrf"] = csrf_de(cl.get("/cuerpo").text)
    assert cl.post("/cuerpo/nuevo", data=d, follow_redirects=False).status_code == 303
    m = _guardadas(web_ctx, uid)["2026-11-20"]
    assert m["escalas"] == {"pgc": REGLA} and m["rangos"]["pgc"] == [18, 28]


def test_fecha_legible_por_idioma():
    def req(idioma):
        return SimpleNamespace(state=SimpleNamespace(idioma=idioma, t=lambda k, **v: i18n.t(k, idioma, **v)))
    assert ajustes_web.fecha_legible(req("es"), "2026-11-20") == "20 nov 2026"
    assert ajustes_web.fecha_legible(req("en"), "2026-11-20") == "Nov 20, 2026"
    assert ajustes_web.fecha_legible(req("es"), "rara") == "rara"


def test_cambiar_bascula_conserva_lo_tecleado_y_no_guarda(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = cl.post("/cuerpo/nuevo", data={"csrf": csrf_de(cl.get("/cuerpo").text), "accion": "cambiar_bascula", "bascula": "570",
                                       "fecha": "2026-11-20", "peso_kg": "80,5", "pgc": "21", "nota": "x"})
    assert r.status_code == 200 and 'name="peso_kg" value="80,5"' in r.text and 'name="pgc" value="21"' in r.text
    assert 'name="angulo_fase"' in r.text and 'value="570" selected' in r.text and "Cambiar báscula" in r.text
    assert _guardadas(web_ctx, uid) == {}
    assert 'method="get"' not in r.text.split("cuerpo-bascula-sel")[1][:300]


def test_cambiar_bascula_al_editar_no_guarda(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-20", valores={"fecha": "2026-11-20", "peso_kg": 80, "pgc": 20, "mme_kg": 35}))
        db.commit()
    r = cl.post("/cuerpo/2026-11-20/editar", data={"csrf": csrf_de(cl.get("/cuerpo").text), "accion": "cambiar_bascula", "bascula": "inbody120",
                                                   "fecha": "2026-11-20", "peso_kg": "99", "pgc": "20", "mme_kg": "35"})
    assert r.status_code == 200 and 'name="peso_kg" value="99"' in r.text and _guardadas(web_ctx, uid)["2026-11-20"]["peso_kg"] == 80


def test_vista_previa_avisa_bascula_no_reconocida(web_ctx):
    uid, cl = nuevo(web_ctx)
    enc = "Date,Measurement device.,Weight(kg),Skeletal Muscle Mass(kg),Percent Body Fat(%)"
    csv = (enc + "\n20261101080000,Zzz 9,80,35,20\n20261108080000,Zzz 9,79,35.2,19.5\n").encode()
    r = cl.post("/cuerpo/subir", data={"csrf": csrf_de(cl.get("/cuerpo").text)}, files={"archivo": ("h.csv", csv)})
    assert "2 nuevas" in r.text and "No reconocimos esta báscula" in r.text
    ok = cl.post("/cuerpo/subir", data={"csrf": csrf_de(cl.get("/cuerpo").text)},
                 files={"archivo": ("h.csv", (enc + "\n20261101080000,570,80,35,20\n20261108080000,570,79,35.2,19.5\n").encode())})
    assert "2 nuevas" in ok.text and "No reconocimos" not in ok.text
