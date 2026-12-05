"""Carga de textos del sitio: reintentos, copia del teléfono y nunca claves a la vista (node)."""
import json
import subprocess

from dashboard import i18n
from test_sitio_arte import DOM, SITE, con_node

MUNDO = """
globalThis.localStorage = { d: {}, getItem(k) { return k in this.d ? this.d[k] : null; }, setItem(k, v) { this.d[k] = String(v); } };
globalThis.setTimeout = (f) => { f(); };
globalThis.window = globalThis;
document.documentElement = {};
let pedidas = 0, red = [];   // lo que contesta cada intento: un objeto (200), un número (estado) o null (sin red); el último se repite
globalThis.fetch = async () => {
  const x = red[Math.min(pedidas++, red.length - 1)];
  if (x === null) throw new Error("Load failed");
  return typeof x === "number" ? { ok: false, status: x } : { ok: true, json: async () => x };
};
const EN = { "sitio.meses": "Jan,Feb", "sitio.dias": "Mon,Tue", "sitio.x": "Hi" };
"""


def _node(js):
    fuente = (SITE / "base.js").read_text(encoding="utf-8")
    r = subprocess.run(["node", "-e", DOM + fuente + MUNDO + "(async () => {" + js + "})();"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_reintenta_y_guarda_la_copia():
    r = _node("""red = [null, 503, EN]; const ok = await cargarIdioma("en");
console.log(JSON.stringify([ok, pedidas, IDIOMA, T("sitio.x"), MESES, "textos-en" in localStorage.d]));""")
    assert r == [True, 3, "en", "Hi", ["Jan", "Feb"], True]


@con_node
def test_sin_red_usa_la_copia_del_telefono():
    r = _node("""localStorage.setItem("textos-en", JSON.stringify(EN)); red = [null]; const ok = await cargarIdioma("en");
console.log(JSON.stringify([ok, pedidas, IDIOMA, T("sitio.x")]));""")
    assert r == [True, 3, "en", "Hi"]


@con_node
def test_sin_red_ni_copia_no_da_el_idioma_por_cargado():
    r = _node("""red = [null]; const ok = await cargarIdioma("en");
console.log(JSON.stringify([ok, IDIOMA, MESES, "idioma" in localStorage.d]));""")
    assert r == [False, "es", [], False]


@con_node
def test_si_falla_el_segundo_idioma_se_queda_el_primero():
    r = _node("""red = [EN]; await cargarIdioma("en"); red = [null]; const ok = await cargarIdioma("es");
console.log(JSON.stringify([ok, IDIOMA, T("sitio.x")]));""")
    assert r == [False, "en", "Hi"]


@con_node
def test_textos_de_la_pantalla_de_error_iguales_al_catalogo():
    r = _node("console.log(JSON.stringify(TEXTOS_ERROR));")
    assert set(r) == set(i18n.idiomas())
    for idioma, textos in r.items():
        assert textos == {k: i18n.t(k, idioma) for k in textos}


def test_sin_textos_la_app_no_se_pinta():
    vistas = (SITE / "vistas.js").read_text(encoding="utf-8")
    inicio = vistas[vistas.index("async function iniciar()"):]
    falla = inicio.index("if (!(await cargarIdioma(idiomaInicial())))")
    assert falla < inicio.index("DS.errorCarga") < inicio.index("return;") < inicio.index("pintarTabs()")


def test_el_service_worker_sirve_la_copia_de_los_textos_si_el_servidor_falla():
    sw = (SITE / "sw.js").read_text(encoding="utf-8")
    assert '!url.pathname.endsWith("/data.json") && resp.status >= 500' in sw
