"""U3 InBody: formulario con báscula obligatoria y «Más datos», lote sin báscula y la hoja completa en Cuerpo."""
import html as _html
import json
import re
import shutil

import pytest

from ayudas import csrf_de, nuevo
from dashboard.metricas.inbody import composicion
from test_sitio_arte import DOM
from test_sitio_progreso_aislado import SITE, _node
from web.modelos import InBody

BASE = {"fecha": "2026-11-20", "peso_kg": "80", "pgc": "20", "mme_kg": "35"}
VIEJA = {"fecha": "2026-11-20", "peso_kg": 80, "pgc": 20, "mme_kg": 35}
CSV = ("Date,Weight(kg),Skeletal Muscle Mass(kg),Percent Body Fat(%)\n"
       "20261101080000,80,35,20\n20261108080000,79,35.2,19.5\n").encode()


def _meds(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return {m.fecha: m.valores for m in db.query(InBody).filter_by(usuario_id=uid)}


def _agrega(web_ctx, uid, **v):
    with web_ctx.sesiones() as db:
        m = {**VIEJA, **v}
        db.add(InBody(usuario_id=uid, fecha=m["fecha"], valores=m))
        db.commit()


def _post(cl, url="/cuerpo/nuevo", **c):
    return cl.post(url, data={"csrf": csrf_de(cl.get("/cuerpo").text), **c}, follow_redirects=False)


def _abierto(h):
    return re.search(r'<details class="cuerpo-mas"( open)?>', h)[1] is not None


def test_obligatorios_arriba_y_mas_datos_cerrado(web_ctx):
    _, cl = nuevo(web_ctx)
    h = cl.get("/cuerpo/nuevo").text
    arriba, abajo = h.split('<details class="cuerpo-mas"')
    for n in ("fecha", "peso_kg", "pgc", "mme_kg", "bascula"):
        assert re.search(rf'name="{n}" value="[^"]*"[^>]* required', arriba), n
    for n in ("hora", "agua_l", "peso_kg_min", "pgc_max", "mme_kg_pct"):
        assert f'name="{n}"' in abajo, n
    assert 'name="peso_kg"' not in abajo and not _abierto(h)


def test_bascula_vacia_es_error_y_el_error_dentro_abre(web_ctx):
    uid, cl = nuevo(web_ctx)
    for vacia in ({}, {"bascula": " <> "}):
        r = _post(cl, **BASE, **vacia)
        assert r.status_code == 400 and "Báscula: es obligatorio" in r.text and not _abierto(r.text)
    r = _post(cl, **BASE, bascula="InBody 270", agua_l="abc")
    assert r.status_code == 400 and _abierto(r.text) and not _meds(web_ctx, uid)


def test_datalist_con_las_usadas_y_las_comunes(web_ctx):
    uid, cl = nuevo(web_ctx)
    _agrega(web_ctx, uid, bascula="Tanita BC-418")
    _agrega(web_ctx, uid, fecha="2026-11-21", bascula="InBody270")
    h = cl.get("/cuerpo/nuevo").text
    opciones = re.findall(r'<option value="([^"]*)"></option>', h.split('<datalist id="basculas-usadas">')[1].split("</datalist>")[0])
    assert opciones == ["InBody270", "Tanita BC-418", "InBody 120", "InBody 570", "InBody 770"]


def test_editar_medicion_vieja_sin_etiqueta_pide_la_bascula(web_ctx):
    uid, cl = nuevo(web_ctx)
    _agrega(web_ctx, uid, agua_l=45)
    h = cl.get("/cuerpo/2026-11-20/editar").text
    assert 'name="bascula" value=""' in h and _abierto(h)
    assert _post(cl, "/cuerpo/2026-11-20/editar", **BASE, agua_l="45").status_code == 400
    assert _post(cl, "/cuerpo/2026-11-20/editar", **BASE, agua_l="45", bascula="InBody 120").status_code == 303
    assert _meds(web_ctx, uid)["2026-11-20"]["bascula"] == "InBody 120"


def _subir(cl, datos):
    return cl.post("/cuerpo/subir", data={"csrf": csrf_de(cl.get("/cuerpo").text)}, files={"archivo": ("h.csv", datos)})


def _importar(cl, r, **c):
    ocultos = {k: _html.unescape(v) for k, v in re.findall(r'name="(payload|firma)" value="([^"]*)"', r.text)}
    return _post(cl, "/cuerpo/importar", **ocultos, **c)


def test_importar_lote_sin_bascula_pide_una(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, CSV)
    assert re.search(r'name="bascula" value=""[^>]* required', r.text)
    mal = _importar(cl, r, bascula="  ")
    assert mal.status_code == 400 and "Báscula: es obligatorio" in mal.text and not _meds(web_ctx, uid)
    assert _importar(cl, mal, bascula="InBody 270").status_code == 303
    assert {m["bascula"] for m in _meds(web_ctx, uid).values()} == {"InBody 270"}


def test_las_filas_sin_bascula_usan_la_del_archivo(web_ctx):
    uid, cl = nuevo(web_ctx)
    datos = ("Date,Measurement device.,Weight(kg),Skeletal Muscle Mass(kg),Percent Body Fat(%)\n"
             "20261101080000,570,80,35,20\n20261108080000,,79,35.2,19.5\n").encode()
    r = _subir(cl, datos)
    assert 'name="bascula"' not in r.text.split('action="/cuerpo/importar"')[1]
    assert _importar(cl, r).status_code == 303
    assert [m["bascula"] for m in _meds(web_ctx, uid).values()] == ["InBody 570", "InBody 570"]


def _pinta(comp):
    src = (SITE / "vista_progreso.js").read_text(encoding="utf-8")
    trozo = src[src.index("// --- Composición corporal"):src.index("// --- Cuerpo: recuperación")]
    base = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js"))
    return _node(DOM + base + """
const PINTAR = { cuerpo: [] }; const miniLinea = () => ({});
MESES.push(..."ene feb mar abr may jun jul ago sep oct nov dic".split(" "));
""" + trozo + """
const t = tarjetaComposicion(%s);
console.log(JSON.stringify({ textos: todos(t).flatMap((n) => [n.texto, ...(n.hijos || []).map((x) => x && x.texto)]).filter(Boolean),
  abiertos: todos(t).filter((n) => (n.attrs || {}).open !== undefined).length }));
""" % json.dumps(comp))


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_la_hoja_pinta_agua_y_otros_y_no_truena_sin_ellos():
    med = {**VIEJA, "bascula": "InBody 770", "razon_ecw": 0.378, "ecw_tronco": 0.381, "angulo_fase": 6.1, "control_magra_kg": 1.5}
    comp = composicion({"mediciones": [med]})
    r = _pinta(comp)
    todo = " | ".join(str(x) for x in r["textos"])
    for s in ("sitio.ib.agua", "0.378", "0.381", "6.1", "sitio.ib.cp_magra", comp["hoja"]["otros"][0]["nombre"]):
        assert s in todo, s
    assert r["abiertos"] == 0
    for k in ("agua", "otros", "rangos", "control_peso", "segmental_ecw"):
        comp["hoja"].pop(k, None)
    todo = " | ".join(str(x) for x in _pinta(comp)["textos"])
    assert "sitio.ib.agua" not in todo and "0.381" not in todo
